#!/usr/bin/env python3
"""Fetch macro Socrata datasets for Bronx bus upgrades (Tier B & Tier C).

Outputs under data/macro/:
  - bronx_route_monthly_speeds.parquet  (also copied to outputs/tables/bronx_route_monthly_speeds.csv)
  - bronx_route_monthly_speeds_dir.parquet (directional grain for verification/analysis)
  - tier_c_segments_2026.parquet (2026 YTD Jan-Nov weekday daytime & peak timepoint pairs)
  - tier_c_segments_2026_monthly.parquet (monthly timepoint pairs for trend)
  - bronx_route_ridership_2026.parquet (2026 average weekday ridership per route)
  - bronx_route_ridership_2026_monthly.parquet (monthly weekday ridership trend)
  - bronx_ace_violations_monthly.parquet (monthly ACE violation sightings & status breakdown)
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

ROOT = Path("/home/antigravity/bronx-bus-upgrades")
DATA_MACRO = ROOT / "data" / "macro"
OUT_TABLES = ROOT / "outputs" / "tables"
DATA_MACRO.mkdir(parents=True, exist_ok=True)
OUT_TABLES.mkdir(parents=True, exist_ok=True)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "bronx-bus-upgrades-macro-analyst/1.0"})

BASE_URL = "https://data.ny.gov/resource/{ds}.json"
PAGE_LIMIT = 50000


def soql_query(ds: str, sql: str, max_retries: int = 5, timeout: int = 120) -> list[dict[str, Any]]:
    """Execute a SoQL $query with pagination and exponential backoff retries."""
    all_rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        paged_sql = f"{sql} LIMIT {PAGE_LIMIT} OFFSET {offset}"
        url = BASE_URL.format(ds=ds) + "?$query=" + urllib.parse.quote(paged_sql)
        last_err: Exception | None = None
        for attempt in range(1, max_retries + 1):
            try:
                resp = SESSION.get(url, timeout=timeout)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {resp.status_code}: {resp.text[:300]}", response=resp)
                resp.raise_for_status()
                batch = resp.json()
                if not isinstance(batch, list):
                    raise ValueError(f"Unexpected non-list response: {str(batch)[:300]}")
                break
            except Exception as exc:
                last_err = exc
                wait = min(30, 2 ** attempt)
                print(f"  [retry {attempt}/{max_retries}] {ds} offset={offset}: {exc} (sleep {wait}s)", flush=True)
                time.sleep(wait)
        else:
            raise RuntimeError(f"Failed query on {ds} after {max_retries} retries: {last_err}")

        all_rows.extend(batch)
        if len(batch) < PAGE_LIMIT:
            break
        offset += PAGE_LIMIT
        print(f"  [paginate] {ds} fetched {len(all_rows)} rows so far...", flush=True)
    return all_rows


def fetch_monthly_speeds() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch 2023-01..2026-11 weekday daytime & peak monthly route speeds (Bronx + B41)."""
    datasets = [
        ("58t6-89vi", [2023, 2024]),
        ("kufs-yh3x", [2025, 2026]),
    ]
    day_frames = []
    peak_frames = []

    for ds, years in datasets:
        for yr in years:
            print(f"[speeds] Fetching {ds} year={yr} daytime (directional)...", flush=True)
            sql_day = (
                "SELECT year, month, route_id, direction, "
                "sum(road_distance * bus_trip_count) AS bus_miles, "
                "sum(average_travel_time * bus_trip_count) / 60.0 AS bus_hours, "
                "sum(bus_trip_count) AS trip_segment_obs, "
                "count(*) AS n_cells "
                f"WHERE (borough='Bronx' OR route_id='B41') "
                f"AND year={yr} "
                "AND day_of_week NOT IN ('Saturday','Sunday') "
                "AND hour_of_day >= 6 AND hour_of_day < 20 "
                "AND road_distance > 0 AND average_travel_time > 0 AND bus_trip_count > 0 "
                "GROUP BY year, month, route_id, direction "
                "ORDER BY year, month, route_id, direction"
            )
            rows_day = soql_query(ds, sql_day)
            df_d = pd.DataFrame(rows_day)
            df_d["dataset"] = ds
            print(f"    -> {len(df_d)} directional rows", flush=True)
            day_frames.append(df_d)

            print(f"[speeds] Fetching {ds} year={yr} peak (directional)...", flush=True)
            sql_peak = (
                "SELECT year, month, route_id, direction, "
                "sum(road_distance * bus_trip_count) AS peak_bus_miles, "
                "sum(average_travel_time * bus_trip_count) / 60.0 AS peak_bus_hours, "
                "sum(bus_trip_count) AS peak_trip_segment_obs "
                f"WHERE (borough='Bronx' OR route_id='B41') "
                f"AND year={yr} "
                "AND day_of_week NOT IN ('Saturday','Sunday') "
                "AND hour_of_day IN (7,8,9,16,17,18,19) "
                "AND road_distance > 0 AND average_travel_time > 0 AND bus_trip_count > 0 "
                "GROUP BY year, month, route_id, direction "
                "ORDER BY year, month, route_id, direction"
            )
            rows_peak = soql_query(ds, sql_peak)
            df_p = pd.DataFrame(rows_peak)
            df_p["dataset"] = ds
            print(f"    -> {len(df_p)} directional peak rows", flush=True)
            peak_frames.append(df_p)

    # Also check dropped null/zero rows count as sanity check
    for ds in ["58t6-89vi", "kufs-yh3x"]:
        bad = soql_query(
            ds,
            "SELECT count(*) AS n WHERE (borough='Bronx' OR route_id='B41') "
            "AND day_of_week NOT IN ('Saturday','Sunday') "
            "AND hour_of_day >= 6 AND hour_of_day < 20 "
            "AND (road_distance IS NULL OR road_distance <= 0 OR average_travel_time IS NULL "
            "OR average_travel_time <= 0 OR bus_trip_count IS NULL OR bus_trip_count <= 0)",
        )
        print(f"  [sanity] {ds} filtered zero/null rows: {bad}", flush=True)

    df_day = pd.concat(day_frames, ignore_index=True)
    df_peak = pd.concat(peak_frames, ignore_index=True)

    for col in ["year", "month"]:
        df_day[col] = df_day[col].astype(int)
        df_peak[col] = df_peak[col].astype(int)
    for col in ["bus_miles", "bus_hours", "trip_segment_obs", "n_cells"]:
        df_day[col] = df_day[col].astype(float)
    for col in ["peak_bus_miles", "peak_bus_hours", "peak_trip_segment_obs"]:
        df_peak[col] = df_peak[col].astype(float)

    df_dir = df_day.merge(
        df_peak,
        on=["year", "month", "route_id", "direction", "dataset"],
        how="left",
    )
    df_dir["ym"] = df_dir["year"].astype(str) + "-" + df_dir["month"].astype(str).str.zfill(2)
    df_dir["route_id_base"] = df_dir["route_id"].str.rstrip("+")
    df_dir["is_sbs"] = df_dir["route_id"].str.endswith("+")
    df_dir["harmonic_mph"] = df_dir["bus_miles"] / df_dir["bus_hours"]
    df_dir["peak_harmonic_mph"] = df_dir["peak_bus_miles"] / df_dir["peak_bus_hours"]

    # Collapse to route-month grain
    df_route = (
        df_dir.groupby(["year", "month", "ym", "route_id", "route_id_base", "is_sbs", "dataset"], as_index=False)
        .agg(
            bus_miles=("bus_miles", "sum"),
            bus_hours=("bus_hours", "sum"),
            trip_segment_obs=("trip_segment_obs", "sum"),
            n_cells=("n_cells", "sum"),
            peak_bus_miles=("peak_bus_miles", "sum"),
            peak_bus_hours=("peak_bus_hours", "sum"),
            peak_trip_segment_obs=("peak_trip_segment_obs", "sum"),
        )
        .sort_values(["route_id", "year", "month"])
        .reset_index(drop=True)
    )
    df_route["harmonic_mph"] = df_route["bus_miles"] / df_route["bus_hours"]
    df_route["peak_harmonic_mph"] = np.where(
        df_route["peak_bus_hours"] > 0,
        df_route["peak_bus_miles"] / df_route["peak_bus_hours"],
        np.nan,
    )
    df_route["offpeak_bus_miles"] = df_route["bus_miles"] - df_route["peak_bus_miles"]
    df_route["offpeak_bus_hours"] = df_route["bus_hours"] - df_route["peak_bus_hours"]
    df_route["offpeak_harmonic_mph"] = np.where(
        df_route["offpeak_bus_hours"] > 0,
        df_route["offpeak_bus_miles"] / df_route["offpeak_bus_hours"],
        np.nan,
    )

    df_route.to_parquet(DATA_MACRO / "bronx_route_monthly_speeds.parquet", index=False)
    df_route.to_csv(OUT_TABLES / "bronx_route_monthly_speeds.csv", index=False)
    df_dir.to_parquet(DATA_MACRO / "bronx_route_monthly_speeds_dir.parquet", index=False)
    print(f"[speeds] Saved {len(df_route)} route-month rows ({df_route['route_id'].nunique()} routes, "
          f"{df_route['ym'].min()}..{df_route['ym'].max()})", flush=True)
    return df_route, df_dir


def fetch_tier_c_segments() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch 2026 YTD (Jan-Nov) segment-level speeds for Tier C routes."""
    routes_sql = "('BX1','BX2','BX6','BX6+','BX10','BX12','BX12+','BX32')"
    print("[tier-c] Fetching 2026 YTD daytime segments...", flush=True)
    sql_day = (
        "SELECT route_id, route_type, direction, "
        "timepoint_stop_id, timepoint_stop_name, timepoint_stop_latitude, timepoint_stop_longitude, "
        "next_timepoint_stop_id, next_timepoint_stop_name, next_timepoint_stop_latitude, next_timepoint_stop_longitude, "
        "min(stop_order) AS min_stop_order, "
        "sum(road_distance * bus_trip_count) AS bus_miles, "
        "sum(average_travel_time * bus_trip_count) / 60.0 AS bus_hours, "
        "sum(bus_trip_count) AS trip_count, "
        "avg(road_distance) AS avg_road_distance_mi "
        f"WHERE year=2026 AND route_id IN {routes_sql} "
        "AND day_of_week NOT IN ('Saturday','Sunday') "
        "AND hour_of_day >= 6 AND hour_of_day < 20 "
        "AND road_distance > 0 AND average_travel_time > 0 AND bus_trip_count > 0 "
        "GROUP BY route_id, route_type, direction, "
        "timepoint_stop_id, timepoint_stop_name, timepoint_stop_latitude, timepoint_stop_longitude, "
        "next_timepoint_stop_id, next_timepoint_stop_name, next_timepoint_stop_latitude, next_timepoint_stop_longitude "
        "ORDER BY route_id, direction, min_stop_order"
    )
    df_d = pd.DataFrame(soql_query("kufs-yh3x", sql_day))
    print(f"    -> {len(df_d)} segment rows", flush=True)

    print("[tier-c] Fetching 2026 YTD peak segments...", flush=True)
    sql_peak = (
        "SELECT route_id, route_type, direction, "
        "timepoint_stop_id, next_timepoint_stop_id, "
        "sum(road_distance * bus_trip_count) AS peak_bus_miles, "
        "sum(average_travel_time * bus_trip_count) / 60.0 AS peak_bus_hours, "
        "sum(bus_trip_count) AS peak_trip_count "
        f"WHERE year=2026 AND route_id IN {routes_sql} "
        "AND day_of_week NOT IN ('Saturday','Sunday') "
        "AND hour_of_day IN (7,8,9,16,17,18,19) "
        "AND road_distance > 0 AND average_travel_time > 0 AND bus_trip_count > 0 "
        "GROUP BY route_id, route_type, direction, timepoint_stop_id, next_timepoint_stop_id"
    )
    df_p = pd.DataFrame(soql_query("kufs-yh3x", sql_peak))
    print(f"    -> {len(df_p)} peak segment rows", flush=True)

    df_seg = df_d.merge(
        df_p,
        on=["route_id", "route_type", "direction", "timepoint_stop_id", "next_timepoint_stop_id"],
        how="left",
    )
    num_cols = [
        "timepoint_stop_latitude", "timepoint_stop_longitude",
        "next_timepoint_stop_latitude", "next_timepoint_stop_longitude",
        "min_stop_order", "bus_miles", "bus_hours", "trip_count", "avg_road_distance_mi",
        "peak_bus_miles", "peak_bus_hours", "peak_trip_count",
    ]
    for c in num_cols:
        df_seg[c] = pd.to_numeric(df_seg[c], errors="coerce")
    df_seg["harmonic_mph"] = df_seg["bus_miles"] / df_seg["bus_hours"]
    df_seg["peak_harmonic_mph"] = df_seg["peak_bus_miles"] / df_seg["peak_bus_hours"]
    df_seg["avg_travel_time_min"] = (df_seg["bus_hours"] * 60.0) / df_seg["trip_count"]
    df_seg["peak_avg_travel_time_min"] = (df_seg["peak_bus_hours"] * 60.0) / df_seg["peak_trip_count"]
    df_seg.to_parquet(DATA_MACRO / "tier_c_segments_2026.parquet", index=False)

    print("[tier-c] Fetching 2026 monthly segment series...", flush=True)
    sql_m = (
        "SELECT month, route_id, route_type, direction, "
        "timepoint_stop_id, timepoint_stop_name, next_timepoint_stop_id, next_timepoint_stop_name, "
        "sum(road_distance * bus_trip_count) AS bus_miles, "
        "sum(average_travel_time * bus_trip_count) / 60.0 AS bus_hours, "
        "sum(bus_trip_count) AS trip_count "
        f"WHERE year=2026 AND route_id IN {routes_sql} "
        "AND day_of_week NOT IN ('Saturday','Sunday') "
        "AND hour_of_day >= 6 AND hour_of_day < 20 "
        "AND road_distance > 0 AND average_travel_time > 0 AND bus_trip_count > 0 "
        "GROUP BY month, route_id, route_type, direction, "
        "timepoint_stop_id, timepoint_stop_name, next_timepoint_stop_id, next_timepoint_stop_name "
        "ORDER BY route_id, direction, month"
    )
    df_m = pd.DataFrame(soql_query("kufs-yh3x", sql_m))
    for c in ["month", "bus_miles", "bus_hours", "trip_count"]:
        df_m[c] = pd.to_numeric(df_m[c], errors="coerce")
    df_m["month"] = df_m["month"].astype(int)
    df_m["harmonic_mph"] = df_m["bus_miles"] / df_m["bus_hours"]
    df_m.to_parquet(DATA_MACRO / "tier_c_segments_2026_monthly.parquet", index=False)
    print(f"[tier-c] Saved {len(df_seg)} YTD segments, {len(df_m)} monthly segment rows", flush=True)
    return df_seg, df_m


def fetch_ridership_2026() -> pd.DataFrame:
    """Fetch 2026 Jan-Nov weekday ridership for Bronx routes + B41 from gxb3-akrn."""
    print("[ridership] Fetching 2026 daily weekday ridership from gxb3-akrn...", flush=True)
    frames = []
    # Split into quarters to keep Socrata fast and reliable
    quarters = [
        ("2026-01-01T00:00:00", "2026-04-01T00:00:00"),
        ("2026-04-01T00:00:00", "2026-07-01T00:00:00"),
        ("2026-07-01T00:00:00", "2026-10-01T00:00:00"),
        ("2026-10-01T00:00:00", "2026-12-01T00:00:00"),
    ]
    for start, end in quarters:
        sql = (
            "SELECT date_trunc_ymd(transit_timestamp) AS service_date, bus_route, "
            "sum(ridership) AS ridership, sum(transfers) AS transfers "
            f"WHERE transit_timestamp >= '{start}' AND transit_timestamp < '{end}' "
            "AND date_extract_dow(transit_timestamp) NOT IN (0, 6) "
            "AND (starts_with(bus_route, 'BX') OR bus_route='B41') "
            "GROUP BY date_trunc_ymd(transit_timestamp), bus_route "
            "ORDER BY service_date, bus_route"
        )
        rows = soql_query("gxb3-akrn", sql, timeout=180)
        print(f"    -> {start[:10]}..{end[:10]}: {len(rows)} route-day rows", flush=True)
        frames.append(pd.DataFrame(rows))

    df_daily = pd.concat(frames, ignore_index=True)
    df_daily["service_date"] = pd.to_datetime(df_daily["service_date"])
    df_daily["ridership"] = pd.to_numeric(df_daily["ridership"], errors="coerce")
    df_daily["transfers"] = pd.to_numeric(df_daily["transfers"], errors="coerce")
    df_daily["ym"] = df_daily["service_date"].dt.strftime("%Y-%m")
    # Flag standard US weekday holidays in 2026 Jan-Nov so we can inspect/report both
    holidays_2026 = {
        "2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25",
        "2026-06-19", "2026-07-03", "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26",
    }
    df_daily["is_holiday"] = df_daily["service_date"].dt.strftime("%Y-%m-%d").isin(holidays_2026)

    df_daily.to_parquet(DATA_MACRO / "bronx_route_ridership_2026_daily.parquet", index=False)

    df_summary = (
        df_daily.groupby("bus_route", as_index=False)
        .agg(
            n_weekdays_all=("service_date", "nunique"),
            avg_weekday_ridership_all=("ridership", "mean"),
            median_weekday_ridership=("ridership", "median"),
            total_weekday_ridership=("ridership", "sum"),
            total_weekday_transfers=("transfers", "sum"),
            min_date=("service_date", "min"),
            max_date=("service_date", "max"),
        )
    )
    df_nonhol = (
        df_daily[~df_daily["is_holiday"]]
        .groupby("bus_route", as_index=False)
        .agg(
            n_weekdays_nonholiday=("service_date", "nunique"),
            avg_weekday_ridership=("ridership", "mean"),
            avg_weekday_transfers=("transfers", "mean"),
        )
    )
    df_route_rid = (
        df_summary.merge(df_nonhol, on="bus_route", how="left")
        .rename(columns={"bus_route": "route_id"})
        .sort_values("avg_weekday_ridership", ascending=False)
        .reset_index(drop=True)
    )
    df_route_rid["route_id_base"] = df_route_rid["route_id"].str.rstrip("+")
    df_route_rid.to_parquet(DATA_MACRO / "bronx_route_ridership_2026.parquet", index=False)
    df_route_rid.to_csv(OUT_TABLES / "bronx_route_ridership_2026.csv", index=False)

    df_monthly_rid = (
        df_daily[~df_daily["is_holiday"]]
        .groupby(["ym", "bus_route"], as_index=False)
        .agg(
            n_weekdays=("service_date", "nunique"),
            avg_weekday_ridership=("ridership", "mean"),
            total_weekday_ridership=("ridership", "sum"),
        )
        .rename(columns={"bus_route": "route_id"})
    )
    df_monthly_rid.to_parquet(DATA_MACRO / "bronx_route_ridership_2026_monthly.parquet", index=False)
    print(f"[ridership] Saved {len(df_route_rid)} routes, {df_daily['service_date'].nunique()} weekdays "
          f"({df_daily['service_date'].min().date()}..{df_daily['service_date'].max().date()})", flush=True)
    return df_route_rid


def fetch_ace_violations() -> pd.DataFrame:
    """Fetch monthly Bronx ACE violation counts by route, type, and status."""
    print("[ace-viol] Fetching monthly ACE violations from kh8p-hcbm...", flush=True)
    sql = (
        "SELECT date_extract_y(first_occurrence) AS year, "
        "date_extract_m(first_occurrence) AS month, "
        "bus_route_id, violation_type, violation_status, "
        "count(*) AS n_violations "
        "WHERE starts_with(bus_route_id, 'BX') "
        "AND first_occurrence >= '2022-01-01T00:00:00' "
        "GROUP BY date_extract_y(first_occurrence), date_extract_m(first_occurrence), "
        "bus_route_id, violation_type, violation_status "
        "ORDER BY year, month, bus_route_id"
    )
    rows = soql_query("kh8p-hcbm", sql, timeout=180)
    df = pd.DataFrame(rows)
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df["n_violations"] = df["n_violations"].astype(int)
    df["ym"] = df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2)
    df.to_parquet(DATA_MACRO / "bronx_ace_violations_monthly.parquet", index=False)
    print(f"[ace-viol] Saved {len(df)} rows, total violations={df['n_violations'].sum():,}, "
          f"range={df['ym'].min()}..{df['ym'].max()}", flush=True)
    return df


def main() -> None:
    t0 = time.time()
    fetch_monthly_speeds()
    fetch_tier_c_segments()
    fetch_ridership_2026()
    try:
        fetch_ace_violations()
    except Exception as exc:
        print(f"[ace-viol] Warning: failed optional violations pull: {exc}", flush=True)
    print(f"\nALL DONE in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
