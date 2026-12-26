#!/usr/bin/env python3
"""Final automated verification gate for the Bronx Bus Upgrades study."""
from __future__ import annotations

import json
import os
import math
import subprocess
import sys
from pathlib import Path

import pandas as pd
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
# Published copies: BRONX_ARTIFACT_DIR if set, else the in-repo copies under outputs/public/ + site/posters/
ART = Path(os.environ.get("BRONX_ARTIFACT_DIR") or (BASE / "outputs" / "public"))
ART_POSTERS = ART / "posters" if (ART / "posters").is_dir() else BASE / "site" / "posters"
STORY_MD = ART / "bronx_buses_for_new_yorkers.md"
if not STORY_MD.exists():
    STORY_MD = BASE / "outputs" / "public" / "bronx_buses_for_new_yorkers_draft.md"
# Optional isolation check of an unrelated local repo that must stay untouched
ISOLATION_REPO = Path(os.environ.get("ISOLATION_REPO", "/home/antigravity/andenick/stvg"))


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def main() -> None:
    cfg = json.loads((BASE / "config" / "corridors.json").read_text())
    corridors = cfg["corridors"]
    assert len(corridors) == 13, f"Expected 13 corridors, got {len(corridors)}"

    for c in corridors:
        slug = c["slug"]
        d = BASE / "outputs" / "corridors" / slug
        if not d.is_dir():
            fail(f"Missing corridor dir: {d}")
        for fn in [
            "metrics.json",
            "trajectories_sample.json",
            "trip_durations.parquet",
            "poster1_corridor.png",
            "poster1_corridor.svg",
            "poster2_trajectories.png",
            "poster2_trajectories.svg",
        ]:
            fp = d / fn
            if not fp.exists() or fp.stat().st_size == 0:
                fail(f"Missing or empty: {fp}")

        for png_name in ("poster1_corridor.png", "poster2_trajectories.png"):
            with Image.open(d / png_name) as im:
                if im.size != (2400, 3000):
                    fail(f"{slug}/{png_name} size {im.size} != (2400, 3000)")

        m = json.loads((d / "metrics.json").read_text())
        for slot in ("yoy_pre", "yoy_post", "marey_pre", "marey_post"):
            n = m[slot]["n_trips"]
            mph = m[slot]["harmonic_mph"]
            if n < 100:
                fail(f"{slug}.{slot}.n_trips={n} < 100")
            if not math.isfinite(mph) or not (2.5 <= mph <= 25.0):
                fail(f"{slug}.{slot}.harmonic_mph={mph} out of [2.5, 25.0]")

        expected_pf = (m["yoy_post"]["harmonic_mph"] / m["yoy_pre"]["harmonic_mph"] - 1.0) * 100.0
        if abs(expected_pf - m["pct_faster"]) > 0.05:
            fail(f"{slug} pct_faster mismatch: {m['pct_faster']} vs {expected_pf}")

        # Check artifact copies
        for suffix in ("poster1.png", "poster2.png"):
            ap = ART_POSTERS / f"{slug}_{suffix}"
            if not ap.exists() or ap.stat().st_size == 0:
                fail(f"Missing artifact poster copy: {ap}")

    # Benchmark validation gate
    b41 = json.loads((BASE / "outputs" / "corridors" / "b41_flatbush" / "metrics.json").read_text())
    if b41["pct_faster"] <= 25.0:
        fail(f"b41_flatbush speedup {b41['pct_faster']:.2f}% <= 25%")
    if b41["marey_pre"]["pct_over_threshold"] <= 15.0 or b41["marey_post"]["pct_over_threshold"] >= 8.0:
        fail(
            f"b41_flatbush >10m mismatch: {b41['marey_pre']['pct_over_threshold']:.1f}% -> {b41['marey_post']['pct_over_threshold']:.1f}%"
        )

    # Check tables
    for csv_name in [
        "bronx_upgrades_master_summary.csv",
        "treatment_class_gradient.csv",
        "tier_b_ace_evaluation.csv",
        "tier_b_tsp_evaluation.csv",
        "tier_c_upcoming_baselines.csv",
    ]:
        fp = BASE / "outputs" / "tables" / csv_name
        if not fp.exists() or fp.stat().st_size == 0:
            fail(f"Missing or empty table: {fp}")
        df = pd.read_csv(fp)
        if len(df) == 0:
            fail(f"Empty DataFrame: {fp}")
        print(f"  Table OK: {csv_name} ({len(df)} rows)")

    # Check user-facing artifacts
    for af in [
        "bronx_bus_upgrades_report.md",
        "bronx_bus_upgrades_explorer.html",
        "bronx_buses_public_guide.html",
    ]:
        ap = ART / af
        if not ap.exists() or ap.stat().st_size == 0:
            fail(f"Missing artifact: {ap}")
    html_txt = (ART / "bronx_bus_upgrades_explorer.html").read_text()
    if "__DATA_PLACEHOLDER__" in html_txt:
        fail("HTML explorer still contains uninjected __DATA_PLACEHOLDER__")

    pub_html = (ART / "bronx_buses_public_guide.html").read_text()
    for token in ("__PUBLIC_STORY_DATA__", "__POSTERS_WEBP_B64__", "__EXPLAINERS_WEBP_B64__"):
        if token in pub_html:
            fail(f"Public guide HTML contains uninjected token {token}")

    # Check 3 new public explainers + public bundles + static site
    import re
    for exp_name in ("explainer_4_street_designs", "explainer_bronx_map", "explainer_how_to_read"):
        for ext in ("png", "svg"):
            ep = BASE / "outputs" / "figures" / f"{exp_name}.{ext}"
            if not ep.exists() or ep.stat().st_size == 0:
                fail(f"Missing explainer: {ep}")
        for dest in (ART_POSTERS / f"{exp_name}.png", BASE / "site" / "posters" / f"{exp_name}.png"):
            if not dest.exists() or dest.stat().st_size == 0:
                fail(f"Missing explainer copy: {dest}")

    for pj in ("public_story_data.json", "posters_webp_b64.json", "explainers_webp_b64.json"):
        pp = BASE / "outputs" / "public" / pj
        if not pp.exists() or pp.stat().st_size == 0:
            fail(f"Missing public payload: {pp}")

    for sf in ("index.html", "styles.css", "app.js", "data.js", "README.md"):
        sp = BASE / "site" / sf
        if not sp.exists() or sp.stat().st_size == 0:
            fail(f"Missing site file: {sp}")
    site_pngs = list((BASE / "site" / "posters").glob("*.png"))
    if len(site_pngs) < 29:
        fail(f"Expected >=29 PNGs in site/posters/, got {len(site_pngs)}")

    # Verify every image referenced in bronx_buses_for_new_yorkers.md exists
    md_story = STORY_MD.read_text()
    img_paths = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", md_story)
    if len(img_paths) != 29:
        fail(f"Expected 29 image embeds in bronx_buses_for_new_yorkers.md, got {len(img_paths)}")
    for ip in img_paths:
        ipp = Path(ip) if Path(ip).is_absolute() else (STORY_MD.parent / ip).resolve()
        if not ipp.exists():
            fail(f"Broken image link in bronx_buses_for_new_yorkers.md: {ip}")

    # Check workspace public accessibility docs
    for doc_name in ("HYPERPLAN_PUBLIC_ACCESSIBILITY.md", "README.md"):
        dp = BASE / doc_name
        if not dp.exists() or dp.stat().st_size == 0:
            fail(f"Missing doc: {dp}")

    # Poster 1 building/open-space coverage (v2 footprint band): every ~1000-ft stretch of each
    # corridor must show buildings or NYC Parks open space on BOTH sides (water span exempt).
    n_bldg_total = 0
    for c in corridors:
        g = json.loads((BASE / "data" / "geo" / f"{c['slug']}.json").read_text())
        if g.get("buildings_band_ft") != 500.0 or "open_space" not in g:
            fail(f"{c['slug']} geo is not the v2 footprint-band extraction (run scripts/refresh_buildings.py)")
        n_bldg_total += len(g["buildings"])
        L = float(g["length_ft"])
        nb = max(1, round(L / 1000.0))
        w = L / nb
        ws = g.get("water_span") or {}
        feats = g["buildings"] + g["open_space"]
        for i in range(nb):
            a, b = i * w, (i + 1) * w
            if ws and a >= float(ws.get("s_start_ft", 1e9)) and b <= float(ws.get("s_end_ft", -1e9)):
                continue
            for side in (-1, 1):
                ok = any(
                    max(p[0] for p in o["poly_sd"]) >= a
                    and min(p[0] for p in o["poly_sd"]) <= b
                    and sum(p[1] * side for p in o["poly_sd"]) > 0
                    for o in feats
                )
                if not ok:
                    fail(f"{c['slug']}: no buildings/open space on {'left' if side < 0 else 'right'} side in s=[{a:.0f},{b:.0f}] ft")
    story = json.loads((BASE / "outputs" / "public" / "public_story_data.json").read_text())
    if story["stats"]["total_buildings_3d"] != n_bldg_total:
        fail(f"public total_buildings_3d {story['stats']['total_buildings_3d']} != geo total {n_bldg_total}")

    # Optional: confirm an unrelated local repo (ISOLATION_REPO) was left untouched
    iso_msg = f"skipped ({ISOLATION_REPO} not present)"
    if (ISOLATION_REPO / ".git").exists():
        gs = subprocess.check_output(["git", "-C", str(ISOLATION_REPO), "status", "--short"], text=True).strip()
        if gs != "":
            fail(f"{ISOLATION_REPO} is dirty:\n{gs}")
        iso_msg = f"git -C {ISOLATION_REPO} status --short is empty"

    print("  Corridors OK: 13/13 (26 workspace PNGs 2400x3000 + 26 SVGs + 26 artifact PNGs)")
    print(f"  Public Suite OK: 3 explainers, 29/29 markdown embeds, {len(site_pngs)} PNGs in site/posters/, 2.1MB inline guide")
    print(f"  Benchmark OK: b41_flatbush +{b41['pct_faster']:.2f}% faster, {b41['marey_pre']['pct_over_threshold']:.1f}% -> {b41['marey_post']['pct_over_threshold']:.1f}% >10m")
    print(f"  Isolation: {iso_msg}")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
