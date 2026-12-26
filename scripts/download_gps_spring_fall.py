#!/usr/bin/env python3
"""Download and project Cornell Tech Bus Observatory S3 Parquet files for 5
spring/fall/May/Nov weekday windows into canonical local Parquet files.

Windows:
  - win_2026_spr: S3 2026-04-27..2026-05-07, keep local weekdays 2026-04-27..2026-05-06 (8 weekdays)
  - win_2025_oct: S3 2025-10-06..2025-10-16, keep local weekdays 2025-10-06..2025-10-15 excl 2025-10-13 (7 weekdays)
  - win_2026_oct: S3 2026-10-05..2026-10-15, keep local weekdays 2026-10-05..2026-10-14 excl 2026-10-12 (7 weekdays)
  - win_2024_nov: S3 2024-11-04..2024-11-15, keep local weekdays 2024-11-04..2024-11-13 excl 2024-11-11 (7 weekdays)
  - win_2023_may: S3 2023-05-08..2023-05-19, keep local weekdays 2023-05-08..2023-05-17 (8 weekdays)
"""

from __future__ import annotations

import concurrent.futures
import gc
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

S3_BASE = "https://busobservatory-lake.s3.amazonaws.com/"
S3_PREFIX = "feeds/nyct_mta_bus_gtfsrt/COMPACTED_nyct_mta_bus_gtfsrt_"
S3_NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

OUT_DIR = Path("/home/antigravity/bronx-bus-upgrades/data/pings")
TMP_DIR = Path("/tmp/gps_sf_")

DESIRED_COLS = [
    "vehicle.trip.trip_id",
    "vehicle.trip.route_id",
    "vehicle.trip.direction_id",
    "vehicle.position.latitude",
    "vehicle.position.longitude",
    "vehicle.timestamp",
    "vehicle.stop_id",
    "vehicle.vehicle.id",
]

CANONICAL_SCHEMA = pa.schema(
    [
        pa.field("ts_utc", pa.int64()),
        pa.field("local_date", pa.string()),
        pa.field("local_hour", pa.int8()),
        pa.field("route_id_raw", pa.string()),
        pa.field("route_id_base", pa.string()),
        pa.field("trip_id", pa.string()),
        pa.field("direction_id", pa.int8(), nullable=True),
        pa.field("vehicle_id", pa.string()),
        pa.field("lat", pa.float64()),
        pa.field("lon", pa.float64()),
        pa.field("stop_id", pa.string()),
    ]
)

KEY_ROUTES = [
    "B41",
    "BX3",
    "BX5",
    "BX6",
    "BX6+",
    "BX11",
    "BX12",
    "BX12+",
    "BX13",
    "BX19",
    "BX28",
    "BX35",
    "BX36",
    "BX38",
    "BX41",
    "BX41+",
]

WINDOWS = [
    {
        "name": "win_2026_spr",
        "s3_start": "2026-04-27",
        "s3_end": "2026-05-07",
        "keep_start": "2026-04-27",
        "keep_end": "2026-05-06",
        "exclude_dates": [],
        "expected_weekdays": 8,
        "notes": "Spring 2026 baseline (Apr 27-May 6, 2026).",
    },
    {
        "name": "win_2025_oct",
        "s3_start": "2025-10-06",
        "s3_end": "2025-10-16",
        "keep_start": "2025-10-06",
        "keep_end": "2025-10-15",
        "exclude_dates": ["2025-10-13"],
        "expected_weekdays": 7,
        "notes": "Oct 2025 baseline; excluded 2025-10-13 (Columbus Day).",
    },
    {
        "name": "win_2026_oct",
        "s3_start": "2026-10-05",
        "s3_end": "2026-10-15",
        "keep_start": "2026-10-05",
        "keep_end": "2026-10-14",
        "exclude_dates": ["2026-10-12"],
        "expected_weekdays": 7,
        "notes": "Oct 2026 window; excluded 2026-10-12 (Columbus Day).",
    },
    {
        "name": "win_2024_nov",
        "s3_start": "2024-11-04",
        "s3_end": "2024-11-15",
        "keep_start": "2024-11-04",
        "keep_end": "2024-11-13",
        "exclude_dates": ["2024-11-11"],
        "expected_weekdays": 7,
        "notes": "Nov 2024 window; excluded 2024-11-11 (Veterans Day). 2024 files roll at ~13:43 UTC. Note: 2024-11-05 was US Election Day (retained per spec).",
    },
    {
        "name": "win_2023_may",
        "s3_start": "2023-05-08",
        "s3_end": "2023-05-19",
        "keep_start": "2023-05-08",
        "keep_end": "2023-05-17",
        "exclude_dates": [],
        "expected_weekdays": 8,
        "notes": "May 2023 window (May 8-17, 2023). 2023 files roll at ~13:42 UTC.",
    },
]

_log_lock = threading.Lock()


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    with _log_lock:
        print(f"[{ts}] {msg}", flush=True)


def daterange(start_iso: str, end_iso: str) -> list[str]:
    cur = date.fromisoformat(start_iso)
    end = date.fromisoformat(end_iso)
    out = []
    while cur <= end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def list_s3_keys_for_date(d_str: str, retries: int = 3) -> list[tuple[str, int]]:
    prefix = f"{S3_PREFIX}{d_str}"
    params = {"list-type": "2", "prefix": prefix}
    continuation: str | None = None
    keys: list[tuple[str, int]] = []

    while True:
        q = dict(params)
        if continuation:
            q["continuation-token"] = continuation
        url = S3_BASE + "?" + urllib.parse.urlencode(q)
        data = None
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                with urllib.request.urlopen(url, timeout=30) as resp:
                    data = resp.read()
                break
            except Exception as e:
                last_err = e
                time.sleep(1.5 * attempt)
        if data is None:
            raise RuntimeError(f"Failed to list S3 keys for {d_str}: {last_err}")

        root = ET.fromstring(data)
        for item in root.findall("s3:Contents", S3_NS):
            k_el = item.find("s3:Key", S3_NS)
            s_el = item.find("s3:Size", S3_NS)
            if k_el is not None and k_el.text and k_el.text.endswith(".parquet"):
                sz = int(s_el.text) if s_el is not None and s_el.text else 0
                keys.append((k_el.text, sz))

        is_trunc = root.find("s3:IsTruncated", S3_NS)
        if is_trunc is not None and is_trunc.text == "true":
            tok = root.find("s3:NextContinuationToken", S3_NS)
            if tok is not None and tok.text:
                continuation = tok.text
                continue
        break
    return sorted(keys, key=lambda x: x[0])


def download_file(key: str, dest: Path, expected_size: int, retries: int = 3) -> int:
    url = S3_BASE + urllib.parse.quote(key, safe="/")
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, open(dest, "wb") as f:
                shutil.copyfileobj(resp, f, length=1024 * 1024)
            actual = dest.stat().st_size
            if expected_size > 0 and actual != expected_size:
                raise IOError(f"Size mismatch for {key}: got {actual}, expected {expected_size}")
            return actual
        except Exception as e:
            last_err = e
            if dest.exists():
                dest.unlink(missing_ok=True)
            time.sleep(2.0 * attempt)
    raise RuntimeError(f"Failed to download {key}: {last_err}")


def parse_timestamp_utc(series: pd.Series, arrow_type: pa.DataType) -> pd.Series:
    """Convert vehicle.timestamp column to timezone-aware UTC pandas Series."""
    if pa.types.is_timestamp(arrow_type):
        return pd.to_datetime(series, utc=True, errors="coerce")
    if pa.types.is_integer(arrow_type) or pa.types.is_floating(arrow_type):
        vals = pd.to_numeric(series, errors="coerce")
        med = vals.dropna().abs().median()
        if pd.isna(med):
            return pd.to_datetime(vals, utc=True, errors="coerce")
        if med > 1e16:
            unit = "ns"
        elif med > 1e13:
            unit = "us"
        elif med > 1e10:
            unit = "ms"
        else:
            unit = "s"
        return pd.to_datetime(vals, unit=unit, utc=True, errors="coerce")
    return pd.to_datetime(series, utc=True, errors="coerce")


def process_single_key(
    key: str,
    expected_size: int,
    keep_dates: set[str],
) -> tuple[pa.Table | None, dict[str, Any]]:
    t0 = time.time()
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix="raw_", suffix=".parquet", dir=str(TMP_DIR))
    os.close(fd)
    tmp_path = Path(tmp_name)

    stats: dict[str, Any] = {
        "key": key,
        "bytes": expected_size,
        "raw_rows": 0,
        "kept_rows": 0,
        "ts_min_utc": None,
        "ts_max_utc": None,
        "present_cols": [],
        "missing_cols": [],
        "elapsed_s": 0.0,
    }

    try:
        actual_bytes = download_file(key, tmp_path, expected_size)
        stats["bytes"] = actual_bytes

        pf = pq.ParquetFile(tmp_path)
        available = set(pf.schema_arrow.names)
        read_cols = [c for c in DESIRED_COLS if c in available]
        stats["present_cols"] = read_cols
        stats["missing_cols"] = [c for c in DESIRED_COLS if c not in available]

        tbl = pq.read_table(tmp_path, columns=read_cols)
        stats["raw_rows"] = tbl.num_rows
        if tbl.num_rows == 0:
            return None, stats

        # Immediately delete raw temp file once read into memory
        tmp_path.unlink(missing_ok=True)

        ts_arrow_type = (
            tbl.schema.field("vehicle.timestamp").type
            if "vehicle.timestamp" in read_cols
            else pa.null()
        )
        df = tbl.to_pandas()
        del tbl

        if "vehicle.trip.route_id" not in df.columns or "vehicle.timestamp" not in df.columns:
            log(f"  WARNING: {key} missing route_id or timestamp column")
            return None, stats

        # Early route filter before heavy timestamp TZ conversion
        route_raw = df["vehicle.trip.route_id"].astype("string").str.strip().str.upper()
        route_raw = route_raw.str.replace(r"^(?:MTA NYCT_|MTABC_)", "", regex=True)
        route_base = route_raw.str.rstrip("+")
        mask_route = (route_base == "B41") | route_base.str.startswith("BX")
        mask_route = mask_route.fillna(False).to_numpy(dtype=bool, copy=False)
        if not mask_route.any():
            return None, stats

        df = df.loc[mask_route].copy()
        route_raw = route_raw.loc[mask_route]
        route_base = route_base.loc[mask_route]

        # Drop nulls in required core columns early (lat, lon, vehicle_id)
        for req_col in (
            "vehicle.position.latitude",
            "vehicle.position.longitude",
            "vehicle.vehicle.id",
        ):
            if req_col not in df.columns:
                log(f"  WARNING: {key} missing required column {req_col}")
                return None, stats

        ts_utc_dt = parse_timestamp_utc(df["vehicle.timestamp"], ts_arrow_type)
        lat = pd.to_numeric(df["vehicle.position.latitude"], errors="coerce")
        lon = pd.to_numeric(df["vehicle.position.longitude"], errors="coerce")
        veh = df["vehicle.vehicle.id"].astype("string")

        # Record file's UTC span (across B41/BX*) before date filtering
        ts_valid = ts_utc_dt.dropna()
        if not ts_valid.empty:
            stats["ts_min_utc"] = ts_valid.min().isoformat()
            stats["ts_max_utc"] = ts_valid.max().isoformat()

        valid_mask = (
            ts_utc_dt.notna() & lat.notna() & lon.notna() & veh.notna()
        ).to_numpy(dtype=bool, copy=False)
        if not valid_mask.any():
            return None, stats

        ts_utc_dt = ts_utc_dt.loc[valid_mask]
        ts_ny = ts_utc_dt.dt.tz_convert("America/New_York")
        local_date = ts_ny.dt.strftime("%Y-%m-%d")
        local_hour = ts_ny.dt.hour
        dow = ts_ny.dt.day_of_week

        time_mask = (
            (dow < 5)
            & (local_hour >= 6)
            & (local_hour < 20)
            & local_date.isin(keep_dates)
        ).to_numpy(dtype=bool, copy=False)

        if not time_mask.any():
            return None, stats

        df_kept = df.loc[valid_mask].loc[time_mask]
        ts_utc_kept = ts_utc_dt.loc[time_mask]
        # Explicit epoch seconds (safe across pandas 2/3 & ns/us/s resolutions)
        epoch = pd.Timestamp("1970-01-01", tz="UTC")
        ts_utc_sec = ((ts_utc_kept - epoch) // pd.Timedelta(seconds=1)).astype("int64")

        local_date_kept = local_date.loc[time_mask]
        local_hour_kept = local_hour.loc[time_mask].astype("int8")
        route_raw_kept = route_raw.loc[valid_mask].loc[time_mask]
        route_base_kept = route_base.loc[valid_mask].loc[time_mask]
        lat_kept = lat.loc[valid_mask].loc[time_mask].astype("float64")
        lon_kept = lon.loc[valid_mask].loc[time_mask].astype("float64")
        veh_kept = veh.loc[valid_mask].loc[time_mask]

        n = len(df_kept)
        if "vehicle.trip.trip_id" in df_kept.columns:
            trip_arr = pa.array(df_kept["vehicle.trip.trip_id"], type=pa.string(), from_pandas=True)
        else:
            trip_arr = pa.nulls(n, type=pa.string())

        if "vehicle.trip.direction_id" in df_kept.columns:
            dir_num = pd.to_numeric(df_kept["vehicle.trip.direction_id"], errors="coerce")
            valid_dir = dir_num.notna() & np.isfinite(dir_num) & (dir_num == np.floor(dir_num)) & (dir_num >= -128) & (dir_num <= 127)
            dir_clean = dir_num.where(valid_dir, np.nan).astype("Int8")
            dir_arr = pa.array(dir_clean, type=pa.int8(), from_pandas=True)
        else:
            dir_arr = pa.nulls(n, type=pa.int8())

        if "vehicle.stop_id" in df_kept.columns:
            stop_arr = pa.array(df_kept["vehicle.stop_id"], type=pa.string(), from_pandas=True)
        else:
            stop_arr = pa.nulls(n, type=pa.string())

        out_tbl = pa.table(
            {
                "ts_utc": pa.array(ts_utc_sec.to_numpy(dtype=np.int64, copy=False), type=pa.int64()),
                "local_date": pa.array(local_date_kept, type=pa.string(), from_pandas=True),
                "local_hour": pa.array(local_hour_kept.to_numpy(dtype=np.int8, copy=False), type=pa.int8()),
                "route_id_raw": pa.array(route_raw_kept, type=pa.string(), from_pandas=True),
                "route_id_base": pa.array(route_base_kept, type=pa.string(), from_pandas=True),
                "trip_id": trip_arr,
                "direction_id": dir_arr,
                "vehicle_id": pa.array(veh_kept, type=pa.string(), from_pandas=True),
                "lat": pa.array(lat_kept.to_numpy(dtype=np.float64, copy=False), type=pa.float64()),
                "lon": pa.array(lon_kept.to_numpy(dtype=np.float64, copy=False), type=pa.float64()),
                "stop_id": stop_arr,
            },
            schema=CANONICAL_SCHEMA,
        )
        stats["kept_rows"] = out_tbl.num_rows
        return out_tbl, stats
    finally:
        tmp_path.unlink(missing_ok=True)
        stats["elapsed_s"] = round(time.time() - t0, 2)


def compute_keep_dates(win: dict[str, Any]) -> list[str]:
    excl = set(win["exclude_dates"])
    keep = []
    for d_str in daterange(win["keep_start"], win["keep_end"]):
        d_obj = date.fromisoformat(d_str)
        if d_obj.weekday() < 5 and d_str not in excl:
            keep.append(d_str)
    return keep


def run_window(win: dict[str, Any]) -> dict[str, Any]:
    wname = win["name"]
    t_win = time.time()
    keep_dates_list = compute_keep_dates(win)
    keep_dates_set = set(keep_dates_list)
    assert len(keep_dates_list) == win["expected_weekdays"], (
        f"{wname}: expected {win['expected_weekdays']} weekdays, got {len(keep_dates_list)}: {keep_dates_list}"
    )

    log(f"=== {wname}: S3 {win['s3_start']}..{win['s3_end']}, keep {len(keep_dates_list)} weekdays {keep_dates_list} ===")

    s3_dates = daterange(win["s3_start"], win["s3_end"])
    all_keys: list[tuple[str, int]] = []
    missing_s3_dates: list[str] = []
    multi_file_dates: dict[str, int] = {}

    for d_str in s3_dates:
        keys = list_s3_keys_for_date(d_str)
        if not keys:
            missing_s3_dates.append(d_str)
            log(f"  MISSING S3 date: {d_str}")
        else:
            if len(keys) > 1:
                multi_file_dates[d_str] = len(keys)
            all_keys.extend(keys)

    log(f"  Found {len(all_keys)} S3 parquet files ({sum(sz for _, sz in all_keys)/1e6:.1f} MB total); {len(missing_s3_dates)} missing dates")

    tables: list[pa.Table] = []
    file_stats: list[dict[str, Any]] = []
    errors: list[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        fut_to_key = {
            ex.submit(process_single_key, k, sz, keep_dates_set): k
            for k, sz in all_keys
        }
        for fut in concurrent.futures.as_completed(fut_to_key):
            k = fut_to_key[fut]
            try:
                tbl, st = fut.result()
                file_stats.append(st)
                if tbl is not None and tbl.num_rows > 0:
                    tables.append(tbl)
                log(
                    f"  done {Path(k).name}: raw={st['raw_rows']:,} kept={st['kept_rows']:,} "
                    f"({st['bytes']/1e6:.1f} MB, {st['elapsed_s']:.1f}s)"
                )
            except Exception as e:
                err_msg = f"{k}: {e}"
                errors.append(err_msg)
                log(f"  ERROR {err_msg}")

    if errors:
        raise RuntimeError(f"{wname} encountered download/parse errors: {errors}")

    if not tables:
        raise RuntimeError(f"{wname} produced 0 rows!")

    combined = pa.concat_tables(tables, promote_options="default")
    del tables
    pre_dedup_rows = combined.num_rows

    # Deterministic sort + deduplicate exact (trip_id, vehicle_id, ts_utc)
    df = combined.to_pandas(types_mapper=pd.ArrowDtype)
    del combined
    df = df.sort_values(
        ["local_date", "ts_utc", "route_id_base", "trip_id", "vehicle_id"],
        kind="mergesort",
        na_position="last",
    )
    df = df.drop_duplicates(subset=["trip_id", "vehicle_id", "ts_utc"], keep="first")
    post_dedup_rows = len(df)
    dups_dropped = pre_dedup_rows - post_dedup_rows

    # Verify invariants
    observed_dates = sorted(str(d) for d in df["local_date"].unique().tolist())
    observed_hours = sorted(int(h) for h in df["local_hour"].unique().tolist())
    min_h, max_h = min(observed_hours), max(observed_hours)
    assert min_h >= 6 and max_h <= 19, f"{wname}: invalid hours {observed_hours}"
    assert set(observed_dates).issubset(keep_dates_set), (
        f"{wname}: unexpected dates {set(observed_dates) - keep_dates_set}"
    )

    dir_unique = sorted(int(v) for v in df["direction_id"].dropna().unique().tolist())

    out_tbl = pa.table(
        {col.name: pa.array(df[col.name], type=col.type, from_pandas=True) for col in CANONICAL_SCHEMA},
        schema=CANONICAL_SCHEMA,
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{wname}.parquet"
    pq.write_table(out_tbl, out_path, compression="zstd")
    out_size = out_path.stat().st_size

    # Summary stats
    rows_per_date = {str(k): int(v) for k, v in df["local_date"].value_counts().sort_index().items()}
    rows_per_hour = {str(int(k)): int(v) for k, v in df["local_hour"].value_counts().sort_index().items()}
    # Check hourly coverage per date (to spot any truncated afternoons!)
    hourly_min_max_per_date = {}
    for d, grp in df.groupby("local_date"):
        hrs = sorted(int(h) for h in grp["local_hour"].unique().tolist())
        hourly_min_max_per_date[str(d)] = {
            "rows": int(len(grp)),
            "hours_present": len(hrs),
            "min_hour": min(hrs),
            "max_hour": max(hrs),
            "missing_hours": [h for h in range(6, 20) if h not in hrs],
        }

    raw_vc = df["route_id_raw"].value_counts()
    base_vc = df["route_id_base"].value_counts()
    key_route_counts_raw = {r: int(raw_vc.get(r, 0)) for r in KEY_ROUTES}
    key_route_counts_base = {
        r: int(base_vc.get(r, 0))
        for r in sorted({r.rstrip("+") for r in KEY_ROUTES})
    }

    null_counts = {col: int(df[col].isna().sum()) for col in df.columns}
    missing_keep_dates = sorted(keep_dates_set - set(observed_dates))

    meta: dict[str, Any] = {
        "window": wname,
        "output_path": str(out_path),
        "output_bytes": out_size,
        "output_mb": round(out_size / 1e6, 2),
        "s3_date_range": [win["s3_start"], win["s3_end"]],
        "keep_date_range": [win["keep_start"], win["keep_end"]],
        "excluded_dates": win["exclude_dates"],
        "expected_weekdays": win["expected_weekdays"],
        "expected_dates": keep_dates_list,
        "observed_dates": observed_dates,
        "missing_expected_dates": missing_keep_dates,
        "s3_files_found": len(all_keys),
        "s3_missing_dates": missing_s3_dates,
        "s3_multi_file_dates": multi_file_dates,
        "s3_total_download_mb": round(sum(st["bytes"] for st in file_stats) / 1e6, 2),
        "raw_rows_total_all_routes": int(sum(st["raw_rows"] for st in file_stats)),
        "pre_dedup_rows": int(pre_dedup_rows),
        "post_dedup_rows": int(post_dedup_rows),
        "duplicates_dropped": int(dups_dropped),
        "ts_utc_min": int(df["ts_utc"].min()),
        "ts_utc_max": int(df["ts_utc"].max()),
        "ts_utc_min_iso": datetime.fromtimestamp(int(df["ts_utc"].min()), tz=timezone.utc).isoformat(),
        "ts_utc_max_iso": datetime.fromtimestamp(int(df["ts_utc"].max()), tz=timezone.utc).isoformat(),
        "hours_observed": observed_hours,
        "rows_per_date": rows_per_date,
        "hourly_coverage_per_date": hourly_min_max_per_date,
        "rows_per_hour": rows_per_hour,
        "unique_routes_raw": int(df["route_id_raw"].nunique()),
        "unique_routes_base": int(df["route_id_base"].nunique()),
        "unique_vehicles": int(df["vehicle_id"].nunique()),
        "unique_trips": int(df["trip_id"].nunique(dropna=True)),
        "direction_id_unique": dir_unique,
        "key_route_counts_raw": key_route_counts_raw,
        "key_route_counts_base": key_route_counts_base,
        "null_counts": null_counts,
        "notes": win["notes"],
        "elapsed_s": round(time.time() - t_win, 2),
        "s3_files": sorted(file_stats, key=lambda x: x["key"]),
    }

    del df, out_tbl
    gc.collect()

    log(
        f"=== FINISHED {wname}: {post_dedup_rows:,} rows (dups dropped {dups_dropped:,}), "
        f"{out_size/1e6:.2f} MB, dates={len(observed_dates)}/{win['expected_weekdays']}, "
        f"hours={min_h}..{max_h}, {meta['elapsed_s']:.1f}s ==="
    )
    return meta


def main() -> int:
    t_all = time.time()
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    summary: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Cornell Tech Bus Observatory S3 (feeds/nyct_mta_bus_gtfsrt/COMPACTED_*)",
        "timezone_filter": "America/New_York, Mon-Fri, 06 <= local_hour < 20",
        "route_filter": "B41 or BX* (after stripping MTA NYCT_/MTABC_, uppercase, rstrip('+'))",
        "dedup_key": ["trip_id", "vehicle_id", "ts_utc"],
        "compression": "zstd",
        "canonical_schema": [
            {"name": f.name, "type": str(f.type), "nullable": f.nullable}
            for f in CANONICAL_SCHEMA
        ],
        "windows": {},
        "total_elapsed_s": 0.0,
    }

    try:
        for win in WINDOWS:
            meta = run_window(win)
            summary["windows"][win["name"]] = meta
    finally:
        # Clean up temp dir if empty or only leftovers
        shutil.rmtree(TMP_DIR, ignore_errors=True)

    summary["total_elapsed_s"] = round(time.time() - t_all, 2)
    meta_path = OUT_DIR / "meta_spring_fall.json"
    with open(meta_path, "w") as f:
        json.dump(summary, f, indent=2)
    log(f"Wrote summary metadata to {meta_path} (total elapsed {summary['total_elapsed_s']:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
