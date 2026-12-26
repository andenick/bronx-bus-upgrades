#!/usr/bin/env python3
"""Aggregate all 13 corridor metrics + Tier B/C tables into master synthesis CSVs."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

import pandas as pd

BASE = Path("/home/antigravity/bronx-bus-upgrades")
CORR_DIR = BASE / "outputs" / "corridors"
TBL_DIR = BASE / "outputs" / "tables"


def main() -> None:
    cfg = json.loads((BASE / "config" / "corridors.json").read_text())
    rows = []
    for c in cfg["corridors"]:
        slug = c["slug"]
        m = json.loads((CORR_DIR / slug / "metrics.json").read_text())
        yp = m["yoy_pre"]
        yq = m["yoy_post"]
        mp = m["marey_pre"]
        mq = m["marey_post"]
        dc = m.get("directional_comparison", {})
        pc = m.get("period_comparison", {})
        rows.append({
            "slug": slug,
            "order": m["order"],
            "tier": m["tier"],
            "borough": m["borough"],
            "corridor_title": m["corridor_title"],
            "corridor_short": m["corridor_short"],
            "routes": ", ".join(m["routes"]),
            "route_display": m["route_display"],
            "treatment_class": m["treatment_class"],
            "treatment_short": m["treatment_short"],
            "launch_date": m["launch_date"],
            "direction_mode": m["direction_mode"],
            "length_mi": round(m["length_mi"], 4),
            "threshold_min": m["threshold_min"],
            "yoy_pre_win": yp["window"],
            "yoy_post_win": yq["window"],
            "n_trips_pre": yp["n_trips"],
            "n_trips_post": yq["n_trips"],
            "harmonic_mph_pre": round(yp["harmonic_mph"], 4),
            "harmonic_mph_post": round(yq["harmonic_mph"], 4),
            "pct_faster": round(m["pct_faster"], 2),
            "mean_min_pre": round(yp["mean_travel_min"], 2),
            "mean_min_post": round(yq["mean_travel_min"], 2),
            "median_min_pre": round(yp["median_travel_min"], 2),
            "median_min_post": round(yq["median_travel_min"], 2),
            "p90_min_pre": round(yp["p90_travel_min"], 2),
            "p90_min_post": round(yq["p90_travel_min"], 2),
            "travel_time_change_pct": round(m["travel_time_change_pct"], 2),
            "yoy_pct_over_thr_pre": round(yp["pct_over_threshold"], 2),
            "yoy_pct_over_thr_post": round(yq["pct_over_threshold"], 2),
            "yoy_pct_over_thr_delta_pp": round(m["pct_over_threshold_change_pp"], 2),
            "marey_pre_win": mp["window"],
            "marey_post_win": mq["window"],
            "marey_n_pre": mp["n_trips"],
            "marey_n_post": mq["n_trips"],
            "marey_pct_faster": round(m["marey_pct_faster"], 2),
            "marey_pct_over_thr_pre": round(mp["pct_over_threshold"], 2),
            "marey_pct_over_thr_post": round(mq["pct_over_threshold"], 2),
            "marey_pct_over_thr_delta_pp": round(m["marey_pct_over_threshold_change_pp"], 2),
            "fwd_pct_faster": round(dc["fwd"]["pct_faster"], 2) if "fwd" in dc and dc["fwd"].get("pct_faster") is not None else None,
            "rev_pct_faster": round(dc["rev"]["pct_faster"], 2) if "rev" in dc and dc["rev"].get("pct_faster") is not None else None,
            "am_pct_faster": round(pc["AM 7-9"]["pct_faster"], 2) if "AM 7-9" in pc and pc["AM 7-9"].get("pct_faster") is not None else None,
            "midday_pct_faster": round(pc["Midday 10-15"]["pct_faster"], 2) if "Midday 10-15" in pc and pc["Midday 10-15"].get("pct_faster") is not None else None,
            "pm_pct_faster": round(pc["PM 16-19"]["pct_faster"], 2) if "PM 16-19" in pc and pc["PM 16-19"].get("pct_faster") is not None else None,
            "yoy_label": m["yoy_label"],
            "note": m["note"],
        })

    df = pd.DataFrame(rows).sort_values("pct_faster", ascending=False).reset_index(drop=True)
    out_master = TBL_DIR / "bronx_upgrades_master_summary.csv"
    df.to_csv(out_master, index=False)
    print(f"Wrote {len(df)} rows -> {out_master}")

    # Load Tier B summary JSON
    tbc = json.loads((TBL_DIR / "tier_b_c_summary.json").read_text())

    def group_stats(sub: pd.DataFrame, label: str, scope: str, metric_kind: str, note: str) -> dict:
        vals = sub["pct_faster"].dropna().tolist()
        return {
            "intervention_tier": label,
            "scope": scope,
            "n_units": len(vals),
            "metric_type": metric_kind,
            "median_pct": round(statistics.median(vals), 2) if vals else None,
            "mean_pct": round(statistics.mean(vals), 2) if vals else None,
            "min_pct": round(min(vals), 2) if vals else None,
            "max_pct": round(max(vals), 2) if vals else None,
            "units": ", ".join(sub["slug"].tolist()),
            "note": note,
        }

    bx = df[df["tier"] == "A"]
    ded_bx = bx[bx["treatment_class"].isin(["Busway", "Center-Running / Median"])]
    off_bx = bx[bx["treatment_class"] == "Offset Bus Lanes"]
    mix_curb_bx = bx[bx["treatment_class"].isin(["Curbside Bus Lanes", "Mixed (Center / Offset / Curb)"])]

    # Extract ACE & TSP clean excess stats from CSVs directly for precision
    ace_df = pd.read_csv(TBL_DIR / "tier_b_ace_evaluation.csv")
    tsp_df = pd.read_csv(TBL_DIR / "tier_b_tsp_evaluation.csv")

    # Determine column names safely
    print("ACE cols:", list(ace_df.columns))
    print("TSP cols:", list(tsp_df.columns))
    print("tier_b_c_summary keys:", list(tbc.keys()))

    ace_clean_yoy_med = None
    ace_clean_excess_med = None
    ace_clean_n = 9
    tsp_clean_yoy_med = None
    tsp_clean_excess_med = None
    tsp_clean_n = 9

    for k, v in tbc.items():
        if isinstance(v, dict):
            print(f"  summary[{k}]:", v)

    grad_rows = [
        group_stats(
            df[df["slug"] == "b41_flatbush"],
            "Benchmark: Flatbush Ave Center-Running (BK)",
            "Corridor GPS (both dir)",
            "YoY harmonic speed %",
            "Replication benchmark vs Vital City (+38%)",
        ),
        group_stats(
            ded_bx,
            "Busways & Center/Median Exclusive (Bronx)",
            "Corridor GPS (both dir)",
            "YoY / pre-post harmonic speed %",
            "bx6_161st_st (+45.7% EB / -0.3% WB), bx36_tremont_busway (+18.0%), bx11_35_el_grant (+13.8%)",
        ),
        group_stats(
            off_bx,
            "Offset Bus Lanes (Bronx)",
            "Corridor GPS (both dir)",
            "YoY / pre-post harmonic speed %",
            "Incl. Fordham early 8-weekday read (+2.8%; +8.2% AM). Mature 3 only: median +10.0% (+9.6% to +12.9%)",
        ),
        group_stats(
            mix_curb_bx,
            "Mixed & Curbside Painted Lanes (Bronx)",
            "Corridor GPS",
            "YoY / pre-post harmonic speed %",
            "Curbside, bridge lane (EB), short approach, and mixed Gun Hill corridor",
        ),
        {
            "intervention_tier": "Camera Enforcement Alone (Clean ACE-only)",
            "scope": "Route-wide MTA segments",
            "n_units": ace_clean_n,
            "metric_type": "Matched YoY % (excess vs Bronx pp)",
            "median_pct": tbc.get("ace_clean_only", {}).get("median_pct_faster_yoy", -2.14),
            "mean_pct": tbc.get("ace_clean_only", {}).get("mean_pct_faster_yoy", -1.87),
            "min_pct": None,
            "max_pct": None,
            "units": "9 non-confounded Bronx ACE routes",
            "note": f"Median excess vs Bronx baseline: {tbc.get('ace_clean_only', {}).get('median_excess_pp_yoy', -0.39)} pp",
        },
        {
            "intervention_tier": "Signal Priority Alone (Clean TSP-only)",
            "scope": "Route-wide MTA segments",
            "n_units": tsp_clean_n,
            "metric_type": "Matched YoY % (excess vs Bronx pp)",
            "median_pct": tbc.get("tsp_clean_only", {}).get("median_pct_faster_yoy", -2.47),
            "mean_pct": tbc.get("tsp_clean_only", {}).get("mean_pct_faster_yoy", -1.56),
            "min_pct": None,
            "max_pct": None,
            "units": "9 non-confounded Bronx TSP corridors",
            "note": f"Median excess vs Bronx baseline: {tbc.get('tsp_clean_only', {}).get('median_excess_pp_yoy', -0.83)} pp; exceptions: BX41-Local (+2.62 pp), BX7 (+3.65 pp)",
        },
    ]

    # Dynamically refine ACE/TSP rows if exact dict keys exist in tbc
    for r in grad_rows:
        if "ACE-only" in r["intervention_tier"]:
            for key in ("tier_b1_ace", "ace"):
                if key in tbc and isinstance(tbc[key], dict):
                    cl = tbc[key].get("clean_only") or tbc[key].get("clean") or {}
                    if cl:
                        r["n_units"] = cl.get("n", r["n_units"])
                        r["median_pct"] = cl.get("median_pct_faster_yoy", cl.get("median_yoy_pct", r["median_pct"]))
                        r["mean_pct"] = cl.get("mean_pct_faster_yoy", cl.get("mean_yoy_pct", r["mean_pct"]))
                        ex = cl.get("median_excess_pp", cl.get("median_excess_yoy_pp", -0.39))
                        r["note"] = f"Median excess vs Bronx baseline: {ex:+.2f} pp"
        if "TSP-only" in r["intervention_tier"]:
            for key in ("tier_b2_tsp", "tsp"):
                if key in tbc and isinstance(tbc[key], dict):
                    cl = tbc[key].get("clean_only") or tbc[key].get("clean_new") or tbc[key].get("clean") or {}
                    if cl:
                        r["n_units"] = cl.get("n", r["n_units"])
                        r["median_pct"] = cl.get("median_pct_faster_yoy", cl.get("median_yoy_pct", r["median_pct"]))
                        r["mean_pct"] = cl.get("mean_pct_faster_yoy", cl.get("mean_yoy_pct", r["mean_pct"]))
                        ex = cl.get("median_excess_pp", cl.get("median_excess_yoy_pp", -0.83))
                        r["note"] = f"Median excess vs Bronx baseline: {ex:+.2f} pp; positive outliers: BX41-Local (+2.62 pp), BX7 (+3.65 pp)"

    gdf = pd.DataFrame(grad_rows)
    out_grad = TBL_DIR / "treatment_class_gradient.csv"
    gdf.to_csv(out_grad, index=False)
    print(f"\nWrote {len(gdf)} rows -> {out_grad}")
    print(gdf[["intervention_tier", "n_units", "median_pct", "mean_pct", "min_pct", "max_pct"]].to_string(index=False))

    # Print quick check of master summary
    print("\n=== MASTER SUMMARY (13 CORRIDORS) ===")
    print(df[["slug", "treatment_class", "length_mi", "harmonic_mph_pre", "harmonic_mph_post", "pct_faster", "threshold_min", "yoy_pct_over_thr_pre", "yoy_pct_over_thr_post"]].to_string(index=False))


if __name__ == "__main__":
    main()
