#!/usr/bin/env python3
"""Render Poster 2 (Stacked BEFORE / AFTER Marey bus trajectory chart).

CLI:
    python3 src/render_poster2_marey.py --slug <slug>

Writes:
    outputs/corridors/<slug>/poster2_trajectories.svg
    outputs/corridors/<slug>/poster2_trajectories.png  (2400x3000 px)
"""
from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

BASE_DIR = Path("/home/antigravity/bronx-bus-upgrades")
DEFAULT_CONFIG = BASE_DIR / "config" / "corridors.json"
DEFAULT_OUT_DIR = BASE_DIR / "outputs" / "corridors"
FONT_DIR = BASE_DIR / "assets" / "fonts"

FAST_COLOR = "rgba(208, 224, 52, 0.25)"
SLOW_COLOR = "rgba(238, 108, 69, 0.42)"
FAST_HEX = "#d0e034"
SLOW_HEX = "#ee6c45"


def format_threshold_num(thr: float) -> str:
    return str(int(thr)) if abs(thr - round(thr)) < 1e-6 else f"{thr:g}"


def format_pct_callout(pct: float | None) -> str:
    if pct is None or not math.isfinite(pct):
        return "—"
    if 0.0 < pct < 0.5:
        return "<1%"
    return f"{round(pct)}%"


def choose_x_axis(threshold_min: float, metrics: dict[str, Any], sample: dict[str, Any]) -> tuple[int, float]:
    """Return (max_labeled_tick_min, x_domain_max_min)."""
    p99_pre = (metrics.get("marey_pre") or {}).get("p99_travel_min")
    p99_post = (metrics.get("marey_post") or {}).get("p99_travel_min")
    vals = []
    if p99_pre is not None:
        vals.append(float(p99_pre))
    if p99_post is not None:
        vals.append(float(p99_post))
    if not vals:
        all_d = [float(tr["duration_min"]) for tr in sample.get("pre", []) + sample.get("post", [])]
        if all_d:
            vals.append(float(np.percentile(all_d, 99)))
    p99_max = max(vals) if vals else threshold_min * 2.5

    raw_max = max(threshold_min * 2.5, p99_max * 1.05)
    max_tick = int(math.ceil(raw_max / 5.0) * 5)
    max_tick = max(15, min(45, max_tick))
    # Extend domain 10% beyond last tick so giant % callout has breathing room
    x_domain = max_tick * 1.10
    return max_tick, x_domain


def build_panel_svg(
    panel_id: str,
    prefix_bold: str,
    date_label: str,
    trips: list[dict[str, Any]],
    pct_over: float | None,
    threshold_min: float,
    max_tick: int,
    x_domain: float,
    width: int = 1072,
    height: int = 418,
    vector_hex_opacity: bool = False,
) -> str:
    """Build one Marey panel SVG (eyebrow + plot + grid + polylines + callout + axis)."""
    pad_top = 38.0
    pad_bottom = 36.0
    plot_l = 0.0
    plot_r = float(width)
    plot_t = pad_top
    plot_b = float(height) - pad_bottom
    plot_w = plot_r - plot_l
    plot_h = plot_b - plot_t

    def sx(t_min: float) -> float:
        return plot_l + (t_min / x_domain) * plot_w

    def sy(frac: float) -> float:
        return plot_b - frac * plot_h

    thr_str = format_threshold_num(threshold_min)
    pct_str = format_pct_callout(pct_over)
    clip_id = f"clip-{panel_id}"
    fade_id = f"fade-{panel_id}"

    # Build gridlines & ticks
    ticks_svg: list[str] = []
    grid_svg: list[str] = []
    for tick in range(0, max_tick + 1, 5):
        tx = sx(tick)
        is_thr = abs(tick - threshold_min) < 1e-6
        if tick > 0 and not is_thr:
            grid_svg.append(
                f'<line x1="{tx:.2f}" y1="{plot_t:.2f}" x2="{tx:.2f}" y2="{plot_b:.2f}" '
                f'stroke="#e5e5e5" stroke-width="1.05"/>'
            )
        # Skip gray tick label if close to bold threshold label (e.g. '8 minutes' next to '10')
        if not is_thr and abs(tick - threshold_min) < max(2.2, 0.08 * x_domain):
            continue
        if is_thr:
            continue
        anchor = "start" if tick == 0 else "middle"
        ticks_svg.append(
            f'<text x="{tx:.2f}" y="{plot_b + 26:.2f}" font-family="Plus Jakarta Sans, sans-serif" '
            f'font-size="18.5" font-weight="500" fill="#666666" text-anchor="{anchor}">{tick}</text>'
        )

    # Vertical dotted threshold line & bold tick label
    thr_x = sx(threshold_min)
    thr_line = (
        f'<line x1="{thr_x:.2f}" y1="{plot_t:.2f}" x2="{thr_x:.2f}" y2="{plot_b:.2f}" '
        f'stroke="#111111" stroke-width="2.4" stroke-dasharray="1.8 6.8" stroke-linecap="round"/>'
    )
    thr_tick = (
        f'<text x="{thr_x:.2f}" y="{plot_b + 26:.2f}" font-family="Plus Jakarta Sans, sans-serif" '
        f'font-size="18.5" font-weight="800" fill="#111111" text-anchor="middle">{html.escape(thr_str)} minutes</text>'
    )

    # Fast trips underneath, slow trips on top
    fast_paths: list[str] = []
    slow_paths: list[str] = []
    for tr in trips:
        pts = tr.get("points") or []
        if len(pts) < 2:
            continue
        coords = " ".join(f"{sx(float(t)):.1f},{sy(float(f)):.1f}" for t, f in pts)
        if tr.get("is_slow") or float(tr.get("duration_min", 0.0)) > threshold_min:
            slow_paths.append(f'<polyline points="{coords}"/>')
        else:
            fast_paths.append(f'<polyline points="{coords}"/>')

    if vector_hex_opacity:
        fast_g = (
            f'<g fill="none" stroke="{FAST_HEX}" stroke-opacity="0.25" '
            f'stroke-width="1.1" stroke-linejoin="round" stroke-linecap="round">'
            + "".join(fast_paths)
            + "</g>"
        )
        slow_g = (
            f'<g fill="none" stroke="{SLOW_HEX}" stroke-opacity="0.42" '
            f'stroke-width="1.15" stroke-linejoin="round" stroke-linecap="round">'
            + "".join(slow_paths)
            + "</g>"
        )
    else:
        fast_g = (
            f'<g fill="none" stroke="{FAST_COLOR}" '
            f'stroke-width="1.1" stroke-linejoin="round" stroke-linecap="round">'
            + "".join(fast_paths)
            + "</g>"
        )
        slow_g = (
            f'<g fill="none" stroke="{SLOW_COLOR}" '
            f'stroke-width="1.15" stroke-linejoin="round" stroke-linecap="round">'
            + "".join(slow_paths)
            + "</g>"
        )

    # Soft white radial/linear fade behind right callout so giant serif % is always crisp
    callout_cx = plot_r - 120.0
    callout_cy = plot_t + plot_h * 0.50
    callout_r = 165.0

    # Ensure callout sits clearly right of threshold line
    callout_x = plot_r - 2.0
    num_y = plot_t + plot_h * 0.54
    sub_y = num_y + 46.0

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <clipPath id="{clip_id}">
      <rect x="{plot_l:.1f}" y="{plot_t:.1f}" width="{plot_w:.1f}" height="{plot_h:.1f}"/>
    </clipPath>
    <radialGradient id="{fade_id}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>
      <stop offset="60%" stop-color="#ffffff" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0.0"/>
    </radialGradient>
  </defs>
  <text x="0" y="23" font-family="Plus Jakarta Sans, sans-serif" font-size="18.5" letter-spacing="0.9">
    <tspan font-weight="800" fill="#111111">{html.escape(prefix_bold)}</tspan>
    <tspan font-weight="500" fill="#666666" dx="6">{html.escape(date_label)}</tspan>
  </text>
  <text x="{plot_r:.1f}" y="23" font-family="Plus Jakarta Sans, sans-serif" font-size="18.5" font-weight="500" fill="#666666" text-anchor="end">End of the stretch</text>
  {"".join(grid_svg)}
  <g clip-path="url(#{clip_id})">
    {fast_g}
    {slow_g}
  </g>
  {thr_line}
  <line x1="{plot_l:.1f}" y1="{plot_t:.1f}" x2="{plot_r:.1f}" y2="{plot_t:.1f}" stroke="#222222" stroke-width="1.5"/>
  <line x1="{plot_l:.1f}" y1="{plot_b:.1f}" x2="{plot_r:.1f}" y2="{plot_b:.1f}" stroke="#222222" stroke-width="1.5"/>
  <text x="{plot_r:.1f}" y="{plot_b - 12:.1f}" font-family="Plus Jakarta Sans, sans-serif" font-size="18.5" font-weight="500" fill="#666666" text-anchor="end" style="paint-order:stroke;stroke:#ffffff;stroke-width:5px;">Start of the stretch</text>
  <ellipse cx="{callout_cx:.1f}" cy="{callout_cy:.1f}" rx="{callout_r:.1f}" ry="118" fill="url(#{fade_id})" clip-path="url(#{clip_id})"/>
  <text x="{callout_x:.1f}" y="{num_y:.1f}" font-family="Playfair Display, Georgia, serif" font-size="146" font-weight="400" fill="#111111" text-anchor="end" letter-spacing="-4" style="font-variant-numeric: lining-nums tabular-nums;">{html.escape(pct_str)}</text>
  <text x="{callout_x:.1f}" y="{sub_y:.1f}" font-family="Plus Jakarta Sans, sans-serif" font-size="25" font-weight="800" fill="#111111" text-anchor="end" letter-spacing="-0.4">took over {html.escape(thr_str)} minutes</text>
  {"".join(ticks_svg)}
  {thr_tick}
</svg>"""


def choose_headline_p2_size(line1: str, line2: str) -> int:
    m = max(len(line1), len(line2))
    if m <= 25:
        return 66
    if m <= 30:
        return 60
    return 54


def render_poster2_html(
    corridor: dict[str, Any],
    metrics: dict[str, Any],
    sample: dict[str, Any],
    panel_before_svg: str,
    panel_after_svg: str,
) -> str:
    pre_trips = sample.get("pre") or []
    post_trips = sample.get("post") or []
    total_lines = len(pre_trips) + len(post_trips)
    place = str(corridor.get("headline_p2_place") or corridor.get("corridor_short") or "")
    hl_l1 = f"{total_lines:,} bus trips down the"
    hl_l2 = f"same stretch of {place}"
    hl_size = choose_headline_p2_size(hl_l1, hl_l2)

    route_disp = str(corridor.get("route_display") or "")
    length_mi = float(metrics.get("length_mi") or corridor.get("expected_mi") or 0.8)
    thr_str = format_threshold_num(float(corridor["threshold_min"]))

    start_name = str(corridor.get("start_name") or "")
    end_name = str(corridor.get("end_name") or "")
    dir_label = str(corridor.get("direction_label") or "both directions")
    hours_label = str(corridor.get("hours_label") or "weekdays 6 a.m.–8 p.m.").rstrip(".")
    before_dates = str(corridor.get("marey_before_dates") or "")
    after_dates = str(corridor.get("marey_after_dates") or "")
    n_tot_pre = int(sample.get("n_marey_pre_total") or (metrics.get("marey_pre") or {}).get("n_trips") or 0)
    n_tot_post = int(sample.get("n_marey_post_total") or (metrics.get("marey_post") or {}).get("n_trips") or 0)

    pjs_url = f"file://{FONT_DIR / 'PlusJakartaSans.ttf'}"
    playfair_url = f"file://{FONT_DIR / 'PlayfairDisplay.ttf'}"

    extra_note = ""
    if "early post" in str(corridor.get("note") or "").lower():
        extra_note = " Early post-launch read."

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
    padding: 58px 64px 44px 64px;
    display: flex;
    flex-direction: column;
  }}
  .headline {{
    font-size: {hl_size}px;
    font-weight: 800;
    line-height: 1.05;
    letter-spacing: -0.026em;
    color: #111111;
    margin-bottom: 18px;
  }}
  .subtitle {{
    font-size: 27px;
    line-height: 1.42;
    color: #555555;
    font-weight: 400;
    margin-bottom: 34px;
    max-width: 1050px;
  }}
  .orange-pill {{
    background: #f2855e;
    color: #111111;
    font-weight: 800;
    padding: 2px 10px 3px 10px;
    border-radius: 1px;
    white-space: nowrap;
  }}
  .panels {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 26px;
    margin-bottom: 24px;
  }}
  .panel svg {{
    width: 1072px;
    height: 418px;
    display: block;
  }}
  .footer {{
    border-top: 1px solid #ecece8;
    padding-top: 15px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .footer-meta {{
    font-size: 16.5px;
    line-height: 1.42;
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
    <h1 class="headline">{html.escape(hl_l1)}<br/>{html.escape(hl_l2)}</h1>
    <div class="subtitle">
      Each line is one real {html.escape(route_disp)} trip over about {length_mi:.1f} miles. Steep is fast, flat is stuck.
      <span class="orange-pill">Orange trips took more than {html.escape(thr_str)} minutes.</span>
    </div>
    <div class="panels">
      <div class="panel">{panel_before_svg}</div>
      <div class="panel">{panel_after_svg}</div>
    </div>
    <div class="footer">
      <div class="footer-meta">
        {html.escape(route_disp)}, {html.escape(start_name)} to {html.escape(end_name)}, {html.escape(dir_label)}, {html.escape(hours_label)}.
        Lines: {len(pre_trips):,} random trips with complete records from {html.escape(before_dates)}, {len(post_trips):,} from {html.escape(after_dates)}.<br/>
        Percentages: all {n_tot_pre:,} trips before and {n_tot_post:,} after.{html.escape(extra_note)} Source: authors’ analysis of bus GPS position records.
      </div>
      <div class="footer-bottom">
        <span class="footer-brand">Bronx Bus Upgrade Study</span>
        <span class="footer-right">{html.escape(str(corridor.get("treatment_class") or ""))}</span>
      </div>
    </div>
  </div>
</body>
</html>
"""


def build_standalone_poster2_svg(
    corridor: dict[str, Any],
    metrics: dict[str, Any],
    sample: dict[str, Any],
    panel_before_svg: str,
    panel_after_svg: str,
) -> str:
    pre_trips = sample.get("pre") or []
    post_trips = sample.get("post") or []
    total_lines = len(pre_trips) + len(post_trips)
    place = str(corridor.get("headline_p2_place") or corridor.get("corridor_short") or "")
    hl_l1 = f"{total_lines:,} bus trips down the"
    hl_l2 = f"same stretch of {place}"
    hl_size = choose_headline_p2_size(hl_l1, hl_l2)

    route_disp = str(corridor.get("route_display") or "")
    length_mi = float(metrics.get("length_mi") or corridor.get("expected_mi") or 0.8)
    thr_str = format_threshold_num(float(corridor["threshold_min"]))
    start_name = str(corridor.get("start_name") or "")
    end_name = str(corridor.get("end_name") or "")
    dir_label = str(corridor.get("direction_label") or "both directions")
    hours_label = str(corridor.get("hours_label") or "weekdays 6 a.m.–8 p.m.").rstrip(".")
    before_dates = str(corridor.get("marey_before_dates") or "")
    after_dates = str(corridor.get("marey_after_dates") or "")
    n_tot_pre = int(sample.get("n_marey_pre_total") or 0)
    n_tot_post = int(sample.get("n_marey_post_total") or 0)

    def inner_of(svg_str: str) -> str:
        s = svg_str.find(">") + 1
        e = svg_str.rfind("</svg>")
        return svg_str[s:e]

    pill_text = f"Orange trips took more than {thr_str} minutes."
    pill_w = max(460, len(pill_text) * 14.5 + 24)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1500" viewBox="0 0 1200 1500">
  <rect width="1200" height="1500" fill="#ffffff"/>
  <text font-family="Plus Jakarta Sans, sans-serif" font-size="{hl_size}" font-weight="800" fill="#111111" letter-spacing="-1.6">
    <tspan x="64" y="118">{html.escape(hl_l1)}</tspan>
    <tspan x="64" y="{118 + round(hl_size * 1.05)}">{html.escape(hl_l2)}</tspan>
  </text>
  <text x="64" y="242" font-family="Plus Jakarta Sans, sans-serif" font-size="26" fill="#555555">Each line is one real {html.escape(route_disp)} trip over about {length_mi:.1f} miles. Steep is fast,</text>
  <text x="64" y="282" font-family="Plus Jakarta Sans, sans-serif" font-size="26" fill="#555555">flat is stuck.</text>
  <rect x="234" y="254" width="{pill_w:.0f}" height="38" rx="1" fill="#f2855e"/>
  <text x="244" y="282" font-family="Plus Jakarta Sans, sans-serif" font-size="25" font-weight="800" fill="#111111">{html.escape(pill_text)}</text>
  <svg x="64" y="330" width="1072" height="418" viewBox="0 0 1072 418">{inner_of(panel_before_svg)}</svg>
  <svg x="64" y="810" width="1072" height="418" viewBox="0 0 1072 418">{inner_of(panel_after_svg)}</svg>
  <line x1="64" y1="1332" x2="1136" y2="1332" stroke="#ecece8" stroke-width="1"/>
  <text x="64" y="1364" font-family="Plus Jakarta Sans, sans-serif" font-size="16" fill="#666666">{html.escape(route_disp)}, {html.escape(start_name)} to {html.escape(end_name)}, {html.escape(dir_label)}, {html.escape(hours_label)}. Lines: {len(pre_trips):,} random trips from {html.escape(before_dates)}, {len(post_trips):,} from {html.escape(after_dates)}.</text>
  <text x="64" y="1390" font-family="Plus Jakarta Sans, sans-serif" font-size="16" fill="#666666">Percentages: all {n_tot_pre:,} trips before and {n_tot_post:,} after. Source: authors’ analysis of bus GPS position records.</text>
  <text x="64" y="1434" font-family="Plus Jakarta Sans, sans-serif" font-size="19" font-weight="800" fill="#111111">Bronx Bus Upgrade Study</text>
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


def render_corridor_poster2(slug: str, config_path: Path, out_dir: Path) -> tuple[Path, Path]:
    with open(config_path) as f:
        cfg = json.load(f)
    corridor = {c["slug"]: c for c in cfg["corridors"]}[slug]

    corridor_out = out_dir / slug
    with open(corridor_out / "metrics.json") as f:
        metrics = json.load(f)
    with open(corridor_out / "trajectories_sample.json") as f:
        sample = json.load(f)

    thr = float(corridor["threshold_min"])
    max_tick, x_domain = choose_x_axis(thr, metrics, sample)

    before_lbl = str(corridor.get("marey_before_label") or "")
    after_lbl = str(corridor.get("marey_after_label") or "")
    treatment_short = str(corridor.get("treatment_short") or "the upgrade").upper()
    before_prefix = f"BEFORE THE {treatment_short}" if len(f"BEFORE THE {treatment_short}") <= 24 else "BEFORE"
    after_prefix = "AFTER"

    pct_pre = (metrics.get("marey_pre") or {}).get("pct_over_threshold")
    pct_post = (metrics.get("marey_post") or {}).get("pct_over_threshold")

    panel_before_vec = build_panel_svg(
        "before", before_prefix, before_lbl, sample.get("pre") or [], pct_pre, thr, max_tick, x_domain, vector_hex_opacity=True
    )
    panel_after_vec = build_panel_svg(
        "after", after_prefix, after_lbl, sample.get("post") or [], pct_post, thr, max_tick, x_domain, vector_hex_opacity=True
    )
    svg_full = build_standalone_poster2_svg(corridor, metrics, sample, panel_before_vec, panel_after_vec)
    svg_path = corridor_out / "poster2_trajectories.svg"
    svg_path.write_text(svg_full, encoding="utf-8")

    panel_before_html = build_panel_svg(
        "before", before_prefix, before_lbl, sample.get("pre") or [], pct_pre, thr, max_tick, x_domain, vector_hex_opacity=False
    )
    panel_after_html = build_panel_svg(
        "after", after_prefix, after_lbl, sample.get("post") or [], pct_post, thr, max_tick, x_domain, vector_hex_opacity=False
    )
    html_content = render_poster2_html(corridor, metrics, sample, panel_before_html, panel_after_html)
    tmp_html = corridor_out / "_poster2_render.html"
    tmp_html.write_text(html_content, encoding="utf-8")
    png_path = corridor_out / "poster2_trajectories.png"
    try:
        render_html_to_png(tmp_html, png_path)
    finally:
        tmp_html.unlink(missing_ok=True)

    print(f"Rendered Poster 2 (x_max={max_tick}m) -> {svg_path} & {png_path}")
    return svg_path, png_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Poster 2 Marey trajectory chart.")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    render_corridor_poster2(args.slug, args.config, args.out_dir)


if __name__ == "__main__":
    main()
