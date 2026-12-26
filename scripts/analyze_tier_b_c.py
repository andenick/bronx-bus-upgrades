#!/usr/bin/env python3
"""Analyze Tier B (ACE/ABLE & TSP) and Tier C (4 upcoming priority corridors).

Inputs (pre-fetched under data/macro/ and data/reference/):
  - data/macro/bronx_route_monthly_speeds.parquet
  - data/macro/bronx_route_monthly_speeds_dir.parquet
  - data/macro/tier_c_segments_2026.parquet
  - data/macro/tier_c_segments_2026_monthly.parquet
  - data/macro/bronx_route_ridership_2026.parquet
  - data/macro/bronx_ace_violations_monthly.parquet
  - data/reference/ace_ki2b_sg5y.json
  - data/reference/tsp_iufa_jszv.json
  - data/reference/queue_jumps_9tj3_ecrv.json
  - config/corridors.json

Outputs:
  - outputs/tables/tier_b_ace_evaluation.csv
  - outputs/tables/tier_b_tsp_evaluation.csv
  - outputs/tables/tier_c_upcoming_baselines.csv
  - outputs/tables/tier_c_segment_details_2026.csv
  - outputs/tables/tier_b_c_summary.json
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path("/home/antigravity/bronx-bus-upgrades")
DATA_MACRO = ROOT / "data" / "macro"
DATA_REF = ROOT / "data" / "reference"
OUT_TABLES = ROOT / "outputs" / "tables"
OUT_TABLES.mkdir(parents=True, exist_ok=True)

COV_START = pd.Period("2023-01", freq="M")
COV_END = pd.Period("2026-11", freq="M")


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def agg_window(df: pd.DataFrame, periods: list[pd.Period]) -> dict[str, float]:
    """Compute trip-and-distance-weighted harmonic speed across calendar months."""
    yms = [str(p) for p in periods]
    sub = df[df["ym"].isin(yms)]
    if sub.empty:
        return {
            "n_months": 0, "bm": np.nan, "bh": np.nan, "mph": np.nan,
            "trips": np.nan, "pk_bm": np.nan, "pk_bh": np.nan, "pk_mph": np.nan,
            "pk_trips": np.nan,
        }
    n_months = sub["ym"].nunique()
    bm = float(sub["bus_miles"].sum())
    bh = float(sub["bus_hours"].sum())
    trips = float(sub["trip_segment_obs"].sum())
    pk_bm = float(sub["peak_bus_miles"].sum())
    pk_bh = float(sub["peak_bus_hours"].sum())
    pk_trips = float(sub["peak_trip_segment_obs"].sum())
    return {
        "n_months": int(n_months),
        "bm": bm,
        "bh": bh,
        "mph": bm / bh if bh > 0 else np.nan,
        "trips": trips,
        "pk_bm": pk_bm,
        "pk_bh": pk_bh,
        "pk_mph": pk_bm / pk_bh if pk_bh > 0 else np.nan,
        "pk_trips": pk_trips,
    }


def pct_faster(post_mph: float, pre_mph: float) -> float:
    if pd.isna(post_mph) or pd.isna(pre_mph) or pre_mph <= 0:
        return np.nan
    return (post_mph / pre_mph - 1.0) * 100.0


def fmt_window(periods: list[pd.Period]) -> str:
    if not periods:
        return ""
    if len(periods) == 1:
        return str(periods[0])
    return f"{periods[0]}..{periods[-1]}"


def eval_event_windows(
    route_df: pd.DataFrame,
    bronx_df: pd.DataFrame,
    impl_date: pd.Timestamp,
) -> dict[str, Any]:
    """Compute ±3m and matched-seasonal YoY stats for an activation date."""
    m0 = pd.Period(impl_date.strftime("%Y-%m"), freq="M")
    pre_3m = [p for p in [m0 - 3, m0 - 2, m0 - 1] if COV_START <= p <= COV_END]
    post_3m = [p for p in [m0 + 1, m0 + 2, m0 + 3] if COV_START <= p <= COV_END]

    pre_stats = agg_window(route_df, pre_3m)
    post_stats = agg_window(route_df, post_3m)

    # Matched seasonal YoY: exact same calendar months 1 year earlier vs post window
    yoy_pairs = [(p - 12, p) for p in [m0 + 1, m0 + 2, m0 + 3] if (COV_START <= (p - 12) <= COV_END) and (COV_START <= p <= COV_END)]
    yoy_pre_periods = [a for a, _ in yoy_pairs]
    yoy_post_periods = [b for _, b in yoy_pairs]
    yoy_pre = agg_window(route_df, yoy_pre_periods)
    yoy_post = agg_window(route_df, yoy_post_periods)

    # Borough-wide control (excluding B41 and the evaluated route(s))
    bx_pre = agg_window(bronx_df, pre_3m)
    bx_post = agg_window(bronx_df, post_3m)
    bx_yoy_pre = agg_window(bronx_df, yoy_pre_periods)
    bx_yoy_post = agg_window(bronx_df, yoy_post_periods)

    pf_3m = pct_faster(post_stats["mph"], pre_stats["mph"])
    pf_3m_pk = pct_faster(post_stats["pk_mph"], pre_stats["pk_mph"])
    pf_yoy = pct_faster(yoy_post["mph"], yoy_pre["mph"])
    pf_yoy_pk = pct_faster(yoy_post["pk_mph"], yoy_pre["pk_mph"])

    bx_pf_3m = pct_faster(bx_post["mph"], bx_pre["mph"])
    bx_pf_yoy = pct_faster(bx_yoy_post["mph"], bx_yoy_pre["mph"])

    # Determine coverage status
    if pre_stats["n_months"] == 0 and post_stats["n_months"] == 0:
        status = "pre_coverage"
    elif pre_stats["n_months"] == 0:
        status = "pre_coverage_post_only"
    elif post_stats["n_months"] == 0:
        status = "post_not_yet_covered"
    elif pre_stats["n_months"] < 3:
        status = f"partial_pre_{pre_stats['n_months']}m"
    elif post_stats["n_months"] < 3:
        status = f"partial_post_{post_stats['n_months']}m"
    elif yoy_pre["n_months"] < 3:
        status = "full_3m_no_yoy"
    else:
        status = "full_3m_and_yoy"

    # Also compute 2026 YTD baseline (Jan-Nov 2026)
    ytd_2026 = [pd.Period(f"2026-{m:02d}", freq="M") for m in range(1, 12)]
    b26 = agg_window(route_df, ytd_2026)

    # Check if 2024-12 / 2025-01 dataset seam falls inside YoY comparison
    spans_dataset_seam = (
        any(str(p) <= "2024-12" for p in yoy_pre_periods) and any(str(p) >= "2025-01" for p in yoy_post_periods)
    )

    return {
        "activation_month": str(m0),
        "coverage_status": status,
        "pre_window": fmt_window(pre_3m),
        "post_window": fmt_window(post_3m),
        "n_months_pre": pre_stats["n_months"],
        "n_months_post": post_stats["n_months"],
        "pre_3m_mph": round(pre_stats["mph"], 4) if pd.notna(pre_stats["mph"]) else np.nan,
        "post_3m_mph": round(post_stats["mph"], 4) if pd.notna(post_stats["mph"]) else np.nan,
        "pct_faster_3m": round(pf_3m, 2) if pd.notna(pf_3m) else np.nan,
        "pre_3m_peak_mph": round(pre_stats["pk_mph"], 4) if pd.notna(pre_stats["pk_mph"]) else np.nan,
        "post_3m_peak_mph": round(post_stats["pk_mph"], 4) if pd.notna(post_stats["pk_mph"]) else np.nan,
        "pct_faster_3m_peak": round(pf_3m_pk, 2) if pd.notna(pf_3m_pk) else np.nan,
        "n_trips_pre": int(round(pre_stats["trips"])) if pd.notna(pre_stats["trips"]) else np.nan,
        "n_trips_post": int(round(post_stats["trips"])) if pd.notna(post_stats["trips"]) else np.nan,
        "yoy_pre_window": fmt_window(yoy_pre_periods),
        "yoy_post_window": fmt_window(yoy_post_periods),
        "n_months_yoy": yoy_pre["n_months"] if yoy_pre["n_months"] == yoy_post["n_months"] else min(yoy_pre["n_months"], yoy_post["n_months"]),
        "pre_yoy_mph": round(yoy_pre["mph"], 4) if pd.notna(yoy_pre["mph"]) else np.nan,
        "post_yoy_mph": round(yoy_post["mph"], 4) if pd.notna(yoy_post["mph"]) else np.nan,
        "pct_faster_yoy": round(pf_yoy, 2) if pd.notna(pf_yoy) else np.nan,
        "pre_yoy_peak_mph": round(yoy_pre["pk_mph"], 4) if pd.notna(yoy_pre["pk_mph"]) else np.nan,
        "post_yoy_peak_mph": round(yoy_post["pk_mph"], 4) if pd.notna(yoy_post["pk_mph"]) else np.nan,
        "pct_faster_yoy_peak": round(pf_yoy_pk, 2) if pd.notna(pf_yoy_pk) else np.nan,
        "n_trips_yoy_pre": int(round(yoy_pre["trips"])) if pd.notna(yoy_pre["trips"]) else np.nan,
        "n_trips_yoy_post": int(round(yoy_post["trips"])) if pd.notna(yoy_post["trips"]) else np.nan,
        "bronx_pct_faster_3m": round(bx_pf_3m, 2) if pd.notna(bx_pf_3m) else np.nan,
        "excess_pct_faster_3m": round(pf_3m - bx_pf_3m, 2) if pd.notna(pf_3m) and pd.notna(bx_pf_3m) else np.nan,
        "bronx_pct_faster_yoy": round(bx_pf_yoy, 2) if pd.notna(bx_pf_yoy) else np.nan,
        "excess_pct_faster_yoy": round(pf_yoy - bx_pf_yoy, 2) if pd.notna(pf_yoy) and pd.notna(bx_pf_yoy) else np.nan,
        "yoy_spans_2025_dataset_seam": bool(spans_dataset_seam),
        "baseline_2026_ytd_mph": round(b26["mph"], 4) if pd.notna(b26["mph"]) else np.nan,
        "baseline_2026_ytd_peak_mph": round(b26["pk_mph"], 4) if pd.notna(b26["pk_mph"]) else np.nan,
        "baseline_2026_ytd_trips": int(round(b26["trips"])) if pd.notna(b26["trips"]) else np.nan,
    }


def summarize_series(vals: pd.Series) -> dict[str, Any]:
    s = pd.to_numeric(vals, errors="coerce").dropna()
    if s.empty:
        return {"n": 0, "mean": None, "median": None, "min": None, "max": None, "iqr_25": None, "iqr_75": None}
    return {
        "n": int(len(s)),
        "mean": round(float(s.mean()), 2),
        "median": round(float(s.median()), 2),
        "min": round(float(s.min()), 2),
        "max": round(float(s.max()), 2),
        "iqr_25": round(float(s.quantile(0.25)), 2),
        "iqr_75": round(float(s.quantile(0.75)), 2),
    }


def parse_tsp_routes(raw_route: str) -> list[str]:
    """Map NYC DOT TSP bus_route labels to exact MTA segment-speed route_ids."""
    s = raw_route.strip()
    mapping = {
        "BX41 (SBS)": ["BX41+"],
        "BX6 (SBS)": ["BX6+"],
        "BX19": ["BX19"],
        "BX15/BX21": ["BX15", "BX21"],
        "BX1/BX2": ["BX1", "BX2"],
        "BX12 (SBS)": ["BX12+"],
        "BX28/BX30/BX38": ["BX28", "BX30", "BX38"],
        "BX35": ["BX35"],
        "BX5": ["BX5"],
        "BX3": ["BX3"],
        "BX12Local": ["BX12"],
        "BX36": ["BX36"],
        "BX9": ["BX9"],
        "BX21": ["BX21"],
        "BX30": ["BX30"],
        "BX40, BX42": ["BX40", "BX42"],
        "BX6-Local": ["BX6"],
        "BX12-SBS": ["BX12+"],
        "BX41-Local": ["BX41"],
        "BX32": ["BX32"],
        "BX17": ["BX17"],
        "BX11": ["BX11"],
        "BX22": ["BX22"],
        "BX39": ["BX39"],
        "BX7": ["BX7"],
        "BX27": ["BX27"],
        "BX33": ["BX33"],
    }
    if s in mapping:
        return mapping[s]
    # Fallback regex
    tokens = re.findall(r"BX\d+\+?", s.upper())
    return tokens


def parse_adj_dates(raw: str | None) -> list[pd.Timestamp]:
    """Parse improved_adjustment_date strings including numbered lists and typo '1.1/14/2025'."""
    if not raw or not isinstance(raw, str):
        return []
    # Fix typo '1.1/14/2025' -> '1. 1/14/2025'
    cleaned = re.sub(r"(?<!\d)(\d+)\.(\d{1,2}/\d{1,2}/\d{4})", r"\1. \2", raw)
    matches = re.findall(r"\b(\d{1,2}/\d{1,2}/\d{4})\b", cleaned)
    dates = []
    for m in matches:
        try:
            dates.append(pd.to_datetime(m))
        except Exception:
            pass
    return dates


def check_date_overlap(impl_date: pd.Timestamp, other_date: pd.Timestamp, pre_m: int = 12, post_m: int = 4) -> bool:
    """True if other_date falls within [impl_date - pre_m months, impl_date + post_m months]."""
    lo = impl_date - pd.DateOffset(months=pre_m)
    hi = impl_date + pd.DateOffset(months=post_m)
    return lo <= other_date <= hi


def check_date_overlap_3m(impl_date: pd.Timestamp, other_date: pd.Timestamp) -> bool:
    """True if other_date falls within ±3 months (strictly inside pre_3m or post_3m window)."""
    m0 = pd.Period(impl_date.strftime("%Y-%m"), freq="M")
    mo = pd.Period(other_date.strftime("%Y-%m"), freq="M")
    return (m0 - 3) <= mo <= (m0 + 3)


# ---------------------------------------------------------------------------
# Known Bronx physical lane buildouts (Tier A, from config/corridors.json)
# ---------------------------------------------------------------------------
PHYSICAL_EVENTS: list[tuple[str, list[str], str, str]] = [
    ("bx6_161st_st", ["BX6", "BX6+"], "2017-09-03", "E 161st St center-running median (2017-09-03)"),
    ("bx41_webster_south", ["BX41", "BX41+"], "2019-09-21", "Webster Ave offset lanes (2019-09-21)"),
    ("bx19_149th_st", ["BX19"], "2020-08-05", "E 149th St offset lanes (2020-08-05)"),
    ("bx11_35_el_grant", ["BX11", "BX35"], "2020-11-13", "E.L. Grant Hwy median lanes (2020-11-13)"),
    ("bx5_story_ave", ["BX5"], "2021-12-03", "Story Ave curbside lanes (2021-12-03)"),
    ("bx28_38_gun_hill", ["BX28", "BX38"], "2023-10-31", "E Gun Hill Rd median/lanes (2023-10-31)"),
    ("bx3_university_ave", ["BX3"], "2023-12-01", "University Ave Phase 3 offset lanes (2023-12-01)"),
    ("bx12_pelham_pkwy", ["BX12", "BX12+"], "2023-12-27", "Pelham Pkwy curbside lanes (2023-12-27)"),
    ("washington_bridge", ["BX3", "BX11", "BX13", "BX35", "BX36"], "2024-09-16", "Washington Bridge EB bus lane (2024-09-16)"),
    ("bx6_hunts_point", ["BX6", "BX6+"], "2025-11-12", "Hunts Point Ave curbside lanes (2025-11-12)"),
    ("bx6_161st_capital_rebuild", ["BX6", "BX6+"], "2026-03-24", "E 161st St underpass capital rebuild groundbreaking (2026-03-24)"),
    ("bx36_tremont_busway", ["BX36"], "2026-09-19", "E Tremont Ave Busway 6am-8pm (2026-09-19)"),
    ("bx12_fordham_offset", ["BX12", "BX12+"], "2026-12-11", "Fordham Rd offset lanes (2026-12-11, after Nov 2026 data)"),
]

QUEUE_JUMP_EVENTS: list[tuple[list[str], str, str]] = [
    (["BX1", "BX2", "BX11"], "2024-09-10", "Queue jump Grand Concourse/E 170 St (2024-09-10)"),
    (["BX1", "BX2", "BX36", "BX40", "BX42"], "2024-09-12", "Queue jump Grand Concourse/E Tremont (2024-09-12)"),
    (["BX41", "BX41+", "BX35"], "2025-05-10", "Queue jump Webster Ave/E 167 St (2025-05-10)"),
    (["BX3", "BX9", "BX32"], "2025-07-12", "Queue jump W Kingsbridge/Jerome (2025-07-12)"),
    (["BX9", "BX36", "BX40", "BX42"], "2026-05-05", "Queue jump E 180 St/Southern Blvd (2026-05-05)"),
]


def load_data() -> dict[str, Any]:
    speeds = pd.read_parquet(DATA_MACRO / "bronx_route_monthly_speeds.parquet")
    speeds_dir = pd.read_parquet(DATA_MACRO / "bronx_route_monthly_speeds_dir.parquet")
    seg_c = pd.read_parquet(DATA_MACRO / "tier_c_segments_2026.parquet")
    seg_c_m = pd.read_parquet(DATA_MACRO / "tier_c_segments_2026_monthly.parquet")
    rid = pd.read_parquet(DATA_MACRO / "bronx_route_ridership_2026.parquet")
    viol = pd.read_parquet(DATA_MACRO / "bronx_ace_violations_monthly.parquet")

    with open(DATA_REF / "ace_ki2b_sg5y.json") as f:
        ace_raw = json.load(f)
    with open(DATA_REF / "tsp_iufa_jszv.json") as f:
        tsp_raw = json.load(f)
    return {
        "speeds": speeds,
        "speeds_dir": speeds_dir,
        "seg_c": seg_c,
        "seg_c_m": seg_c_m,
        "rid": rid,
        "viol": viol,
        "ace_raw": ace_raw,
        "tsp_raw": tsp_raw,
    }


def make_tsp_lookup(tsp_raw: list[dict[str, Any]]) -> list[tuple[list[str], pd.Timestamp, str]]:
    out = []
    for r in tsp_raw:
        if r.get("borough") != "Bronx":
            continue
        rts = parse_tsp_routes(r.get("bus_route", ""))
        if r.get("tsp_effective_implementation"):
            d = pd.to_datetime(r["tsp_effective_implementation"])
            out.append((rts, d, f"TSP impl ({r.get('bus_route')}, {d.strftime('%Y-%m-%d')})"))
        for ad in parse_adj_dates(r.get("improved_adjustment_date")):
            out.append((rts, ad, f"TSP {r.get('improved_adjustment_type') or 'adj'} ({r.get('bus_route')}, {ad.strftime('%Y-%m-%d')})"))
    return out


# ---------------------------------------------------------------------------
# Tier B1: ACE/ABLE Evaluation
# ---------------------------------------------------------------------------

def build_tier_b_ace(data: dict[str, Any]) -> pd.DataFrame:
    speeds = data["speeds"]
    rid = data["rid"].set_index("route_id")["avg_weekday_ridership"].to_dict()
    viol = data["viol"]
    tsp_events = make_tsp_lookup(data["tsp_raw"])

    # Aggregate ACE violations by route_id
    v_tot = viol.groupby("bus_route_id")["n_violations"].sum().to_dict()
    v_iss = viol[viol["violation_status"] == "VIOLATION ISSUED"].groupby("bus_route_id")["n_violations"].sum().to_dict()
    v_type = viol.pivot_table(index="bus_route_id", columns="violation_type", values="n_violations", aggfunc="sum", fill_value=0)

    bx_ace = [r for r in data["ace_raw"] if r["route"].upper().startswith("BX")]
    rows = []
    for r in bx_ace:
        route = r["route"].upper()
        prog = r["program"]
        impl_dt = pd.to_datetime(r["implementation_date"])
        route_df = speeds[speeds["route_id"] == route]
        ctrl_df = speeds[(speeds["route_id"] != "B41") & (speeds["route_id"] != route)]

        stats = eval_event_windows(route_df, ctrl_df, impl_dt)

        # Check confounding overlaps
        phys_hits = []
        phys_3m = False
        for slug, prts, pdate_s, pdesc in PHYSICAL_EVENTS:
            if route in prts:
                pdt = pd.to_datetime(pdate_s)
                if check_date_overlap(impl_dt, pdt, pre_m=12, post_m=4):
                    phys_hits.append(pdesc)
                if check_date_overlap_3m(impl_dt, pdt):
                    phys_3m = True
                # Also note major simultaneous/nearby buildouts explicitly named in prompt
                if slug in ("bx36_tremont_busway", "bx28_38_gun_hill", "bx12_pelham_pkwy", "bx3_university_ave") and pdesc not in phys_hits:
                    if abs((impl_dt - pdt).days) <= 730:
                        phys_hits.append(f"corridor_context:{pdesc}")

        tsp_hits = []
        tsp_3m = False
        for trts, tdt, tdesc in tsp_events:
            if route in trts or (route.rstrip("+") in trts and not route.endswith("+")):
                if check_date_overlap(impl_dt, tdt, pre_m=12, post_m=4):
                    tsp_hits.append(tdesc)
                if check_date_overlap_3m(impl_dt, tdt):
                    tsp_3m = True

        qj_hits = []
        for qrts, qdate_s, qdesc in QUEUE_JUMP_EVENTS:
            if route in qrts:
                qdt = pd.to_datetime(qdate_s)
                if check_date_overlap(impl_dt, qdt, pre_m=12, post_m=4):
                    qj_hits.append(qdesc)

        # Clean ACE-only requires no physical or TSP event inside the ±3m/YoY comparison window
        # (Note: corridor_context tags older/later events outside 12m pre / 4m post — don't falsely disqualify clean YoY!)
        phys_active = [h for h in phys_hits if not h.startswith("corridor_context:")]
        is_clean_yoy = (len(phys_active) == 0) and (len(tsp_hits) == 0) and (stats["coverage_status"] in ("full_3m_and_yoy", "partial_post_2m", "partial_post_1m"))
        is_clean_3m = (not phys_3m) and (not tsp_3m) and (stats["n_months_pre"] == 3 and stats["n_months_post"] >= 2)

        notes = phys_hits + tsp_hits + qj_hits
        if stats["yoy_spans_2025_dataset_seam"]:
            notes.append("YoY spans 2024-12(58t6-89vi) to 2025(kufs-yh3x) + Jan 2025 Congestion Pricing")
        if stats["post_window"] and ("2026-02" in stats["post_window"] or ("2025-12" in stats["post_window"] and "2026-02" in stats["post_window"])):
            notes.append("Post window includes Feb 2026 winter slowdown (Bronx -6.1% YoY in 2026-02)")
        if route == "BX12+" and prog == "ACE":
            notes.append("Fordham Rd offset lanes launched 2026-12-11 (after 2026-11 data cutoff)")

        # Post-only 2023-01..2023-03 context for 2022 ABLE routes
        vt_row = v_type.loc[route] if route in v_type.index else None

        rows.append({
            "route": route,
            "route_id_base": route.rstrip("+"),
            "program": prog,
            "implementation_date": impl_dt.strftime("%Y-%m-%d"),
            **stats,
            "ridership_2026_avg_weekday": round(rid[route], 1) if route in rid else np.nan,
            "ace_violations_total": int(v_tot.get(route, 0)),
            "ace_violations_issued": int(v_iss.get(route, 0)),
            "ace_viol_double_parked": int(vt_row.get("MOBILE DOUBLE PARKED", 0)) if vt_row is not None else 0,
            "ace_viol_bus_stop": int(vt_row.get("MOBILE BUS STOP", 0)) if vt_row is not None else 0,
            "ace_viol_bus_lane": int(vt_row.get("MOBILE BUS LANE", 0)) if vt_row is not None else 0,
            "confounded_physical": bool(len(phys_active) > 0),
            "confounded_tsp": bool(len(tsp_hits) > 0),
            "confounded_queue_jump": bool(len(qj_hits) > 0),
            "is_clean_ace_only_yoy": bool(is_clean_yoy),
            "is_clean_ace_only_3m": bool(is_clean_3m),
            "confounded_note": "; ".join(notes) if notes else "none",
        })

    df = pd.DataFrame(rows).sort_values(["implementation_date", "route"]).reset_index(drop=True)
    df.to_csv(OUT_TABLES / "tier_b_ace_evaluation.csv", index=False)
    return df


# ---------------------------------------------------------------------------
# Tier B2: TSP Evaluation
# ---------------------------------------------------------------------------

def build_tier_b_tsp(data: dict[str, Any]) -> pd.DataFrame:
    speeds = data["speeds"]
    bx_ace = [
        (r["route"].upper(), r["program"], pd.to_datetime(r["implementation_date"]))
        for r in data["ace_raw"] if r["route"].upper().startswith("BX")
    ]
    eval_start = pd.Timestamp("2023-04-01")
    eval_end = pd.Timestamp("2026-08-31")

    def collapse_routes(route_ids: list[str]) -> pd.DataFrame:
        sub = speeds[speeds["route_id"].isin(route_ids)]
        if len(route_ids) == 1:
            return sub
        return (
            sub.groupby(["year", "month", "ym", "dataset"], as_index=False)
            .agg(
                bus_miles=("bus_miles", "sum"),
                bus_hours=("bus_hours", "sum"),
                trip_segment_obs=("trip_segment_obs", "sum"),
                peak_bus_miles=("peak_bus_miles", "sum"),
                peak_bus_hours=("peak_bus_hours", "sum"),
                peak_trip_segment_obs=("peak_trip_segment_obs", "sum"),
            )
        )

    rows = []
    for idx, r in enumerate([x for x in data["tsp_raw"] if x.get("borough") == "Bronx"]):
        raw_route = r.get("bus_route", "")
        route_ids = parse_tsp_routes(raw_route)
        corridor = r.get("name_of_corridor", "")
        start_pt = r.get("start_point", "")
        end_pt = r.get("end_point", "")
        len_mi = float(r["length_miles"]) if r.get("length_miles") else np.nan
        impl_s = r.get("tsp_effective_implementation")
        impl_dt = pd.to_datetime(impl_s) if impl_s else pd.NaT
        adj_dates = parse_adj_dates(r.get("improved_adjustment_date"))
        adj_type = r.get("improved_adjustment_type") or ""

        route_df = collapse_routes(route_ids)
        ctrl_df = speeds[(speeds["route_id"] != "B41") & (~speeds["route_id"].isin(route_ids))]

        ytd_2026 = [pd.Period(f"2026-{m:02d}", freq="M") for m in range(1, 12)]
        b26 = agg_window(route_df, ytd_2026)

        # Collect candidate events for this corridor
        events: list[tuple[str, pd.Timestamp]] = []
        if pd.notna(impl_dt) and eval_start <= impl_dt <= pd.Timestamp("2026-10-31"):
            events.append(("implementation", impl_dt))
        for ad in adj_dates:
            # Skip duplicate if adjustment date equals implementation date (e.g., BX9 2026-05-22)
            if pd.notna(impl_dt) and ad == impl_dt:
                events[-1] = ("implementation_and_perf_adj", impl_dt)
                continue
            if pd.Timestamp("2023-01-01") <= ad <= pd.Timestamp("2026-10-31"):
                etype = "performance_adjustment" if "perf" in adj_type.lower() else "parameter_adjustment"
                events.append((etype, ad))

        if not events:
            # Pre-coverage or no-date corridor — keep in CSV with 2026 baseline
            tag = "no_date" if (pd.isna(impl_dt) and not adj_dates) else "pre_coverage"
            rows.append({
                "tsp_corridor_idx": idx,
                "bus_route_raw": raw_route,
                "matched_route_ids": ",".join(route_ids),
                "corridor_name": corridor,
                "start_point": start_pt,
                "end_point": end_pt,
                "length_miles": len_mi,
                "event_type": tag,
                "event_date": impl_dt.strftime("%Y-%m-%d") if pd.notna(impl_dt) else (adj_dates[-1].strftime("%Y-%m-%d") if adj_dates else ""),
                "tsp_effective_implementation": impl_dt.strftime("%Y-%m-%d") if pd.notna(impl_dt) else "",
                "improved_adjustment_date_raw": (r.get("improved_adjustment_date") or "").replace("\n", "; "),
                "improved_adjustment_type": adj_type,
                "in_core_window_2023_04_2026_08": False,
                "activation_month": "",
                "coverage_status": tag,
                "pre_window": "", "post_window": "",
                "n_months_pre": 0, "n_months_post": 0,
                "pre_3m_mph": np.nan, "post_3m_mph": np.nan, "pct_faster_3m": np.nan,
                "pre_3m_peak_mph": np.nan, "post_3m_peak_mph": np.nan, "pct_faster_3m_peak": np.nan,
                "n_trips_pre": np.nan, "n_trips_post": np.nan,
                "yoy_pre_window": "", "yoy_post_window": "", "n_months_yoy": 0,
                "pre_yoy_mph": np.nan, "post_yoy_mph": np.nan, "pct_faster_yoy": np.nan,
                "pre_yoy_peak_mph": np.nan, "post_yoy_peak_mph": np.nan, "pct_faster_yoy_peak": np.nan,
                "n_trips_yoy_pre": np.nan, "n_trips_yoy_post": np.nan,
                "bronx_pct_faster_3m": np.nan, "excess_pct_faster_3m": np.nan,
                "bronx_pct_faster_yoy": np.nan, "excess_pct_faster_yoy": np.nan,
                "yoy_spans_2025_dataset_seam": False,
                "baseline_2026_ytd_mph": round(b26["mph"], 4) if pd.notna(b26["mph"]) else np.nan,
                "baseline_2026_ytd_peak_mph": round(b26["pk_mph"], 4) if pd.notna(b26["pk_mph"]) else np.nan,
                "baseline_2026_ytd_trips": int(round(b26["trips"])) if pd.notna(b26["trips"]) else np.nan,
                "confounded_ace": False,
                "confounded_physical": False,
                "is_clean_tsp_only_yoy": False,
                "is_clean_tsp_only_3m": False,
                "confounded_note": "No effective date in source" if tag == "no_date" else "Implemented before 2023-04 window",
            })
            continue

        for etype, edt in events:
            in_core = eval_start <= edt <= eval_end
            stats = eval_event_windows(route_df, ctrl_df, edt)
            # Check ACE overlaps
            ace_hits = []
            ace_3m = False
            for ar, aprog, adt in bx_ace:
                if ar in route_ids:
                    if check_date_overlap(edt, adt, pre_m=12, post_m=4):
                        ace_hits.append(f"{aprog} {ar} ({adt.strftime('%Y-%m-%d')})")
                    if check_date_overlap_3m(edt, adt):
                        ace_3m = True
            # Check physical overlaps
            phys_hits = []
            phys_3m = False
            for slug, prts, pdate_s, pdesc in PHYSICAL_EVENTS:
                if any(rt in prts for rt in route_ids):
                    pdt = pd.to_datetime(pdate_s)
                    if check_date_overlap(edt, pdt, pre_m=12, post_m=4):
                        phys_hits.append(pdesc)
                    if check_date_overlap_3m(edt, pdt):
                        phys_3m = True
            # Check queue jumps
            qj_hits = []
            for qrts, qdate_s, qdesc in QUEUE_JUMP_EVENTS:
                if any(rt in qrts for rt in route_ids):
                    qdt = pd.to_datetime(qdate_s)
                    if check_date_overlap(edt, qdt, pre_m=12, post_m=4):
                        qj_hits.append(qdesc)

            notes = ace_hits + phys_hits + qj_hits
            if not in_core:
                notes.append("Outside core 2023-04..2026-08 window (partial pre/post)")
            if stats["yoy_spans_2025_dataset_seam"]:
                notes.append("YoY spans 2024-12(58t6-89vi) to 2025(kufs-yh3x) + Jan 2025 Congestion Pricing")
            if raw_route == "BX41-Local" and etype == "parameter_adjustment":
                notes.append("Source typo '1.1/14/2025' parsed as 2025-01-14")
            if raw_route == "BX12Local" and etype == "parameter_adjustment":
                notes.append("Adj 2023-06-01 precedes impl 2023-06-05 by 4 days")

            is_clean_yoy = in_core and (len(ace_hits) == 0) and (len(phys_hits) == 0) and (stats["coverage_status"] == "full_3m_and_yoy")
            is_clean_3m = in_core and (not ace_3m) and (not phys_3m) and (stats["n_months_pre"] == 3 and stats["n_months_post"] == 3)

            rows.append({
                "tsp_corridor_idx": idx,
                "bus_route_raw": raw_route,
                "matched_route_ids": ",".join(route_ids),
                "corridor_name": corridor,
                "start_point": start_pt,
                "end_point": end_pt,
                "length_miles": len_mi,
                "event_type": etype,
                "event_date": edt.strftime("%Y-%m-%d"),
                "tsp_effective_implementation": impl_dt.strftime("%Y-%m-%d") if pd.notna(impl_dt) else "",
                "improved_adjustment_date_raw": (r.get("improved_adjustment_date") or "").replace("\n", "; "),
                "improved_adjustment_type": adj_type,
                "in_core_window_2023_04_2026_08": bool(in_core),
                **stats,
                "confounded_ace": bool(len(ace_hits) > 0),
                "confounded_physical": bool(len(phys_hits) > 0),
                "is_clean_tsp_only_yoy": bool(is_clean_yoy),
                "is_clean_tsp_only_3m": bool(is_clean_3m),
                "confounded_note": "; ".join(notes) if notes else "none",
            })

    df = pd.DataFrame(rows).sort_values(["in_core_window_2023_04_2026_08", "event_date", "tsp_corridor_idx"], ascending=[False, True, True]).reset_index(drop=True)
    df.to_csv(OUT_TABLES / "tier_b_tsp_evaluation.csv", index=False)
    return df


# ---------------------------------------------------------------------------
# Tier C: 4 Upcoming / Under-Construction Bronx Priority Corridors
# ---------------------------------------------------------------------------

def build_tier_c(data: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    seg = data["seg_c"].copy()
    seg_m = data["seg_c_m"].copy()
    rid = data["rid"].set_index("route_id")["avg_weekday_ridership"].to_dict()

    def is_gc_bx1(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        # Exclude the W 231 St / Riverdale western spur beyond Mosholu Pkwy
        return not ("231 ST" in a or "231 ST" in b)

    def is_gc_bx2(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        return not ("231 ST" in a or "231 ST" in b)

    def is_161_core(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        return ("E 161 ST/RIVER AV" in a and "E 161 ST/MELROSE AV" in b) or ("E 161 ST/MELROSE AV" in a and "E 161 ST/RIVER AV" in b)

    def is_161_extended(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        # Yankee Stadium / 155 St Bridge to Prospect Ave (includes Melrose-River gap + immediate approaches)
        keys = ("W 155 ST/AMSTERDAM AV", "E 161 ST/RIVER AV", "E 161 ST/MELROSE AV", "E 163 ST/PROSPECT AV")
        return any(k in a for k in keys) and any(k in b for k in keys)

    def is_bx6sbs_trunk(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        return ("RIVERSIDE DR" in a and "FOOD CENTER" not in b) or ("RIVERSIDE DR" in b and "FOOD CENTER" not in a)

    def is_bailey_sedgwick(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        return "SEDGWICK AV" in a or "SEDGWICK AV" in b

    def is_jerome_el_target(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        if r["route_id"] == "BX10":
            return "JEROME AV/E 205 ST" in a or "JEROME AV/E 205 ST" in b
        if r["route_id"] == "BX32":
            # V A Hospital <-> Burnside covers Jerome Ave W 192nd St under the El
            return "V A HOSPITAL" in a or "V A HOSPITAL" in b
        return False

    def is_jerome_el_extended(r: pd.Series) -> bool:
        a, b = r["timepoint_stop_name"], r["next_timepoint_stop_name"]
        if r["route_id"] == "BX10":
            return "JEROME AV/E 205 ST" in a or "JEROME AV/E 205 ST" in b
        if r["route_id"] == "BX32":
            return "JEROME AV" in a or "JEROME AV" in b
        return False

    specs: list[dict[str, Any]] = [
        {
            "corridor_id": "grand_concourse",
            "corridor_name": "Grand Concourse (E 138th St – Mosholu Pkwy)",
            "slice_label": "ALL_BX1_BX2",
            "routes": ["BX1", "BX2"],
            "direction_filter": None,
            "filter_fn": lambda r: (r["route_id"] == "BX1" and is_gc_bx1(r)) or (r["route_id"] == "BX2" and is_gc_bx2(r)),
            "status_note": "Proposed bus priority; BX2 NB/SB north of Fordham Rd extends to Sedgwick/Ft Independence (partially overlaps Grand Concourse).",
        },
        {
            "corridor_id": "grand_concourse",
            "corridor_name": "Grand Concourse (E 138th St – Mosholu Pkwy)",
            "slice_label": "BX1_only_NB_SB",
            "routes": ["BX1"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX1" and is_gc_bx1(r),
            "status_note": "Cleanest Grand Concourse alignment (E 138 St / Lincoln Ave <-> Mosholu Pkwy).",
        },
        {
            "corridor_id": "grand_concourse",
            "corridor_name": "Grand Concourse (E 138th St – Mosholu Pkwy)",
            "slice_label": "BX2_only_NB_SB",
            "routes": ["BX2"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX2" and is_gc_bx2(r),
            "status_note": "BX2 Local trunk; north of Fordham Rd continues to Sedgwick/Ft Independence.",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6_core_161st_BOTH",
            "routes": ["BX6"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX6" and is_161_core(r),
            "status_note": "Groundbreaking March 24, 2026. Core River Ave <-> Melrose Ave E 161st St segment (both directions).",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6_core_161st_EB",
            "routes": ["BX6"],
            "direction_filter": "E",
            "filter_fn": lambda r: r["route_id"] == "BX6" and r["direction"] == "E" and is_161_core(r),
            "status_note": "Eastbound E 161st St (River Ave -> Melrose Ave): HAS existing center-running busway/median.",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6_core_161st_WB",
            "routes": ["BX6"],
            "direction_filter": "W",
            "filter_fn": lambda r: r["route_id"] == "BX6" and r["direction"] == "W" and is_161_core(r),
            "status_note": "Westbound E 161st St (Melrose Ave -> River Ave): EXPOSES westbound underpass bus-lane gap (4.49 vs 6.83 mph EB!).",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6_extended_155_to_Prospect_EB",
            "routes": ["BX6"],
            "direction_filter": "E",
            "filter_fn": lambda r: r["route_id"] == "BX6" and r["direction"] == "E" and is_161_extended(r),
            "status_note": "Extended Eastbound approach (W 155 St/Amsterdam -> E 163 St/Prospect).",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6_extended_155_to_Prospect_WB",
            "routes": ["BX6"],
            "direction_filter": "W",
            "filter_fn": lambda r: r["route_id"] == "BX6" and r["direction"] == "W" and is_161_extended(r),
            "status_note": "Extended Westbound approach (E 163 St/Prospect -> W 155 St/Amsterdam).",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6+_SBS_trunk_EB",
            "routes": ["BX6+"],
            "direction_filter": "E",
            "filter_fn": lambda r: r["route_id"] == "BX6+" and r["direction"] == "E" and is_bx6sbs_trunk(r),
            "status_note": "BX6+ SBS coarser timepoint pair (Riverside Dr -> Hunts Pt Ave/Bruckner Blvd, 3.72 mi).",
        },
        {
            "corridor_id": "e161st_capital_rebuild",
            "corridor_name": "East 161st St Capital Rebuild (2026–2028)",
            "slice_label": "BX6+_SBS_trunk_WB",
            "routes": ["BX6+"],
            "direction_filter": "W",
            "filter_fn": lambda r: r["route_id"] == "BX6+" and r["direction"] == "W" and is_bx6sbs_trunk(r),
            "status_note": "BX6+ SBS coarser timepoint pair (Hunts Pt/Simpson -> Riverside Dr, ~3.6 mi); slower WB despite coarse aggregation.",
        },
        {
            "corridor_id": "bailey_sedgwick",
            "corridor_name": "Bailey & Sedgwick Aves (W 225th St – Hall of Fame Terr)",
            "slice_label": "BX12_sedgwick_approach_ALL",
            "routes": ["BX12"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX12" and is_bailey_sedgwick(r),
            "status_note": "Data caveat: MTA segment speeds only publish BX12 timepoints at Sedgwick Ave/Webb Ave (near W Fordham Rd); does not isolate Bailey Ave or Hall of Fame Terr separately.",
        },
        {
            "corridor_id": "bailey_sedgwick",
            "corridor_name": "Bailey & Sedgwick Aves (W 225th St – Hall of Fame Terr)",
            "slice_label": "BX12_sedgwick_to_university_EB",
            "routes": ["BX12"],
            "direction_filter": "E",
            "filter_fn": lambda r: r["route_id"] == "BX12" and r["direction"] == "E" and is_bailey_sedgwick(r),
            "status_note": "Eastbound Sedgwick/Webb -> W Fordham/University (plus rare Bway/Isham -> Fordham/Sedgwick trips).",
        },
        {
            "corridor_id": "bailey_sedgwick",
            "corridor_name": "Bailey & Sedgwick Aves (W 225th St – Hall of Fame Terr)",
            "slice_label": "BX12_university_to_sedgwick_WB",
            "routes": ["BX12"],
            "direction_filter": "W",
            "filter_fn": lambda r: r["route_id"] == "BX12" and r["direction"] == "W" and is_bailey_sedgwick(r),
            "status_note": "Westbound W Fordham/University -> Sedgwick/Webb (plus rare Fordham/Sedgwick -> Bway/Isham trips).",
        },
        {
            "corridor_id": "jerome_ave_under_el",
            "corridor_name": "Jerome Ave Bus Stops Under El (W 192nd St & E 205th St)",
            "slice_label": "ALL_BX10_BX32_target_stops",
            "routes": ["BX10", "BX32"],
            "direction_filter": None,
            "filter_fn": is_jerome_el_target,
            "status_note": "Target boarding-island stops: BX10 segments touching Jerome Ave/E 205 St + BX32 segments touching VA Hospital (W 192 St area under El).",
        },
        {
            "corridor_id": "jerome_ave_under_el",
            "corridor_name": "Jerome Ave Bus Stops Under El (W 192nd St & E 205th St)",
            "slice_label": "BX10_E205_St",
            "routes": ["BX10"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX10" and is_jerome_el_target(r),
            "status_note": "BX10 segments entering/exiting Jerome Ave/E 205 St (includes Local + School trips).",
        },
        {
            "corridor_id": "jerome_ave_under_el",
            "corridor_name": "Jerome Ave Bus Stops Under El (W 192nd St & E 205th St)",
            "slice_label": "BX32_W192_VA_Hospital",
            "routes": ["BX32"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX32" and is_jerome_el_target(r),
            "status_note": "BX32 Jerome Ave (Burnside Ave <-> VA Hospital, spanning W 192 St under the 4-train El).",
        },
        {
            "corridor_id": "jerome_ave_under_el",
            "corridor_name": "Jerome Ave Bus Stops Under El (W 192nd St & E 205th St)",
            "slice_label": "BX32_Jerome_Ave_extended_E176_to_VA",
            "routes": ["BX32"],
            "direction_filter": None,
            "filter_fn": lambda r: r["route_id"] == "BX32" and is_jerome_el_extended(r),
            "status_note": "Adjacent Jerome Ave under-El segments (includes E 176 St <-> Burnside Ave, ~4.7-4.8 mph bottleneck).",
        },
    ]

    summary_rows = []
    detail_frames = []

    for sp in specs:
        mask = seg.apply(sp["filter_fn"], axis=1)
        sub = seg[mask].copy()
        if sub.empty:
            continue

        # Attach to detail CSV for the primary/full slices to keep clean
        if sp["slice_label"] in (
            "ALL_BX1_BX2",
            "BX6_extended_155_to_Prospect_EB", "BX6_extended_155_to_Prospect_WB",
            "BX6+_SBS_trunk_EB", "BX6+_SBS_trunk_WB",
            "BX12_sedgwick_approach_ALL",
            "BX10_E205_St", "BX32_Jerome_Ave_extended_E176_to_VA",
        ):
            sub_det = sub.copy()
            sub_det.insert(0, "corridor_id", sp["corridor_id"])
            sub_det.insert(1, "slice_label", sp["slice_label"])
            detail_frames.append(sub_det)

        bm = float(sub["bus_miles"].sum())
        bh = float(sub["bus_hours"].sum())
        mph = bm / bh if bh > 0 else np.nan
        trips = int(round(sub["trip_count"].sum()))
        pk_bm = float(sub["peak_bus_miles"].sum())
        pk_bh = float(sub["peak_bus_hours"].sum())
        pk_mph = pk_bm / pk_bh if pk_bh > 0 else np.nan
        pk_trips = int(round(sub["peak_trip_count"].sum()))

        # Slowest segment among substantial segments (>= 100 trips so rare 13-trip noise doesn't dominate)
        sub_sig = sub[sub["trip_count"] >= 100]
        if sub_sig.empty:
            sub_sig = sub
        slow_row = sub_sig.sort_values("harmonic_mph", ascending=True).iloc[0]
        slow_seg_name = f"{slow_row['route_id']} {slow_row['route_type']} ({slow_row['direction']}): {slow_row['timepoint_stop_name']} -> {slow_row['next_timepoint_stop_name']}"

        # Monthly trend over the EXACT matched (route_id, route_type, direction, timepoint_stop_id, next_timepoint_stop_id) pairs
        pair_keys = sub[["route_id", "route_type", "direction", "timepoint_stop_id", "next_timepoint_stop_id"]].drop_duplicates()
        sub_m = seg_m.merge(pair_keys, on=["route_id", "route_type", "direction", "timepoint_stop_id", "next_timepoint_stop_id"], how="inner")
        m_agg = (
            sub_m.groupby("month", as_index=False)
            .agg(bus_miles=("bus_miles", "sum"), bus_hours=("bus_hours", "sum"), trip_count=("trip_count", "sum"))
            .sort_values("month")
        )
        m_agg["mph"] = m_agg["bus_miles"] / m_agg["bus_hours"]
        if len(m_agg) >= 2:
            slope = float(np.polyfit(m_agg["month"].astype(float), m_agg["mph"].astype(float), 1)[0])
            jan_mph = float(m_agg[m_agg["month"] == m_agg["month"].min()]["mph"].iloc[0])
            nov_mph = float(m_agg[m_agg["month"] == m_agg["month"].max()]["mph"].iloc[0])
            q1_mph = float(m_agg[m_agg["month"].isin([1, 2, 3])]["bus_miles"].sum() / m_agg[m_agg["month"].isin([1, 2, 3])]["bus_hours"].sum()) if m_agg["month"].isin([1, 2, 3]).any() else np.nan
            fall_mph = float(m_agg[m_agg["month"].isin([9, 10, 11])]["bus_miles"].sum() / m_agg[m_agg["month"].isin([9, 10, 11])]["bus_hours"].sum()) if m_agg["month"].isin([9, 10, 11]).any() else np.nan
            monthly_str = "; ".join(f"2026-{int(mr['month']):02d}:{mr['mph']:.2f}" for _, mr in m_agg.iterrows())
        else:
            slope = jan_mph = nov_mph = q1_mph = fall_mph = np.nan
            monthly_str = ""

        # Combined route weekday ridership in 2026
        rt_rid = sum(rid.get(rt, 0.0) for rt in sp["routes"])

        summary_rows.append({
            "corridor_id": sp["corridor_id"],
            "corridor_name": sp["corridor_name"],
            "slice_label": sp["slice_label"],
            "routes": ",".join(sp["routes"]),
            "direction": sp["direction_filter"] or "ALL",
            "n_segment_pairs": int(len(sub)),
            "corridor_mph_2026_ytd": round(mph, 3) if pd.notna(mph) else np.nan,
            "corridor_peak_mph_2026_ytd": round(pk_mph, 3) if pd.notna(pk_mph) else np.nan,
            "trip_segment_obs_2026_ytd": trips,
            "peak_trip_segment_obs_2026_ytd": pk_trips,
            "bus_miles_2026_ytd": round(bm, 1),
            "slowest_segment_name": slow_seg_name,
            "slowest_segment_mph": round(float(slow_row["harmonic_mph"]), 3),
            "slowest_segment_peak_mph": round(float(slow_row["peak_harmonic_mph"]), 3) if pd.notna(slow_row["peak_harmonic_mph"]) else np.nan,
            "slowest_segment_dist_mi": round(float(slow_row["avg_road_distance_mi"]), 3),
            "slowest_segment_trips": int(round(slow_row["trip_count"])),
            "jan_2026_mph": round(jan_mph, 3) if pd.notna(jan_mph) else np.nan,
            "nov_2026_mph": round(nov_mph, 3) if pd.notna(nov_mph) else np.nan,
            "q1_2026_mph": round(q1_mph, 3) if pd.notna(q1_mph) else np.nan,
            "sep_nov_2026_mph": round(fall_mph, 3) if pd.notna(fall_mph) else np.nan,
            "trend_slope_mph_per_month": round(slope, 4) if pd.notna(slope) else np.nan,
            "route_2026_avg_weekday_ridership_sum": round(rt_rid, 0),
            "monthly_mph_series": monthly_str,
            "status_note": sp["status_note"],
        })

    df_sum = pd.DataFrame(summary_rows)
    df_sum.to_csv(OUT_TABLES / "tier_c_upcoming_baselines.csv", index=False)

    df_det = pd.concat(detail_frames, ignore_index=True).drop_duplicates()
    df_det.to_csv(OUT_TABLES / "tier_c_segment_details_2026.csv", index=False)
    return df_sum, df_det


# ---------------------------------------------------------------------------
# Tier A Route-Level Context (from monthly series, NOT corridor-level GPS)
# ---------------------------------------------------------------------------

def build_tier_a_route_context(data: dict[str, Any]) -> list[dict[str, Any]]:
    speeds = data["speeds"]
    rows = []
    checks = [
        ("b41_flatbush", ["B41"], "2026-11-01", "Center-Running / Median", "Brooklyn benchmark; Nov 2026 full launch (post=2026-11 only, 1 month)"),
        ("bx36_tremont_busway", ["BX36"], "2026-09-19", "Busway (6am-8pm)", "Route-wide signal (post=2026-10..2026-11, 2 full months)"),
        ("bx6_hunts_point", ["BX6", "BX6+"], "2025-11-12", "Curbside Bus Lanes (short)", "Route-wide; includes Feb 2026 winter slowdown"),
        ("washington_bridge", ["BX3", "BX11", "BX35", "BX36"], "2024-09-16", "Curbside Bus Lanes (Bridge)", "Route-wide across 4 bridge routes; overlaps ACE on BX35/BX36"),
        ("bx12_pelham_pkwy", ["BX12", "BX12+"], "2023-12-27", "Curbside Bus Lanes", "Route-wide; YoY post=2024-01..03 vs 2023-01..03"),
        ("bx3_university_ave", ["BX3"], "2023-12-01", "Offset Bus Lanes (Phase 3)", "Route-wide; YoY post=2024-01..03 vs 2023-01..03"),
        ("bx28_38_gun_hill", ["BX28", "BX38"], "2023-10-31", "Center-Running / Median (mixed)", "Route-wide; YoY covers 1 matched month only (2023-01 vs 2024-01); ±3m is 2023-07..09 vs 2023-11..2024-01"),
    ]
    for slug, rts, ldate, tclass, note in checks:
        sub = speeds[speeds["route_id"].isin(rts)]
        if len(rts) > 1:
            sub = sub.groupby(["year", "month", "ym", "dataset"], as_index=False).agg(
                bus_miles=("bus_miles", "sum"), bus_hours=("bus_hours", "sum"),
                trip_segment_obs=("trip_segment_obs", "sum"),
                peak_bus_miles=("peak_bus_miles", "sum"), peak_bus_hours=("peak_bus_hours", "sum"),
                peak_trip_segment_obs=("peak_trip_segment_obs", "sum"),
            )
        ctrl = speeds[(speeds["route_id"] != "B41") & (~speeds["route_id"].isin(rts))]
        ldt = pd.to_datetime(ldate)
        # For b41_flatbush, launch is 2026-11-01 so include 2026-11 as post month!
        if slug == "b41_flatbush":
            post_p = [pd.Period("2026-11", freq="M")]
            pre_p = [pd.Period("2026-10", freq="M")]
            yoy_pre_p = [pd.Period("2025-11", freq="M")]
            a_pre, a_post = agg_window(sub, pre_p), agg_window(sub, post_p)
            a_yp, a_yq = agg_window(sub, yoy_pre_p), agg_window(sub, post_p)
            bx_yp, bx_yq = agg_window(ctrl, yoy_pre_p), agg_window(ctrl, post_p)
            pf_y = pct_faster(a_yq["mph"], a_yp["mph"])
            bx_y = pct_faster(bx_yq["mph"], bx_yp["mph"])
            rows.append({
                "slug": slug, "routes": rts, "launch_date": ldate, "treatment_class": tclass,
                "post_window": "2026-11", "yoy_pre_window": "2025-11", "n_months_yoy": 1,
                "pct_faster_3m": round(pct_faster(a_post["mph"], a_pre["mph"]), 2),
                "pct_faster_yoy": round(pf_y, 2),
                "bronx_pct_faster_yoy": round(bx_y, 2),
                "excess_pct_faster_yoy": round(pf_y - bx_y, 2),
                "pre_yoy_mph": round(a_yp["mph"], 3), "post_yoy_mph": round(a_yq["mph"], 3),
                "note": note,
            })
        else:
            st = eval_event_windows(sub, ctrl, ldt)
            rows.append({
                "slug": slug, "routes": rts, "launch_date": ldate, "treatment_class": tclass,
                "post_window": st["post_window"], "yoy_pre_window": st["yoy_pre_window"], "n_months_yoy": st["n_months_yoy"],
                "pct_faster_3m": st["pct_faster_3m"],
                "pct_faster_yoy": st["pct_faster_yoy"],
                "bronx_pct_faster_yoy": st["bronx_pct_faster_yoy"],
                "excess_pct_faster_yoy": st["excess_pct_faster_yoy"],
                "pre_yoy_mph": st["pre_yoy_mph"], "post_yoy_mph": st["post_yoy_mph"],
                "note": note,
            })
    return rows


# ---------------------------------------------------------------------------
# Summary JSON
# ---------------------------------------------------------------------------

def build_summary_json(
    data: dict[str, Any],
    df_ace: pd.DataFrame,
    df_tsp: pd.DataFrame,
    df_c: pd.DataFrame,
    tier_a_ctx: list[dict[str, Any]],
) -> dict[str, Any]:
    speeds = data["speeds"]
    bx_m = speeds[speeds["route_id"] != "B41"].groupby("ym", as_index=False).agg(bm=("bus_miles", "sum"), bh=("bus_hours", "sum"))
    bx_m["mph"] = bx_m["bm"] / bx_m["bh"]

    ace_all_post = df_ace[(df_ace["program"] == "ACE") & (df_ace["n_months_pre"] == 3) & (df_ace["n_months_post"] >= 2)]
    ace_clean_yoy = df_ace[(df_ace["program"] == "ACE") & (df_ace["is_clean_ace_only_yoy"])]
    ace_conf_yoy = df_ace[(df_ace["program"] == "ACE") & (~df_ace["is_clean_ace_only_yoy"]) & (df_ace["n_months_yoy"] >= 2)]
    able_3m = df_ace[(df_ace["program"] == "ABLE") & (df_ace["n_months_pre"] == 3) & (df_ace["n_months_post"] == 3)]

    tsp_core = df_tsp[df_tsp["in_core_window_2023_04_2026_08"]]
    tsp_impl = tsp_core[tsp_core["event_type"].str.startswith("implementation")]
    tsp_adj = tsp_core[~tsp_core["event_type"].str.startswith("implementation")]
    tsp_clean_impl = tsp_impl[tsp_impl["is_clean_tsp_only_yoy"]]
    tsp_clean_all = tsp_core[tsp_core["is_clean_tsp_only_yoy"]]
    tsp_conf_impl = tsp_impl[~tsp_impl["is_clean_tsp_only_yoy"]]

    # Tier C key comparison for E 161st St EB vs WB
    e161_eb = df_c[df_c["slice_label"] == "BX6_core_161st_EB"].iloc[0]
    e161_wb = df_c[df_c["slice_label"] == "BX6_core_161st_WB"].iloc[0]
    eb_wb_gap_pct = round((e161_wb["corridor_mph_2026_ytd"] / e161_eb["corridor_mph_2026_ytd"] - 1.0) * 100.0, 1)

    phys_yoy = pd.Series([r["pct_faster_yoy"] for r in tier_a_ctx if r["pct_faster_yoy"] is not None and not pd.isna(r["pct_faster_yoy"])])
    phys_exc = pd.Series([r["excess_pct_faster_yoy"] for r in tier_a_ctx if r["excess_pct_faster_yoy"] is not None and not pd.isna(r["excess_pct_faster_yoy"])])

    summary = {
        "metadata": {
            "speed_datasets": ["58t6-89vi (2023-01..2024-12)", "kufs-yh3x (2025-01..2026-11)"],
            "ridership_dataset": "gxb3-akrn (2026-01-01..2026-11-30 weekdays)",
            "ace_registry": "ki2b-sg5y (24 Bronx rows, 19 unique routes)",
            "tsp_registry": "iufa-jszv (29 Bronx rows)",
            "ace_violations_dataset": "kh8p-hcbm (2022-11..2026-12)",
            "filter": "weekday (Mon-Fri), daytime 06:00-19:59 (peak: 07-09, 16-19); harmonic speed = sum(dist*trips)/sum(tt*trips/60)",
            "coverage_start": "2023-01",
            "coverage_end": "2026-11",
            "n_bronx_routes_plus_b41": int(speeds["route_id"].nunique()),
            "macro_confounders": {
                "jan_2025_congestion_pricing_bronx_yoy_pct": round(pct_faster(
                    float(bx_m[bx_m["ym"] == "2025-01"]["mph"].iloc[0]),
                    float(bx_m[bx_m["ym"] == "2024-01"]["mph"].iloc[0]),
                ), 2),
                "feb_2026_winter_storm_bronx_yoy_pct": round(pct_faster(
                    float(bx_m[bx_m["ym"] == "2026-02"]["mph"].iloc[0]),
                    float(bx_m[bx_m["ym"] == "2025-02"]["mph"].iloc[0]),
                ), 2),
                "summer_vs_fall_2025_pct": round(pct_faster(
                    float(bx_m[bx_m["ym"].isin(["2025-07", "2025-08"])]["bm"].sum() / bx_m[bx_m["ym"].isin(["2025-07", "2025-08"])]["bh"].sum()),
                    float(bx_m[bx_m["ym"].isin(["2025-09", "2025-10", "2025-11"])]["bm"].sum() / bx_m[bx_m["ym"].isin(["2025-09", "2025-10", "2025-11"])]["bh"].sum()),
                ), 2),
            },
        },
        "tier_b1_ace_able": {
            "total_bronx_rows": int(len(df_ace)),
            "unique_bronx_routes": int(df_ace["route"].nunique()),
            "able_3m": summarize_series(able_3m["pct_faster_3m"]),
            "able_routes_3m": able_3m[["route", "implementation_date", "pct_faster_3m", "excess_pct_faster_3m"]].to_dict(orient="records"),
            "ace_all_evaluated_3m": summarize_series(ace_all_post["pct_faster_3m"]),
            "ace_all_evaluated_yoy": summarize_series(ace_all_post["pct_faster_yoy"]),
            "ace_all_evaluated_excess_yoy": summarize_series(ace_all_post["excess_pct_faster_yoy"]),
            "ace_clean_only_yoy": summarize_series(ace_clean_yoy["pct_faster_yoy"]),
            "ace_clean_only_excess_yoy": summarize_series(ace_clean_yoy["excess_pct_faster_yoy"]),
            "ace_clean_only_peak_yoy": summarize_series(ace_clean_yoy["pct_faster_yoy_peak"]),
            "ace_clean_only_routes": ace_clean_yoy[["route", "implementation_date", "pct_faster_yoy", "excess_pct_faster_yoy", "pct_faster_3m"]].to_dict(orient="records"),
            "ace_confounded_yoy": summarize_series(ace_conf_yoy["pct_faster_yoy"]),
            "ace_confounded_excess_yoy": summarize_series(ace_conf_yoy["excess_pct_faster_yoy"]),
            "ace_confounded_routes": ace_conf_yoy[["route", "implementation_date", "pct_faster_yoy", "excess_pct_faster_yoy", "confounded_note"]].to_dict(orient="records"),
            "total_bronx_ace_violation_sightings_2022_2026": int(data["viol"]["n_violations"].sum()),
            "total_bronx_ace_violations_issued_2022_2026": int(data["viol"][data["viol"]["violation_status"] == "VIOLATION ISSUED"]["n_violations"].sum()),
        },
        "tier_b2_tsp": {
            "total_bronx_corridors_in_registry": int(len([x for x in data["tsp_raw"] if x.get("borough") == "Bronx"])),
            "total_evaluation_rows": int(len(df_tsp)),
            "in_core_window_events": int(len(tsp_core)),
            "tsp_new_impl_all_3m": summarize_series(tsp_impl["pct_faster_3m"]),
            "tsp_new_impl_all_yoy": summarize_series(tsp_impl["pct_faster_yoy"]),
            "tsp_new_impl_all_excess_yoy": summarize_series(tsp_impl["excess_pct_faster_yoy"]),
            "tsp_clean_impl_only_yoy": summarize_series(tsp_clean_impl["pct_faster_yoy"]),
            "tsp_clean_impl_only_excess_yoy": summarize_series(tsp_clean_impl["excess_pct_faster_yoy"]),
            "tsp_clean_impl_routes": tsp_clean_impl[["bus_route_raw", "event_date", "pct_faster_yoy", "excess_pct_faster_yoy", "pct_faster_3m"]].to_dict(orient="records"),
            "tsp_confounded_impl_yoy": summarize_series(tsp_conf_impl["pct_faster_yoy"]),
            "tsp_confounded_impl_excess_yoy": summarize_series(tsp_conf_impl["excess_pct_faster_yoy"]),
            "tsp_adjustments_yoy": summarize_series(tsp_adj["pct_faster_yoy"]),
            "tsp_adjustments_excess_yoy": summarize_series(tsp_adj["excess_pct_faster_yoy"]),
            "tsp_clean_all_events_yoy": summarize_series(tsp_clean_all["pct_faster_yoy"]),
            "tsp_clean_all_events_excess_yoy": summarize_series(tsp_clean_all["excess_pct_faster_yoy"]),
        },
        "physical_space_route_wide_context": {
            "caveat": "WHOLE-ROUTE segment speeds dilute a short physical upgrade across the entire bus route length; use Wave 2 GPS corridor Marey results for exact upgraded-segment impacts (e.g. Vital City B41 Flatbush corridor = +38% faster).",
            "route_wide_yoy": summarize_series(phys_yoy),
            "route_wide_excess_yoy": summarize_series(phys_exc),
            "corridors": tier_a_ctx,
            "external_benchmark": {"slug": "b41_flatbush_vital_city_corridor", "corridor_pct_faster": 38.0, "trips_over_10min_before_pct": 25.0, "trips_over_10min_after_pct": 2.0},
        },
        "tier_c_upcoming_highlights": {
            "grand_concourse_all_mph": float(df_c[df_c["slice_label"] == "ALL_BX1_BX2"]["corridor_mph_2026_ytd"].iloc[0]),
            "grand_concourse_slowest": df_c[df_c["slice_label"] == "ALL_BX1_BX2"]["slowest_segment_name"].iloc[0],
            "grand_concourse_slowest_mph": float(df_c[df_c["slice_label"] == "ALL_BX1_BX2"]["slowest_segment_mph"].iloc[0]),
            "e161st_core_eb_mph": float(e161_eb["corridor_mph_2026_ytd"]),
            "e161st_core_wb_mph": float(e161_wb["corridor_mph_2026_ytd"]),
            "e161st_wb_vs_eb_speed_pct": eb_wb_gap_pct,
            "e161st_sbs_eb_mph": float(df_c[df_c["slice_label"] == "BX6+_SBS_trunk_EB"]["corridor_mph_2026_ytd"].iloc[0]),
            "e161st_sbs_wb_mph": float(df_c[df_c["slice_label"] == "BX6+_SBS_trunk_WB"]["corridor_mph_2026_ytd"].iloc[0]),
            "bailey_sedgwick_bx12_mph": float(df_c[df_c["slice_label"] == "BX12_sedgwick_approach_ALL"]["corridor_mph_2026_ytd"].iloc[0]),
            "jerome_el_target_mph": float(df_c[df_c["slice_label"] == "ALL_BX10_BX32_target_stops"]["corridor_mph_2026_ytd"].iloc[0]),
            "jerome_el_bx32_extended_slowest_mph": float(df_c[df_c["slice_label"] == "BX32_Jerome_Ave_extended_E176_to_VA"]["slowest_segment_mph"].iloc[0]),
        },
    }

    with open(OUT_TABLES / "tier_b_c_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    return summary


def main() -> None:
    data = load_data()
    df_ace = build_tier_b_ace(data)
    df_tsp = build_tier_b_tsp(data)
    df_c, df_c_det = build_tier_c(data)
    tier_a_ctx = build_tier_a_route_context(data)
    summary = build_summary_json(data, df_ace, df_tsp, df_c, tier_a_ctx)

    print("=== TIER B1: ACE/ABLE (24 rows) ===")
    cols_ace = ["route", "program", "implementation_date", "coverage_status", "pct_faster_3m", "pct_faster_yoy", "excess_pct_faster_yoy", "pct_faster_yoy_peak", "is_clean_ace_only_yoy"]
    print(df_ace[cols_ace].to_string(index=False))

    print("\n=== TIER B2: TSP (in core window 2023-04..2026-08) ===")
    cols_tsp = ["bus_route_raw", "event_type", "event_date", "coverage_status", "pct_faster_3m", "pct_faster_yoy", "excess_pct_faster_yoy", "is_clean_tsp_only_yoy"]
    print(df_tsp[df_tsp["in_core_window_2023_04_2026_08"]][cols_tsp].to_string(index=False))

    print("\n=== TIER C: UPCOMING BASELINES (2026 YTD) ===")
    cols_c = ["corridor_id", "slice_label", "direction", "corridor_mph_2026_ytd", "corridor_peak_mph_2026_ytd", "slowest_segment_mph", "trip_segment_obs_2026_ytd", "trend_slope_mph_per_month"]
    print(df_c[cols_c].to_string(index=False))

    print("\n=== SUMMARY JSON HIGHLIGHTS ===")
    print(json.dumps({
        "ace_clean_only_yoy": summary["tier_b1_ace_able"]["ace_clean_only_yoy"],
        "ace_clean_only_excess_yoy": summary["tier_b1_ace_able"]["ace_clean_only_excess_yoy"],
        "ace_all_evaluated_yoy": summary["tier_b1_ace_able"]["ace_all_evaluated_yoy"],
        "ace_all_evaluated_excess_yoy": summary["tier_b1_ace_able"]["ace_all_evaluated_excess_yoy"],
        "tsp_clean_impl_only_yoy": summary["tier_b2_tsp"]["tsp_clean_impl_only_yoy"],
        "tsp_clean_impl_only_excess_yoy": summary["tier_b2_tsp"]["tsp_clean_impl_only_excess_yoy"],
        "tsp_new_impl_all_yoy": summary["tier_b2_tsp"]["tsp_new_impl_all_yoy"],
        "tsp_adjustments_yoy": summary["tier_b2_tsp"]["tsp_adjustments_yoy"],
        "tier_a_route_wide": summary["physical_space_route_wide_context"]["corridors"],
        "tier_c_highlights": summary["tier_c_upcoming_highlights"],
    }, indent=2))


if __name__ == "__main__":
    main()
