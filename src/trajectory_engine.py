#!/usr/bin/env python3
"""Spatial-temporal bus trajectory engine for the Bronx Bus Upgrade Study.

CLI:
    python3 src/trajectory_engine.py --slug <slug>

Reads:
    config/corridors.json
    data/geo/<slug>.json
    data/pings/<win>.parquet

Writes:
    outputs/corridors/<slug>/metrics.json
    outputs/corridors/<slug>/trajectories_sample.json
    outputs/corridors/<slug>/trip_durations.parquet
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import LineString

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = BASE_DIR / "config" / "corridors.json"
DEFAULT_GEO_DIR = BASE_DIR / "data" / "geo"
DEFAULT_PINGS_DIR = BASE_DIR / "data" / "pings"
DEFAULT_OUT_DIR = BASE_DIR / "outputs" / "corridors"

LOCAL_TZ = "America/New_York"
MAX_PERP_DIST_FT = 250.0
UPSTREAM_BUF_FT = 1200.0
DOWNSTREAM_BUF_FT = 1200.0
RUN_SPLIT_GAP_S = 1500.0  # 25 minutes
BACKTRACK_TOL_FT = 250.0
MIN_START_FRAC = 0.08
MIN_END_FRAC = 0.92
INTERNAL_BUF_FT = 200.0
DEFAULT_MAX_GAP_S = 240.0
FALLBACK_MAX_GAP_S = 300.0
MIN_TRIPS_BEFORE_FALLBACK = 150
MIN_PINGS_PER_RUN = 3
MAX_SPEED_MPH = 35.0
MAX_DURATION_MIN = 45.0
MAX_MAREY_SAMPLE = 1000
SAMPLE_SEED = 42


def normalize_route_base(series: pd.Series) -> pd.Series:
    """Strip agency prefixes, whitespace, and trailing '+' (SBS marker)."""
    s = series.astype(str).str.strip().str.upper()
    s = s.str.replace(r"^(MTA NYCT_|MTABC_|MTA_)", "", regex=True)
    s = s.str.replace(r"\+$", "", regex=True)
    return s


def extract_ext_line(geo: dict[str, Any]) -> tuple[LineString, float, float]:
    """Return (extended_line_2263, s0_offset_ft, L_ft)."""
    raw = geo.get("extended_line_2263") or geo.get("extended_line")
    if raw is None:
        raw = geo.get("corridor_line_2263") or geo.get("corridor_line")
    if raw is None:
        raise ValueError("geo JSON missing extended_line_2263 / corridor_line_2263")
    if isinstance(raw, dict) and "coordinates" in raw:
        coords = raw["coordinates"]
    else:
        coords = raw
    ext_line = LineString([(float(p[0]), float(p[1])) for p in coords])

    s0_offset_ft = float(geo.get("s0_offset_ft", 0.0))
    l_ft = geo.get("length_ft") or geo.get("corridor_length_ft") or geo.get("L_ft")
    if l_ft is None:
        corr_raw = geo.get("corridor_line_2263") or geo.get("corridor_line")
        if corr_raw is not None:
            c_coords = corr_raw["coordinates"] if isinstance(corr_raw, dict) else corr_raw
            l_ft = LineString([(float(p[0]), float(p[1])) for p in c_coords]).length
        else:
            l_ft = ext_line.length - 2.0 * s0_offset_ft
    l_ft = float(l_ft)
    if l_ft <= 0:
        raise ValueError(f"Invalid corridor length L_ft={l_ft}")
    return ext_line, s0_offset_ft, l_ft


def parse_ts_utc_seconds(series: pd.Series) -> np.ndarray:
    """Convert epoch seconds/ms/ns or datetime-like column to float64 UTC epoch seconds."""
    if pd.api.types.is_numeric_dtype(series):
        vals = series.to_numpy(dtype=np.float64)
        finite = vals[np.isfinite(vals)]
        if finite.size:
            med = float(np.median(np.abs(finite)))
            if med > 1e14:
                vals = vals / 1e9  # nanoseconds
            elif med > 1e11:
                vals = vals / 1e3  # milliseconds
        return vals
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    epoch = pd.Timestamp("1970-01-01T00:00:00Z")
    secs = (dt - epoch).dt.total_seconds().to_numpy(dtype=np.float64)
    return secs


def ensure_local_time_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Populate ts_utc_s, local_date (YYYY-MM-DD), local_hour (int 0..23), is_weekday."""
    ts_col = None
    for cand in ("ts_utc", "timestamp_utc", "recorded_at_time", "ts", "timestamp"):
        if cand in df.columns:
            ts_col = cand
            break
    if ts_col is None:
        raise ValueError(f"Ping parquet missing timestamp column. Found: {list(df.columns)}")

    df["ts_utc_s"] = parse_ts_utc_seconds(df[ts_col])
    df = df[np.isfinite(df["ts_utc_s"])].copy()

    # Compute authoritative America/New_York timestamps from ts_utc_s
    dt_ny = pd.to_datetime(df["ts_utc_s"], unit="s", utc=True).dt.tz_convert(LOCAL_TZ)
    if "local_date" not in df.columns:
        df["local_date"] = dt_ny.dt.strftime("%Y-%m-%d")
    else:
        df["local_date"] = df["local_date"].astype(str)

    if "local_hour" in df.columns and pd.api.types.is_numeric_dtype(df["local_hour"]):
        lh = df["local_hour"].to_numpy(dtype=np.float64)
        # Keep float hour comparison 06:00 <= local_hour < 20:00
        df["_hour_num"] = lh
    else:
        df["_hour_num"] = dt_ny.dt.hour.to_numpy(dtype=np.float64) + (
            dt_ny.dt.minute.to_numpy(dtype=np.float64) / 60.0
        )

    df["_dow"] = dt_ny.dt.day_of_week.to_numpy(dtype=np.int8)
    return df


def ensure_xy_2263(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Return EPSG:2263 (x_ft, y_ft) arrays, projecting from lat/lon if needed."""
    x_col = next((c for c in ("x_2263", "x_ft", "x") if c in df.columns), None)
    y_col = next((c for c in ("y_2263", "y_ft", "y") if c in df.columns), None)
    if x_col and y_col:
        return df[x_col].to_numpy(dtype=np.float64), df[y_col].to_numpy(dtype=np.float64)

    lat_col = next((c for c in ("lat", "latitude") if c in df.columns), None)
    lon_col = next((c for c in ("lon", "longitude", "lng") if c in df.columns), None)
    if lat_col and lon_col:
        from pyproj import Transformer

        tr = Transformer.from_crs("EPSG:4326", "EPSG:2263", always_xy=True)
        xs, ys = tr.transform(
            df[lon_col].to_numpy(dtype=np.float64),
            df[lat_col].to_numpy(dtype=np.float64),
        )
        return np.asarray(xs, dtype=np.float64), np.asarray(ys, dtype=np.float64)

    raise ValueError(f"Ping parquet missing coordinates. Columns: {list(df.columns)}")


def period_label(hour_int: int) -> str:
    if 7 <= hour_int <= 9:
        return "AM 7-9"
    if 10 <= hour_int <= 15:
        return "Midday 10-15"
    if 16 <= hour_int <= 19:
        return "PM 16-19"
    return "Early 6"


def compute_trend(t: np.ndarray, s: np.ndarray) -> float:
    """Linear regression slope ds/dt (ft/s); falls back to endpoint delta."""
    if t.size >= 3:
        tc = t - t.mean()
        denom = float(np.dot(tc, tc))
        if denom > 0:
            slope = float(np.dot(tc, s - s.mean()) / denom)
            if abs(slope) > 1e-6:
                return slope
    return float(s[-1] - s[0])


def monotonic_filter(t: np.ndarray, s: np.ndarray, tol_ft: float = BACKTRACK_TOL_FT) -> tuple[np.ndarray, np.ndarray]:
    """Drop pings backtracking more than tol_ft below running max s."""
    keep = np.zeros(s.size, dtype=bool)
    run_max = -math.inf
    for i in range(s.size):
        val = s[i]
        if val >= run_max - tol_ft:
            keep[i] = True
            if val > run_max:
                run_max = val
    return t[keep], s[keep]


def interpolate_crossing_entry(t: np.ndarray, s: np.ndarray) -> tuple[float | None, bool]:
    """Interpolate t at s=0. Returns (t_entry, was_extrapolated)."""
    n = s.size
    if n < 2:
        return None, False
    min_s = float(s.min())
    max_s = float(s.max())

    if min_s <= 0.0 <= max_s:
        # Use the latest crossing from <=0 to >=0 before the interior traversal
        last_idx = None
        for i in range(n - 1):
            if s[i] <= 0.0 <= s[i + 1]:
                last_idx = i
            elif s[i] > 0.0 and last_idx is not None:
                break
        if last_idx is not None:
            ds = s[last_idx + 1] - s[last_idx]
            if ds == 0.0:
                return float(t[last_idx + 1]), False
            frac = (0.0 - s[last_idx]) / ds
            return float(t[last_idx] + frac * (t[last_idx + 1] - t[last_idx])), False
        # Exact hit
        hits = np.where(s == 0.0)[0]
        if hits.size:
            return float(t[hits[-1]]), False
        return None, False

    # Extrapolate from first two pings separated by at least 50 ft if possible
    j = 1
    while j < n - 1 and (s[j] - s[0]) < 50.0:
        j += 1
    ds = s[j] - s[0]
    if ds <= 1e-3:
        return None, True
    t_ext = t[0] + (0.0 - s[0]) / ds * (t[j] - t[0])
    return float(t_ext), True


def interpolate_crossing_exit(t: np.ndarray, s: np.ndarray, l_ft: float) -> tuple[float | None, bool]:
    """Interpolate t at s=l_ft. Returns (t_exit, was_extrapolated)."""
    n = s.size
    if n < 2:
        return None, False
    min_s = float(s.min())
    max_s = float(s.max())

    if min_s <= l_ft <= max_s:
        for i in range(n - 1):
            if s[i] <= l_ft <= s[i + 1]:
                ds = s[i + 1] - s[i]
                if ds == 0.0:
                    return float(t[i]), False
                frac = (l_ft - s[i]) / ds
                return float(t[i] + frac * (t[i + 1] - t[i])), False
        hits = np.where(s == l_ft)[0]
        if hits.size:
            return float(t[hits[0]]), False
        return None, False

    # Extrapolate from last two pings separated by at least 50 ft if possible
    k = n - 2
    while k > 0 and (s[n - 1] - s[k]) < 50.0:
        k -= 1
    ds = s[n - 1] - s[k]
    if ds <= 1e-3:
        return None, True
    t_ext = t[n - 1] + (l_ft - s[n - 1]) / ds * (t[n - 1] - t[k])
    return float(t_ext), True


def build_trajectory_points(
    t: np.ndarray,
    s: np.ndarray,
    t_entry: float,
    t_exit: float,
    l_ft: float,
) -> list[list[float]]:
    """Construct clean monotonic Marey polyline anchored at [0, 0] and [duration_min, 1]."""
    dur_min = (t_exit - t_entry) / 60.0
    pts: list[list[float]] = [[0.0, 0.0]]

    mask = (t > t_entry) & (t < t_exit)
    if np.any(mask):
        t_mid = (t[mask] - t_entry) / 60.0
        s_mid = np.clip(s[mask], 0.0, l_ft)
        # Running maximum enforces non-decreasing visual progress along corridor
        s_mono = np.maximum.accumulate(s_mid)
        frac_mid = s_mono / l_ft
        for tm, fm in zip(t_mid, frac_mid):
            t_r = round(float(tm), 3)
            f_r = round(float(fm), 4)
            if t_r <= pts[-1][0]:
                continue
            if t_r >= round(dur_min, 3):
                break
            pts.append([t_r, f_r])

    pts.append([round(dur_min, 3), 1.0])
    return pts


def load_target_pings(parquet_path: Path, target_routes: set[str]) -> pd.DataFrame:
    """Normalize distinct labels, then materialize only matching rows in pandas.

    Read in bounded batches. Keep source order, including interleaved routes and
    prefixes, because deduplication later retains the first ping at a timestamp.
    """
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    parts = []
    with pq.ParquetFile(parquet_path) as source:
        names = source.schema_arrow.names
        col = next((n for n in ("route_id_base", "route_id", "route") if n in names), None)
        if not col:
            raise ValueError(f"Ping parquet missing route column. Found: {names}")
        typ = source.schema_arrow.field(col).type
        if not (pa.types.is_string(typ) or pa.types.is_large_string(typ)):
            df = source.read().to_pandas()
            df["_route_norm"] = normalize_route_base(df[col])
            return df[df["_route_norm"].isin(target_routes)].copy()
        for batch in source.iter_batches(batch_size=131072):
            labels = batch.column(col)
            distinct = pc.unique(labels).drop_null()
            norm = normalize_route_base(pd.Series(distinct.to_pylist(), dtype=object))
            keep = distinct.filter(pa.array(norm.isin(target_routes)))
            if len(keep):
                parts.append(batch.filter(pc.is_in(labels, value_set=keep)))
    if not parts:
        return pd.DataFrame()
    df = pa.Table.from_batches(parts).to_pandas()
    df["_route_norm"] = normalize_route_base(df[col])
    return df


def extract_runs_from_window(
    parquet_path: Path,
    corridor: dict[str, Any],
    ext_line: LineString,
    s0_offset_ft: float,
    l_ft: float,
    max_gap_s: float,
) -> list[dict[str, Any]]:
    """Load, filter, segment, and interpolate valid complete corridor traversals."""
    if not parquet_path.exists():
        raise FileNotFoundError(f"Missing ping parquet: {parquet_path}")

    target_routes = {str(r).strip().upper().rstrip("+") for r in corridor["routes"]}
    df = load_target_pings(parquet_path, target_routes)
    if df.empty:
        return []

    df = ensure_local_time_columns(df)
    # Weekdays Mon-Fri (0..4) and 06:00 <= local_hour < 20:00
    df = df[(df["_dow"] < 5) & (df["_hour_num"] >= 6.0) & (df["_hour_num"] < 20.0)].copy()
    if df.empty:
        return []

    # Normalize ID columns
    if "vehicle_id" not in df.columns:
        raise ValueError(f"Ping parquet missing vehicle_id. Found: {list(df.columns)}")
    if "trip_id" not in df.columns:
        df["trip_id"] = "__NO_TRIP__"
    df["vehicle_id"] = df["vehicle_id"].fillna("__NO_VEH__").astype(str)
    df["trip_id"] = df["trip_id"].fillna("__NO_TRIP__").astype(str)

    # Deduplicate (trip_id, vehicle_id, ts_utc)
    df = df.drop_duplicates(subset=["trip_id", "vehicle_id", "ts_utc_s"], keep="first").copy()

    # Project to corridor centerline
    xs, ys = ensure_xy_2263(df)
    valid_xy = np.isfinite(xs) & np.isfinite(ys)
    if not np.all(valid_xy):
        df = df[valid_xy].copy()
        xs, ys = xs[valid_xy], ys[valid_xy]
    if df.empty:
        return []

    pts = shapely.points(xs, ys)
    perp_dist = shapely.distance(ext_line, pts)
    s_rel = shapely.line_locate_point(ext_line, pts) - s0_offset_ft

    keep_geom = (
        (perp_dist <= MAX_PERP_DIST_FT)
        & (s_rel >= -UPSTREAM_BUF_FT)
        & (s_rel <= l_ft + DOWNSTREAM_BUF_FT)
    )
    df["s_rel_ft"] = s_rel
    df["perp_dist_ft"] = perp_dist
    df = df[keep_geom].copy()
    if df.empty:
        return []

    # Sort and segment into runs
    df = df.sort_values(["local_date", "vehicle_id", "trip_id", "ts_utc_s"], kind="mergesort")

    direction_mode = str(corridor.get("direction_mode", "both")).lower()
    l_mi = l_ft / 5280.0
    threshold_min = float(corridor["threshold_min"])

    valid_runs: list[dict[str, Any]] = []

    # Use numpy arrays over grouped indices for speed
    ld_arr = df["local_date"].to_numpy()
    veh_arr = df["vehicle_id"].to_numpy()
    trip_arr = df["trip_id"].to_numpy()
    rt_arr = df["_route_norm"].to_numpy()
    ts_arr = df["ts_utc_s"].to_numpy(dtype=np.float64)
    s_arr = df["s_rel_ft"].to_numpy(dtype=np.float64)

    n_rows = ts_arr.size
    # Find run boundaries where key changes or gap > RUN_SPLIT_GAP_S
    same_key = (
        (ld_arr[1:] == ld_arr[:-1])
        & (veh_arr[1:] == veh_arr[:-1])
        & (trip_arr[1:] == trip_arr[:-1])
        & ((ts_arr[1:] - ts_arr[:-1]) <= RUN_SPLIT_GAP_S)
    )
    split_idx = np.flatnonzero(~same_key) + 1
    starts = np.concatenate(([0], split_idx))
    ends = np.concatenate((split_idx, [n_rows]))

    for a, b in zip(starts, ends):
        if b - a < MIN_PINGS_PER_RUN:
            continue
        t = ts_arr[a:b]
        s = s_arr[a:b]

        # Collapse identical timestamps if any remain
        if np.any(np.diff(t) == 0.0):
            uniq_t, inv = np.unique(t, return_inverse=True)
            if uniq_t.size < MIN_PINGS_PER_RUN:
                continue
            s_sum = np.bincount(inv, weights=s)
            s_cnt = np.bincount(inv)
            t = uniq_t
            s = s_sum / s_cnt

        trend = compute_trend(t, s)
        if abs(trend) < 1e-6:
            continue

        if direction_mode == "eastbound":
            if trend <= 0:
                continue
            dir_label = "fwd"
        elif direction_mode == "westbound":
            if trend >= 0:
                continue
            s = l_ft - s
            dir_label = "rev"
        else:
            if trend < 0:
                s = l_ft - s
                dir_label = "rev"
            else:
                dir_label = "fwd"

        # Monotonic filter (250 ft backtrack tolerance)
        t_m, s_m = monotonic_filter(t, s, BACKTRACK_TOL_FT)
        if t_m.size < MIN_PINGS_PER_RUN:
            continue

        min_s = float(s_m.min())
        max_s = float(s_m.max())
        if min_s > MIN_START_FRAC * l_ft or max_s < MIN_END_FRAC * l_ft:
            continue

        # Max internal gap inside [-200, L_ft + 200]
        in_core = (s_m >= -INTERNAL_BUF_FT) & (s_m <= l_ft + INTERNAL_BUF_FT)
        t_core = t_m[in_core]
        if t_core.size >= 2:
            max_internal_gap = float(np.max(np.diff(t_core)))
        else:
            # If pings jump cleanly across the entire corridor with none in core, reject
            max_internal_gap = float(np.max(np.diff(t_m))) if t_m.size >= 2 else math.inf
        if max_internal_gap > max_gap_s:
            continue

        # Also guard against extreme blind jumps directly across s=0 or s=L_ft
        t_entry, entry_extrap = interpolate_crossing_entry(t_m, s_m)
        t_exit, exit_extrap = interpolate_crossing_exit(t_m, s_m, l_ft)
        if t_entry is None or t_exit is None:
            continue
        if not (math.isfinite(t_entry) and math.isfinite(t_exit)):
            continue

        dur_min = (t_exit - t_entry) / 60.0
        if dur_min <= 0.0 or dur_min > MAX_DURATION_MIN:
            continue
        mph = l_mi / (dur_min / 60.0)
        if not math.isfinite(mph) or mph > MAX_SPEED_MPH:
            continue

        # Local hour of entry
        entry_dt_ny = pd.Timestamp(t_entry, unit="s", tz="UTC").tz_convert(LOCAL_TZ)
        entry_hour = int(entry_dt_ny.hour)
        # Keep only trips whose entry falls inside the study window?
        # Pings were already filtered to [6, 20); allow slight extrapolation near 06:00 boundary
        entry_hour_clamped = max(6, min(19, entry_hour))

        valid_runs.append(
            {
                "local_date": str(ld_arr[a]),
                "entry_ts_utc": float(t_entry),
                "entry_hour_local": entry_hour_clamped,
                "period": period_label(entry_hour_clamped),
                "vehicle_id": str(veh_arr[a]),
                "trip_id": str(trip_arr[a]),
                "route_id_base": str(rt_arr[a]),
                "direction": dir_label,
                "duration_min": float(dur_min),
                "mph": float(mph),
                "is_over_threshold": bool(dur_min > threshold_min),
                "n_pings": int(t_m.size),
                "max_internal_gap_s": float(max_internal_gap),
                "t_entry_extrapolated": bool(entry_extrap),
                "t_exit_extrapolated": bool(exit_extrap),
                "points": build_trajectory_points(t_m, s_m, t_entry, t_exit, l_ft),
            }
        )

    # Sort deterministically for reproducible seeded sampling
    valid_runs.sort(key=lambda r: (r["local_date"], r["vehicle_id"], r["trip_id"], r["entry_ts_utc"]))
    return valid_runs


def load_window_with_fallback(
    win_name: str,
    pings_dir: Path,
    corridor: dict[str, Any],
    ext_line: LineString,
    s0_offset_ft: float,
    l_ft: float,
    cache: dict[str, tuple[list[dict[str, Any]], int]],
) -> tuple[list[dict[str, Any]], int]:
    """Cached window runner with automatic 240s -> 300s internal gap fallback if < 150 runs."""
    if win_name in cache:
        return cache[win_name]

    parquet_path = pings_dir / f"{win_name}.parquet"
    gap_used = int(DEFAULT_MAX_GAP_S)
    runs = extract_runs_from_window(parquet_path, corridor, ext_line, s0_offset_ft, l_ft, DEFAULT_MAX_GAP_S)
    print(f"  [{win_name}] max_gap={gap_used}s -> {len(runs)} valid complete runs")

    if len(runs) < MIN_TRIPS_BEFORE_FALLBACK:
        runs_fb = extract_runs_from_window(parquet_path, corridor, ext_line, s0_offset_ft, l_ft, FALLBACK_MAX_GAP_S)
        print(
            f"  [{win_name}] < {MIN_TRIPS_BEFORE_FALLBACK} runs; retrying max_gap={int(FALLBACK_MAX_GAP_S)}s "
            f"-> {len(runs_fb)} valid complete runs"
        )
        runs = runs_fb
        gap_used = int(FALLBACK_MAX_GAP_S)

    cache[win_name] = (runs, gap_used)
    return runs, gap_used


def summarize_subset(runs: list[dict[str, Any]], l_mi: float, threshold_min: float) -> dict[str, Any]:
    n = len(runs)
    if n == 0:
        return {
            "n_trips": 0,
            "harmonic_mph": None,
            "mean_travel_min": None,
            "median_travel_min": None,
            "p90_travel_min": None,
            "p99_travel_min": None,
            "pct_over_threshold": None,
            "n_over_threshold": 0,
        }
    durs = np.array([r["duration_min"] for r in runs], dtype=np.float64)
    total_hr = float(np.sum(durs)) / 60.0
    harmonic_mph = (n * l_mi) / total_hr if total_hr > 0 else None
    n_over = int(np.sum(durs > threshold_min))
    return {
        "n_trips": int(n),
        "harmonic_mph": round(float(harmonic_mph), 4) if harmonic_mph is not None else None,
        "mean_travel_min": round(float(np.mean(durs)), 4),
        "median_travel_min": round(float(np.median(durs)), 4),
        "p90_travel_min": round(float(np.percentile(durs, 90)), 4),
        "p99_travel_min": round(float(np.percentile(durs, 99)), 4),
        "pct_over_threshold": round(float(n_over / n * 100.0), 4),
        "n_over_threshold": n_over,
    }


def summarize_window(
    win_name: str,
    runs: list[dict[str, Any]],
    gap_used: int,
    l_mi: float,
    threshold_min: float,
) -> dict[str, Any]:
    base = summarize_subset(runs, l_mi, threshold_min)
    days = len({r["local_date"] for r in runs})
    by_dir = {
        d: summarize_subset([r for r in runs if r["direction"] == d], l_mi, threshold_min)
        for d in ("fwd", "rev")
    }
    by_period = {
        p: summarize_subset([r for r in runs if r["period"] == p], l_mi, threshold_min)
        for p in ("AM 7-9", "Midday 10-15", "PM 16-19", "Early 6")
    }
    return {
        "window": win_name,
        "n_days": days,
        "max_gap_s_used": gap_used,
        **base,
        "by_direction": by_dir,
        "by_period": by_period,
    }


def pct_change_mph(pre_mph: float | None, post_mph: float | None) -> float | None:
    if pre_mph is None or post_mph is None or pre_mph <= 0:
        return None
    return round((post_mph / pre_mph - 1.0) * 100.0, 4)


def pct_change_tt(pre_tt: float | None, post_tt: float | None) -> float | None:
    if pre_tt is None or post_tt is None or pre_tt <= 0:
        return None
    return round((post_tt / pre_tt - 1.0) * 100.0, 4)


def run_corridor(
    slug: str,
    config_path: Path,
    geo_dir: Path,
    pings_dir: Path,
    out_dir: Path,
) -> dict[str, Any]:
    with open(config_path) as f:
        cfg = json.load(f)
    corridors_by_slug = {c["slug"]: c for c in cfg["corridors"]}
    if slug not in corridors_by_slug:
        raise KeyError(f"Unknown corridor slug: {slug}. Available: {list(corridors_by_slug)}")
    corridor = corridors_by_slug[slug]

    geo_path = geo_dir / f"{slug}.json"
    with open(geo_path) as f:
        geo = json.load(f)
    ext_line, s0_offset_ft, l_ft = extract_ext_line(geo)
    l_mi = l_ft / 5280.0
    threshold_min = float(corridor["threshold_min"])

    print(f"=== Trajectory engine: {slug} (L={l_ft:.1f} ft / {l_mi:.3f} mi, thr={threshold_min} min) ===")

    slots = {
        "yoy_pre": corridor["yoy_pre_win"],
        "yoy_post": corridor["yoy_post_win"],
        "marey_pre": corridor["marey_pre_win"],
        "marey_post": corridor["marey_post_win"],
    }

    cache: dict[str, tuple[list[dict[str, Any]], int]] = {}
    slot_stats: dict[str, dict[str, Any]] = {}
    slot_runs: dict[str, list[dict[str, Any]]] = {}

    for slot_name, win_name in slots.items():
        runs, gap_used = load_window_with_fallback(
            win_name, pings_dir, corridor, ext_line, s0_offset_ft, l_ft, cache
        )
        slot_runs[slot_name] = runs
        slot_stats[slot_name] = summarize_window(win_name, runs, gap_used, l_mi, threshold_min)

    yp = slot_stats["yoy_pre"]
    yo = slot_stats["yoy_post"]
    mp = slot_stats["marey_pre"]
    mo = slot_stats["marey_post"]

    pct_faster = pct_change_mph(yp["harmonic_mph"], yo["harmonic_mph"])
    tt_chg = pct_change_tt(yp["mean_travel_min"], yo["mean_travel_min"])
    marey_pct_faster = pct_change_mph(mp["harmonic_mph"], mo["harmonic_mph"])
    marey_tt_chg = pct_change_tt(mp["mean_travel_min"], mo["mean_travel_min"])

    pct_over_pp = (
        round(yo["pct_over_threshold"] - yp["pct_over_threshold"], 4)
        if yo["pct_over_threshold"] is not None and yp["pct_over_threshold"] is not None
        else None
    )
    marey_pct_over_pp = (
        round(mo["pct_over_threshold"] - mp["pct_over_threshold"], 4)
        if mo["pct_over_threshold"] is not None and mp["pct_over_threshold"] is not None
        else None
    )

    dir_comp = {}
    for d in ("fwd", "rev"):
        dir_comp[d] = {
            "pre_n": yp["by_direction"][d]["n_trips"],
            "post_n": yo["by_direction"][d]["n_trips"],
            "pre_mph": yp["by_direction"][d]["harmonic_mph"],
            "post_mph": yo["by_direction"][d]["harmonic_mph"],
            "pct_faster": pct_change_mph(
                yp["by_direction"][d]["harmonic_mph"],
                yo["by_direction"][d]["harmonic_mph"],
            ),
            "pre_pct_over": yp["by_direction"][d]["pct_over_threshold"],
            "post_pct_over": yo["by_direction"][d]["pct_over_threshold"],
        }

    period_comp = {}
    for p in ("AM 7-9", "Midday 10-15", "PM 16-19", "Early 6"):
        period_comp[p] = {
            "pre_n": yp["by_period"][p]["n_trips"],
            "post_n": yo["by_period"][p]["n_trips"],
            "pre_mph": yp["by_period"][p]["harmonic_mph"],
            "post_mph": yo["by_period"][p]["harmonic_mph"],
            "pct_faster": pct_change_mph(
                yp["by_period"][p]["harmonic_mph"],
                yo["by_period"][p]["harmonic_mph"],
            ),
            "pre_pct_over": yp["by_period"][p]["pct_over_threshold"],
            "post_pct_over": yo["by_period"][p]["pct_over_threshold"],
        }

    metrics = {
        "slug": slug,
        "order": corridor.get("order"),
        "tier": corridor.get("tier"),
        "borough": corridor.get("borough"),
        "corridor_short": corridor.get("corridor_short"),
        "corridor_title": corridor.get("corridor_title"),
        "treatment_class": corridor.get("treatment_class"),
        "treatment_short": corridor.get("treatment_short"),
        "treatment_month_year": corridor.get("treatment_month_year"),
        "launch_date": corridor.get("launch_date"),
        "lane_style": corridor.get("lane_style"),
        "routes": corridor.get("routes"),
        "route_display": corridor.get("route_display"),
        "direction_mode": corridor.get("direction_mode"),
        "direction_label": corridor.get("direction_label"),
        "start_name": corridor.get("start_name"),
        "end_name": corridor.get("end_name"),
        "threshold_min": corridor.get("threshold_min"),
        "length_ft": round(l_ft, 2),
        "length_mi": round(l_mi, 4),
        "s0_offset_ft": round(s0_offset_ft, 2),
        "hours_label": corridor.get("hours_label"),
        "yoy_label": corridor.get("yoy_label"),
        "marey_before_label": corridor.get("marey_before_label"),
        "marey_after_label": corridor.get("marey_after_label"),
        "marey_before_dates": corridor.get("marey_before_dates"),
        "marey_after_dates": corridor.get("marey_after_dates"),
        "bracket_text": corridor.get("bracket_text"),
        "note": corridor.get("note"),
        "pct_faster": pct_faster,
        "travel_time_change_pct": tt_chg,
        "pct_over_threshold_change_pp": pct_over_pp,
        "marey_pct_faster": marey_pct_faster,
        "marey_travel_time_change_pct": marey_tt_chg,
        "marey_pct_over_threshold_change_pp": marey_pct_over_pp,
        "yoy_pre": yp,
        "yoy_post": yo,
        "marey_pre": mp,
        "marey_post": mo,
        "directional_comparison": dir_comp,
        "period_comparison": period_comp,
        "parameters": {
            "max_perp_dist_ft": MAX_PERP_DIST_FT,
            "upstream_buf_ft": UPSTREAM_BUF_FT,
            "downstream_buf_ft": DOWNSTREAM_BUF_FT,
            "run_split_gap_s": RUN_SPLIT_GAP_S,
            "backtrack_tol_ft": BACKTRACK_TOL_FT,
            "min_start_frac": MIN_START_FRAC,
            "min_end_frac": MIN_END_FRAC,
            "internal_buf_ft": INTERNAL_BUF_FT,
            "default_max_gap_s": DEFAULT_MAX_GAP_S,
            "fallback_max_gap_s": FALLBACK_MAX_GAP_S,
            "min_trips_before_fallback": MIN_TRIPS_BEFORE_FALLBACK,
            "max_speed_mph": MAX_SPEED_MPH,
            "max_duration_min": MAX_DURATION_MIN,
            "sample_seed": SAMPLE_SEED,
        },
    }

    # Build seeded Marey sample
    rng = random.Random(SAMPLE_SEED)
    pre_all = slot_runs["marey_pre"]
    post_all = slot_runs["marey_post"]
    m_sample = min(MAX_MAREY_SAMPLE, len(pre_all), len(post_all))
    pre_idx = sorted(rng.sample(range(len(pre_all)), m_sample)) if m_sample > 0 else []
    post_idx = sorted(rng.sample(range(len(post_all)), m_sample)) if m_sample > 0 else []

    def pack_trip(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "duration_min": round(r["duration_min"], 3),
            "is_slow": bool(r["is_over_threshold"]),
            "dir": r["direction"],
            "points": r["points"],
        }

    trajectories_sample = {
        "slug": slug,
        "threshold_min": corridor["threshold_min"],
        "sample_size_per_panel": m_sample,
        "n_marey_pre_total": len(pre_all),
        "n_marey_post_total": len(post_all),
        "marey_pre_window": slots["marey_pre"],
        "marey_post_window": slots["marey_post"],
        "seed": SAMPLE_SEED,
        "pre": [pack_trip(pre_all[i]) for i in pre_idx],
        "post": [pack_trip(post_all[i]) for i in post_idx],
    }

    # Build trip_durations.parquet across distinct cached windows
    win_to_slots: dict[str, list[str]] = {}
    for slot_name, win_name in slots.items():
        win_to_slots.setdefault(win_name, []).append(slot_name)

    rows = []
    for win_name, (runs, gap_used) in cache.items():
        slots_str = ",".join(win_to_slots[win_name])
        for r in runs:
            rows.append(
                {
                    "slug": slug,
                    "window": win_name,
                    "slots": slots_str,
                    "local_date": r["local_date"],
                    "entry_ts_utc": r["entry_ts_utc"],
                    "entry_hour_local": r["entry_hour_local"],
                    "period": r["period"],
                    "vehicle_id": r["vehicle_id"],
                    "trip_id": r["trip_id"],
                    "route_id_base": r["route_id_base"],
                    "direction": r["direction"],
                    "duration_min": r["duration_min"],
                    "mph": r["mph"],
                    "is_over_threshold": r["is_over_threshold"],
                    "n_pings": r["n_pings"],
                    "max_internal_gap_s": r["max_internal_gap_s"],
                    "max_gap_s_used": gap_used,
                    "t_entry_extrapolated": r["t_entry_extrapolated"],
                    "t_exit_extrapolated": r["t_exit_extrapolated"],
                }
            )

    corridor_out = out_dir / slug
    corridor_out.mkdir(parents=True, exist_ok=True)

    with open(corridor_out / "metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)

    with open(corridor_out / "trajectories_sample.json", "w") as f:
        json.dump(trajectories_sample, f)

    df_out = pd.DataFrame(rows)
    df_out.to_parquet(corridor_out / "trip_durations.parquet", index=False)

    pf_str = f"{pct_faster:+.1f}%" if pct_faster is not None else "N/A"
    print(
        f"  DONE {slug}: YoY {yp['harmonic_mph']} -> {yo['harmonic_mph']} mph ({pf_str}) | "
        f">{threshold_min:.0f}m: {yp['pct_over_threshold']}% -> {yo['pct_over_threshold']}% | "
        f"Marey sample: {m_sample}+{m_sample} | wrote -> {corridor_out}"
    )
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute corridor bus trajectories and metrics.")
    parser.add_argument("--slug", required=True, help="Corridor slug from config/corridors.json")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--geo-dir", type=Path, default=DEFAULT_GEO_DIR)
    parser.add_argument("--pings-dir", type=Path, default=DEFAULT_PINGS_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    run_corridor(args.slug, args.config, args.geo_dir, args.pings_dir, args.out_dir)


if __name__ == "__main__":
    main()
