#!/usr/bin/env python3
"""Render Poster 1 (Hero KPI + true 30° isometric 3D corridor illustration).

CLI:
    python3 src/render_poster1_isometric.py --slug <slug>

Writes:
    outputs/corridors/<slug>/poster1_corridor.svg
    outputs/corridors/<slug>/poster1_corridor.png  (2400x3000 px)
"""
from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import LineString, Polygon, shape

BASE_DIR = Path("/home/antigravity/bronx-bus-upgrades")
DEFAULT_CONFIG = BASE_DIR / "config" / "corridors.json"
DEFAULT_GEO_DIR = BASE_DIR / "data" / "geo"
DEFAULT_OUT_DIR = BASE_DIR / "outputs" / "corridors"
FONT_DIR = BASE_DIR / "assets" / "fonts"

# Axonometric 27° corridor projection matching Vital City reference
THETA_DEG = 27.0
THETA = math.radians(THETA_DEG)
COS_T = math.cos(THETA)
SIN_T = math.sin(THETA)

S_LEN = 1000.0
APRON_BEFORE = 62.0
APRON_AFTER = 68.0
ROAD_HALF_V = 22.0
SIDEWALK_OUTER_V = 28.5

LANE_ORANGE = "#ff5a26"
LANE_ORANGE_HALO = "#ff8a65"
ROAD_GRAY = "#e6e7e3"
SIDEWALK_GRAY = "#f4f4f1"
STROKE_DARK = "#262626"


def proj(s_v: float, d_v: float, z_v: float = 0.0) -> tuple[float, float]:
    """Project corridor-local visual coords (s, d, z) to isometric 2D (x, y)."""
    x = s_v * COS_T - d_v * COS_T
    y = s_v * SIN_T + d_v * SIN_T - z_v
    return (x, y)


def pts_str(coords: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in coords)


def ensure_ccw(poly: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(poly) < 3:
        return poly
    area2 = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    return poly if area2 >= 0 else list(reversed(poly))


def extract_ext_line_and_meta(geo: dict[str, Any]) -> tuple[LineString, float, float]:
    raw = geo.get("extended_line_2263") or geo.get("extended_line") or geo.get("corridor_line_2263")
    if raw is None:
        raise ValueError("geo JSON missing extended_line_2263")
    coords = raw["coordinates"] if isinstance(raw, dict) and "coordinates" in raw else raw
    ext_line = LineString([(float(p[0]), float(p[1])) for p in coords])
    s0_offset_ft = float(geo.get("s0_offset_ft", 0.0))
    l_ft = geo.get("length_ft") or geo.get("corridor_length_ft") or geo.get("L_ft")
    if l_ft is None:
        l_ft = ext_line.length - 2.0 * s0_offset_ft
    return ext_line, s0_offset_ft, float(l_ft)


def xy2263_to_sd(x: float, y: float, ext_line: LineString, s0_offset_ft: float) -> tuple[float, float]:
    """Signed (s_ft, d_ft) where d>0 is right-of-travel (lower-left in iso), d<0 is left-of-travel (upper-right)."""
    from shapely.geometry import Point

    pt = Point(x, y)
    s_abs = ext_line.project(pt)
    on_line = ext_line.interpolate(s_abs)
    eps = 2.0
    p0 = ext_line.interpolate(max(0.0, s_abs - eps))
    p1 = ext_line.interpolate(min(ext_line.length, s_abs + eps))
    tx, ty = p1.x - p0.x, p1.y - p0.y
    tlen = math.hypot(tx, ty) or 1.0
    tx, ty = tx / tlen, ty / tlen
    vx, vy = x - on_line.x, y - on_line.y
    # Cross product t x v > 0 means left side in 2D map coords -> d < 0 (far/upper-right)
    cross = tx * vy - ty * vx
    dist = math.hypot(vx, vy)
    d_ft = -dist if cross >= 0 else dist
    return (s_abs - s0_offset_ft, d_ft)


def latlon_to_2263(lat: float, lon: float) -> tuple[float, float]:
    from pyproj import Transformer

    tr = Transformer.from_crs("EPSG:4326", "EPSG:2263", always_xy=True)
    x, y = tr.transform(lon, lat)
    return float(x), float(y)


def load_buildings_sd(geo: dict[str, Any], ext_line: LineString, s0_offset_ft: float) -> list[dict[str, Any]]:
    raw_bldgs = geo.get("buildings") or []
    out: list[dict[str, Any]] = []
    for b in raw_bldgs:
        ring_sd: list[tuple[float, float]] | None = None
        for key in ("poly_sd", "polygon_sd", "coords_sd", "footprint_sd"):
            if key in b and b[key]:
                ring_sd = [(float(p[0]), float(p[1])) for p in b[key]]
                break
        if ring_sd is None and b.get("rings_sd"):
            ring_sd = [(float(p[0]), float(p[1])) for p in b["rings_sd"][0]]
        if ring_sd is None:
            raw_geom = b.get("polygon_2263") or b.get("coords_2263") or b.get("geometry")
            if raw_geom is not None:
                if isinstance(raw_geom, dict):
                    g = shape(raw_geom)
                    if g.geom_type == "MultiPolygon":
                        g = max(g.geoms, key=lambda p: p.area)
                    if g.geom_type == "Polygon":
                        ring_sd = [xy2263_to_sd(x, y, ext_line, s0_offset_ft) for x, y in g.exterior.coords]
                elif isinstance(raw_geom, list) and len(raw_geom) >= 3:
                    ring_sd = [xy2263_to_sd(float(p[0]), float(p[1]), ext_line, s0_offset_ft) for p in raw_geom]
        if not ring_sd or len(ring_sd) < 3:
            continue
        # Remove closing duplicate vertex
        if math.hypot(ring_sd[0][0] - ring_sd[-1][0], ring_sd[0][1] - ring_sd[-1][1]) < 1e-3:
            ring_sd = ring_sd[:-1]
        if len(ring_sd) < 3:
            continue
        h = b.get("height_ft") or b.get("height_roof") or b.get("height") or 36.0
        try:
            h = float(h)
        except (TypeError, ValueError):
            h = 36.0
        if not math.isfinite(h) or h <= 0:
            h = 28.0
        h = max(12.0, min(280.0, h))
        out.append({"ring_sd": ring_sd, "height_ft": h, "name": b.get("name", "")})
    return out


def load_cross_streets(geo: dict[str, Any], ext_line: LineString, s0_offset_ft: float, l_ft: float) -> list[dict[str, Any]]:
    raw = geo.get("cross_streets") or []
    streets: list[dict[str, Any]] = []
    for st in raw:
        name = str(st.get("name") or st.get("street") or "").strip()
        if not name:
            continue
        s_ft = st.get("s_ft")
        if s_ft is None:
            s_ft = st.get("s_rel_ft")
        if s_ft is None and "x_2263" in st and "y_2263" in st:
            s_ft, _ = xy2263_to_sd(float(st["x_2263"]), float(st["y_2263"]), ext_line, s0_offset_ft)
        elif s_ft is None and "lat" in st and "lon" in st:
            x, y = latlon_to_2263(float(st["lat"]), float(st["lon"]))
            s_ft, _ = xy2263_to_sd(x, y, ext_line, s0_offset_ft)
        if s_ft is None:
            continue
        s_ft = float(s_ft)
        if -150 <= s_ft <= l_ft + 150:
            streets.append({"name": name, "s_ft": s_ft})
    streets.sort(key=lambda r: r["s_ft"])
    # Deduplicate same street name close together
    deduped: list[dict[str, Any]] = []
    for st in streets:
        if any(st["name"].lower() == d["name"].lower() and abs(st["s_ft"] - d["s_ft"]) < 450 for d in deduped):
            continue
        deduped.append(st)
    return deduped


def load_landmarks(
    geo: dict[str, Any],
    corridor: dict[str, Any],
    ext_line: LineString,
    s0_offset_ft: float,
    l_ft: float,
) -> list[dict[str, Any]]:
    raw = geo.get("landmarks") or corridor.get("landmarks") or []
    out: list[dict[str, Any]] = []
    for lm in raw:
        name = str(lm.get("name") or "").strip()
        if not name:
            continue
        side = str(lm.get("side") or "right").lower()
        s_ft = lm.get("s_ft") if lm.get("s_ft") is not None else lm.get("s_rel_ft")
        d_ft = lm.get("d_ft")
        if s_ft is None and "x_2263" in lm and "y_2263" in lm:
            s_ft, d_ft = xy2263_to_sd(float(lm["x_2263"]), float(lm["y_2263"]), ext_line, s0_offset_ft)
        elif s_ft is None and "lat" in lm and "lon" in lm:
            x, y = latlon_to_2263(float(lm["lat"]), float(lm["lon"]))
            s_ft, d_ft = xy2263_to_sd(x, y, ext_line, s0_offset_ft)
        if s_ft is None:
            continue
        s_ft = float(s_ft)
        d_ft = float(d_ft) if d_ft is not None else (-190.0 if side in ("right", "far", "top") else 130.0)
        # Keep within corridor neighborhood
        if -400 <= s_ft <= l_ft + 400:
            out.append({"name": name, "s_ft": s_ft, "d_ft": d_ft, "side": side})
    return out


def draw_building_svg(
    ring_v: list[tuple[float, float]],
    z_v: float,
    opacity: float = 1.0,
    is_front: bool = False,
) -> str:
    """Extrude a footprint polygon in visual (s_v, d_v) coords by height z_v."""
    ring = ensure_ccw(ring_v)
    n = len(ring)
    if n < 3 or z_v <= 0.5:
        return ""

    # Simplify tiny edge noise to keep crisp architectural look
    top_pts = [proj(s, d, z_v) for s, d in ring]
    bot_pts = [proj(s, d, 0.0) for s, d in ring]

    walls: list[tuple[float, str]] = []
    windows_svg: list[str] = []

    for i in range(n):
        s1, d1 = ring[i]
        s2, d2 = ring[(i + 1) % n]
        es, ed = s2 - s1, d2 - d1
        elen = math.hypot(es, ed)
        if elen < 1e-3:
            continue
        # Outward normal for CCW ring in (s, d) right-handed space: (ed, -es)
        ns, nd = ed / elen, -es / elen
        # Visible iff facing camera (+s, +d) direction
        if ns + nd <= 0.02:
            continue

        # Screen-space horizontal facing determines architectural shadow tone:
        # screen_x = (s - d) * COS_T  => outward screen_x normal ~ ns - nd
        nx_scr = ns - nd
        if nx_scr > 0.25:
            fill = "#e1e4dd"  # right-facing shaded wall
            win_fill = "#bfc3bb"
        elif nx_scr < -0.25:
            fill = "#f3f4f0"  # left-facing light wall
            win_fill = "#cdd0c8"
        else:
            fill = "#eaede7"
            win_fill = "#c6c9c1"

        quad = [bot_pts[i], bot_pts[(i + 1) % n], top_pts[(i + 1) % n], top_pts[i]]
        depth = (s1 + s2 + d1 + d2) * 0.5
        wall_svg = (
            f'<polygon points="{pts_str(quad)}" fill="{fill}" '
            f'stroke="{STROKE_DARK}" stroke-width="0.82" stroke-linejoin="round"/>'
        )
        walls.append((depth, wall_svg))

        # Subtle window rectangles on tall, wide walls
        if z_v >= 18.0 and elen >= 12.0:
            n_cols = max(1, min(8, int(elen / 7.5)))
            n_rows = max(2, min(10, int(z_v / 7.5)))
            u_pad = 0.14
            v_pad = 0.14
            for r in range(n_rows):
                t_b = v_pad + (r + 0.18) / n_rows * (1.0 - 1.8 * v_pad)
                t_t = v_pad + (r + 0.64) / n_rows * (1.0 - 1.8 * v_pad)
                if t_t >= 0.94:
                    continue
                for c in range(n_cols):
                    u_l = u_pad + (c + 0.18) / n_cols * (1.0 - 2.0 * u_pad)
                    u_r = u_pad + (c + 0.68) / n_cols * (1.0 - 2.0 * u_pad)
                    p1 = proj(s1 + es * u_l, d1 + ed * u_l, z_v * t_b)
                    p2 = proj(s1 + es * u_r, d1 + ed * u_r, z_v * t_b)
                    p3 = proj(s1 + es * u_r, d1 + ed * u_r, z_v * t_t)
                    p4 = proj(s1 + es * u_l, d1 + ed * u_l, z_v * t_t)
                    windows_svg.append(
                        f'<polygon points="{pts_str([p1, p2, p3, p4])}" fill="{win_fill}" stroke="none"/>'
                    )

    walls.sort(key=lambda item: item[0])
    roof_fill = "#ffffff" if not is_front else "#fcfcfa"
    roof_svg = (
        f'<polygon points="{pts_str(top_pts)}" fill="{roof_fill}" '
        f'stroke="{STROKE_DARK}" stroke-width="0.88" stroke-linejoin="round"/>'
    )
    # Subtle roof parapet inner inset line on larger buildings
    cs = sum(p[0] for p in ring) / n
    cd = sum(p[1] for p in ring) / n
    parapet = ""
    if max(math.hypot(s - cs, d - cd) for s, d in ring) >= 12.0:
        inner_top = [proj(cs + (s - cs) * 0.80, cd + (d - cd) * 0.80, z_v) for s, d in ring]
        parapet = (
            f'<polygon points="{pts_str(inner_top)}" fill="none" '
            f'stroke="#d5d7d1" stroke-width="0.65"/>'
        )

    op_attr = f' opacity="{opacity:.2f}"' if opacity < 0.99 else ""
    parts = [f"<g{op_attr}>"]
    parts.extend(w for _, w in walls)
    parts.extend(windows_svg)
    parts.append(roof_svg)
    if parapet:
        parts.append(parapet)
    parts.append("</g>")
    return "".join(parts)


def draw_box_iso(
    s_center: float,
    d_center: float,
    s_len: float,
    d_wid: float,
    z_bot: float,
    z_top: float,
    roof_fill: str,
    left_fill: str,
    right_fill: str,
    stroke: str = "#1a1a1a",
    stroke_w: float = 0.85,
) -> str:
    hs, hd = s_len * 0.5, d_wid * 0.5
    s0, s1 = s_center - hs, s_center + hs
    d0, d1 = d_center - hd, d_center + hd
    # Near/left wall (d = d1)
    left_wall = [proj(s0, d1, z_bot), proj(s1, d1, z_bot), proj(s1, d1, z_top), proj(s0, d1, z_top)]
    # End/right wall (s = s1)
    right_wall = [proj(s1, d0, z_bot), proj(s1, d1, z_bot), proj(s1, d1, z_top), proj(s1, d0, z_top)]
    roof = [proj(s0, d0, z_top), proj(s1, d0, z_top), proj(s1, d1, z_top), proj(s0, d1, z_top)]
    return (
        f'<polygon points="{pts_str(left_wall)}" fill="{left_fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
        f'<polygon points="{pts_str(right_wall)}" fill="{right_fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
        f'<polygon points="{pts_str(roof)}" fill="{roof_fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
    )


def draw_articulated_bus(s_v: float, d_v: float, direction: int = 1) -> str:
    """Crisp isometric articulated white-and-black transit bus riding inside the bus lane."""
    # Ground shadow
    sh = [
        proj(s_v - 22, d_v - 3.6, 0.0),
        proj(s_v + 23, d_v - 3.6, 0.0),
        proj(s_v + 23, d_v + 4.8, 0.0),
        proj(s_v - 22, d_v + 4.8, 0.0),
    ]
    parts = [f'<polygon points="{pts_str(sh)}" fill="rgba(20,20,20,0.22)"/>']

    # Two articulated body sections with middle bellows seam
    seg1_s = s_v - 10.5
    seg2_s = s_v + 11.2
    parts.append(draw_box_iso(seg1_s, d_v, 19.0, 6.2, 0.8, 8.6, "#1f1f1f", "#f7f7f5", "#2b2b2b", "#111111", 0.9))
    # Accordion bellows
    parts.append(draw_box_iso(s_v + 0.3, d_v, 3.0, 5.5, 1.0, 8.2, "#3a3a3a", "#262626", "#1d1d1d", "#111111", 0.7))
    parts.append(draw_box_iso(seg2_s, d_v, 19.0, 6.2, 0.8, 8.6, "#1f1f1f", "#f7f7f5", "#2b2b2b", "#111111", 0.9))

    # White roof AC pods + crisp dark window strips along visible d_v+3.1 side
    for sc in (seg1_s, seg2_s):
        parts.append(draw_box_iso(sc, d_v, 11.0, 3.8, 8.6, 9.7, "#ffffff", "#d9dcd6", "#c4c7c0", "#222222", 0.55))
        win = [
            proj(sc - 8.2, d_v + 3.12, 3.7),
            proj(sc + 8.2, d_v + 3.12, 3.7),
            proj(sc + 8.2, d_v + 3.12, 6.9),
            proj(sc - 8.2, d_v + 3.12, 6.9),
        ]
        parts.append(f'<polygon points="{pts_str(win)}" fill="#202226"/>')
    # Front windshield on leading face (+s if direction>0)
    if direction >= 0:
        wf = [
            proj(seg2_s + 9.52, d_v - 2.3, 3.0),
            proj(seg2_s + 9.52, d_v + 2.3, 3.0),
            proj(seg2_s + 9.52, d_v + 2.3, 7.2),
            proj(seg2_s + 9.52, d_v - 2.3, 7.2),
        ]
        parts.append(f'<polygon points="{pts_str(wf)}" fill="#dce5ec" stroke="#111" stroke-width="0.4"/>')
    # Tiny orange-white accent stripe at skirt
    stripe = [
        proj(seg1_s - 9.0, d_v + 3.14, 1.9),
        proj(seg2_s + 9.0, d_v + 3.14, 1.9),
        proj(seg2_s + 9.0, d_v + 3.14, 2.7),
        proj(seg1_s - 9.0, d_v + 3.14, 2.7),
    ]
    parts.append(f'<polygon points="{pts_str(stripe)}" fill="#2b2b2b"/>')
    return "".join(parts)


def draw_car(s_v: float, d_v: float) -> str:
    sh = [proj(s_v - 5.2, d_v - 2.2), proj(s_v + 5.6, d_v - 2.2), proj(s_v + 5.6, d_v + 2.6), proj(s_v - 5.2, d_v + 2.6)]
    body = draw_box_iso(s_v, d_v, 10.2, 4.3, 0.4, 2.6, "#f2f3ef", "#e5e6e1", "#cfd2cb", "#444444", 0.65)
    cabin = draw_box_iso(s_v - 0.5, d_v, 5.2, 3.5, 2.6, 4.4, "#ffffff", "#d5d8d2", "#bfc2bb", "#444444", 0.55)
    return f'<polygon points="{pts_str(sh)}" fill="rgba(0,0,0,0.12)"/>' + body + cabin


def draw_tree(s_v: float, d_v: float, r: float = 5.4) -> str:
    bx, by = proj(s_v, d_v, 0.0)
    tx, ty = proj(s_v, d_v, 10.5)
    return (
        f'<g>'
        f'<line x1="{bx:.2f}" y1="{by:.2f}" x2="{tx:.2f}" y2="{ty:.2f}" stroke="#2f2f2f" stroke-width="0.95"/>'
        f'<circle cx="{tx:.2f}" cy="{ty - r * 0.55:.2f}" r="{r:.2f}" fill="#f6f7f3" stroke="#2c2c2c" stroke-width="0.88"/>'
        f'<path d="M {tx - r * 0.45:.2f} {ty - r * 0.15:.2f} A {r:.2f} {r:.2f} 0 0 0 {tx + r * 0.65:.2f} {ty - r * 0.8:.2f}" '
        f'fill="none" stroke="#d9ddd3" stroke-width="1.3"/>'
        f'</g>'
    )


def draw_signal_mast(s_v: float, d_v: float) -> str:
    bx, by = proj(s_v, d_v, 0.0)
    tx, ty = proj(s_v, d_v, 22.0)
    # Signal arm extends slightly inward toward road center
    arm_d = d_v * 0.35
    ax, ay = proj(s_v, arm_d, 20.5)
    return (
        f'<g>'
        f'<line x1="{bx:.2f}" y1="{by:.2f}" x2="{tx:.2f}" y2="{ty:.2f}" stroke="#2b2b2b" stroke-width="1.05"/>'
        f'<line x1="{tx:.2f}" y1="{ty + 1.5:.2f}" x2="{ax:.2f}" y2="{ay:.2f}" stroke="#2b2b2b" stroke-width="0.95"/>'
        f'<rect x="{tx - 1.9:.2f}" y="{ty - 6.8:.2f}" width="3.8" height="8.2" rx="1.0" fill="#222222"/>'
        f'<circle cx="{tx:.2f}" cy="{ty - 5.1:.2f}" r="0.9" fill="#ff5a26"/>'
        f'<circle cx="{tx:.2f}" cy="{ty - 2.7:.2f}" r="0.9" fill="#e5d935"/>'
        f'<circle cx="{tx:.2f}" cy="{ty - 0.3:.2f}" r="0.9" fill="#46b868"/>'
        f'</g>'
    )


def goal_callout(pct_faster: float | None) -> tuple[str, str, str]:
    """Return (bg_hex, bold_phrase, plain_suffix)."""
    if pct_faster is None or not math.isfinite(pct_faster):
        return "#e5e7eb", "Insufficient data", " to compare to the city’s 20% goal."
    if pct_faster >= 15.0:
        bg = "#dce757"  # lime
    elif pct_faster >= 3.0:
        bg = "#fde68a"  # amber
    else:
        bg = "#fbb6a0"  # soft coral

    if pct_faster >= 44.0:
        phrase = f"{pct_faster / 20.0:.1f}×"
    elif 39.5 <= pct_faster < 44.0:
        phrase = "Double"
    elif 35.0 <= pct_faster < 39.5:
        phrase = "Nearly double"
    elif 22.5 <= pct_faster < 35.0:
        above_pct = round((pct_faster / 20.0 - 1.0) * 100.0)
        phrase = f"{above_pct}% above"
    elif 19.5 <= pct_faster < 22.5:
        phrase = "Met"
    elif 3.0 <= pct_faster < 19.5:
        phrase = f"{round(pct_faster / 20.0 * 100.0)}% of"
    else:
        phrase = "Did not beat"
    return bg, phrase, "the city’s 20% goal."


def corner_badge_text(corridor: dict[str, Any]) -> tuple[str, str]:
    """Return (badge_label, style_class)."""
    tier = str(corridor.get("tier") or "").lower()
    yoy_lbl = str(corridor.get("yoy_label") or "").lower()
    note = str(corridor.get("note") or "").lower()
    if tier == "benchmark":
        return "BENCHMARK", "badge-bench"
    if "early post" in yoy_lbl or "early post" in note:
        return "EARLY READ", "badge-early"
    return str(corridor.get("route_display") or "").upper(), "badge-route"


def build_isometric_svg(corridor: dict[str, Any], geo: dict[str, Any]) -> str:
    ext_line, s0_offset_ft, l_ft = extract_ext_line_and_meta(geo)
    bldgs_raw = load_buildings_sd(geo, ext_line, s0_offset_ft)
    cross_streets = load_cross_streets(geo, ext_line, s0_offset_ft, l_ft)
    landmarks = load_landmarks(geo, corridor, ext_line, s0_offset_ft, l_ft)

    lane_style = str(corridor.get("lane_style") or "center").lower()
    slug = str(corridor.get("slug") or "")
    dir_mode = str(corridor.get("direction_mode") or "both").lower()
    is_bridge = slug == "washington_bridge"

    # Estimate real curb-to-building half-width from nearby buildings
    near_ds = []
    for b in bldgs_raw:
        cs = sum(p[0] for p in b["ring_sd"]) / len(b["ring_sd"])
        if 0 <= cs <= l_ft:
            md = min(abs(p[1]) for p in b["ring_sd"])
            if 22.0 <= md <= 120.0:
                near_ds.append(md)
    curb_d_real = float(np.percentile(near_ds, 18)) if near_ds else 46.0
    curb_d_real = max(32.0, min(72.0, curb_d_real))

    # Visual lateral scaling keeps buildings tight along sidewalks across 0.3..2.1 mi corridors
    max_raw_d = max((abs(p[1]) for b in bldgs_raw for p in b["ring_sd"]), default=260.0)
    bldg_d_scale = min(0.72, 195.0 / max(160.0, max_raw_d - curb_d_real))
    bldg_d_scale = max(0.42, bldg_d_scale)

    # Height scaling calibrated so ~50ft buildings are crisp (~24 visual units) and 150ft towers pop (~72)
    h_vals = [b["height_ft"] for b in bldgs_raw] or [45.0]
    p85_h = float(np.percentile(h_vals, 85))
    z_scale = min(0.62, max(0.36, 36.0 / max(45.0, p85_h)))

    def map_s(s_ft: float) -> float:
        return (s_ft / l_ft) * S_LEN

    def map_d(d_ft: float) -> float:
        sgn = 1.0 if d_ft >= 0 else -1.0
        ad = abs(d_ft)
        if ad <= curb_d_real:
            return sgn * (ad / curb_d_real) * SIDEWALK_OUTER_V
        return sgn * (SIDEWALK_OUTER_V + (ad - curb_d_real) * bldg_d_scale)

    # Prepare buildings sorted into back (d < 0) and front (d > 0) groups
    back_bldgs: list[tuple[float, str]] = []
    front_bldgs: list[tuple[float, str]] = []

    for b in bldgs_raw:
        ring_sd = b["ring_sd"]
        cs_ft = sum(p[0] for p in ring_sd) / len(ring_sd)
        cd_ft = sum(p[1] for p in ring_sd) / len(ring_sd)
        if cs_ft < -0.07 * l_ft or cs_ft > 1.07 * l_ft:
            continue
        if abs(cd_ft) < curb_d_real * 0.70:
            continue
        ring_v = [(map_s(s), map_d(d)) for s, d in ring_sd]
        cd_v = sum(p[1] for p in ring_v) / len(ring_v)
        cs_v = sum(p[0] for p in ring_v) / len(ring_v)
        # Keep tight visual frame
        if cd_v < -250.0 or cd_v > 145.0:
            continue
        z_v = min(b["height_ft"], 220.0) * z_scale
        depth = cs_v + cd_v
        if cd_v < 0:
            # Far side (upper-right): full architectural extrusion!
            svg_b = draw_building_svg(ring_v, z_v, opacity=1.0, is_front=False)
            if svg_b:
                back_bldgs.append((depth, svg_b))
        else:
            # Near side (lower-left): gently cap height so roofs never hide the orange bus lane
            d_min_v = min(p[1] for p in ring_v)
            max_clear_z = max(14.0, (d_min_v - ROAD_HALF_V) * 0.90 + 6.0)
            z_front = min(z_v, max_clear_z, 34.0)
            svg_b = draw_building_svg(ring_v, z_front, opacity=0.96, is_front=True)
            if svg_b:
                front_bldgs.append((depth, svg_b))

    back_bldgs.sort(key=lambda x: x[0])
    front_bldgs.sort(key=lambda x: x[0])

    # Cross street visual s positions for crosswalks, ticks, labels
    cs_v_list = [{"name": st["name"], "s_v": map_s(st["s_ft"])} for st in cross_streets]
    # Add start/end if absent
    s_start_name = str(corridor.get("start_name") or "Start")
    s_end_name = str(corridor.get("end_name") or "End")
    if not any(abs(x["s_v"]) < 45 for x in cs_v_list):
        cs_v_list.insert(0, {"name": s_start_name, "s_v": 0.0})
    if not any(abs(x["s_v"] - S_LEN) < 45 for x in cs_v_list):
        cs_v_list.append({"name": s_end_name, "s_v": S_LEN})
    cs_v_list.sort(key=lambda x: x["s_v"])

    # Keep well-spaced subset for labels (zero overlap!)
    label_streets: list[dict[str, Any]] = []
    min_label_gap_sv = 115.0
    for idx, st in enumerate(cs_v_list):
        if st["s_v"] < -10 or st["s_v"] > S_LEN + 10:
            continue
        is_end = idx == 0 or idx == len(cs_v_list) - 1
        if not label_streets:
            label_streets.append(st)
        elif st["s_v"] - label_streets[-1]["s_v"] >= min_label_gap_sv:
            label_streets.append(st)
        elif is_end:
            if len(label_streets) >= 1 and st["s_v"] - label_streets[-1]["s_v"] < 65:
                label_streets[-1] = st
            else:
                label_streets.append(st)

    # Cap total cross-street labels cleanly to max 8
    if len(label_streets) > 8:
        keep_idx = sorted({0, len(label_streets) - 1} | {round(i * (len(label_streets) - 1) / 7) for i in range(8)})
        label_streets = [label_streets[i] for i in keep_idx]

    # Pick crosswalk positions
    crosswalk_sv = [st["s_v"] for st in label_streets if 10 <= st["s_v"] <= S_LEN - 10]
    if len(crosswalk_sv) < 4:
        crosswalk_sv = [S_LEN * f for f in (0.12, 0.32, 0.52, 0.72, 0.90)]

    # Build SVG layers
    defs = f"""
    <defs>
      <filter id="lane-glow" x="-15%" y="-40%" width="130%" height="180%">
        <feGaussianBlur stdDeviation="4.5" result="blur"/>
        <feMerge>
          <feMergeNode in="blur"/>
          <feMergeNode in="SourceGraphic"/>
        </feMerge>
      </filter>
    </defs>
    """

    # NYC Parks open space (flat green ground) so legitimate building gaps read as parks
    from shapely.geometry import box as _box

    layer_parks: list[str] = ['<g id="open-space">']
    vis_clip = _box(-0.07 * S_LEN, -250.0, 1.07 * S_LEN, 145.0)
    road_cut = _box(-0.5 * S_LEN, -SIDEWALK_OUTER_V - 2.0, 1.5 * S_LEN, SIDEWALK_OUTER_V + 2.0)
    for os_ in geo.get("open_space") or []:
        ring = os_.get("poly_sd") or []
        if len(ring) < 3:
            continue
        try:
            pv = Polygon([(map_s(float(s)), map_d(float(d))) for s, d in ring])
            if not pv.is_valid:
                pv = pv.buffer(0)
            pv = pv.intersection(vis_clip).difference(road_cut)
        except Exception:
            continue
        for part in list(pv.geoms) if hasattr(pv, "geoms") else [pv]:
            if not isinstance(part, Polygon) or part.is_empty or part.area < 30.0:
                continue
            pts = [proj(x, y, 0.0) for x, y in list(part.exterior.coords)[:-1]]
            layer_parks.append(
                f'<polygon points="{pts_str(pts)}" fill="#dfe8d2" stroke="#b9c8a6" stroke-width="0.8"/>'
            )
    layer_parks.append("</g>")

    layer_back = ['<g id="back-buildings">', *(b for _, b in back_bldgs), "</g>"]

    # Special Harlem River water ribbon for Washington Bridge (under deck!)
    layer_river = []
    ws = geo.get("water_span")
    if is_bridge or (isinstance(ws, dict) and "s_start_ft" in ws and "s_end_ft" in ws):
        if isinstance(ws, dict) and "s_start_ft" in ws and "s_end_ft" in ws:
            rv_s0 = map_s(float(ws["s_start_ft"])) - 25.0
            rv_s1 = map_s(float(ws["s_end_ft"])) + 25.0
        else:
            rv_s0, rv_s1 = 230.0, 755.0
        rv = [
            proj(rv_s0, -245, -18),
            proj(rv_s1, -245, -18),
            proj(rv_s1, 225, -18),
            proj(rv_s0, 225, -18),
        ]
        layer_river.append(f'<polygon points="{pts_str(rv)}" fill="#c4d6e2" stroke="#93aebf" stroke-width="1.0"/>')
        # Stylized river ripples running perpendicular along d axis
        n_rip = 6
        for ri in range(n_rip):
            s_r = rv_s0 + (ri + 0.6) / (n_rip + 0.2) * (rv_s1 - rv_s0)
            r_pts = []
            for k in range(13):
                dd = -225 + k * 36
                wig = math.sin(k * 1.4 + s_r * 0.05) * 8.0
                r_pts.append(proj(s_r + wig, dd, -18))
            layer_river.append(
                f'<polyline points="{pts_str(r_pts)}" fill="none" stroke="#e3edf3" stroke-width="1.6" stroke-linecap="round"/>'
            )
        # Bridge masonry arch / underside fascia along front edge (d = SIDEWALK_OUTER_V)
        fascia = [
            proj(rv_s0, SIDEWALK_OUTER_V, 0),
            proj(rv_s1, SIDEWALK_OUTER_V, 0),
            proj(rv_s1, SIDEWALK_OUTER_V, -13),
            proj(rv_s0, SIDEWALK_OUTER_V, -13),
        ]
        layer_river.append(f'<polygon points="{pts_str(fascia)}" fill="#d7dad3" stroke="#555" stroke-width="0.8"/>')
        for frac_p in (0.20, 0.50, 0.80):
            p_s = rv_s0 + frac_p * (rv_s1 - rv_s0)
            pier = [
                proj(p_s - 9, SIDEWALK_OUTER_V, -11),
                proj(p_s + 9, SIDEWALK_OUTER_V, -11),
                proj(p_s + 9, SIDEWALK_OUTER_V, -22),
                proj(p_s - 9, SIDEWALK_OUTER_V, -22),
            ]
            layer_river.append(f'<polygon points="{pts_str(pier)}" fill="#b8bcb5" stroke="#555" stroke-width="0.7"/>')

    # Street deck & sidewalks
    s0_all, s1_all = -APRON_BEFORE, S_LEN + APRON_AFTER
    sw_poly = [
        proj(s0_all, -SIDEWALK_OUTER_V),
        proj(s1_all, -SIDEWALK_OUTER_V),
        proj(s1_all, SIDEWALK_OUTER_V),
        proj(s0_all, SIDEWALK_OUTER_V),
    ]
    rd_poly = [
        proj(s0_all, -ROAD_HALF_V),
        proj(s1_all, -ROAD_HALF_V),
        proj(s1_all, ROAD_HALF_V),
        proj(s0_all, ROAD_HALF_V),
    ]
    layer_street = [
        f'<polygon points="{pts_str(sw_poly)}" fill="{SIDEWALK_GRAY}" stroke="#c2c4be" stroke-width="0.85"/>',
        f'<polygon points="{pts_str(rd_poly)}" fill="{ROAD_GRAY}" stroke="#8e918a" stroke-width="0.75"/>',
    ]

    # Subtle cross-street approach aprons on both sides
    for sv in crosswalk_sv:
        ap_top = [proj(sv - 16, -92), proj(sv + 16, -92), proj(sv + 16, -SIDEWALK_OUTER_V), proj(sv - 16, -SIDEWALK_OUTER_V)]
        ap_bot = [proj(sv - 16, SIDEWALK_OUTER_V), proj(sv + 16, SIDEWALK_OUTER_V), proj(sv + 16, 86), proj(sv - 16, 86)]
        layer_street.append(f'<polygon points="{pts_str(ap_top)}" fill="#efefeb" stroke="none"/>')
        layer_street.append(f'<polygon points="{pts_str(ap_bot)}" fill="#efefeb" stroke="none"/>')

    # Glowing coral-orange bus lane ribbons matched to lane_style
    def lane_poly(s_a: float, s_b: float, d_a: float, d_b: float) -> list[tuple[float, float]]:
        return [proj(s_a, d_a), proj(s_b, d_a), proj(s_b, d_b), proj(s_a, d_b)]

    lane_bands: list[tuple[float, float]] = []
    bus_d_positions: list[tuple[float, int]] = []  # (d_v, direction)
    car_d_positions: list[float] = []
    islands_d: list[tuple[float, float]] = []

    if lane_style == "busway":
        lane_bands = [(-16.5, -0.8), (0.8, 16.5)]
        bus_d_positions = [(-8.6, -1), (8.6, 1)]
        car_d_positions = []
    elif lane_style == "center":
        lane_bands = [(-8.8, -0.8), (0.8, 8.8)]
        bus_d_positions = [(-4.8, -1), (4.8, 1)]
        car_d_positions = [-15.8, 15.8]
        islands_d = [(-11.3, -9.1), (9.1, 11.3)]
    elif lane_style == "offset":
        lane_bands = [(-14.5, -8.5), (8.5, 14.5)]
        bus_d_positions = [(-11.5, -1), (11.5, 1)]
        car_d_positions = [-4.2, 4.2]
    elif lane_style == "left_median":
        lane_bands = [(-10.2, -1.8)]
        bus_d_positions = [(-6.0, 1)]
        car_d_positions = [5.5, 14.5]
        islands_d = [(-1.4, 1.2)]
    else:  # curbside
        if is_bridge or dir_mode == "eastbound":
            lane_bands = [(11.5, 19.8)]
            bus_d_positions = [(15.6, 1)]
            car_d_positions = [-14.0, -5.0, 4.5]
        else:
            lane_bands = [(-19.8, -11.5), (11.5, 19.8)]
            bus_d_positions = [(-15.6, -1), (15.6, 1)]
            car_d_positions = [-5.0, 5.0]

    # Soft orange glow halo underneath
    halo_group = ['<g filter="url(#lane-glow)" opacity="0.58">']
    for da, db in lane_bands:
        halo_group.append(f'<polygon points="{pts_str(lane_poly(0, S_LEN, da - 1.2, db + 1.2))}" fill="{LANE_ORANGE_HALO}"/>')
    halo_group.append("</g>")
    layer_street.extend(halo_group)

    # Vivid crisp coral-orange lanes
    for da, db in lane_bands:
        layer_street.append(f'<polygon points="{pts_str(lane_poly(0, S_LEN, da, db))}" fill="{LANE_ORANGE}" opacity="0.96"/>')
        # Subtle white outer lane edge
        e1 = [proj(0, da), proj(S_LEN, da)]
        e2 = [proj(0, db), proj(S_LEN, db)]
        layer_street.append(f'<polyline points="{pts_str(e1)}" fill="none" stroke="rgba(255,255,255,0.65)" stroke-width="0.7"/>')
        layer_street.append(f'<polyline points="{pts_str(e2)}" fill="none" stroke="rgba(255,255,255,0.65)" stroke-width="0.7"/>')

    # Busway directional chevrons
    if lane_style == "busway":
        for sv in (110, 290, 470, 650, 830):
            for dv, sgn in ((-8.6, -1), (8.6, 1)):
                c1 = proj(sv - 6 * sgn, dv - 2.6)
                c2 = proj(sv + 4 * sgn, dv)
                c3 = proj(sv - 6 * sgn, dv + 2.6)
                layer_street.append(
                    f'<polyline points="{pts_str([c1, c2, c3])}" fill="none" stroke="rgba(255,255,255,0.85)" stroke-width="1.35" stroke-linejoin="round"/>'
                )

    # Center dashed divider line
    if lane_style in ("busway", "center", "offset", "curbside") and not (is_bridge or dir_mode == "eastbound"):
        cl_a, cl_b = proj(s0_all, 0.0), proj(s1_all, 0.0)
        dash_color = "#ffffff" if lane_style in ("busway", "center") else "#b9bcb5"
        layer_street.append(
            f'<line x1="{cl_a[0]:.2f}" y1="{cl_a[1]:.2f}" x2="{cl_b[0]:.2f}" y2="{cl_b[1]:.2f}" '
            f'stroke="{dash_color}" stroke-width="1.05" stroke-dasharray="9 8" opacity="0.88"/>'
        )

    # Concrete boarding islands for center & left_median
    for da, db in islands_d:
        for sv in (190, 440, 690, 910):
            layer_street.append(
                draw_box_iso(sv, (da + db) * 0.5, 42.0, abs(db - da), 0.0, 1.8, "#f7f7f4", "#d9dcd6", "#c4c7c0", "#444", 0.55)
            )

    # White zebra crosswalk bars
    for sv in crosswalk_sv:
        for d_bar in range(-18, 20, 4):
            zp = lane_poly(sv - 6.0, sv + 6.0, d_bar - 1.1, d_bar + 1.1)
            layer_street.append(f'<polygon points="{pts_str(zp)}" fill="#ffffff" opacity="0.86"/>')

    # Cars, Trees, Traffic Signal Masts, Buses (sorted along s + d)
    props: list[tuple[float, str]] = []

    # Cars in general traffic lanes
    car_ss = [45, 165, 295, 425, 560, 710, 845, 955]
    for ci, d_car in enumerate(car_d_positions):
        for sj, sv in enumerate(car_ss):
            if (ci + sj) % 2 == 0 and all(abs(sv - cw) > 22 for cw in crosswalk_sv):
                props.append((sv + d_car, draw_car(sv + (ci * 14 - 7), d_car)))

    # 3-4 Articulated Buses inside the orange lane
    if is_bridge or dir_mode == "eastbound":
        bus_specs = [(210, 15.6, 1), (505, 15.6, 1), (805, 15.6, 1)]
    else:
        d_neg, dir_neg = bus_d_positions[0]
        d_pos, dir_pos = bus_d_positions[1] if len(bus_d_positions) > 1 else (bus_d_positions[0][0], 1)
        bus_specs = [
            (225, d_pos, dir_pos),
            (375, d_neg, dir_neg),
            (695, d_pos, dir_pos),
            (865, d_neg, dir_neg),
        ]
    for bs, bd, bdir in bus_specs:
        props.append((bs + bd + 0.5, draw_articulated_bus(bs, bd, bdir)))

    # Minimalist street trees along both sidewalks
    for sv in range(-20, int(S_LEN) + 40, 82):
        if any(abs(sv - cw) < 18 for cw in crosswalk_sv):
            continue
        props.append((sv - SIDEWALK_OUTER_V + 3, draw_tree(sv, -SIDEWALK_OUTER_V + 2.8, r=5.2)))
        if (sv // 82) % 2 == 0:
            props.append((sv + SIDEWALK_OUTER_V - 2, draw_tree(sv + 26, SIDEWALK_OUTER_V - 2.5, r=4.8)))

    # Traffic signal masts at crosswalks
    for idx_cw, sv in enumerate(crosswalk_sv[:6]):
        if idx_cw % 2 == 0:
            props.append((sv - ROAD_HALF_V - 1.5, draw_signal_mast(sv + 9, -ROAD_HALF_V - 1.8)))
        else:
            props.append((sv + ROAD_HALF_V + 1.5, draw_signal_mast(sv - 9, ROAD_HALF_V + 1.8)))

    props.sort(key=lambda x: x[0])
    layer_props = ['<g id="street-props">', *(p for _, p in props), "</g>"]

    layer_front = ['<g id="front-buildings">', *(b for _, b in front_bldgs), "</g>"]

    # Deduplicate cross-street labels that repeat landmark names (e.g. Harlem River)
    lm_names_lower = {lm["name"].lower() for lm in landmarks}
    # Cross-street tick marks & rotated labels along lower-left edge (+d)
    label_d_start = SIDEWALK_OUTER_V + 6.0
    front_max_d = max((p[1] for b in bldgs_raw for p in b["ring_sd"] if p[1] > 0), default=0.0)
    front_max_dv = map_d(front_max_d) if front_bldgs else SIDEWALK_OUTER_V
    label_d_end = max(84.0, min(136.0, front_max_dv * 0.78)) if front_bldgs else 48.0
    # Push slightly outside front buildings near each street if needed
    layer_labels: list[str] = ['<g id="labels">']
    used_x_lbl: list[float] = []
    for st in label_streets:
        if st["name"].lower() in lm_names_lower:
            continue
        sv = st["s_v"]
        px1, py1 = proj(sv, label_d_start)
        px2, py2 = proj(sv, label_d_end)
        if used_x_lbl and abs(px2 - used_x_lbl[-1]) < 48:
            continue
        used_x_lbl.append(px2)
        layer_labels.append(
            f'<line x1="{px1:.2f}" y1="{py1:.2f}" x2="{px2:.2f}" y2="{py2:.2f}" '
            f'stroke="#a8aba4" stroke-width="0.75" stroke-dasharray="2.5 2.5"/>'
        )
        short_name = st["name"][:22]
        layer_labels.append(
            f'<text x="{px2 - 4:.2f}" y="{py2 + 5:.2f}" font-family="Plus Jakarta Sans, sans-serif" '
            f'font-size="10.5" font-weight="600" fill="#6b6e68" text-anchor="end" '
            f'transform="rotate({-THETA_DEG:.1f} {px2 - 4:.2f} {py2 + 5:.2f})" '
            f'style="paint-order:stroke;stroke:#ffffff;stroke-width:3.2px;">{html.escape(short_name)}</text>'
        )

    # Landmark labels (1–3 clean bold callouts lifted clearly above rooftops / water)
    placed_lm_pts: list[tuple[float, float]] = []
    for lm in landmarks[:3]:
        sv = map_s(lm["s_ft"])
        d_raw = lm.get("d_ft")
        if d_raw is not None:
            is_far = float(d_raw) < 0
        else:
            is_far = lm["side"] in ("right", "far", "top")
        dv = -185.0 if is_far else max(label_d_end - 8.0, 96.0)
        z_lbl = 68.0 if is_far else 0.0
        if is_bridge and "harlem river" in lm["name"].lower():
            if isinstance(ws, dict) and "s_start_ft" in ws and "s_end_ft" in ws:
                sv = (map_s(float(ws["s_start_ft"])) + map_s(float(ws["s_end_ft"]))) * 0.5
            else:
                sv = 500.0
            dv = 108.0
            z_lbl = 0.0
        lx, ly = proj(sv, dv, z_lbl)
        if any(math.hypot(lx - ox, ly - oy) < 75 for ox, oy in placed_lm_pts):
            continue
        placed_lm_pts.append((lx, ly))
        ax, ay = proj(sv, -SIDEWALK_OUTER_V - 10 if is_far else SIDEWALK_OUTER_V + 10, 0.0)
        if not (is_bridge and "harlem river" in lm["name"].lower()):
            layer_labels.append(
                f'<line x1="{ax:.2f}" y1="{ay:.2f}" x2="{lx:.2f}" y2="{ly + 5:.2f}" '
                f'stroke="#666666" stroke-width="0.68" opacity="0.55"/>'
            )
        layer_labels.append(
            f'<text x="{lx:.2f}" y="{ly:.2f}" font-family="Plus Jakarta Sans, sans-serif" '
            f'font-size="12.6" font-weight="800" fill="#181818" text-anchor="middle" '
            f'style="paint-order:stroke;stroke:#ffffff;stroke-width:4.5px;">{html.escape(lm["name"])}</text>'
        )

    # End-of-corridor direction arrow label placed cleanly in open space right of road apron
    end_dir_text = "Bronx-bound →" if is_bridge else f"To {s_end_name.split('/')[0].strip()[:18]} →"
    ex, ey = proj(S_LEN + APRON_AFTER + 6, SIDEWALK_OUTER_V + 20)
    layer_labels.append(
        f'<text x="{ex:.2f}" y="{ey:.2f}" font-family="Plus Jakarta Sans, sans-serif" '
        f'font-size="11.4" font-weight="700" fill="#222222" text-anchor="end" '
        f'transform="rotate({THETA_DEG:.1f} {ex:.2f} {ey:.2f})" '
        f'style="paint-order:stroke;stroke:#ffffff;stroke-width:3.5px;">{html.escape(end_dir_text)}</text>'
    )

    # Bottom angled dimension bracket pushed clearly past rotated cross-street labels (zero collision!)
    br_d = label_d_end + 102.0
    b0 = proj(0.0, br_d)
    b1 = proj(S_LEN, br_d)
    tick = 6.5
    tnx, tny = -COS_T * tick, SIN_T * tick
    bmx, bmy = (b0[0] + b1[0]) * 0.5, (b0[1] + b1[1]) * 0.5
    bracket_text = str(corridor.get("bracket_text") or f"Upgraded {corridor.get('treatment_short', 'bus lanes')}")
    layer_labels.append(
        f'<line x1="{b0[0]:.2f}" y1="{b0[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#222222" stroke-width="1.25"/>'
        f'<line x1="{b0[0] - tnx:.2f}" y1="{b0[1] - tny:.2f}" x2="{b0[0] + tnx:.2f}" y2="{b0[1] + tny:.2f}" stroke="#222222" stroke-width="1.25"/>'
        f'<line x1="{b1[0] - tnx:.2f}" y1="{b1[1] - tny:.2f}" x2="{b1[0] + tnx:.2f}" y2="{b1[1] + tny:.2f}" stroke="#222222" stroke-width="1.25"/>'
        f'<text x="{bmx:.2f}" y="{bmy + 17:.2f}" font-family="Plus Jakarta Sans, sans-serif" '
        f'font-size="13.0" font-weight="800" fill="#181818" text-anchor="middle" '
        f'transform="rotate({THETA_DEG:.1f} {bmx:.2f} {bmy + 17:.2f})" '
        f'style="paint-order:stroke;stroke:#ffffff;stroke-width:4.5px;">{html.escape(bracket_text)}</text>'
    )
    layer_labels.append("</g>")

    # Compute tight viewBox encompassing street, buildings, tall roofs, labels, and bracket
    sample_pts = [
        proj(-APRON_BEFORE, -SIDEWALK_OUTER_V),
        proj(S_LEN + APRON_AFTER + 18, -SIDEWALK_OUTER_V),
        proj(-APRON_BEFORE, br_d + 30),
        proj(S_LEN + APRON_AFTER + 18, br_d + 30),
    ]
    for b in bldgs_raw:
        ring_sd = b["ring_sd"]
        cs_ft = sum(p[0] for p in ring_sd) / len(ring_sd)
        if cs_ft < -0.10 * l_ft or cs_ft > 1.10 * l_ft:
            continue
        rv = [(map_s(s), map_d(d)) for s, d in ring_sd]
        cd_v = sum(p[1] for p in rv) / len(rv)
        if cd_v < -250.0 or cd_v > 145.0:
            continue
        zv = min(b["height_ft"], 220.0) * z_scale
        if cd_v >= 0:
            zv = min(zv, 34.0)
        for sv_p, dv_p in rv:
            sample_pts.append(proj(sv_p, dv_p, 0.0))
            sample_pts.append(proj(sv_p, dv_p, zv))
    for lm in landmarks[:3]:
        sv = map_s(lm["s_ft"])
        d_raw = lm.get("d_ft")
        is_far = (float(d_raw) < 0) if d_raw is not None else (lm["side"] in ("right", "far", "top"))
        dv = -185.0 if is_far else max(label_d_end - 8.0, 96.0)
        sample_pts.append(proj(sv, dv, 86.0 if is_far else 0.0))

    min_x = min(p[0] for p in sample_pts) - 50.0
    max_x = max(p[0] for p in sample_pts) + 50.0
    min_y = min(p[1] for p in sample_pts) - 30.0
    max_y = max(p[1] for p in sample_pts) + 32.0
    vb_w = max_x - min_x
    vb_h = max_y - min_y

    inner = "".join(layer_parks + layer_back + layer_river + layer_street + layer_props + layer_front + layer_labels)
    return (
        f'<svg id="iso-svg" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{min_x:.1f} {min_y:.1f} {vb_w:.1f} {vb_h:.1f}" '
        f'width="1116" height="670" preserveAspectRatio="xMidYMid meet">'
        f"{defs}{inner}</svg>"
    )


def format_hero_number(pct_faster: float | None) -> tuple[str, str]:
    if pct_faster is None or not math.isfinite(pct_faster):
        return "N/A", ""
    r = round(pct_faster)
    if r > 0:
        return f"+{r}%", "faster"
    if r < 0:
        return f"−{abs(r)}%", "slower"
    return "0%", "change"


def choose_headline_size(headline: str) -> int:
    max_line = max((len(line) for line in headline.splitlines()), default=15)
    if max_line <= 20:
        return 74
    if max_line <= 24:
        return 68
    if max_line <= 28:
        return 62
    return 56


def render_poster_html(
    corridor: dict[str, Any],
    metrics: dict[str, Any],
    iso_svg: str,
    for_svg_only: bool = False,
) -> str:
    headline = str(corridor.get("headline_p1") or corridor.get("corridor_title") or "")
    hl_size = choose_headline_size(headline)
    headline_html = "<br/>".join(html.escape(line) for line in headline.splitlines())

    length_mi = float(metrics.get("length_mi") or corridor.get("expected_mi") or 0.8)
    route_disp = str(corridor.get("route_display") or "").upper()
    kicker = f"{route_disp} BUSES ON THESE {length_mi:.1f} MILES"
    if abs(length_mi - 1.0) < 0.05:
        kicker = f"{route_disp} BUSES ON THIS {length_mi:.1f} MILE"
    elif str(corridor.get("slug")) == "washington_bridge":
        kicker = f"{route_disp} BUSES ON THIS {length_mi:.1f}-MILE BRIDGE"

    pct_faster = metrics.get("pct_faster")
    hero_num, hero_word = format_hero_number(pct_faster)
    pill_bg, pill_bold, pill_rest = goal_callout(pct_faster)
    badge_txt, badge_cls = corner_badge_text(corridor)

    yoy_label = str(corridor.get("yoy_label") or "")
    pre_n = (metrics.get("yoy_pre") or {}).get("n_trips")
    post_n = (metrics.get("yoy_post") or {}).get("n_trips")
    sample_note = f"{pre_n:,} pre / {post_n:,} post trips" if pre_n is not None and post_n is not None else ""
    treatment_cls = str(corridor.get("treatment_class") or "")

    pjs_url = f"file://{FONT_DIR / 'PlusJakartaSans.ttf'}"
    playfair_url = f"file://{FONT_DIR / 'PlayfairDisplay.ttf'}"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
  @font-face {{
    font-family: 'Plus Jakarta Sans';
    src: url('{pjs_url}') format('truetype');
    font-weight: 200 800;
    font-style: normal;
  }}
  @font-face {{
    font-family: 'Playfair Display';
    src: url('{playfair_url}') format('truetype');
    font-weight: 400 900;
    font-style: normal;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1200px;
    height: 1500px;
    background: #ffffff;
    overflow: hidden;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #111111;
    -webkit-font-smoothing: antialiased;
  }}
  .canvas {{
    width: 1200px;
    height: 1500px;
    padding: 58px 60px 44px 60px;
    display: flex;
    flex-direction: column;
    position: relative;
  }}
  .badge {{
    position: absolute;
    top: 62px;
    right: 60px;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.09em;
    padding: 6px 12px;
    border-radius: 3px;
    text-transform: uppercase;
  }}
  .badge-route {{
    background: #f2f2ef;
    color: #333333;
    border: 1px solid #d9dad4;
  }}
  .badge-bench {{
    background: #111111;
    color: #dce757;
  }}
  .badge-early {{
    background: #fde68a;
    color: #111111;
    border: 1px solid #e5c64b;
  }}
  .headline {{
    font-size: {hl_size}px;
    font-weight: 800;
    line-height: 1.03;
    letter-spacing: -0.028em;
    color: #111111;
    max-width: 960px;
    margin-bottom: 34px;
  }}
  .kicker {{
    font-size: 18px;
    font-weight: 800;
    letter-spacing: 0.085em;
    text-transform: uppercase;
    color: #1a1a1a;
    margin-bottom: 6px;
  }}
  .hero-kpi {{
    display: flex;
    align-items: baseline;
    gap: 18px;
    margin-top: -8px;
    margin-bottom: 30px;
    line-height: 0.96;
  }}
  .hero-num {{
    font-family: 'Playfair Display', Georgia, serif;
    font-size: 212px;
    font-weight: 400;
    letter-spacing: -0.035em;
    color: #111111;
    font-variant-numeric: lining-nums;
  }}
  .hero-word {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 58px;
    font-weight: 800;
    letter-spacing: -0.025em;
    color: #111111;
  }}
  .goal-row {{
    font-size: 35px;
    line-height: 1.25;
    color: #141414;
    font-weight: 500;
    margin-bottom: 18px;
  }}
  .goal-pill {{
    background: {pill_bg};
    color: #111111;
    font-weight: 800;
    padding: 3px 13px 4px 13px;
    margin-right: 6px;
    border-radius: 1px;
    display: inline-block;
  }}
  .iso-wrap {{
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0 -8px 8px -8px;
    min-height: 0;
  }}
  .iso-wrap svg {{
    width: 1116px;
    height: 670px;
    display: block;
    overflow: visible;
  }}
  .footer {{
    border-top: 1px solid #ecece8;
    padding-top: 14px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .footer-meta {{
    font-size: 14.8px;
    line-height: 1.35;
    color: #666666;
  }}
  .footer-bottom {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }}
  .footer-brand {{
    font-size: 19px;
    font-weight: 800;
    color: #111111;
    letter-spacing: -0.01em;
  }}
  .footer-right {{
    font-size: 15px;
    font-weight: 600;
    color: #777777;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="badge {badge_cls}">{html.escape(badge_txt)}</div>
    <h1 class="headline">{headline_html}</h1>
    <div class="kicker">{html.escape(kicker)}</div>
    <div class="hero-kpi">
      <span class="hero-num">{html.escape(hero_num)}</span>
      <span class="hero-word">{html.escape(hero_word)}</span>
    </div>
    <div class="goal-row">
      <span class="goal-pill">{html.escape(pill_bold)}</span><span>{html.escape(pill_rest)}</span>
    </div>
    <div class="iso-wrap">
      {iso_svg}
    </div>
    <div class="footer">
      <div class="footer-meta">{html.escape(yoy_label)} Source: authors’ analysis of bus GPS position records (Bus Observatory / NYC Bus Archive).</div>
      <div class="footer-bottom">
        <span class="footer-brand">Bronx Bus Upgrade Study</span>
        <span class="footer-right">{html.escape(treatment_cls)}{(' · ' + html.escape(sample_note)) if sample_note else ''}</span>
      </div>
    </div>
  </div>
</body>
</html>
"""


def build_standalone_poster_svg(corridor: dict[str, Any], metrics: dict[str, Any], iso_svg: str) -> str:
    """Emit a pure standalone 1200x1500 vector SVG containing header, KPI, iso scene, and footer."""
    headline = str(corridor.get("headline_p1") or corridor.get("corridor_title") or "")
    hl_size = choose_headline_size(headline)
    lines = headline.splitlines()

    length_mi = float(metrics.get("length_mi") or corridor.get("expected_mi") or 0.8)
    route_disp = str(corridor.get("route_display") or "").upper()
    kicker = f"{route_disp} BUSES ON THESE {length_mi:.1f} MILES"
    if abs(length_mi - 1.0) < 0.05:
        kicker = f"{route_disp} BUSES ON THIS {length_mi:.1f} MILE"
    elif str(corridor.get("slug")) == "washington_bridge":
        kicker = f"{route_disp} BUSES ON THIS {length_mi:.1f}-MILE BRIDGE"

    pct_faster = metrics.get("pct_faster")
    hero_num, hero_word = format_hero_number(pct_faster)
    pill_bg, pill_bold, pill_rest = goal_callout(pct_faster)
    yoy_label = str(corridor.get("yoy_label") or "")

    hl_tspans = []
    y0 = 122
    for i, ln in enumerate(lines):
        hl_tspans.append(f'<tspan x="60" y="{y0 + i * round(hl_size * 1.04)}">{html.escape(ln)}</tspan>')
    y_after_hl = y0 + (len(lines) - 1) * round(hl_size * 1.04) + 64
    y_hero = y_after_hl + 190
    y_pill = y_hero + 68
    pill_w = max(140, len(pill_bold) * 20 + 28)

    # Extract viewBox and inner markup of iso_svg
    vb_start = iso_svg.find('viewBox="') + 9
    vb_end = iso_svg.find('"', vb_start)
    vb_attr = iso_svg[vb_start:vb_end]
    body_start = iso_svg.find(">") + 1
    body_end = iso_svg.rfind("</svg>")
    iso_inner = iso_svg[body_start:body_end]

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1500" viewBox="0 0 1200 1500">
  <rect width="1200" height="1500" fill="#ffffff"/>
  <text font-family="Plus Jakarta Sans, sans-serif" font-size="{hl_size}" font-weight="800" fill="#111111" letter-spacing="-1.8">{"".join(hl_tspans)}</text>
  <text x="60" y="{y_after_hl}" font-family="Plus Jakarta Sans, sans-serif" font-size="18" font-weight="800" fill="#1a1a1a" letter-spacing="1.5">{html.escape(kicker)}</text>
  <text x="58" y="{y_hero}" font-family="Playfair Display, Georgia, serif" font-size="212" font-weight="400" fill="#111111" letter-spacing="-6">{html.escape(hero_num)} <tspan font-family="Plus Jakarta Sans, sans-serif" font-size="58" font-weight="800" letter-spacing="-1.5" dx="8">{html.escape(hero_word)}</tspan></text>
  <rect x="60" y="{y_pill - 34}" width="{pill_w}" height="46" rx="1" fill="{pill_bg}"/>
  <text x="{60 + 13}" y="{y_pill}" font-family="Plus Jakarta Sans, sans-serif" font-size="34" font-weight="800" fill="#111111">{html.escape(pill_bold)}</text>
  <text x="{60 + pill_w + 10}" y="{y_pill}" font-family="Plus Jakarta Sans, sans-serif" font-size="34" font-weight="500" fill="#141414">{html.escape(pill_rest)}</text>
  <svg x="52" y="720" width="1096" height="620" viewBox="{vb_attr}" preserveAspectRatio="xMidYMid meet">{iso_inner}</svg>
  <line x1="60" y1="1386" x2="1140" y2="1386" stroke="#ecece8" stroke-width="1"/>
  <text x="60" y="1418" font-family="Plus Jakarta Sans, sans-serif" font-size="16.5" fill="#666666">{html.escape(yoy_label)} Source: authors’ analysis of bus GPS position records.</text>
  <text x="60" y="1448" font-family="Plus Jakarta Sans, sans-serif" font-size="19" font-weight="800" fill="#111111">Bronx Bus Upgrade Study</text>
</svg>
"""


def render_html_to_png(html_path: Path, png_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 1500}, device_scale_factor=2)
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(150)
        page.screenshot(path=str(png_path), full_page=False)
        browser.close()


def render_corridor_poster1(
    slug: str,
    config_path: Path,
    geo_dir: Path,
    out_dir: Path,
) -> tuple[Path, Path]:
    with open(config_path) as f:
        cfg = json.load(f)
    corridor = {c["slug"]: c for c in cfg["corridors"]}[slug]

    with open(geo_dir / f"{slug}.json") as f:
        geo = json.load(f)

    corridor_out = out_dir / slug
    corridor_out.mkdir(parents=True, exist_ok=True)
    with open(corridor_out / "metrics.json") as f:
        metrics = json.load(f)

    iso_svg = build_isometric_svg(corridor, geo)
    svg_full = build_standalone_poster_svg(corridor, metrics, iso_svg)
    svg_path = corridor_out / "poster1_corridor.svg"
    svg_path.write_text(svg_full, encoding="utf-8")

    html_content = render_poster_html(corridor, metrics, iso_svg)
    tmp_html = corridor_out / "_poster1_render.html"
    tmp_html.write_text(html_content, encoding="utf-8")
    png_path = corridor_out / "poster1_corridor.png"
    try:
        render_html_to_png(tmp_html, png_path)
    finally:
        tmp_html.unlink(missing_ok=True)

    print(f"Rendered Poster 1 -> {svg_path} & {png_path}")
    return svg_path, png_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Poster 1 isometric corridor poster.")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--geo-dir", type=Path, default=DEFAULT_GEO_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    render_corridor_poster1(args.slug, args.config, args.geo_dir, args.out_dir)


if __name__ == "__main__":
    main()
