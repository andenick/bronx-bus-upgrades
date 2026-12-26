#!/usr/bin/env python3
"""Download and filter Bus-Data-NYC S3 .csv.xz historical bus positions (2017-2022).

Produces ZSTD-compressed Parquet files matching the canonical Bus Observatory schema:
  ts_utc (int64, Unix epoch seconds), local_date (string), local_hour (int8),
  route_id_raw (string), route_id_base (string), trip_id (string),
  direction_id (int8 nullable), vehicle_id (string), lat (float64),
  lon (float64), stop_id (string)

Uses ThreadPoolExecutor(max_workers=6) for S3 downloads overlapped with
ProcessPoolExecutor(max_workers=4) for GIL-free lzma.open decompression/filtering.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import lzma
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

NYC_TZ = ZoneInfo("America/New_York")
UTC_TZ = dt.timezone.utc

OUT_DIR = Path("/home/antigravity/bronx-bus-upgrades/data/pings")
TMP_DIR = Path("/tmp/gps_hist_")
S3_BASE = "https://s3.amazonaws.com/nycbuspositions"

KEY_ROUTES = ["BX6", "BX41", "BX19", "BX11", "BX35", "BX3", "BX5"]
EXTRA_ROUTES = ["BX12", "BX13", "BX28", "BX36", "BX38", "B41"]

CANONICAL_SCHEMA = pa.schema(
    [
        pa.field("ts_utc", pa.int64()),
        pa.field("local_date", pa.string()),
        pa.field("local_hour", pa.int8()),
        pa.field("route_id_raw", pa.string()),
        pa.field("route_id_base", pa.string()),
        pa.field("trip_id", pa.string()),
        pa.field("direction_id", pa.int8()),
        pa.field("vehicle_id", pa.string()),
        pa.field("lat", pa.float64()),
        pa.field("lon", pa.float64()),
        pa.field("stop_id", pa.string()),
    ]
)

WINDOWS: list[dict[str, Any]] = [
    {
        "name": "win_2017_aug",
        "start": "2017-08-14",
        "end": "2017-08-23",
        "exclude": set(),
    },
    {
        "name": "win_2018_oct",
        "start": "2018-10-15",
        "end": "2018-10-24",
        "exclude": set(),
    },
    {
        "name": "win_2019_oct",
        "start": "2019-10-14",
        "end": "2019-10-23",
        "exclude": {"2019-10-14"},  # Columbus Day
    },
    {
        "name": "win_2021_oct",
        "start": "2021-10-18",
        "end": "2021-10-27",
        "exclude": set(),
    },
    {
        "name": "win_2022_oct",
        "start": "2022-10-17",
        "end": "2022-10-26",
        "exclude": set(),
    },
]

# Known S3 stats captured for win_2017_aug during initial run (avoids re-downloading 215 MB)
PREFETCHED_2017_S3_STATS: list[dict[str, Any]] = [
    {"s3_date": "2017-08-14", "status": "ok", "bytes": 23034088, "total_rows": 1745845, "kept_rows": 287671, "min_ts_utc": "2017-08-14 00:00:00", "max_ts_utc": "2017-08-14 23:59:59"},
    {"s3_date": "2017-08-15", "status": "ok", "bytes": 24020104, "total_rows": 1812581, "kept_rows": 281854, "min_ts_utc": "2017-08-15 00:00:00", "max_ts_utc": "2017-08-15 23:59:59"},
    {"s3_date": "2017-08-16", "status": "ok", "bytes": 24130748, "total_rows": 1815462, "kept_rows": 283692, "min_ts_utc": "2017-08-16 00:00:00", "max_ts_utc": "2017-08-16 23:59:59"},
    {"s3_date": "2017-08-17", "status": "ok", "bytes": 24222028, "total_rows": 1823808, "kept_rows": 282785, "min_ts_utc": "2017-08-17 00:00:05", "max_ts_utc": "2017-08-17 23:59:59"},
    {"s3_date": "2017-08-18", "status": "ok", "bytes": 24213144, "total_rows": 1824753, "kept_rows": 285334, "min_ts_utc": "2017-08-18 00:00:00", "max_ts_utc": "2017-08-18 23:59:59"},
    {"s3_date": "2017-08-21", "status": "ok", "bytes": 22767408, "total_rows": 1720440, "kept_rows": 278297, "min_ts_utc": "2017-08-21 00:00:10", "max_ts_utc": "2017-08-21 23:59:59"},
    {"s3_date": "2017-08-22", "status": "ok", "bytes": 24109532, "total_rows": 1823496, "kept_rows": 285373, "min_ts_utc": "2017-08-22 00:00:00", "max_ts_utc": "2017-08-22 23:59:59"},
    {"s3_date": "2017-08-23", "status": "ok", "bytes": 24207064, "total_rows": 1827243, "kept_rows": 284803, "min_ts_utc": "2017-08-23 00:00:00", "max_ts_utc": "2017-08-23 23:59:59"},
    {"s3_date": "2017-08-24", "status": "ok", "bytes": 24187340, "total_rows": 1823621, "kept_rows": 0, "min_ts_utc": "2017-08-24 00:00:00", "max_ts_utc": "2017-08-24 23:59:59"},
]


def target_weekdays(start_s: str, end_s: str, exclude: set[str]) -> list[str]:
    start = dt.date.fromisoformat(start_s)
    end = dt.date.fromisoformat(end_s)
    out = []
    cur = start
    while cur <= end:
        ds = cur.isoformat()
        if cur.weekday() < 5 and ds not in exclude:
            out.append(ds)
        cur += dt.timedelta(days=1)
    return out


def normalize_route(route_id: str) -> tuple[str, str]:
    r = route_id.strip()
    if r.startswith("MTA NYCT_"):
        r = r[9:]
    elif r.startswith("MTABC_"):
        r = r[6:]
    elif r.upper().startswith("MTA NYCT_"):
        r = r[9:]
    elif r.upper().startswith("MTABC_"):
        r = r[6:]
    raw = r.strip().upper()
    base = raw.rstrip("+")
    return raw, base


def parse_ts_fast(
    ts_str: str, hour_cache: dict[str, tuple[int, str, int, int]]
) -> tuple[int, str, int, int] | None:
    s = ts_str
    if len(s) >= 19 and s[10] in (" ", "T") and s[13] == ":" and s[16] == ":":
        if len(s) == 19 or s[19:] in ("+00", "+00:00", "Z"):
            prefix = s[:13]
            cached = hour_cache.get(prefix)
            if cached is None:
                try:
                    dt_utc = dt.datetime(
                        int(prefix[0:4]),
                        int(prefix[5:7]),
                        int(prefix[8:10]),
                        int(prefix[11:13]),
                        0,
                        0,
                        tzinfo=UTC_TZ,
                    )
                    dt_loc = dt_utc.astimezone(NYC_TZ)
                    cached = (
                        int(dt_utc.timestamp()),
                        dt_loc.date().isoformat(),
                        dt_loc.hour,
                        dt_loc.weekday(),
                    )
                    hour_cache[prefix] = cached
                except ValueError:
                    cached = None
            if cached is not None:
                try:
                    base_epoch, ldate, lhour, lwk = cached
                    return (
                        base_epoch + int(s[14:16]) * 60 + int(s[17:19]),
                        ldate,
                        lhour,
                        lwk,
                    )
                except ValueError:
                    pass

    s = s.strip()
    if not s:
        return None
    try:
        iso = s[:-1] + "+00:00" if s.endswith("Z") else s
        if iso.endswith("+00"):
            iso = iso + ":00"
        parsed = dt.datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC_TZ)
        else:
            parsed = parsed.astimezone(UTC_TZ)
        loc = parsed.astimezone(NYC_TZ)
        return (int(parsed.timestamp()), loc.date().isoformat(), loc.hour, loc.weekday())
    except ValueError:
        return None


def download_file(window_name: str, date_str: str) -> tuple[str, Path | None, int, int, str | None]:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = TMP_DIR / f"{window_name}_{date_str}.csv.xz"
    y, m, _ = date_str.split("-")
    url = f"{S3_BASE}/{y}/{m}/{date_str}-bus-positions.csv.xz"
    for attempt in range(1, 4):
        try:
            with requests.get(url, stream=True, timeout=(15, 120)) as resp:
                if resp.status_code == 404:
                    return (date_str, None, 404, 0, f"404 Not Found: {url}")
                resp.raise_for_status()
                total = 0
                with open(tmp_path, "wb") as out_f:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            out_f.write(chunk)
                            total += len(chunk)
                return (date_str, tmp_path, resp.status_code, total, None)
        except Exception as exc:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            if attempt == 3:
                return (date_str, None, 0, 0, f"{type(exc).__name__}: {exc}")
            time.sleep(2 ** attempt)
    return (date_str, None, 0, 0, "Unknown download failure")


def empty_table() -> pa.Table:
    return pa.Table.from_arrays(
        [pa.array([], type=field.type) for field in CANONICAL_SCHEMA],
        schema=CANONICAL_SCHEMA,
    )


def parse_xz_worker(
    window_name: str,
    date_str: str,
    xz_path_str: str,
    nbytes: int,
    allowed_local_dates: set[str],
) -> tuple[str | None, dict[str, Any]]:
    """Decompress .csv.xz with lzma.open, filter on-the-fly, write compact day parquet, delete .xz."""
    t0 = time.monotonic()
    xz_path = Path(xz_path_str)
    day_pq_path = TMP_DIR / f"day_{window_name}_{date_str}_{os.getpid()}.parquet"

    stats: dict[str, Any] = {
        "s3_date": date_str,
        "status": "ok",
        "bytes": nbytes,
        "total_rows": 0,
        "kept_rows": 0,
        "bad_rows": 0,
        "min_ts_utc": None,
        "max_ts_utc": None,
        "min_local": None,
        "max_local": None,
        "header_cols": [],
        "error": None,
    }

    try:
        ts_utc_list: list[int] = []
        local_date_list: list[str] = []
        local_hour_list: list[int] = []
        route_raw_list: list[str] = []
        route_base_list: list[str] = []
        trip_id_list: list[str] = []
        dir_id_list: list[int | None] = []
        veh_id_list: list[str] = []
        lat_list: list[float] = []
        lon_list: list[float] = []
        stop_id_list: list[str | None] = []

        hour_cache: dict[str, tuple[int, str, int, int]] = {}
        min_ts: bytes | None = None
        max_ts: bytes | None = None
        total_rows = 0
        kept_rows = 0
        bad_rows = 0

        with lzma.open(xz_path, "rb") as f:
            header_raw = f.readline()
            if not header_raw:
                stats["status"] = "empty"
                return None, stats
            header_line = header_raw.decode("utf-8", errors="replace").rstrip("\r\n")
            header_cols = [c.strip().lower() for c in next(csv.reader([header_line]))]
            stats["header_cols"] = header_cols
            idx = {name: i for i, name in enumerate(header_cols)}

            i_ts = idx["timestamp"]
            i_trip = idx["trip_id"]
            i_route = idx["route_id"]
            i_veh = idx["vehicle_id"]
            i_lat = idx["latitude"]
            i_lon = idx["longitude"]
            i_stop = idx.get("stop_id")
            i_dir = idx.get("direction_id")
            req_max_idx = max(i_ts, i_trip, i_route, i_veh, i_lat, i_lon)

            append_ts = ts_utc_list.append
            append_ld = local_date_list.append
            append_lh = local_hour_list.append
            append_rr = route_raw_list.append
            append_rb = route_base_list.append
            append_tr = trip_id_list.append
            append_dr = dir_id_list.append
            append_vh = veh_id_list.append
            append_la = lat_list.append
            append_lo = lon_list.append
            append_st = stop_id_list.append

            for raw_line in f:
                if len(raw_line) < 20:
                    continue
                total_rows += 1

                if (total_rows & 255) == 1:
                    ts_slice = raw_line[:19]
                    if min_ts is None or ts_slice < min_ts:
                        min_ts = ts_slice
                    if max_ts is None or ts_slice > max_ts:
                        max_ts = ts_slice

                if (
                    b"BX" not in raw_line
                    and b"B41" not in raw_line
                    and b"Bx" not in raw_line
                    and b"bx" not in raw_line
                    and b"b41" not in raw_line
                ):
                    continue

                if b'"' in raw_line:
                    try:
                        cols = next(csv.reader([raw_line.decode("utf-8", errors="replace")]))
                    except Exception:
                        bad_rows += 1
                        continue
                else:
                    cols = raw_line.decode("utf-8", errors="replace").rstrip("\r\n").split(",")

                if len(cols) <= req_max_idx:
                    bad_rows += 1
                    continue

                route_raw, route_base = normalize_route(cols[i_route])
                if not (route_raw.startswith("BX") or route_base == "B41"):
                    continue

                ts_slice = raw_line[:19]
                if min_ts is None or ts_slice < min_ts:
                    min_ts = ts_slice
                if max_ts is None or ts_slice > max_ts:
                    max_ts = ts_slice

                parsed_ts = parse_ts_fast(cols[i_ts], hour_cache)
                if parsed_ts is None:
                    bad_rows += 1
                    continue
                ts_sec, ldate, lhour, lwk = parsed_ts

                if lwk >= 5 or lhour < 6 or lhour >= 20 or ldate not in allowed_local_dates:
                    continue

                lat_s = cols[i_lat]
                lon_s = cols[i_lon]
                if not lat_s or not lon_s:
                    bad_rows += 1
                    continue
                try:
                    lat_v = float(lat_s)
                    lon_v = float(lon_s)
                except ValueError:
                    bad_rows += 1
                    continue

                dir_v: int | None = None
                if i_dir is not None and i_dir < len(cols):
                    ds = cols[i_dir].strip()
                    if ds:
                        try:
                            dir_v = int(float(ds))
                        except ValueError:
                            dir_v = None

                stop_v: str | None = None
                if i_stop is not None and i_stop < len(cols):
                    ss = cols[i_stop].strip()
                    if ss:
                        stop_v = ss

                append_ts(ts_sec)
                append_ld(ldate)
                append_lh(lhour)
                append_rr(route_raw)
                append_rb(route_base)
                append_tr(cols[i_trip].strip())
                append_dr(dir_v)
                append_vh(cols[i_veh].strip())
                append_la(lat_v)
                append_lo(lon_v)
                append_st(stop_v)
                kept_rows += 1

        stats["total_rows"] = total_rows
        stats["kept_rows"] = kept_rows
        stats["bad_rows"] = bad_rows
        if min_ts is not None:
            min_s = min_ts.decode("ascii", errors="replace")
            stats["min_ts_utc"] = min_s
            p = parse_ts_fast(min_s, hour_cache)
            if p is not None:
                stats["min_local"] = dt.datetime.fromtimestamp(p[0], tz=UTC_TZ).astimezone(NYC_TZ).isoformat()
        if max_ts is not None:
            max_s = max_ts.decode("ascii", errors="replace")
            stats["max_ts_utc"] = max_s
            p = parse_ts_fast(max_s, hour_cache)
            if p is not None:
                stats["max_local"] = dt.datetime.fromtimestamp(p[0], tz=UTC_TZ).astimezone(NYC_TZ).isoformat()

        stats["elapsed_s"] = round(time.monotonic() - t0, 2)
        if kept_rows == 0:
            return None, stats

        table = pa.Table.from_arrays(
            [
                pa.array(ts_utc_list, type=pa.int64()),
                pa.array(local_date_list, type=pa.string()),
                pa.array(local_hour_list, type=pa.int8()),
                pa.array(route_raw_list, type=pa.string()),
                pa.array(route_base_list, type=pa.string()),
                pa.array(trip_id_list, type=pa.string()),
                pa.array(dir_id_list, type=pa.int8()),
                pa.array(veh_id_list, type=pa.string()),
                pa.array(lat_list, type=pa.float64()),
                pa.array(lon_list, type=pa.float64()),
                pa.array(stop_id_list, type=pa.string()),
            ],
            schema=CANONICAL_SCHEMA,
        )
        pq.write_table(table, day_pq_path, compression="zstd")
        return str(day_pq_path), stats
    except Exception as exc:
        stats["status"] = "error"
        stats["error"] = f"{type(exc).__name__}: {exc}"
        stats["elapsed_s"] = round(time.monotonic() - t0, 2)
        return None, stats
    finally:
        if xz_path.exists():
            try:
                xz_path.unlink()
            except OSError:
                pass


def dedup_and_write(combined: pa.Table, out_path: Path) -> tuple[pa.Table, int]:
    if combined.num_rows == 0:
        out = empty_table()
        pq.write_table(out, out_path, compression="zstd")
        return out, 0

    df = combined.to_pandas()
    n_before = len(df)
    df = df.drop_duplicates(subset=["trip_id", "vehicle_id", "ts_utc"], keep="first")
    df = df.sort_values(["local_date", "route_id_base", "vehicle_id", "ts_utc"], kind="mergesort")
    n_after = len(df)
    deduped = pa.Table.from_pandas(df, schema=CANONICAL_SCHEMA, preserve_index=False, safe=False)
    deduped = deduped.replace_schema_metadata(None)
    if deduped.schema != CANONICAL_SCHEMA:
        deduped = deduped.cast(CANONICAL_SCHEMA, safe=False).replace_schema_metadata(None)
    pq.write_table(deduped, out_path, compression="zstd")
    return deduped, (n_before - n_after)


def compute_counts(col: pa.Array) -> dict[str, int]:
    vc = pc.value_counts(col)
    vals = vc.field("values").to_pylist()
    cnts = vc.field("counts").to_pylist()
    return {str(k): int(v) for k, v in sorted(zip(vals, cnts), key=lambda kv: str(kv[0]))}


def summarize_table(
    name: str,
    out_path: Path,
    deduped: pa.Table,
    t_dates: list[str],
    s3_dates: list[str],
    missing_days: list[str],
    substituted_days: dict[str, str],
    dropped: int,
    file_stats: list[dict[str, Any]],
    elapsed: float,
) -> dict[str, Any]:
    file_size = out_path.stat().st_size
    rows_by_date = compute_counts(deduped.column("local_date")) if deduped.num_rows else {}
    rows_by_hour_raw = compute_counts(deduped.column("local_hour")) if deduped.num_rows else {}
    rows_by_hour = {int(k): v for k, v in sorted(rows_by_hour_raw.items(), key=lambda kv: int(kv[0]))}
    route_base_counts = compute_counts(deduped.column("route_id_base")) if deduped.num_rows else {}
    route_raw_counts = compute_counts(deduped.column("route_id_raw")) if deduped.num_rows else {}

    date_hour_gaps: list[dict[str, Any]] = []
    if deduped.num_rows:
        df_dh = deduped.select(["local_date", "local_hour"]).to_pandas()
        dh_counts = df_dh.groupby(["local_date", "local_hour"]).size().to_dict()
        for d in t_dates:
            for h in range(6, 20):
                c = int(dh_counts.get((d, h), 0))
                if c == 0 or c < 500:
                    date_hour_gaps.append({"local_date": d, "local_hour": h, "rows": c})

    key_route_counts = {r: route_base_counts.get(r, 0) for r in KEY_ROUTES}
    extra_route_counts = {r: route_base_counts.get(r, 0) for r in EXTRA_ROUTES}
    sbs_variant_counts = {
        r: route_raw_counts.get(r, 0)
        for r in ["BX6", "BX6+", "BX41", "BX41+", "BX12", "BX12+", "B41", "B41+"]
        if route_raw_counts.get(r, 0) > 0
    }

    print(
        f"=== [{name}] DONE: rows={deduped.num_rows:,} (dedup_dropped={dropped:,}) "
        f"size={file_size/1e6:.1f}MB dates={len(rows_by_date)} hours={list(rows_by_hour.keys())} "
        f"gaps={len(date_hour_gaps)} elapsed={elapsed}s ===",
        flush=True,
    )
    print(f"    key_routes={key_route_counts}", flush=True)
    print(f"    sbs_variants={sbs_variant_counts}", flush=True)

    return {
        "parquet_path": str(out_path),
        "target_dates": t_dates,
        "fetched_s3_dates": s3_dates,
        "missing_s3_days": missing_days,
        "substituted_days": substituted_days,
        "row_count": int(deduped.num_rows),
        "dedup_dropped_rows": int(dropped),
        "dates_covered": sorted(rows_by_date.keys()),
        "rows_by_date": rows_by_date,
        "hours_covered": sorted(rows_by_hour.keys()),
        "rows_by_hour": {str(k): v for k, v in rows_by_hour.items()},
        "date_hour_gaps": date_hour_gaps,
        "key_route_counts": key_route_counts,
        "extra_route_counts": extra_route_counts,
        "sbs_variant_counts": sbs_variant_counts,
        "unique_routes_raw": sorted(route_raw_counts.keys()),
        "route_base_counts": route_base_counts,
        "s3_file_stats": file_stats,
        "file_size_bytes": int(file_size),
        "elapsed_seconds": elapsed,
    }


def fetch_and_parse_dates(
    name: str, dates: list[str], allowed_set: set[str], proc_pool: ProcessPoolExecutor
) -> tuple[list[str], list[dict[str, Any]], list[str]]:
    day_parquets: list[str] = []
    file_stats: list[dict[str, Any]] = []
    missing_days: list[str] = []
    parse_futs = {}

    with ThreadPoolExecutor(max_workers=6) as dl_pool:
        dl_futs = {dl_pool.submit(download_file, name, d): d for d in dates}
        for dl_fut in as_completed(dl_futs):
            d, tmp_path, status_code, nbytes, err = dl_fut.result()
            if tmp_path is None:
                missing_days.append(d)
                st = {
                    "s3_date": d,
                    "status": "missing" if status_code == 404 else "error",
                    "bytes": nbytes,
                    "error": err,
                }
                file_stats.append(st)
                print(f"  [{name}] {d}: {st['status']} ({err})", flush=True)
            else:
                print(f"  [{name}] {d}: downloaded {nbytes/1e6:.1f}MB -> parsing", flush=True)
                pf = proc_pool.submit(parse_xz_worker, name, d, str(tmp_path), nbytes, allowed_set)
                parse_futs[pf] = d

    for pf in as_completed(parse_futs):
        d = parse_futs[pf]
        day_pq, st = pf.result()
        file_stats.append(st)
        if st["status"] in ("missing", "error"):
            missing_days.append(d)
            print(f"  [{name}] {d}: {st['status']} ({st['error']})", flush=True)
        else:
            if day_pq is not None:
                day_parquets.append(day_pq)
            print(
                f"  [{name}] {d}: total={st['total_rows']:,} kept={st['kept_rows']:,} "
                f"bad={st['bad_rows']} utc=[{st['min_ts_utc']} .. {st['max_ts_utc']}] "
                f"({st.get('elapsed_s', 0)}s)",
                flush=True,
            )

    return day_parquets, file_stats, missing_days


def run_window(spec: dict[str, Any], proc_pool: ProcessPoolExecutor) -> dict[str, Any]:
    t0 = time.monotonic()
    name = spec["name"]
    t_dates = target_weekdays(spec["start"], spec["end"], spec["exclude"])
    allowed_set = set(t_dates)
    out_path = OUT_DIR / f"{name}.parquet"

    # Reuse already-completed win_2017_aug.parquet cleanly (strip pandas metadata if present)
    if name == "win_2017_aug" and out_path.exists() and out_path.stat().st_size > 1_000_000:
        print(f"\n=== [{name}] Reusing existing {out_path} ===", flush=True)
        tbl = pq.read_table(out_path)
        if tbl.schema.metadata:
            tbl = tbl.replace_schema_metadata(None)
            pq.write_table(tbl, out_path, compression="zstd")
        s3_dates = list(t_dates) + ["2017-08-24"]
        return summarize_table(
            name=name,
            out_path=out_path,
            deduped=tbl,
            t_dates=t_dates,
            s3_dates=s3_dates,
            missing_days=[],
            substituted_days={},
            dropped=0,
            file_stats=PREFETCHED_2017_S3_STATS,
            elapsed=round(time.monotonic() - t0, 2),
        )

    print(
        f"\n=== [{name}] target_dates={len(t_dates)} ({t_dates[0]}..{t_dates[-1]}) ===",
        flush=True,
    )
    day_parquets: list[str] = []
    try:
        day_parquets, file_stats, missing_days = fetch_and_parse_dates(
            name, t_dates, allowed_set, proc_pool
        )
        fetched_dates = list(t_dates)

        # Fetch D+1 UTC file if any target day ends before 23:55 UTC (handles evening EDT rollover)
        extra_d_plus_1: list[str] = []
        for st in file_stats:
            sd = st["s3_date"]
            max_utc = st.get("max_ts_utc")
            if st.get("status") == "ok" and (not max_utc or max_utc < f"{sd} 23:55:00"):
                nxt = (dt.date.fromisoformat(sd) + dt.timedelta(days=1)).isoformat()
                if nxt not in fetched_dates and nxt not in extra_d_plus_1:
                    extra_d_plus_1.append(nxt)
        # Always check max(t_dates)+1 if not already checked? Only needed if max_ts_utc < 23:55:00.
        if extra_d_plus_1:
            print(f"  [{name}] Fetching D+1 spillover files: {extra_d_plus_1}", flush=True)
            dp_extra, st_extra, miss_extra = fetch_and_parse_dates(
                name, extra_d_plus_1, allowed_set, proc_pool
            )
            day_parquets.extend(dp_extra)
            file_stats.extend(st_extra)
            missing_days.extend(miss_extra)
            fetched_dates.extend(extra_d_plus_1)

        file_stats.sort(key=lambda x: x["s3_date"])
        tables = [pq.read_table(p) for p in day_parquets]
        combined = pa.concat_tables(tables) if tables else empty_table()
        deduped, dropped = dedup_and_write(combined, out_path)
        elapsed = round(time.monotonic() - t0, 2)
        return summarize_table(
            name=name,
            out_path=out_path,
            deduped=deduped,
            t_dates=t_dates,
            s3_dates=sorted(fetched_dates),
            missing_days=sorted(set(missing_days)),
            substituted_days={},
            dropped=dropped,
            file_stats=file_stats,
            elapsed=elapsed,
        )
    finally:
        for p in day_parquets:
            try:
                Path(p).unlink(missing_ok=True)
            except OSError:
                pass


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    # Clear any stale temp files from canceled runs
    for f in TMP_DIR.iterdir():
        try:
            f.unlink()
        except OSError:
            pass

    selected = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    t_all = time.monotonic()

    meta: dict[str, Any] = {
        "source": "Bus-Data-NYC S3 (https://s3.amazonaws.com/nycbuspositions)",
        "generated_at_utc": dt.datetime.now(tz=UTC_TZ).isoformat(),
        "timezone": "America/New_York",
        "filter_rules": {
            "weekdays_only": "Mon-Fri",
            "local_hour_range": "6 <= local_hour < 20",
            "routes": "BX* (normalized, strip MTA NYCT_/MTABC_, uppercase) + B41",
            "dedup_key": ["trip_id", "vehicle_id", "ts_utc"],
        },
        "ts_utc_unit": "seconds",
        "schema": [
            {"name": f.name, "type": str(f.type), "nullable": f.nullable}
            for f in CANONICAL_SCHEMA
        ],
        "windows": {},
    }

    with ProcessPoolExecutor(max_workers=4) as proc_pool:
        for spec in WINDOWS:
            if selected and spec["name"] not in selected:
                continue
            meta["windows"][spec["name"]] = run_window(spec, proc_pool)

    meta["total_elapsed_seconds"] = round(time.monotonic() - t_all, 2)
    meta_path = OUT_DIR / "meta_historical.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"\nWrote {meta_path} (total elapsed: {meta['total_elapsed_seconds']}s)", flush=True)

    try:
        for leftover in TMP_DIR.iterdir():
            leftover.unlink()
        TMP_DIR.rmdir()
    except OSError:
        pass


if __name__ == "__main__":
    main()
