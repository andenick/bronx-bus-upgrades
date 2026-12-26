#!/usr/bin/env python3
"""Refresh ONLY the building + open-space layers of data/geo/<slug>.json (v2 footprint band).

Re-uses the stored centerline geometry (extended_line_2263, s0_offset_ft) so cross streets,
bus-lane segments, landmarks and every s-coordinate used by the trajectory engine are unchanged.
The previous file is backed up to data/geo/_v1_backup/<slug>.json on first run.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shapely.geometry import LineString  # noqa: E402

import extract_geo as E  # noqa: E402

GEO = ROOT / "data" / "geo"
BACKUP = GEO / "_v1_backup"


def refresh(slug: str, session) -> dict:
    path = GEO / f"{slug}.json"
    g = json.loads(path.read_text())
    BACKUP.mkdir(exist_ok=True)
    if not (BACKUP / path.name).exists():
        shutil.copy2(path, BACKUP / path.name)

    ext_line = LineString(g["extended_line_2263"])
    s0 = float(g["s0_offset_ft"])
    L = float(g["length_ft"])
    lons = [p[0] for p in g["corridor_line_wgs84"]]
    lats = [p[1] for p in g["corridor_line_wgs84"]]
    pad = E.BBOX_PAD_DEG
    min_lon, max_lon, min_lat, max_lat = min(lons) - pad, max(lons) + pad, min(lats) - pad, max(lats) + pad

    raw, n_raw = E.fetch_buildings_recursive(session, min_lat, min_lon, max_lat, max_lon)
    bldgs, capped, within_280 = E.process_buildings(raw, ext_line, s0, L)
    parks = E.process_open_space(E.fetch_open_space(session, min_lat, min_lon, max_lat, max_lon), ext_line, s0, L)

    old_n = len(g.get("buildings") or [])
    g["bbox_wgs84"] = [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)]
    g["buildings_source"] = "nyc_opendata_5zhs-2jue (v2 footprint band <=500ft)"
    g["buildings_count"] = len(bldgs)
    g["buildings_raw_fetched"] = n_raw
    g["buildings_capped"] = capped
    g["buildings_within_280ft"] = within_280
    g["buildings_band_ft"] = E.BUILDINGS_MAX_PERP_FT
    g["buildings"] = bldgs
    g["open_space_source"] = "nyc_opendata_enfh-gkve"
    g["open_space"] = parks
    if slug == "washington_bridge":
        g["water_span"] = E.detect_water_span(slug, bldgs, L)
    path.write_text(json.dumps(g, separators=(",", ":")))
    left = sum(1 for b in bldgs if b["centroid_sd"][1] < 0)
    print(
        f"{slug:22s} raw={n_raw:6d} v1={old_n:4d} -> v2={len(bldgs):5d} (L {left} / R {len(bldgs)-left}) "
        f"capped={capped} parks={len(parks)} [{', '.join(sorted({p['name'] for p in parks if p['name']})[:4])}]"
    )
    return g


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", action="append")
    args = ap.parse_args()
    slugs = args.slug or sorted(p.stem for p in GEO.glob("*.json"))
    s = E.make_session()
    for slug in slugs:
        refresh(slug, s)


if __name__ == "__main__":
    main()
