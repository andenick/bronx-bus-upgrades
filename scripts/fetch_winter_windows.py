#!/usr/bin/env python3
"""Download and project Cornell Tech Bus Observatory S3 Parquet files for 4 winter windows."""

from __future__ import annotations

import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

BUCKET_URL = "https://busobservatory-lake.s3.amazonaws.com"
PREFIX_BASE = "feeds/nyct_mta_bus_gtfsrt/COMPACTED_nyct_mta_bus_gtfsrt_"
S3_NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

OUT_DIR = Path("/home/antigravity/bronx-bus-upgrades/data/pings")
TMP_DIR = Path("/tmp/gps_win_")

READ_COLS = [
    "vehicle.trip.trip_id",
    "vehicle.trip.route_id",
    "vehicle.trip.direction_id",
    "vehicle.position.latitude",
    "vehicle.position.longitude",
    "vehicle.timestamp",
    "vehicle.stop_id",
    "vehicle.vehicle.id",
]

CANONICAL_SCHEMA = pa.schema([
    ("ts_utc", pa.int64()),
    ("local_date", pa.string()),
    ("local_hour", pa.int8()),
    ("route_id_raw", pa.string()),
    ("route_id_base", pa.string()),
    ("trip_id", pa.string()),
    ("direction_id", pa.int8()),
    ("vehicle_id", pa.string()),
    ("lat", pa.float64()),
    ("lon", pa.float64()),
    ("stop_id", pa.string()),
])


def date_range(start_s: str, end_s: str) -> list[str]:
    d = date.fromisoformat(start_s)
    end = date.fromisoformat(end_s)
    out = []
    while d <= end:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


WINDOWS = {
    "win_2026_nov": {
        "s3_dates": date_range("2026-11-09", "2026-11-20"),
        "keep_dates": [
            "2026-11-09", "2026-11-10", "2026-11-12", "2026-11-13",
            "2026-11-16", "2026-11-17", "2026-11-18",
        ],
        "notes": "Excludes 2026-11-11 (Veterans Day); 7 normal weekdays.",
    },
    "win_2025_nov": {
        "s3_dates": date_range("2025-11-10", "2025-11-20"),
        "keep_dates": [
            "2025-11-10", "2025-11-12", "2025-11-13", "2025-11-14",
            "2025-11-17", "2025-11-18", "2025-11-19",
        ],
        "notes": "Excludes 2025-11-11 (Veterans Day); 7 normal weekdays.",
    },
    "win_2026_dec": {
        "s3_dates": date_range("2026-12-14", "2026-12-25"),
        "keep_dates": [
            "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17",
            "2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23",
        ],
        "notes": "8 post-Fordham opening weekdays, avoiding 2026-12-24 Christmas Eve.",
    },
    "win_2025_dec": {
        "s3_dates": date_range("2025-12-15", "2025-12-25"),
        "keep_dates": [
            "2025-12-15", "2025-12-16", "2025-12-17", "2025-12-18",
            "2025-12-19", "2025-12-22", "2025-12-23",
        ],
        "notes": "7 normal weekdays, avoiding 2025-12-24 Christmas Eve.",
    },
}


def list_keys_for_date(d: str) -> list[tuple[str, int]]:
    keys: list[tuple[str, int]] = []
    continuation = None
    while True:
        params = {"list-type": "2", "prefix": f"{PREFIX_BASE}{d}"}
        if continuation:
            params["continuation-token"] = continuation
        r = requests.get(BUCKET_URL, params=params, timeout=30)
        r.raise_for_status()
        root = ET.fromstring(r.text)
        for c in root.findall("s3:Contents", S3_NS):
            k = c.find("s3:Key", S3_NS).text
            s = int(c.find("s3:Size", S3_NS).text)
            if k.endswith(".parquet"):
                keys.append((k, s))
        is_trunc = root.find("s3:IsTruncated", S3_NS)
        if is_trunc is not None and is_trunc.text == "true":
            continuation = root.find("s3:NextContinuationToken", S3_NS).text
        else:
            break
    return sorted(keys)


def to_string_col(arr: pa.ChunkedArray | pa.Array) -> pa.Array:
    if isinstance(arr, pa.ChunkedArray):
        arr = arr.combine_chunks()
    if pa.types.is_string(arr.type):
        return arr
    return pc.cast(arr, pa.string())


def process_timestamp(ts_col: pa.ChunkedArray) -> tuple[pa.Array, pa.Array, pa.Array, pa.Array]:
    """Return (ts_utc_int64, local_date_str, local_hour_int8, dow_int8)."""
    t = ts_col.type
    if pa.types.is_timestamp(t):
        if t.tz is None:
            ts_utc = pc.assume_timezone(ts_col, "UTC")
        elif t.tz != "UTC":
            ts_utc = pc.cast(ts_col, pa.timestamp(t.unit, tz="UTC"))
        else:
            ts_utc = ts_col
        ts_utc_s = pc.cast(pc.floor_temporal(ts_utc, unit="second"), pa.timestamp("s", tz="UTC"))
    elif pa.types.is_integer(t) or pa.types.is_floating(t):
        ts_i64 = pc.cast(ts_col, pa.int64(), safe=False)
        ts_utc_s = pc.cast(ts_i64, pa.timestamp("s", tz="UTC"))
    else:
        raise TypeError(f"Unsupported vehicle.timestamp type: {t}")

    ts_epoch = pc.cast(ts_utc_s, pa.int64())
    ts_ny = pc.cast(ts_utc_s, pa.timestamp("s", tz="America/New_York"))
    local_date = pc.strftime(ts_ny, format="%Y-%m-%d")
    local_hour = pc.cast(pc.hour(ts_ny), pa.int8())
    dow = pc.cast(pc.day_of_week(ts_ny, count_from_zero=True), pa.int8())
    return (
        ts_epoch.combine_chunks(),
        local_date.combine_chunks(),
        local_hour.combine_chunks(),
        dow.combine_chunks(),
    )


def download_and_project(win_name: str, key: str, expected_size: int) -> tuple[pa.Table | None, dict]:
    fname = key.split("/")[-1].replace(":", "-")
    tmp_path = TMP_DIR / f"{win_name}__{fname}"
    url = f"{BUCKET_URL}/{key}"
    t0 = time.time()
    stats = {
        "key": key,
        "expected_size": expected_size,
        "raw_rows": 0,
        "kept_rows_pre_dedup": 0,
        "ts_raw_type": None,
        "dir_raw_type": None,
        "min_local_date": None,
        "max_local_date": None,
        "error": None,
    }

    try:
        # Download with retries
        last_err = None
        for attempt in range(1, 5):
            try:
                with requests.get(url, stream=True, timeout=(20, 120)) as r:
                    r.raise_for_status()
                    with open(tmp_path, "wb") as f:
                        for chunk in r.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                f.write(chunk)
                actual_size = tmp_path.stat().st_size
                if expected_size > 0 and actual_size != expected_size:
                    raise IOError(f"Size mismatch: got {actual_size}, expected {expected_size}")
                last_err = None
                break
            except Exception as e:
                last_err = e
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
                if attempt < 4:
                    time.sleep(2 * attempt)
        if last_err is not None:
            raise last_err

        # Read only required columns
        tbl = pq.read_table(tmp_path, columns=READ_COLS)
        stats["raw_rows"] = tbl.num_rows
        stats["ts_raw_type"] = str(tbl.schema.field("vehicle.timestamp").type)
        stats["dir_raw_type"] = str(tbl.schema.field("vehicle.trip.direction_id").type)

        if tbl.num_rows == 0:
            return None, stats

        # Normalize route first to prune aggressively before heavy timestamp formatting
        route_raw_col = to_string_col(tbl["vehicle.trip.route_id"])
        route_norm = pc.utf8_upper(pc.utf8_trim_whitespace(route_raw_col))
        route_norm = pc.utf8_trim_whitespace(
            pc.replace_substring_regex(route_norm, pattern=r"^(MTA NYCT_|MTABC_)", replacement="")
        )
        route_base = pc.utf8_rtrim(route_norm, characters="+")

        route_valid = pc.and_kleene(
            pc.is_valid(route_base),
            pc.or_kleene(
                pc.equal(route_base, "B41"),
                pc.starts_with(route_base, pattern="BX"),
            ),
        )
        lat_col = pc.cast(tbl["vehicle.position.latitude"], pa.float64()).combine_chunks()
        lon_col = pc.cast(tbl["vehicle.position.longitude"], pa.float64()).combine_chunks()
        veh_col = to_string_col(tbl["vehicle.vehicle.id"])
        ts_col = tbl["vehicle.timestamp"]

        req_mask = pc.and_kleene(
            route_valid,
            pc.and_kleene(
                pc.and_kleene(pc.is_finite(lat_col), pc.is_finite(lon_col)),
                pc.and_kleene(pc.is_valid(veh_col), pc.is_valid(ts_col)),
            ),
        )
        req_mask = pc.fill_null(req_mask, False)

        # Filter early
        idx = pc.indices_nonzero(req_mask)
        if len(idx) == 0:
            return None, stats

        ts_f = pc.take(ts_col, idx)
        ts_utc, local_date, local_hour, dow = process_timestamp(ts_f)

        time_mask = pc.fill_null(
            pc.and_kleene(
                pc.less(dow, 5),
                pc.and_kleene(pc.greater_equal(local_hour, 6), pc.less(local_hour, 20)),
            ),
            False,
        )
        t_idx = pc.indices_nonzero(time_mask)
        if len(t_idx) == 0:
            return None, stats

        orig_idx = pc.take(idx, t_idx)

        ts_utc_k = pc.take(ts_utc, t_idx)
        local_date_k = pc.take(local_date, t_idx)
        local_hour_k = pc.take(local_hour, t_idx)
        route_raw_k = pc.take(route_norm, orig_idx)
        route_base_k = pc.take(route_base, orig_idx)
        trip_k = pc.take(to_string_col(tbl["vehicle.trip.trip_id"]), orig_idx)
        dir_raw_k = pc.take(tbl["vehicle.trip.direction_id"].combine_chunks(), orig_idx)
        if pa.types.is_floating(dir_raw_k.type):
            dir_raw_k = pc.if_else(pc.is_nan(dir_raw_k), pa.scalar(None, type=dir_raw_k.type), dir_raw_k)
        dir_k = pc.cast(dir_raw_k, pa.int8(), safe=True)
        veh_k = pc.take(veh_col, orig_idx)
        lat_k = pc.take(lat_col, orig_idx)
        lon_k = pc.take(lon_col, orig_idx)
        stop_k = pc.take(to_string_col(tbl["vehicle.stop_id"]), orig_idx)

        # Treat empty string vehicle_id? Check, don't drop unless null per spec (we'll log count)
        out = pa.Table.from_arrays(
            [
                ts_utc_k, local_date_k, local_hour_k,
                route_raw_k, route_base_k, trip_k, dir_k,
                veh_k, lat_k, lon_k, stop_k,
            ],
            schema=CANONICAL_SCHEMA,
        )
        stats["kept_rows_pre_dedup"] = out.num_rows
        mm = pc.min_max(local_date_k).as_py()
        stats["min_local_date"] = mm["min"]
        stats["max_local_date"] = mm["max"]
        stats["elapsed_s"] = round(time.time() - t0, 2)
        return out, stats
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def run_window(win_name: str, cfg: dict) -> dict:
    t_win = time.time()
    print(f"\n========== {win_name} ==========", flush=True)
    key_entries: list[tuple[str, int]] = []
    for d in cfg["s3_dates"]:
        ks = list_keys_for_date(d)
        if not ks:
            print(f"WARNING: no S3 files found for {d}", flush=True)
        key_entries.extend(ks)
    # Deduplicate keys if any prefix overlapped
    key_entries = sorted(set(key_entries))
    print(f"Found {len(key_entries)} S3 parquet files ({sum(s for _, s in key_entries)/1e9:.2f} GB).", flush=True)

    tables: list[pa.Table] = []
    file_stats: list[dict] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(download_and_project, win_name, k, s): (k, s) for k, s in key_entries}
        for i, fut in enumerate(as_completed(futs), 1):
            k, _ = futs[fut]
            tbl, st = fut.result()
            file_stats.append(st)
            if tbl is not None and tbl.num_rows > 0:
                tables.append(tbl)
            print(
                f"  [{i}/{len(key_entries)}] {k.split('/')[-1]} raw={st['raw_rows']:,} "
                f"weekday_b41_bx={st['kept_rows_pre_dedup']:,} ts={st['ts_raw_type']} "
                f"({st.get('elapsed_s', '?')}s)",
                flush=True,
            )

    file_stats.sort(key=lambda x: x["key"])
    all_tbl = pa.concat_tables(tables)
    del tables
    rows_before_dedup = all_tbl.num_rows

    # Deduplicate exact (trip_id, vehicle_id, ts_utc) using pandas mask to preserve exact Arrow schema/nulls
    key_df = pd.DataFrame({
        "trip_id": all_tbl["trip_id"].to_pandas(),
        "vehicle_id": all_tbl["vehicle_id"].to_pandas(),
        "ts_utc": all_tbl["ts_utc"].to_numpy(zero_copy_only=False),
    })
    dup_mask = key_df.duplicated(subset=["trip_id", "vehicle_id", "ts_utc"], keep="first").to_numpy()
    dup_count = int(dup_mask.sum())
    dedup_tbl = all_tbl.filter(pa.array(~dup_mask))
    del all_tbl, key_df, dup_mask

    # Observe all weekday counts post-dedup (including Veterans Day / Dec 24 / extra dates)
    obs_df = pd.DataFrame({
        "local_date": dedup_tbl["local_date"].to_pandas(),
        "local_hour": dedup_tbl["local_hour"].to_numpy(zero_copy_only=False),
    })
    obs_summary = {}
    for ld, grp in obs_df.groupby("local_date", sort=True):
        hrs = sorted(int(h) for h in grp["local_hour"].unique())
        obs_summary[str(ld)] = {
            "rows": int(len(grp)),
            "hours_count": len(hrs),
            "min_hour": min(hrs),
            "max_hour": max(hrs),
            "kept": str(ld) in cfg["keep_dates"],
        }
    print("Observed weekday dates (post-dedup, B41/BX*, 6..19):", flush=True)
    for ld, info in obs_summary.items():
        flag = "KEEP" if info["kept"] else "SKIP"
        print(f"  {ld} [{flag}]: rows={info['rows']:,} hours={info['min_hour']}..{info['max_hour']} ({info['hours_count']}/14)", flush=True)
    del obs_df

    # Filter to keep_dates
    keep_set = pa.array(cfg["keep_dates"], type=pa.string())
    keep_mask = pc.is_in(dedup_tbl["local_date"], value_set=keep_set)
    final_tbl = dedup_tbl.filter(keep_mask)
    del dedup_tbl

    # Sort for compact compression and clean locality
    sort_idx = pc.sort_indices(
        final_tbl,
        sort_keys=[
            ("local_date", "ascending"),
            ("ts_utc", "ascending"),
            ("route_id_base", "ascending"),
            ("trip_id", "ascending"),
        ],
    )
    final_tbl = final_tbl.take(sort_idx)
    del sort_idx

    # Verify schema and integrity
    assert final_tbl.schema.equals(CANONICAL_SCHEMA), f"Schema mismatch: {final_tbl.schema}"

    out_path = OUT_DIR / f"{win_name}.parquet"
    pq.write_table(final_tbl, out_path, compression="ZSTD", compression_level=6)
    file_size_mb = round(out_path.stat().st_size / (1024 * 1024), 2)

    # Compute verification metrics
    pdf_meta = pd.DataFrame({
        "local_date": final_tbl["local_date"].to_pandas(),
        "local_hour": final_tbl["local_hour"].to_numpy(zero_copy_only=False),
        "route_id_raw": final_tbl["route_id_raw"].to_pandas(),
        "route_id_base": final_tbl["route_id_base"].to_pandas(),
        "trip_id_null": pc.is_null(final_tbl["trip_id"]).to_numpy(zero_copy_only=False),
        "dir_null": pc.is_null(final_tbl["direction_id"]).to_numpy(zero_copy_only=False),
        "stop_null": pc.is_null(final_tbl["stop_id"]).to_numpy(zero_copy_only=False),
    })

    kept_dates_actual = sorted(str(d) for d in pdf_meta["local_date"].unique())
    expected_hours = list(range(6, 20))
    hour_coverage = {}
    hour_gaps = []
    min_hour_rows = None
    min_hour_cell = None
    for ld in cfg["keep_dates"]:
        sub = pdf_meta[pdf_meta["local_date"] == ld]
        vc = sub["local_hour"].value_counts().sort_index()
        hrs = sorted(int(h) for h in vc.index)
        missing = sorted(set(expected_hours) - set(hrs))
        if missing:
            hour_gaps.append({"date": ld, "missing_hours": missing})
        for h, cnt in vc.items():
            cnt_i = int(cnt)
            if min_hour_rows is None or cnt_i < min_hour_rows:
                min_hour_rows = cnt_i
                min_hour_cell = f"{ld} h{int(h):02d}"
        hour_coverage[ld] = {
            "rows": int(len(sub)),
            "hours": hrs,
            "missing_hours": missing,
            "min_hourly_rows": int(vc.min()) if len(vc) else 0,
            "max_hourly_rows": int(vc.max()) if len(vc) else 0,
            "hourly_rows": {str(int(h)): int(c) for h, c in vc.items()},
        }

    route_vc_base = pdf_meta["route_id_base"].value_counts().sort_index()
    route_vc_raw = pdf_meta["route_id_raw"].value_counts().sort_index()
    unique_routes_base = sorted(str(r) for r in route_vc_base.index)
    unique_routes_raw = sorted(str(r) for r in route_vc_raw.index)

    # Double-check null counts on required columns
    null_checks = {
        col: int(pc.sum(pc.is_null(final_tbl[col])).as_py() or 0)
        for col in ["ts_utc", "local_date", "local_hour", "route_id_raw", "route_id_base",
                    "trip_id", "direction_id", "vehicle_id", "lat", "lon", "stop_id"]
    }
    assert null_checks["lat"] == 0 and null_checks["lon"] == 0 and null_checks["ts_utc"] == 0 and null_checks["vehicle_id"] == 0

    meta = {
        "output_path": str(out_path),
        "file_size_mb": file_size_mb,
        "s3_file_count": len(key_entries),
        "s3_date_range": [cfg["s3_dates"][0], cfg["s3_dates"][-1]],
        "raw_total_rows": int(sum(st["raw_rows"] for st in file_stats)),
        "weekday_b41_bx_rows_before_dedup": int(rows_before_dedup),
        "duplicates_dropped_all_observed_weekdays": dup_count,
        "row_count": int(final_tbl.num_rows),
        "local_dates_kept": kept_dates_actual,
        "local_dates_expected": cfg["keep_dates"],
        "days_kept_count": len(kept_dates_actual),
        "hour_range": [
            int(pdf_meta["local_hour"].min()),
            int(pdf_meta["local_hour"].max()),
        ],
        "full_6_to_19_coverage_all_kept_dates": len(hour_gaps) == 0 and kept_dates_actual == sorted(cfg["keep_dates"]),
        "hour_gaps": hour_gaps,
        "min_hourly_rows_cell": {"cell": min_hour_cell, "rows": min_hour_rows},
        "unique_route_count_base": len(unique_routes_base),
        "unique_routes_base": unique_routes_base,
        "unique_routes_raw": unique_routes_raw,
        "key_route_row_counts_base": {
            "B41": int(route_vc_base.get("B41", 0)),
            "BX36": int(route_vc_base.get("BX36", 0)),
            "BX12": int(route_vc_base.get("BX12", 0)),
        },
        "key_route_row_counts_raw": {
            "B41": int(route_vc_raw.get("B41", 0)),
            "BX36": int(route_vc_raw.get("BX36", 0)),
            "BX12": int(route_vc_raw.get("BX12", 0)),
            "BX12+": int(route_vc_raw.get("BX12+", 0)),
        },
        "null_counts": null_checks,
        "ts_raw_types_seen": sorted(set(st["ts_raw_type"] for st in file_stats if st["ts_raw_type"])),
        "dir_raw_types_seen": sorted(set(st["dir_raw_type"] for st in file_stats if st["dir_raw_type"])),
        "notes": cfg["notes"],
        "all_observed_weekdays_post_dedup": obs_summary,
        "per_kept_date_coverage": hour_coverage,
        "elapsed_s": round(time.time() - t_win, 2),
    }

    print(
        f"DONE {win_name}: rows={meta['row_count']:,} size={file_size_mb}MB "
        f"dups_dropped={dup_count:,} B41={meta['key_route_row_counts_base']['B41']:,} "
        f"BX36={meta['key_route_row_counts_base']['BX36']:,} "
        f"BX12={meta['key_route_row_counts_base']['BX12']:,} "
        f"full_6_19={meta['full_6_to_19_coverage_all_kept_dates']} "
        f"min_cell={min_hour_cell}({min_hour_rows}) ({meta['elapsed_s']}s)",
        flush=True,
    )
    return meta


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    summary = {
        "schema": {f.name: str(f.type) for f in CANONICAL_SCHEMA},
        "source": "https://busobservatory-lake.s3.amazonaws.com/feeds/nyct_mta_bus_gtfsrt/",
        "timezone": "America/New_York",
        "filters": {
            "days": "Mon-Fri (dayofweek < 5)",
            "hours": "6 <= local_hour < 20 (6..19)",
            "routes": "route_id_base == 'B41' or route_id_base.startswith('BX') (after stripping MTA NYCT_/MTABC_, uppercase, strip, rstrip('+'))",
            "dedup_key": ["trip_id", "vehicle_id", "ts_utc"],
        },
        "windows": {},
    }

    for win_name, cfg in WINDOWS.items():
        summary["windows"][win_name] = run_window(win_name, cfg)

    meta_path = OUT_DIR / "meta_winter.json"
    with open(meta_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nWrote metadata to {meta_path}", flush=True)

    # Confirm temp dir empty
    leftovers = list(TMP_DIR.iterdir())
    if leftovers:
        print(f"WARNING: temp leftovers in {TMP_DIR}: {leftovers}", flush=True)
    else:
        print(f"Temp dir {TMP_DIR} is completely clean.", flush=True)


if __name__ == "__main__":
    main()
