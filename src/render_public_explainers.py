#!/usr/bin/env python3
"""Render the 3 public explainer graphics & maps for the Bronx Bus Upgrade Study.

Outputs:
  - outputs/figures/explainer_4_street_designs.{svg,png}  (2400x1600 px)
  - outputs/figures/explainer_bronx_map.{svg,png}         (2400x2100 px)
  - outputs/figures/explainer_how_to_read.{svg,png}       (2400x1350 px)
  - outputs/public/explainers_webp_b64.json               (width=1100, q=82, method=6)
  - Copies of the 3 PNGs into the session artifacts posters/ directory.
"""
from __future__ import annotations

import base64
import html
import io
import json
import math
import shutil
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import sync_playwright

BASE_DIR = Path("/home/antigravity/bronx-bus-upgrades")
DATA_PATH = BASE_DIR / "outputs" / "public" / "public_story_data.json"
FONT_DIR = BASE_DIR / "assets" / "fonts"
FIG_DIR = BASE_DIR / "outputs" / "figures"
PUB_DIR = BASE_DIR / "outputs" / "public"
POSTERS_COPY_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/"
    "jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters"
)
BX36_P1 = BASE_DIR / "outputs" / "corridors" / "bx36_tremont_busway" / "poster1_corridor.png"
BX36_P2 = BASE_DIR / "outputs" / "corridors" / "bx36_tremont_busway" / "poster2_trajectories.png"

# Editorial palette (Vital City / warm paper aesthetic)
BG_PAPER = "#FAF6F0"
CARD_BG = "#FFFDF9"
INK = "#18181B"
SLATE = "#57534E"
MUTED = "#78716C"
BORDER = "#E5DEC9"
BORDER_STRONG = "#D6CEB8"
EMERALD = "#0F766E"
GREEN = "#15803D"
AMBER = "#D97706"
AMBER_TEXT = "#B45309"
ORANGE = "#C2410C"
NAVY = "#1E3A5F"
BUS_RED = "#B8423A"
BUS_RED_DARK = "#9A342E"
ASPHALT = "#4B5563"
ASPHALT_DARK = "#374151"
SIDEWALK = "#DDD7CC"
SIDEWALK_EDGE = "#BFB7A8"
WATER = "#DCE7EC"
BORO_OTHER = "#EFECE6"
BORO_BRONX = "#FFFDF9"
MTA_BLUE = "#0039A6"


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def image_to_webp_b64(img_path: Path, width: int, quality: int = 82, method: int = 6) -> tuple[str, int]:
    """Resize PNG to target width preserving aspect ratio and encode as WebP data URI."""
    with Image.open(img_path) as im:
        im = im.convert("RGB")
        if im.width != width:
            h = round(im.height * (width / im.width))
            im = im.resize((width, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="WEBP", quality=quality, method=method)
        raw = buf.getvalue()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/webp;base64,{b64}", len(raw)


def font_face_css() -> str:
    pjs = (FONT_DIR / "PlusJakartaSans.ttf").resolve().as_uri()
    pf = (FONT_DIR / "PlayfairDisplay.ttf").resolve().as_uri()
    inter = (FONT_DIR / "Inter.ttf").resolve().as_uri()
    return f"""
    @font-face {{
      font-family: 'Plus Jakarta Sans';
      src: url('{pjs}') format('truetype');
      font-weight: 200 800;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Playfair Display';
      src: url('{pf}') format('truetype');
      font-weight: 400 900;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Inter';
      src: url('{inter}') format('truetype');
      font-weight: 100 900;
      font-style: normal;
    }}
    """


def wrap_svg_html(svg_markup: str, width: int, height: int) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  {font_face_css()}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: {BG_PAPER};
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  svg {{
    display: block;
    width: {width}px;
    height: {height}px;
  }}
  .pf {{
    font-family: 'Playfair Display', Georgia, serif;
    font-variant-numeric: lining-nums tabular-nums;
    font-feature-settings: "lnum" 1, "tnum" 1;
  }}
  .ui {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-variant-numeric: lining-nums tabular-nums;
  }}
</style>
</head>
<body>
{svg_markup}
</body>
</html>"""


def svg_defs_common() -> str:
    return f"""
  <defs>
    <filter id="cardShadow" x="-4%" y="-4%" width="108%" height="114%">
      <feDropShadow dx="0" dy="3" stdDeviation="6" flood-color="#18181B" flood-opacity="0.06"/>
    </filter>
    <filter id="pillShadow" x="-8%" y="-12%" width="116%" height="132%">
      <feDropShadow dx="0" dy="1.5" stdDeviation="2.5" flood-color="#18181B" flood-opacity="0.10"/>
    </filter>
    <filter id="posterShadow" x="-6%" y="-4%" width="112%" height="110%">
      <feDropShadow dx="0" dy="6" stdDeviation="10" flood-color="#18181B" flood-opacity="0.14"/>
    </filter>
    <filter id="bxGlow" x="-4%" y="-4%" width="108%" height="110%">
      <feDropShadow dx="0" dy="2" stdDeviation="5" flood-color="#18181B" flood-opacity="0.10"/>
    </filter>
    <pattern id="redStripe" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="12" height="12" fill="{BUS_RED}"/>
      <line x1="0" y1="0" x2="0" y2="12" stroke="#9F352E" stroke-width="2" opacity="0.35"/>
    </pattern>
    <pattern id="hatchBlocked" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
      <rect width="8" height="8" fill="{BUS_RED}"/>
      <line x1="0" y1="0" x2="0" y2="8" stroke="#7F1D1D" stroke-width="2.4" opacity="0.55"/>
    </pattern>
    <marker id="arrEmerald" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{EMERALD}"/>
    </marker>
    <marker id="arrOrange" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{ORANGE}"/>
    </marker>
    <marker id="arrInk" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="5.8" markerHeight="5.8" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{INK}"/>
    </marker>
    <marker id="arrAmber" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="5.8" markerHeight="5.8" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{AMBER_TEXT}"/>
    </marker>
    <marker id="arrSlate" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
      <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="{SLATE}"/>
    </marker>
    <style>
      .pf {{
        font-family: 'Playfair Display', Georgia, serif;
        font-variant-numeric: lining-nums tabular-nums;
        font-feature-settings: "lnum" 1, "tnum" 1;
      }}
      .ui {{
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
        font-variant-numeric: lining-nums tabular-nums;
      }}
    </style>
  </defs>
"""


# ---------------------------------------------------------------------------
# Graphic 1: 4 Street Designs Cross-Section Explainer (1200x800 -> 2400x1600)
# ---------------------------------------------------------------------------

def draw_building_facade(x: float, y: float, w: float, h: float, wall: str, awning: str) -> str:
    """Simple crisp Bronx storefront facade edge flanking the street cross-section."""
    wins = []
    cols = max(1, int(w // 18))
    rows = 3
    pw = (w - 8) / cols
    for r in range(rows):
        wy = y + 8 + r * 20
        if wy + 13 > y + h - 32:
            break
        for c in range(cols):
            wx = x + 5 + c * pw
            wins.append(
                f'<rect x="{wx:.1f}" y="{wy:.1f}" width="{max(6, pw-5):.1f}" height="12" rx="1" fill="#64748B" opacity="0.28"/>'
                f'<rect x="{wx:.1f}" y="{wy+11:.1f}" width="{max(6, pw-5):.1f}" height="2" fill="#9CA3AF" opacity="0.5"/>'
            )
    # Ground floor storefront window + awning
    sf_y = y + h - 26
    return (
        f'<g>'
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{wall}" stroke="#BFB6A8" stroke-width="0.9"/>'
        f'<rect x="{x-1:.1f}" y="{y:.1f}" width="{w+2:.1f}" height="4" fill="#A8A29E"/>'
        f'{"".join(wins)}'
        f'<rect x="{x+3:.1f}" y="{sf_y:.1f}" width="{max(6, w-6):.1f}" height="26" fill="#475569" opacity="0.22"/>'
        f'<rect x="{x+2:.1f}" y="{sf_y-5:.1f}" width="{max(8, w-4):.1f}" height="6" rx="1" fill="{awning}"/>'
        f'</g>'
    )


def draw_mta_bus(cx: float, road_y: float, route_label: str = "Bx36", badge_color: str = EMERALD, scale: float = 1.0) -> str:
    """Front-facing high-detail NYC MTA bus silhouette grounded at road_y."""
    w, h = 50 * scale, 54 * scale
    x = cx - w / 2
    y = road_y - h - 5 * scale
    return f"""
    <g>
      <!-- Ground shadow -->
      <ellipse cx="{cx:.1f}" cy="{road_y+1:.1f}" rx="{w*0.54:.1f}" ry="{3.5*scale:.1f}" fill="#111827" opacity="0.34"/>
      <!-- Wheels -->
      <rect x="{x+4*scale:.1f}" y="{road_y-9*scale:.1f}" width="{9*scale:.1f}" height="{10*scale:.1f}" rx="{2*scale:.1f}" fill="#18181B"/>
      <rect x="{x+w-13*scale:.1f}" y="{road_y-9*scale:.1f}" width="{9*scale:.1f}" height="{10*scale:.1f}" rx="{2*scale:.1f}" fill="#18181B"/>
      <!-- Side mirrors -->
      <rect x="{x-4*scale:.1f}" y="{y+16*scale:.1f}" width="{3.5*scale:.1f}" height="{9*scale:.1f}" rx="1" fill="#27272A"/>
      <rect x="{x+w+0.5*scale:.1f}" y="{y+16*scale:.1f}" width="{3.5*scale:.1f}" height="{9*scale:.1f}" rx="1" fill="#27272A"/>
      <line x1="{x-1*scale:.1f}" y1="{y+18*scale:.1f}" x2="{x+1*scale:.1f}" y2="{y+18*scale:.1f}" stroke="#27272A" stroke-width="{1.2*scale:.1f}"/>
      <line x1="{x+w-1*scale:.1f}" y1="{y+18*scale:.1f}" x2="{x+w+1*scale:.1f}" y2="{y+18*scale:.1f}" stroke="#27272A" stroke-width="{1.2*scale:.1f}"/>
      <!-- Bus body -->
      <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{5*scale:.1f}" fill="#F8FAFC" stroke="#1E293B" stroke-width="{1.2*scale:.1f}"/>
      <!-- Roof AC hump -->
      <rect x="{x+11*scale:.1f}" y="{y-3.5*scale:.1f}" width="{28*scale:.1f}" height="{4.5*scale:.1f}" rx="{2*scale:.1f}" fill="#CBD5E1" stroke="#64748B" stroke-width="0.7"/>
      <!-- Destination LED banner -->
      <rect x="{x+5*scale:.1f}" y="{y+4.5*scale:.1f}" width="{w-10*scale:.1f}" height="{8.5*scale:.1f}" rx="1.5" fill="#18181B"/>
      <text x="{cx:.1f}" y="{y+11*scale:.1f}" text-anchor="middle" class="ui" font-size="{6.8*scale:.1f}" font-weight="800" fill="#FDE047" letter-spacing="0.2">{esc(route_label)}</text>
      <!-- Windshield -->
      <rect x="{x+4*scale:.1f}" y="{y+15*scale:.1f}" width="{w-8*scale:.1f}" height="{19*scale:.1f}" rx="2" fill="#334155"/>
      <path d="M {x+7*scale:.1f} {y+17*scale:.1f} L {x+20*scale:.1f} {y+17*scale:.1f} L {x+10*scale:.1f} {y+31*scale:.1f} L {x+7*scale:.1f} {y+31*scale:.1f} Z" fill="#94A3B8" opacity="0.28"/>
      <!-- Classic MTA blue beltline -->
      <rect x="{x+0.8*scale:.1f}" y="{y+36*scale:.1f}" width="{w-1.6*scale:.1f}" height="{8.5*scale:.1f}" fill="{MTA_BLUE}"/>
      <rect x="{x+0.8*scale:.1f}" y="{y+35*scale:.1f}" width="{w-1.6*scale:.1f}" height="{1.8*scale:.1f}" fill="#38BDF8"/>
      <!-- Headlights + bumper -->
      <rect x="{x+5*scale:.1f}" y="{y+46*scale:.1f}" width="{8*scale:.1f}" height="{4*scale:.1f}" rx="1" fill="#FEF08A" stroke="#CA8A04" stroke-width="0.6"/>
      <rect x="{x+w-13*scale:.1f}" y="{y+46*scale:.1f}" width="{8*scale:.1f}" height="{4*scale:.1f}" rx="1" fill="#FEF08A" stroke="#CA8A04" stroke-width="0.6"/>
      <rect x="{x+18*scale:.1f}" y="{y+46.5*scale:.1f}" width="{14*scale:.1f}" height="{3*scale:.1f}" rx="0.8" fill="#1E293B"/>
      <rect x="{x-1*scale:.1f}" y="{y+51*scale:.1f}" width="{w+2*scale:.1f}" height="{3.5*scale:.1f}" rx="1.2" fill="#27272A"/>
      <!-- Small top status dot -->
      <circle cx="{cx:.1f}" cy="{y-3.5*scale:.1f}" r="0" fill="{badge_color}"/>
    </g>"""


def draw_delivery_truck(cx: float, road_y: float, scale: float = 1.0, hazard: bool = True, accent: str = ORANGE) -> str:
    """Front-facing box delivery van with blinking amber hazard flashers."""
    w, h = 44 * scale, 50 * scale
    x = cx - w / 2
    y = road_y - h - 5 * scale
    hazards = ""
    if hazard:
        hazards = f"""
        <circle cx="{x+6.5*scale:.1f}" cy="{y+42*scale:.1f}" r="{5.5*scale:.1f}" fill="#F59E0B" opacity="0.32"/>
        <circle cx="{x+w-6.5*scale:.1f}" cy="{y+42*scale:.1f}" r="{5.5*scale:.1f}" fill="#F59E0B" opacity="0.32"/>
        <circle cx="{x+6.5*scale:.1f}" cy="{y+42*scale:.1f}" r="{2.8*scale:.1f}" fill="#F59E0B"/>
        <circle cx="{x+w-6.5*scale:.1f}" cy="{y+42*scale:.1f}" r="{2.8*scale:.1f}" fill="#F59E0B"/>
        <!-- Subtle blink rays above roof -->
        <path d="M {cx-11*scale:.1f} {y-4*scale:.1f} L {cx-14*scale:.1f} {y-8*scale:.1f} M {cx+11*scale:.1f} {y-4*scale:.1f} L {cx+14*scale:.1f} {y-8*scale:.1f} M {cx:.1f} {y-5*scale:.1f} L {cx:.1f} {y-9.5*scale:.1f}" stroke="#D97706" stroke-width="{1.6*scale:.1f}" stroke-linecap="round"/>
        """
    return f"""
    <g>
      <ellipse cx="{cx:.1f}" cy="{road_y+1:.1f}" rx="{w*0.54:.1f}" ry="{3.2*scale:.1f}" fill="#111827" opacity="0.32"/>
      <!-- Tires -->
      <rect x="{x+3*scale:.1f}" y="{road_y-8*scale:.1f}" width="{8*scale:.1f}" height="{9*scale:.1f}" rx="1.8" fill="#18181B"/>
      <rect x="{x+w-11*scale:.1f}" y="{road_y-8*scale:.1f}" width="{8*scale:.1f}" height="{9*scale:.1f}" rx="1.8" fill="#18181B"/>
      <!-- Tall cargo box -->
      <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h-18*scale:.1f}" rx="{2.5*scale:.1f}" fill="#FFFBEB" stroke="#78350F" stroke-width="{1.1*scale:.1f}"/>
      <rect x="{x+0.8*scale:.1f}" y="{y+13*scale:.1f}" width="{w-1.6*scale:.1f}" height="{6*scale:.1f}" fill="{accent}"/>
      <text x="{cx:.1f}" y="{y+9.5*scale:.1f}" text-anchor="middle" class="ui" font-size="{5.8*scale:.1f}" font-weight="800" fill="#78350F" letter-spacing="0.4">DELIVERY</text>
      <!-- Lower cab -->
      <rect x="{x+2.5*scale:.1f}" y="{y+22*scale:.1f}" width="{w-5*scale:.1f}" height="{28*scale:.1f}" rx="{3*scale:.1f}" fill="#E7E5E4" stroke="#57534E" stroke-width="{1.0*scale:.1f}"/>
      <rect x="{x+6*scale:.1f}" y="{y+25*scale:.1f}" width="{w-12*scale:.1f}" height="{12*scale:.1f}" rx="1.5" fill="#475569"/>
      <rect x="{x+14*scale:.1f}" y="{y+40*scale:.1f}" width="{16*scale:.1f}" height="{5*scale:.1f}" rx="1" fill="#9CA3AF"/>
      <rect x="{x+1.5*scale:.1f}" y="{y+46*scale:.1f}" width="{w-3*scale:.1f}" height="{4*scale:.1f}" rx="1" fill="#292524"/>
      {hazards}
    </g>"""


def draw_car(cx: float, road_y: float, body_color: str = "#64748B", scale: float = 1.0, brake: bool = False) -> str:
    """Crisp front-facing sedan silhouette."""
    w, h = 34 * scale, 26 * scale
    x = cx - w / 2
    y = road_y - h - 4 * scale
    lights = (
        f'<circle cx="{x+6*scale:.1f}" cy="{y+18*scale:.1f}" r="{2.3*scale:.1f}" fill="#EF4444"/>'
        f'<circle cx="{x+w-6*scale:.1f}" cy="{y+18*scale:.1f}" r="{2.3*scale:.1f}" fill="#EF4444"/>'
        if brake else
        f'<rect x="{x+4*scale:.1f}" y="{y+17*scale:.1f}" width="{6*scale:.1f}" height="{3*scale:.1f}" rx="0.8" fill="#FEF9C3"/>'
        f'<rect x="{x+w-10*scale:.1f}" y="{y+17*scale:.1f}" width="{6*scale:.1f}" height="{3*scale:.1f}" rx="0.8" fill="#FEF9C3"/>'
    )
    return f"""
    <g>
      <ellipse cx="{cx:.1f}" cy="{road_y+1:.1f}" rx="{w*0.54:.1f}" ry="{2.6*scale:.1f}" fill="#111827" opacity="0.28"/>
      <rect x="{x+3*scale:.1f}" y="{road_y-6.5*scale:.1f}" width="{6.5*scale:.1f}" height="{7.5*scale:.1f}" rx="1.5" fill="#18181B"/>
      <rect x="{x+w-9.5*scale:.1f}" y="{road_y-6.5*scale:.1f}" width="{6.5*scale:.1f}" height="{7.5*scale:.1f}" rx="1.5" fill="#18181B"/>
      <!-- Greenhouse -->
      <path d="M {x+4.5*scale:.1f} {y+11*scale:.1f} L {x+8*scale:.1f} {y:.1f} L {x+w-8*scale:.1f} {y:.1f} L {x+w-4.5*scale:.1f} {y+11*scale:.1f} Z" fill="{body_color}" stroke="#1E293B" stroke-width="0.9"/>
      <path d="M {x+7*scale:.1f} {y+10*scale:.1f} L {x+9.5*scale:.1f} {y+2.5*scale:.1f} L {x+w-9.5*scale:.1f} {y+2.5*scale:.1f} L {x+w-7*scale:.1f} {y+10*scale:.1f} Z" fill="#334155" opacity="0.85"/>
      <!-- Lower body -->
      <rect x="{x:.1f}" y="{y+10*scale:.1f}" width="{w:.1f}" height="{14*scale:.1f}" rx="{3.5*scale:.1f}" fill="{body_color}" stroke="#1E293B" stroke-width="0.9"/>
      {lights}
      <rect x="{x+12*scale:.1f}" y="{y+17.5*scale:.1f}" width="{10*scale:.1f}" height="{4*scale:.1f}" rx="0.8" fill="#1E293B" opacity="0.7"/>
    </g>"""


def draw_person(cx: float, base_y: float, shirt: str = EMERALD, scale: float = 1.0) -> str:
    return f"""
    <g>
      <circle cx="{cx:.1f}" cy="{base_y-21*scale:.1f}" r="{3.2*scale:.1f}" fill="#3F3F46"/>
      <rect x="{cx-3.2*scale:.1f}" y="{base_y-17*scale:.1f}" width="{6.4*scale:.1f}" height="{10*scale:.1f}" rx="{2*scale:.1f}" fill="{shirt}"/>
      <line x1="{cx-1.6*scale:.1f}" y1="{base_y-7*scale:.1f}" x2="{cx-2.1*scale:.1f}" y2="{base_y:.1f}" stroke="#27272A" stroke-width="{2*scale:.1f}" stroke-linecap="round"/>
      <line x1="{cx+1.6*scale:.1f}" y1="{base_y-7*scale:.1f}" x2="{cx+2.1*scale:.1f}" y2="{base_y:.1f}" stroke="#27272A" stroke-width="{2*scale:.1f}" stroke-linecap="round"/>
    </g>"""


def draw_street_tree(cx: float, base_y: float, scale: float = 1.0) -> str:
    return f"""
    <g>
      <rect x="{cx-1.5*scale:.1f}" y="{base_y-22*scale:.1f}" width="{3*scale:.1f}" height="{22*scale:.1f}" fill="#78716C"/>
      <circle cx="{cx:.1f}" cy="{base_y-27*scale:.1f}" r="{10*scale:.1f}" fill="#4D7C5D" opacity="0.88"/>
      <circle cx="{cx-5*scale:.1f}" cy="{base_y-23*scale:.1f}" r="{7*scale:.1f}" fill="#649474" opacity="0.8"/>
      <circle cx="{cx+5*scale:.1f}" cy="{base_y-24*scale:.1f}" r="{7*scale:.1f}" fill="#3B6649" opacity="0.72"/>
    </g>"""


def draw_zone_brackets(zones: list[tuple[float, float, str, str, bool]], y_top: float) -> str:
    """Draw neat bracket bar + uppercase micro-label below the street cross-section."""
    out = []
    for x0, x1, label, color, bold in zones:
        xm = (x0 + x1) / 2
        fw = "800" if bold else "600"
        out.append(
            f'<path d="M {x0+1.5:.1f} {y_top:.1f} L {x0+1.5:.1f} {y_top+4:.1f} L {x1-1.5:.1f} {y_top+4:.1f} L {x1-1.5:.1f} {y_top:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{1.4 if bold else 1.0}" opacity="0.85"/>'
            f'<text x="{xm:.1f}" y="{y_top+14.5:.1f}" text-anchor="middle" class="ui" '
            f'font-size="7.6" font-weight="{fw}" fill="{color}" letter-spacing="0.45">{esc(label)}</text>'
        )
    return "".join(out)


def draw_street_panel(
    idx: int,
    px: float,
    py: float,
    title: str,
    subtitle: str,
    kpi_main: str,
    kpi_sub: str,
    accent: str,
    kpi_bg: str,
    kpi_border: str,
    kpi_fg: str,
    kpi_size: float,
    scene_inner: str,
    brackets_svg: str,
    proof_line1: str,
    proof_line2: str,
    title_size: float = 16.4,
) -> str:
    cw, ch = 549, 281
    clip_id = f"cardClip{idx}"
    scene_clip = f"sceneClip{idx}"
    return f"""
  <g transform="translate({px},{py})">
    <defs>
      <clipPath id="{clip_id}">
        <rect x="0" y="0" width="{cw}" height="{ch}" rx="10"/>
      </clipPath>
      <clipPath id="{scene_clip}">
        <rect x="16" y="72" width="517" height="123" rx="6"/>
      </clipPath>
    </defs>
    <!-- Card background -->
    <rect x="0" y="0" width="{cw}" height="{ch}" rx="10" fill="{CARD_BG}" stroke="{BORDER}" stroke-width="1.2" filter="url(#cardShadow)"/>
    <g clip-path="url(#{clip_id})">
      <rect x="0" y="0" width="{cw}" height="5" fill="{accent}"/>
    </g>

    <!-- Number badge + Title -->
    <circle cx="29" cy="31" r="11.5" fill="{accent}"/>
    <text x="29" y="35.2" text-anchor="middle" class="ui" font-size="12" font-weight="800" fill="#FFFFFF">{idx}</text>
    <text x="49" y="31" class="ui" font-size="{title_size}" font-weight="800" fill="{INK}" letter-spacing="-0.25">{esc(title)}</text>
    <text x="49" y="49" class="ui" font-size="11.0" font-weight="600" fill="{SLATE}">{esc(subtitle)}</text>

    <!-- KPI pill -->
    <rect x="374" y="15" width="159" height="46" rx="7" fill="{kpi_bg}" stroke="{kpi_border}" stroke-width="1.2"/>
    <text x="453.5" y="38.5" text-anchor="middle" class="pf" font-size="{kpi_size}" font-weight="700" fill="{kpi_fg}" letter-spacing="-0.3">{esc(kpi_main)}</text>
    <text x="453.5" y="52.5" text-anchor="middle" class="ui" font-size="9.4" font-weight="700" fill="{kpi_fg}" opacity="0.88">{esc(kpi_sub)}</text>

    <!-- Cross-section stage -->
    <g clip-path="url(#{scene_clip})">
      <rect x="16" y="72" width="517" height="123" fill="#F2EFE9"/>
      {scene_inner}
    </g>
    <rect x="16" y="72" width="517" height="123" rx="6" fill="none" stroke="{BORDER_STRONG}" stroke-width="1"/>
    <!-- Zone labels rendered unclipped beneath the cross-section -->
    {brackets_svg}

    <!-- Bottom proof note -->
    <line x1="16" y1="222" x2="533" y2="222" stroke="{BORDER}" stroke-width="1"/>
    <text x="16" y="242" class="ui" font-size="10.8" font-weight="600" fill="{INK}">{proof_line1}</text>
    <text x="16" y="261" class="ui" font-size="10.4" font-weight="500" fill="{SLATE}">{proof_line2}</text>
  </g>
"""


def build_4_street_designs_svg(data: dict[str, Any]) -> str:
    by_slug = {c["slug"]: c for c in data["corridors"]}
    b41 = by_slug["b41_flatbush"]
    bx36 = by_slug["bx36_tremont_busway"]
    bx6 = by_slug["bx6_161st_st"]
    elg = by_slug["bx11_35_el_grant"]
    bx3 = by_slug["bx3_university_ave"]
    bx41 = by_slug["bx41_webster_south"]
    bx19 = by_slug["bx19_149th_st"]
    bx12 = by_slug["bx12_fordham_offset"]
    ace_tix_m = data["ace"]["tickets_issued"] / 1_000_000

    # Shared cross-section baseline inside (16,72) -> (533,195)
    # Sky y=72..172, sidewalk surface y=166..178, road surface y=172..195
    road_y = 180
    sw_y = 172

    def sky_and_buildings() -> str:
        return (
            f'<rect x="16" y="72" width="517" height="100" fill="#EAECEF"/>'
            f'<rect x="16" y="72" width="517" height="72" fill="#F3F0EA"/>'
            # Faint distant cityscape silhouette behind the street for depth
            f'<path d="M 54 172 L 54 128 L 88 128 L 88 118 L 130 118 L 130 135 L 172 135 L 172 112 L 222 112 L 222 126 L 266 126 L 266 116 L 315 116 L 315 130 L 368 130 L 368 114 L 418 114 L 418 128 L 468 128 L 468 120 L 494 120 L 494 172 Z" fill="#E3DDD2" opacity="0.72"/>'
            + draw_building_facade(16, 72, 34, 100, "#E8DFD3", "#B8423A")
            + draw_building_facade(499, 72, 34, 100, "#E4DDD4", "#0F766E")
        )

    # ---------------- Panel 1: Busway ----------------
    # Sidewalks: 16..88 (left), 456..533 (right). Roadway: 88..456 (368px)
    # Zones: 88..178 local delivery bay (asphalt), 178..318 red bus lane 1 (Bus!), 318..456 red bus lane 2 (Bus!)
    p1_scene = (
        sky_and_buildings()
        + f'<rect x="16" y="{sw_y}" width="72" height="23" fill="{SIDEWALK}"/>'
        + f'<rect x="86" y="{sw_y}" width="4" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="456" y="{sw_y}" width="4" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="458" y="{sw_y}" width="75" height="23" fill="{SIDEWALK}"/>'
        + draw_street_tree(66, sw_y, 0.88)
        + draw_street_tree(477, sw_y, 0.88)
        # Roadway base
        + f'<rect x="90" y="{sw_y}" width="366" height="23" fill="{ASPHALT}"/>'
        # Local access loading strip on left + wide clear red busway
        + f'<rect x="180" y="{sw_y}" width="276" height="23" fill="{BUS_RED}"/>'
        + f'<line x1="180" y1="{sw_y}" x2="180" y2="195" stroke="#FFFFFF" stroke-width="2.2"/>'
        + f'<line x1="318" y1="{sw_y}" x2="318" y2="195" stroke="#FFFFFF" stroke-width="1.8" stroke-dasharray="6,4"/>'
        # Roadway perspective arrows painted on red busway
        + f'<text x="249" y="191.5" text-anchor="middle" class="ui" font-size="6.8" font-weight="800" fill="#FFFFFF" opacity="0.92" letter-spacing="0.6">BUS ONLY</text>'
        + f'<text x="387" y="191.5" text-anchor="middle" class="ui" font-size="6.8" font-weight="800" fill="#FFFFFF" opacity="0.92" letter-spacing="0.6">BUS ONLY</text>'
        # Delivery van neatly in local loading zone
        + draw_delivery_truck(135, road_y, scale=0.80, hazard=False, accent="#D97706")
        # Two free-flowing buses
        + draw_mta_bus(249, road_y, "Bx36", EMERALD, scale=0.92)
        + draw_mta_bus(387, road_y, "Bx36", EMERALD, scale=0.82)
        # Green clear path badge floating cleanly
        + f'<rect x="268" y="84" width="144" height="22" rx="11" fill="#ECFDF5" stroke="{EMERALD}" stroke-width="1.2"/>'
        + f'<text x="340" y="98.6" text-anchor="middle" class="ui" font-size="9.0" font-weight="800" fill="{EMERALD}">✓ ZERO THROUGH-CARS</text>'
        # Sign pole at left curb
        + f'<line x1="94" y1="126" x2="94" y2="{sw_y}" stroke="#374151" stroke-width="2"/>'
        + f'<rect x="76" y="108" width="36" height="20" rx="2" fill="#FFFDF9" stroke="{INK}" stroke-width="1"/>'
        + f'<text x="94" y="116.5" text-anchor="middle" class="ui" font-size="5.6" font-weight="800" fill="{BUS_RED}">NO THRU</text>'
        + f'<text x="94" y="123.8" text-anchor="middle" class="ui" font-size="5.6" font-weight="800" fill="{INK}">CARS</text>'
    )
    p1_brackets = draw_zone_brackets([
        (16, 88, "SIDEWALK", SLATE, False),
        (90, 179, "LOCAL / DELIV.", SLATE, False),
        (180, 456, "WIDE BUSWAY  ·  6 AM–8 PM", EMERALD, True),
        (458, 533, "SIDEWALK", SLATE, False),
    ], 199)

    # ---------------- Panel 2: Center / Median Bus Lanes ----------------
    # Sidewalks: 16..62, 487..533. Road: 62..487 (425px)
    # Left curb loading+cars: 62..182 (delivery van at 100, car at 152)
    # Left Center Red Lane: 182..256 (bus 219)
    # Concrete Center Median / Boarding Island: 256..292 (waiting rider + canopy!)
    # Right Center Red Lane: 292..366 (bus 329)
    # Right cars: 366..487 (cars at 404, 452)
    p2_scene = (
        sky_and_buildings()
        + f'<rect x="16" y="{sw_y}" width="46" height="23" fill="{SIDEWALK}"/>'
        + f'<rect x="60" y="{sw_y}" width="3.5" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="485" y="{sw_y}" width="3.5" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="488" y="{sw_y}" width="45" height="23" fill="{SIDEWALK}"/>'
        # Roadway asphalt
        + f'<rect x="63" y="{sw_y}" width="422" height="23" fill="{ASPHALT}"/>'
        # Center red bus lanes
        + f'<rect x="182" y="{sw_y}" width="74" height="23" fill="{BUS_RED}"/>'
        + f'<rect x="292" y="{sw_y}" width="74" height="23" fill="{BUS_RED}"/>'
        + f'<line x1="182" y1="{sw_y}" x2="182" y2="195" stroke="#FFFFFF" stroke-width="2"/>'
        + f'<line x1="366" y1="{sw_y}" x2="366" y2="195" stroke="#FFFFFF" stroke-width="2"/>'
        + f'<text x="219" y="191.5" text-anchor="middle" class="ui" font-size="6.3" font-weight="800" fill="#FFFFFF" letter-spacing="0.4">BUS ONLY</text>'
        + f'<text x="329" y="191.5" text-anchor="middle" class="ui" font-size="6.3" font-weight="800" fill="#FFFFFF" letter-spacing="0.4">BUS ONLY</text>'
        # Curbside delivery van stuck on far left + cars
        + draw_delivery_truck(96, road_y, scale=0.76, hazard=True, accent=ORANGE)
        + draw_car(151, road_y, "#64748B", scale=0.88)
        + draw_car(401, road_y, "#475569", scale=0.88)
        + draw_car(451, road_y, "#6B7280", scale=0.82)
        # Center buses gliding cleanly past median
        + draw_mta_bus(219, road_y, "Bx6", GREEN, scale=0.88)
        + draw_mta_bus(329, road_y, "B41", GREEN, scale=0.88)
        # Raised Concrete Center Median / Boarding Island (drawn over asphalt)
        + f'<rect x="255" y="165" width="38" height="30" rx="2" fill="#E7E2D8" stroke="#78716C" stroke-width="1.2"/>'
        + f'<rect x="255" y="165" width="38" height="4.5" fill="#F5F5F4"/>'
        # Little shelter canopy on island
        + f'<line x1="274" y1="142" x2="274" y2="165" stroke="#52525B" stroke-width="2.2"/>'
        + f'<rect x="260" y="139" width="28" height="4" rx="1.5" fill="#18181B"/>'
        + draw_person(267, 165, GREEN, scale=0.78)
        + draw_person(281, 165, "#334155", scale=0.75)
        # Shield / callout pill
        + f'<rect x="195" y="84" width="158" height="22" rx="11" fill="#F0FDF4" stroke="{GREEN}" stroke-width="1.2"/>'
        + f'<text x="274" y="98.6" text-anchor="middle" class="ui" font-size="8.6" font-weight="800" fill="{GREEN}">PROTECTED FROM CURB VANS</text>'
    )
    p2_brackets = draw_zone_brackets([
        (16, 62, "WALK", SLATE, False),
        (63, 181, "CURB VAN + CARS", SLATE, False),
        (182, 255, "BUS", GREEN, True),
        (256, 292, "MEDIAN", GREEN, True),
        (293, 366, "BUS", GREEN, True),
        (367, 486, "CARS", SLATE, False),
        (487, 533, "WALK", SLATE, False),
    ], 199)

    # ---------------- Panel 3: Offset "Floating" Bus Lanes ----------------
    p3_scene = (
        sky_and_buildings()
        + f'<rect x="16" y="{sw_y}" width="46" height="23" fill="{SIDEWALK}"/>'
        + f'<rect x="60" y="{sw_y}" width="3.5" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="485" y="{sw_y}" width="3.5" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="488" y="{sw_y}" width="45" height="23" fill="{SIDEWALK}"/>'
        + f'<rect x="63" y="{sw_y}" width="422" height="23" fill="{ASPHALT}"/>'
        # Offset red bus lanes (1 lane out from curb!)
        + f'<rect x="128" y="{sw_y}" width="72" height="23" fill="{BUS_RED}"/>'
        + f'<rect x="336" y="{sw_y}" width="72" height="23" fill="{BUS_RED}"/>'
        + f'<line x1="128" y1="{sw_y}" x2="128" y2="195" stroke="#FFFFFF" stroke-width="1.8"/>'
        + f'<line x1="200" y1="{sw_y}" x2="200" y2="195" stroke="#FFFFFF" stroke-width="1.8"/>'
        + f'<line x1="336" y1="{sw_y}" x2="336" y2="195" stroke="#FFFFFF" stroke-width="1.8"/>'
        + f'<line x1="408" y1="{sw_y}" x2="408" y2="195" stroke="#FFFFFF" stroke-width="1.8"/>'
        + f'<line x1="268" y1="{sw_y}" x2="268" y2="195" stroke="#FDE047" stroke-width="1.5" stroke-dasharray="5,4"/>'
        + f'<text x="164" y="191.5" text-anchor="middle" class="ui" font-size="6.1" font-weight="800" fill="#FFFFFF" letter-spacing="0.4">BUS ONLY</text>'
        + f'<text x="372" y="191.5" text-anchor="middle" class="ui" font-size="6.1" font-weight="800" fill="#FFFFFF" letter-spacing="0.4">BUS ONLY</text>'
        # Delivery van tucked safely at left curb parking lane
        + draw_delivery_truck(96, road_y, scale=0.76, hazard=False, accent="#B45309")
        # Buses in offset lanes
        + draw_mta_bus(164, road_y, "Bx3", AMBER, scale=0.86)
        + draw_mta_bus(372, road_y, "Bx41", AMBER, scale=0.86)
        # Center car lanes
        + draw_car(234, road_y, "#64748B", scale=0.88)
        + draw_car(302, road_y, "#475569", scale=0.86)
        # Right concrete boarding island between bus lane & curb
        + f'<rect x="410" y="165" width="44" height="30" rx="2" fill="#E7E2D8" stroke="#78716C" stroke-width="1.2"/>'
        + f'<rect x="410" y="165" width="44" height="4.5" fill="#F5F5F4"/>'
        + f'<line x1="434" y1="143" x2="434" y2="165" stroke="#52525B" stroke-width="2"/>'
        + f'<rect x="421" y="140" width="26" height="3.8" rx="1.4" fill="#18181B"/>'
        + draw_person(425, 165, AMBER_TEXT, scale=0.78)
        + draw_person(443, 165, "#334155", scale=0.75)
        + draw_car(471, road_y, "#94A3B8", scale=0.68)
        # Callout badge
        + f'<rect x="176" y="84" width="186" height="22" rx="11" fill="#FFFBEB" stroke="{AMBER}" stroke-width="1.2"/>'
        + f'<text x="269" y="98.6" text-anchor="middle" class="ui" font-size="8.4" font-weight="800" fill="{AMBER_TEXT}">CURB PARKING KEPT · 1 LANE OUT</text>'
    )
    p3_brackets = draw_zone_brackets([
        (16, 62, "WALK", SLATE, False),
        (63, 127, "PARK / VAN", SLATE, False),
        (128, 200, "OFFSET BUS", AMBER_TEXT, True),
        (201, 335, "THROUGH CARS", SLATE, False),
        (336, 408, "OFFSET BUS", AMBER_TEXT, True),
        (409, 456, "ISLAND", AMBER_TEXT, True),
        (457, 533, "PARK/WALK", SLATE, False),
    ], 199)

    # ---------------- Panel 4: Curbside Paint / Cameras / Smart Lights Alone ----------------
    p4_scene = (
        sky_and_buildings()
        + f'<rect x="16" y="{sw_y}" width="54" height="23" fill="{SIDEWALK}"/>'
        + f'<rect x="68" y="{sw_y}" width="3.5" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="477" y="{sw_y}" width="3.5" height="23" fill="{SIDEWALK_EDGE}"/>'
        + f'<rect x="480" y="{sw_y}" width="53" height="23" fill="{SIDEWALK}"/>'
        # Roadway asphalt
        + f'<rect x="71" y="{sw_y}" width="406" height="23" fill="{ASPHALT}"/>'
        # Painted curbside red lanes (hatched where blocked!)
        + f'<rect x="71" y="{sw_y}" width="92" height="23" fill="url(#hatchBlocked)"/>'
        + f'<line x1="163" y1="{sw_y}" x2="163" y2="195" stroke="#FFFFFF" stroke-width="2" stroke-dasharray="5,4"/>'
        + f'<line x1="276" y1="{sw_y}" x2="276" y2="195" stroke="#FFFFFF" stroke-width="1.5" stroke-dasharray="5,4"/>'
        + f'<line x1="385" y1="{sw_y}" x2="385" y2="195" stroke="#FDE047" stroke-width="1.5" stroke-dasharray="5,4"/>'
        + f'<text x="117" y="191.5" text-anchor="middle" class="ui" font-size="6.1" font-weight="800" fill="#FFFFFF" letter-spacing="0.3">BLOCKED</text>'
        # Double-parked truck squarely inside the curb bus lane
        + draw_delivery_truck(117, road_y, scale=0.88, hazard=True, accent=ORANGE)
        # Bus forced to swerve right into general traffic lane
        + draw_mta_bus(222, road_y, "Bx5", ORANGE, scale=0.88)
        # Swerve arrow curving out from blocked lane around truck into jammed car lane!
        + f'<path d="M 134 114 C 156 102, 186 104, 210 118" fill="none" stroke="{ORANGE}" stroke-width="3.2" stroke-dasharray="5,3" marker-end="url(#arrOrange)"/>'
        + f'<rect x="134" y="84" width="128" height="20" rx="10" fill="#FFF7ED" stroke="{ORANGE}" stroke-width="1.2"/>'
        + f'<text x="198" y="97.3" text-anchor="middle" class="ui" font-size="8.0" font-weight="800" fill="{ORANGE}">FORCED TO SWERVE</text>'
        # Jammed bumper-to-bumper cars with brake lights
        + draw_car(308, road_y, "#475569", scale=0.90, brake=True)
        + draw_car(355, road_y, "#64748B", scale=0.88, brake=True)
        + draw_car(422, road_y, "#52525B", scale=0.88, brake=True)
        # Tiny ACE camera badge + pole (upper left, clear of facade awning)
        + f'<line x1="86" y1="90" x2="86" y2="{sw_y}" stroke="#3F3F46" stroke-width="1.6"/>'
        + f'<rect x="86" y="86" width="17" height="10" rx="2" fill="#18181B"/>'
        + f'<circle cx="103" cy="91" r="2.6" fill="#EF4444"/>'
        + f'<text x="95" y="81.5" text-anchor="middle" class="ui" font-size="6.4" font-weight="800" fill="{SLATE}">ACE CAM</text>'
        # Tiny red traffic signal on right side
        + f'<line x1="471" y1="100" x2="471" y2="{sw_y}" stroke="#3F3F46" stroke-width="1.8"/>'
        + f'<rect x="462" y="82" width="18" height="36" rx="4" fill="#18181B"/>'
        + f'<circle cx="471" cy="91" r="3.6" fill="#EF4444"/>'
        + f'<circle cx="471" cy="100" r="3.6" fill="#52525B"/>'
        + f'<circle cx="471" cy="109" r="3.6" fill="#52525B"/>'
        + f'<text x="454" y="103" text-anchor="end" class="ui" font-size="6.4" font-weight="700" fill="{SLATE}">TSP</text>'
    )
    p4_brackets = draw_zone_brackets([
        (16, 70, "WALK", SLATE, False),
        (71, 163, "CURB PAINT (VAN)", ORANGE, True),
        (164, 276, "BUS SWERVES", ORANGE, True),
        (277, 478, "JAMMED CAR LANES", SLATE, False),
        (479, 533, "WALK", SLATE, False),
    ], 199)

    p1 = draw_street_panel(
        1, 40, 136,
        "Busway (Through-Cars Diverted)",
        "Local access & deliveries only; cut-through cars rerouted",
        f"+{bx36['pct_faster']:.1f}%",
        "median faster",
        EMERALD, "#ECFDF5", "#99F6E4", EMERALD, 25,
        p1_scene, p1_brackets,
        f"E Tremont Ave (Bx36): +{bx36['pct_faster']:.1f}% faster  ·  trips >8 min fell 28% → 8%",
        "The Bronx’s first busway (Sept. 2026) cleared the lane all day without banning local vans.",
    )
    p2 = draw_street_panel(
        2, 611, 136,
        "Center / Median Bus Lanes",
        "Buses run down the middle, shielded from curb chaos",
        f"+{elg['pct_faster']:.1f}% to +{bx6['pct_faster']:.1f}%",
        f"Flatbush B41: +{b41['pct_faster']:.1f}%",
        GREEN, "#F0FDF4", "#BBF7D0", GREEN, 19.5,
        p2_scene, p2_brackets,
        f"E 161st (EB +{bx6['fwd_pct_faster']:.1f}% vs. WB {bx6['rev_pct_faster']:.1f}%)  ·  E.L. Grant +{elg['pct_faster']:.1f}%",
        f"Brooklyn’s Flatbush Ave benchmark jumped +{b41['pct_faster']:.1f}% (Vital City: +38%) with the same center idea.",
    )
    p3 = draw_street_panel(
        3, 40, 434,
        "Offset “Floating” Bus Lanes",
        "Parked cars stay at the curb; buses move 1 lane out",
        "+9.8%",
        "mature 3 median: +10.0%",
        AMBER, "#FFFBEB", "#FDE68A", AMBER_TEXT, 25,
        p3_scene, p3_brackets,
        f"University +{bx3['pct_faster']:.1f}%  ·  Webster +{bx41['pct_faster']:.1f}%  ·  149th St +{bx19['pct_faster']:.1f}%",
        f"Fordham Rd (Dec. 11, 2026, early Week 1–2): +{bx12['pct_faster']:.1f}% all day, +8.2% morning rush.",
    )
    p4 = draw_street_panel(
        4, 611, 434,
        "Curb Paint, Cameras & Lights",
        "Cars keep space—tickets & signals can’t clear a truck",
        "−0.1% to −2.5%",
        "median speed change",
        ORANGE, "#FFF7ED", "#FED7AA", ORANGE, 20.5,
        p4_scene, p4_brackets,
        f"Curb paint/mixed: −0.1%  ·  ACE: −2.1% (−0.39 pp)  ·  TSP: −2.5% (−0.83 pp)",
        f"{ace_tix_m:.2f}M camera tickets issued, yet double-parked trucks still force buses into traffic.",
        title_size=15.8,
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800">
  {svg_defs_common()}
  <!-- Paper backdrop -->
  <rect width="1200" height="800" fill="{BG_PAPER}"/>
  <!-- Top editorial accent bar -->
  <rect x="0" y="0" width="300" height="4" fill="{EMERALD}"/>
  <rect x="300" y="0" width="300" height="4" fill="{GREEN}"/>
  <rect x="600" y="0" width="300" height="4" fill="{AMBER}"/>
  <rect x="900" y="0" width="300" height="4" fill="{ORANGE}"/>

  <!-- Header -->
  <text x="40" y="34" class="ui" font-size="10.5" font-weight="800" fill="{SLATE}" letter-spacing="1.4">STREET DESIGN GUIDE  ·  CROSS-SECTION VIEW</text>
  <text x="40" y="75" class="pf" font-size="38.5" font-weight="700" fill="{INK}" letter-spacing="-0.6">Why One Strip of Red Paint Isn’t Enough</text>
  <text x="40" y="102" class="ui" font-size="14.2" font-weight="500" fill="{SLATE}">A 10-second street guide to the 4 bus designs tested across the Bronx (2017–Dec. 2026)</text>

  <!-- Compact key chip top-right -->
  <g transform="translate(888,24)">
    <rect x="0" y="0" width="272" height="54" rx="8" fill="{CARD_BG}" stroke="{BORDER}" stroke-width="1"/>
    <text x="14" y="17" class="ui" font-size="8.2" font-weight="800" fill="{MUTED}" letter-spacing="0.9">KEY</text>
    <rect x="14" y="25" width="16" height="10" rx="2" fill="{BUS_RED}"/>
    <text x="35" y="33.5" class="ui" font-size="9.5" font-weight="600" fill="{INK}">Bus lane</text>
    <rect x="94" y="25" width="16" height="10" rx="2" fill="{MTA_BLUE}"/>
    <text x="115" y="33.5" class="ui" font-size="9.5" font-weight="600" fill="{INK}">MTA bus</text>
    <rect x="176" y="25" width="16" height="10" rx="2" fill="{ORANGE}"/>
    <text x="197" y="33.5" class="ui" font-size="9.5" font-weight="600" fill="{INK}">Delivery van</text>
    <rect x="14" y="40" width="16" height="7" rx="1.5" fill="#E7E2D8" stroke="#78716C" stroke-width="0.9"/>
    <text x="35" y="46.5" class="ui" font-size="9.2" font-weight="600" fill="{SLATE}">Concrete island / median</text>
    <rect x="176" y="40" width="16" height="7" rx="1.5" fill="#64748B"/>
    <text x="197" y="46.5" class="ui" font-size="9.2" font-weight="600" fill="{SLATE}">Cars</text>
  </g>

  <line x1="40" y1="118" x2="1160" y2="118" stroke="{BORDER}" stroke-width="1.2"/>

  <!-- 2x2 Street Cards -->
  {p1}
  {p2}
  {p3}
  {p4}

  <!-- Bottom takeaway bar -->
  <rect x="40" y="728" width="1120" height="44" rx="8" fill="{INK}"/>
  <rect x="40" y="728" width="8" height="44" rx="2" fill="{EMERALD}"/>
  <text x="64" y="754.5" class="ui" font-size="12.6" font-weight="800" fill="#5EEAD4" letter-spacing="0.6">THE RULE:</text>
  <text x="144" y="754.5" class="ui" font-size="12.4" font-weight="500" fill="#FAF6F0">Speed follows dedicated asphalt—not paint or camera fines. When trucks or through-cars lose a lane, buses speed up +10% to +35%.</text>

  <text x="40" y="790" class="ui" font-size="9.6" font-weight="500" fill="{MUTED}">Source: Bus-Data-NYC, Cornell Tech Bus Observatory, MTA, NYC Open Data (2017–Dec. 2026)  ·  {esc(data['stats']['total_gps_pings'])} GPS pings analyzed.</text>
  <text x="1160" y="790" text-anchor="end" class="ui" font-size="9.6" font-weight="700" fill="{SLATE}">Bronx Bus Upgrade Study</text>
</svg>"""


# ---------------------------------------------------------------------------
# Graphic 2: Real Projected Bronx Map + Brooklyn Inset (1200x1050 -> 2400x2100)
# ---------------------------------------------------------------------------

def poly_to_path(rings: list[list[list[float]]], proj) -> str:
    parts = []
    for ring in rings:
        if not ring:
            continue
        pts = [proj(p[0], p[1]) for p in ring]
        cmd = "M " + f"{pts[0][0]:.1f},{pts[0][1]:.1f}"
        cmd += " " + " ".join(f"L {x:.1f},{y:.1f}" for x, y in pts[1:]) + " Z"
        parts.append(cmd)
    return " ".join(parts)


def line_to_path(coords: list[list[float]], proj) -> str:
    pts = [proj(p[0], p[1]) for p in coords]
    return "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def color_for_corridor(c: dict[str, Any]) -> tuple[str, str, str]:
    """Return (line_color, pill_bg, pill_border) matching prompt 3-tier system."""
    pct = float(c["pct_faster"])
    if pct >= 13.0:
        return EMERALD, "#ECFDF5", EMERALD
    if pct >= 3.0 or c.get("early_read"):
        return AMBER, "#FFFBEB", AMBER
    return ORANGE, "#FFF7ED", ORANGE


def draw_map_callout(
    bx: float,
    by: float,
    bw: float,
    bh: float,
    title: str,
    stat: str,
    sub: str | None,
    dot_x: float,
    dot_y: float,
    color: str,
    bg: str,
    anchor_side: str = "right",
    dashed: bool = False,
    bend_pts: list[tuple[float, float]] | None = None,
    stat_bg: str | None = None,
    stat_fg: str | None = None,
) -> tuple[str, str]:
    """Return (leader_svg, pill_svg) so leaders draw cleanly under pills."""
    if anchor_side == "right":
        ax, ay = bx + bw, by + bh / 2
    elif anchor_side == "left":
        ax, ay = bx, by + bh / 2
    elif anchor_side == "bottom":
        ax, ay = bx + bw / 2, by + bh
    elif anchor_side == "top":
        ax, ay = bx + bw / 2, by
    else:
        ax, ay = bx + bw / 2, by + bh / 2

    if bend_pts:
        pts = [(ax, ay)] + bend_pts + [(dot_x, dot_y)]
    else:
        # Clean elbow leader
        if anchor_side in ("right", "left"):
            mid_x = ax + (18 if anchor_side == "right" else -18)
            pts = [(ax, ay), (mid_x, ay), (dot_x, dot_y)]
        else:
            mid_y = ay + (16 if anchor_side == "bottom" else -16)
            pts = [(ax, ay), (ax, mid_y), (dot_x, dot_y)]

    d_path = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dash_attr = ' stroke-dasharray="4,2.5"' if dashed else ""
    leader = (
        f'<path d="{d_path}" fill="none" stroke="#FFFFFF" stroke-width="3.6" stroke-linejoin="round" opacity="0.88"/>'
        f'<path d="{d_path}" fill="none" stroke="{color}" stroke-width="1.5" stroke-linejoin="round"{dash_attr}/>'
        f'<circle cx="{dot_x:.1f}" cy="{dot_y:.1f}" r="4.8" fill="#FFFFFF" stroke="{color}" stroke-width="2.2"/>'
        f'<circle cx="{dot_x:.1f}" cy="{dot_y:.1f}" r="1.8" fill="{color}"/>'
    )

    s_bg = stat_bg or color
    s_fg = stat_fg or "#FFFFFF"
    badge_w = max(48, len(stat) * 6.4 + 14)
    if sub:
        pill_body = (
            f'<text x="{bx+10:.1f}" y="{by+15.5:.1f}" class="ui" font-size="10.2" font-weight="800" fill="{INK}">{esc(title)}</text>'
            f'<text x="{bx+10:.1f}" y="{by+28.5:.1f}" class="ui" font-size="8.6" font-weight="600" fill="{SLATE}">{esc(sub)}</text>'
            f'<rect x="{bx+bw-badge_w-6:.1f}" y="{by+(bh-18)/2:.1f}" width="{badge_w:.1f}" height="18" rx="4" fill="{s_bg}"/>'
            f'<text x="{bx+bw-badge_w/2-6:.1f}" y="{by+(bh-18)/2+12.2:.1f}" text-anchor="middle" class="ui" font-size="9.4" font-weight="800" fill="{s_fg}">{esc(stat)}</text>'
        )
    else:
        pill_body = (
            f'<text x="{bx+10:.1f}" y="{by+bh/2+3.6:.1f}" class="ui" font-size="10.2" font-weight="800" fill="{INK}">{esc(title)}</text>'
            f'<rect x="{bx+bw-badge_w-6:.1f}" y="{by+(bh-18)/2:.1f}" width="{badge_w:.1f}" height="18" rx="4" fill="{s_bg}"/>'
            f'<text x="{bx+bw-badge_w/2-6:.1f}" y="{by+(bh-18)/2+12.2:.1f}" text-anchor="middle" class="ui" font-size="9.4" font-weight="800" fill="{s_fg}">{esc(stat)}</text>'
        )

    pill = (
        f'<g filter="url(#pillShadow)">'
        f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="6" fill="{bg}" stroke="{color}" stroke-width="1.3"/>'
        f'<rect x="{bx:.1f}" y="{by+4:.1f}" width="3.5" height="{bh-8:.1f}" rx="1.5" fill="{color}"/>'
        f'{pill_body}'
        f'</g>'
    )
    return leader, pill


def build_bronx_map_svg(data: dict[str, Any]) -> str:
    boro_data = data["map"]["boroughs"]["boroughs"]
    bg_lines = data["map"]["bg_lines"]
    n_labels = data["map"]["neighborhood_labels"]
    corridors = {c["slug"]: c for c in data["corridors"]}
    upcoming = {u["id"]: u for u in data["upcoming"]}

    # Main map box inside 1200x1050
    MX, MY, MW, MH = 36, 122, 1128, 782
    LAT_MIN, LAT_MAX = 40.782, 40.922
    COS_LAT = math.cos(math.radians(40.85))
    LON_CENTER = -73.878

    scale_y = MH / (LAT_MAX - LAT_MIN)
    scale_x = scale_y * COS_LAT
    lon_span = MW / scale_x
    LON_MIN = LON_CENTER - lon_span / 2
    LON_MAX = LON_CENTER + lon_span / 2

    def proj(lon: float, lat: float) -> tuple[float, float]:
        return MX + (lon - LON_MIN) * scale_x, MY + (LAT_MAX - lat) * scale_y

    # Scale bar: 1 mile at 40.85° lat = 1 / 69.05 deg_lat
    one_mile_px = (1.0 / 69.05) * scale_y

    # Land layers
    other_boros_svg = []
    for name in ("Queens", "Manhattan", "Brooklyn"):
        if name in boro_data:
            other_boros_svg.append(
                f'<path d="{poly_to_path(boro_data[name], proj)}" fill="{BORO_OTHER}" stroke="#CFC8BC" stroke-width="1.2"/>'
            )

    bronx_svg = (
        f'<path d="{poly_to_path(boro_data["Bronx"], proj)}" fill="{BORO_BRONX}" '
        f'stroke="#9E9689" stroke-width="1.8" filter="url(#bxGlow)"/>'
    )

    # Subtle background GTFS bus lines clipped inside Bronx area
    bg_paths = [
        f'<path d="{line_to_path(line, proj)}" fill="none" stroke="#C8BFA8" stroke-width="0.95" opacity="0.48" stroke-linecap="round" stroke-linejoin="round"/>'
        for line in bg_lines
    ]

    # Neighborhood labels with nudges tuned to stay completely clear of pills, leaders, and corridors
    label_nudges = {
        "Riverdale": (-6, -12),
        "Fordham": (64, -24),
        "Norwood / Gun Hill": (-6, -24),
        "Co-op City": (8, -8),
        "Highbridge": (-17, 22),
        "Tremont": (-2, 26),
        "Pelham Pkwy": (-4, 24),
        "Yankee Stadium": (-46, -18),
        "The Hub / Mott Haven": (-30, 30),
        "Hunts Point": (26, 16),
        "Soundview": (16, -22),
        "Throggs Neck": (-64, 20),
    }
    nb_svg = []
    for nl in n_labels:
        x, y = proj(nl["lon"], nl["lat"])
        dx, dy = label_nudges.get(nl["name"], (0, 0))
        nb_svg.append(
            f'<text x="{x+dx:.1f}" y="{y+dy:.1f}" text-anchor="middle" class="ui" '
            f'font-size="8.4" font-weight="700" fill="#7D756A" letter-spacing="0.45" '
            f'style="paint-order:stroke;stroke:{BORO_BRONX};stroke-width:3.4px;stroke-linejoin:round;">'
            f'{esc(nl["name"].upper())}</text>'
        )

    # River / water labels placed in open water clear of all callout pills & leaders
    river_labels = [
        (-73.930, 40.896, "HUDSON RIVER", -73),
        (-73.936, 40.818, "HARLEM R.", -55),
        (-73.852, 40.800, "EAST RIVER", -5),
        (-73.768, 40.913, "L.I. SOUND", -12),
    ]
    riv_svg = []
    for lon, lat, txt, rot in river_labels:
        rx, ry = proj(lon, lat)
        riv_svg.append(
            f'<text x="{rx:.1f}" y="{ry:.1f}" text-anchor="middle" class="ui" font-size="8.6" '
            f'font-weight="700" fill="#5E7C8A" letter-spacing="1.6" opacity="0.88" '
            f'transform="rotate({rot},{rx:.1f},{ry:.1f})">{esc(txt)}</text>'
        )
    # Subtle Manhattan, Queens & Yonkers context labels in open space
    for lon, lat, txt in [(-73.954, 40.818, "MANHATTAN"), (-73.890, 40.793, "QUEENS"), (-73.850, 40.903, "YONKERS")]:
        lx, ly = proj(lon, lat)
        riv_svg.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" class="ui" font-size="9.2" '
            f'font-weight="800" fill="#9A9286" letter-spacing="1.8" opacity="0.84">{esc(txt)}</text>'
        )

    # Subtle offset for E 161st WB rebuild so BOTH EB emerald & WB dashed navy lines stay visible
    e161_wb_coords = [[p[0], p[1] + 0.0014] for p in upcoming["e161st_capital_rebuild"]["approx_wgs84"]]

    # Plot upcoming corridors (dashed navy with white casing)
    upcoming_paths = []
    for uid, u in upcoming.items():
        coords = e161_wb_coords if uid == "e161st_capital_rebuild" else u["approx_wgs84"]
        d_str = line_to_path(coords, proj)
        upcoming_paths.append(
            f'<path d="{d_str}" fill="none" stroke="#FFFFFF" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round" opacity="0.88"/>'
            f'<path d="{d_str}" fill="none" stroke="{NAVY}" stroke-width="3.6" stroke-dasharray="7,4.5" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    # Plot upgraded Bronx corridors (thick color-coded lines with crisp white halo casing)
    corridor_paths = []
    for slug in [
        "bx12_pelham_pkwy", "bx28_38_gun_hill", "bx5_story_ave", "washington_bridge", "bx6_hunts_point",
        "bx12_fordham_offset", "bx19_149th_st", "bx41_webster_south", "bx3_university_ave",
        "bx11_35_el_grant", "bx36_tremont_busway", "bx6_161st_st",
    ]:
        c = corridors[slug]
        col, _, _ = color_for_corridor(c)
        d_str = line_to_path(c["line_wgs84"], proj)
        corridor_paths.append(
            f'<path d="{d_str}" fill="none" stroke="#FFFFFF" stroke-width="8.8" stroke-linecap="round" stroke-linejoin="round" opacity="0.94"/>'
            f'<path d="{d_str}" fill="none" stroke="{col}" stroke-width="5.2" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    # Helper to project point on a corridor
    def mid_px(slug: str) -> tuple[float, float]:
        return proj(*corridors[slug]["mid_wgs84"])

    def pt_px(lon: float, lat: float) -> tuple[float, float]:
        return proj(lon, lat)

    # 16 meticulously placed non-overlapping callout pills
    leaders = []
    pills = []

    def add_callout(**kw: Any) -> None:
        l_svg, p_svg = draw_map_callout(**kw)
        leaders.append(l_svg)
        pills.append(p_svg)

    # --- TOP MARGIN (2 upcoming pills) ---
    gc_x, gc_y = pt_px(-73.896, 40.867)
    add_callout(
        bx=208, by=136, bw=258, bh=39,
        title="Grand Concourse (Bx1/2)", stat="4.1 mph",
        sub="Slowest spot · Planned redesign",
        dot_x=gc_x, dot_y=gc_y, color=NAVY, bg="#F8FAFC",
        anchor_side="bottom", dashed=True,
        bend_pts=[(360, 195), (gc_x - 28, 392)],
    )
    jer_x, jer_y = pt_px(-73.889, 40.876)
    add_callout(
        bx=528, by=136, bw=252, bh=39,
        title="Jerome Ave (Under El)", stat="4.7 mph",
        sub="Bx10/32 · Under study",
        dot_x=jer_x, dot_y=jer_y, color=NAVY, bg="#F8FAFC",
        anchor_side="bottom", dashed=True,
        bend_pts=[(654, 210), (jer_x, 315)],
    )

    # --- LEFT RAIL (x = 50..308, bw = 258, strictly top-to-bottom latitude order!) ---
    bs_x, bs_y = pt_px(-73.908, 40.869)
    add_callout(
        bx=50, by=278, bw=258, bh=39,
        title="Bailey & Sedgwick Aves", stat="4.3 mph",
        sub="Bx12 bottleneck · Upcoming",
        dot_x=bs_x, dot_y=bs_y, color=NAVY, bg="#F8FAFC",
        anchor_side="right", dashed=True,
        bend_pts=[(330, 297.5), (bs_x - 36, 412)],
    )
    u_x, u_y = pt_px(-73.912, 40.854)
    add_callout(
        bx=50, by=350, bw=258, bh=39,
        title="University Ave (Bx3)", stat="+12.9%",
        sub="Offset lanes + islands · 2023",
        dot_x=u_x, dot_y=u_y, color=AMBER, bg="#FFFBEB",
        anchor_side="right",
        bend_pts=[(336, 369.5), (u_x - 42, 476)],
    )
    wb_x, wb_y = pt_px(-73.927, 40.8465)
    add_callout(
        bx=50, by=422, bw=258, bh=39,
        title="Washington Bridge (EB)", stat="+2.7%",
        sub="Curb lane (PM +8.3%) · 2024",
        dot_x=wb_x, dot_y=wb_y, color=ORANGE, bg="#FFF7ED",
        anchor_side="right",
        bend_pts=[(342, 441.5), (wb_x - 32, 540)],
    )
    elg_x, elg_y = mid_px("bx11_35_el_grant")
    add_callout(
        bx=50, by=494, bw=258, bh=39,
        title="E.L. Grant Hwy (Bx11/35)", stat="+13.8%",
        sub="Center-median busway · 2020",
        dot_x=elg_x, dot_y=elg_y, color=EMERALD, bg="#ECFDF5",
        anchor_side="right",
        bend_pts=[(336, 513.5), (elg_x - 36, 594)],
    )
    e161_x, e161_y = pt_px(-73.924, 40.8271)
    add_callout(
        bx=50, by=568, bw=258, bh=39,
        title="E 161st St (Bx6)", stat="+21.3%",
        sub="EB +45.7% center · WB −0.3%",
        dot_x=e161_x, dot_y=e161_y, color=EMERALD, bg="#ECFDF5",
        anchor_side="right",
        bend_pts=[(330, 587.5), (e161_x - 32, 666)],
    )
    e161wb_x, e161wb_y = pt_px(-73.918, 40.8266 + 0.0014)
    add_callout(
        bx=50, by=642, bw=258, bh=39,
        title="E 161st WB Rebuild", stat="4.5 mph",
        sub="Under construction (2026–28)",
        dot_x=e161wb_x, dot_y=e161wb_y, color=NAVY, bg="#F8FAFC",
        anchor_side="right", dashed=True,
        bend_pts=[(324, 661.5), (378, 690), (420, 690)],
    )
    b19_x, b19_y = pt_px(-73.922, 40.8172)
    add_callout(
        bx=50, by=718, bw=258, bh=39,
        title="East 149th St (Bx19)", stat="+9.7%",
        sub="Offset lanes · The Hub · 2020",
        dot_x=b19_x, dot_y=b19_y, color=AMBER, bg="#FFFBEB",
        anchor_side="right",
        bend_pts=[(338, 737.5), (b19_x - 24, 737.5)],
    )
    # Webster Ave bottom-left of Bronx (clean vertical climb straight to Webster!)
    web_x, web_y = pt_px(-73.908, 40.8355)
    add_callout(
        bx=170, by=834, bw=254, bh=39,
        title="Webster Ave (Bx41)", stat="+10.0%",
        sub="Offset gap-fill · 2019",
        dot_x=web_x, dot_y=web_y, color=AMBER, bg="#FFFBEB",
        anchor_side="top",
        bend_pts=[(340, 816), (484, 790), (508, 680)],
    )

    # --- RIGHT RAIL (x = 858..1144, bw = 286, above Brooklyn inset!) ---
    gh_x, gh_y = pt_px(-73.854, 40.8738)
    add_callout(
        bx=858, by=228, bw=286, bh=39,
        title="East Gun Hill Rd (Bx28/38)", stat="−0.1%",
        sub="Mixed patches · 2023",
        dot_x=gh_x, dot_y=gh_y, color=ORANGE, bg="#FFF7ED",
        anchor_side="left",
        bend_pts=[(832, 247.5), (gh_x + 28, 392)],
    )
    fd_x, fd_y = pt_px(-73.884, 40.858)
    add_callout(
        bx=858, by=306, bw=286, bh=39,
        title="Fordham Rd (Bx12)", stat="+2.8%*",
        sub="New Dec. 11 · AM +8.2% early",
        dot_x=fd_x, dot_y=fd_y, color=AMBER, bg="#FFFBEB",
        anchor_side="left",
        bend_pts=[(822, 325.5), (710, 444), (fd_x + 24, 466)],
    )
    pl_x, pl_y = pt_px(-73.844, 40.8573)
    add_callout(
        bx=858, by=384, bw=286, bh=39,
        title="Pelham Pkwy (Bx12)", stat="−0.1%",
        sub="Curb paint (11.5 mph base)",
        dot_x=pl_x, dot_y=pl_y, color=ORANGE, bg="#FFF7ED",
        anchor_side="left",
        bend_pts=[(826, 403.5), (pl_x + 26, 488)],
    )
    tr_x, tr_y = pt_px(-73.886, 40.843)
    add_callout(
        bx=858, by=462, bw=286, bh=39,
        title="E Tremont Busway (Bx36)", stat="+18.0%",
        sub="1st Bronx busway · 28%→8%",
        dot_x=tr_x, dot_y=tr_y, color=EMERALD, bg="#ECFDF5",
        anchor_side="left",
        bend_pts=[(820, 481.5), (706, 560)],
    )
    st_x, st_y = pt_px(-73.864, 40.8235)
    add_callout(
        bx=858, by=540, bw=286, bh=39,
        title="Story Ave (Bx5)", stat="+1.3%",
        sub="Curbside paint · 2021",
        dot_x=st_x, dot_y=st_y, color=ORANGE, bg="#FFF7ED",
        anchor_side="left",
        bend_pts=[(822, 559.5), (750, 668)],
    )

    # Hunts Point bottom-center cleanly below East River
    hp_x, hp_y = mid_px("bx6_hunts_point")
    add_callout(
        bx=470, by=834, bw=272, bh=39,
        title="Hunts Point Ave (Bx6)", stat="−10.9%",
        sub="0.06 mi curb patch · Bruckner jam",
        dot_x=hp_x, dot_y=hp_y, color="#B91C1C", bg="#FEF2F2",
        anchor_side="top", stat_bg="#B91C1C",
        bend_pts=[(606, 810), (hp_x, 760)],
    )

    # ---------------- BROOKLYN INSET BOX (bottom-right) ----------------
    IX, IY, IW, IH = 858, 616, 290, 272
    b_lon_min, b_lon_max = -74.055, -73.850
    b_lat_min, b_lat_max = 40.562, 40.750
    b_cos = math.cos(math.radians(40.66))
    b_sy = (IH - 64) / (b_lat_max - b_lat_min)
    b_sx = b_sy * b_cos
    b_cx = IX + IW / 2
    b_lon_c = (b_lon_min + b_lon_max) / 2

    def b_proj(lon: float, lat: float) -> tuple[float, float]:
        return b_cx + (lon - b_lon_c) * b_sx, (IY + 50) + (b_lat_max - lat) * b_sy

    b41_line = line_to_path(corridors["b41_flatbush"]["line_wgs84"], b_proj)
    b41_mid = b_proj(*corridors["b41_flatbush"]["mid_wgs84"])
    b41_p0 = b_proj(*corridors["b41_flatbush"]["line_wgs84"][0])
    b41_p1 = b_proj(*corridors["b41_flatbush"]["line_wgs84"][-1])

    inset_svg = f"""
    <g filter="url(#cardShadow)">
      <rect x="{IX}" y="{IY}" width="{IW}" height="{IH}" rx="8" fill="{CARD_BG}" stroke="{INK}" stroke-width="1.6"/>
      <defs>
        <clipPath id="bkClip">
          <rect x="{IX+1}" y="{IY+44}" width="{IW-2}" height="{IH-45}" rx="0"/>
        </clipPath>
      </defs>
      <!-- Water inside inset -->
      <rect x="{IX+1}" y="{IY+44}" width="{IW-2}" height="{IH-45}" fill="{WATER}"/>
      <g clip-path="url(#bkClip)">
        <path d="{poly_to_path(boro_data['Queens'], b_proj)}" fill="{BORO_OTHER}" stroke="#CFC8BC" stroke-width="0.9"/>
        <path d="{poly_to_path(boro_data['Manhattan'], b_proj)}" fill="{BORO_OTHER}" stroke="#CFC8BC" stroke-width="0.9"/>
        <path d="{poly_to_path(boro_data['Brooklyn'], b_proj)}" fill="{BORO_BRONX}" stroke="#8F877B" stroke-width="1.4"/>
        <!-- B41 Flatbush highlighted -->
        <path d="{b41_line}" fill="none" stroke="#FFFFFF" stroke-width="9" stroke-linecap="round"/>
        <path d="{b41_line}" fill="none" stroke="{EMERALD}" stroke-width="5.5" stroke-linecap="round"/>
        <circle cx="{b41_p0[0]:.1f}" cy="{b41_p0[1]:.1f}" r="3.2" fill="#FFFFFF" stroke="{EMERALD}" stroke-width="1.8"/>
        <circle cx="{b41_p1[0]:.1f}" cy="{b41_p1[1]:.1f}" r="3.2" fill="#FFFFFF" stroke="{EMERALD}" stroke-width="1.8"/>
        <text x="{IX+150}" y="{IY+178}" text-anchor="middle" class="ui" font-size="9.5" font-weight="800" fill="#9A9286" letter-spacing="1.4">BROOKLYN</text>
        <!-- Crisp leader callout inside inset -->
        <path d="M {b41_mid[0]+3:.1f},{b41_mid[1]:.1f} L {IX+148},{IY+116} L {IX+148},{IY+98}" fill="none" stroke="#FFFFFF" stroke-width="3.2"/>
        <path d="M {b41_mid[0]+3:.1f},{b41_mid[1]:.1f} L {IX+148},{IY+116} L {IX+148},{IY+98}" fill="none" stroke="{EMERALD}" stroke-width="1.5"/>
        <circle cx="{b41_mid[0]:.1f}" cy="{b41_mid[1]:.1f}" r="4.0" fill="#FFFFFF" stroke="{EMERALD}" stroke-width="1.9"/>
        <rect x="{IX+124}" y="{IY+54}" width="154" height="44" rx="5" fill="#ECFDF5" stroke="{EMERALD}" stroke-width="1.2"/>
        <text x="{IX+201}" y="{IY+71}" text-anchor="middle" class="ui" font-size="10.0" font-weight="800" fill="{INK}">B41 Flatbush Ave</text>
        <text x="{IX+201}" y="{IY+88}" text-anchor="middle" class="pf" font-size="13.5" font-weight="700" fill="{EMERALD}">+35.0% <tspan class="ui" font-size="8.6" font-weight="600" fill="{SLATE}">(Vital City +38%)</tspan></text>
        <text x="{IX+14}" y="{IY+IH-10}" class="ui" font-size="8.6" font-weight="600" fill="{SLATE}">0.85 mi center lane · Nov. 2026</text>
      </g>
      <!-- Inset header strip -->
      <rect x="{IX}" y="{IY}" width="{IW}" height="44" rx="7" fill="{INK}"/>
      <rect x="{IX}" y="{IY+36}" width="{IW}" height="8" fill="{INK}"/>
      <text x="{IX+14}" y="{IY+19}" class="ui" font-size="9.2" font-weight="800" fill="#5EEAD4" letter-spacing="1.0">OUTSIDE BENCHMARK  ·  BROOKLYN</text>
      <text x="{IX+14}" y="{IY+34}" class="ui" font-size="9.4" font-weight="500" fill="#E7E5E4">Separate borough, south of Manhattan</text>
    </g>"""

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1050" viewBox="0 0 1200 1050">
  {svg_defs_common()}
  <defs>
    <clipPath id="mapClip">
      <rect x="{MX}" y="{MY}" width="{MW}" height="{MH}" rx="10"/>
    </clipPath>
  </defs>
  <rect width="1200" height="1050" fill="{BG_PAPER}"/>
  <rect x="0" y="0" width="1200" height="4" fill="{INK}"/>

  <!-- Header -->
  <text x="36" y="34" class="ui" font-size="10.5" font-weight="800" fill="{SLATE}" letter-spacing="1.4">GEOGRAPHIC OVERVIEW  ·  2017–DEC. 2026</text>
  <text x="36" y="75" class="pf" font-size="37.5" font-weight="700" fill="{INK}" letter-spacing="-0.6">Where Bronx Buses Sped Up—and Where They Still Crawl</text>
  <text x="36" y="103" class="ui" font-size="13.8" font-weight="500" fill="{SLATE}">All 12 measured Bronx street upgrades, 4 upcoming slow streets, and Brooklyn’s Flatbush Ave benchmark</text>

  <!-- Map frame & water -->
  <rect x="{MX}" y="{MY}" width="{MW}" height="{MH}" rx="10" fill="{WATER}" stroke="{BORDER_STRONG}" stroke-width="1.4"/>
  <g clip-path="url(#mapClip)">
    {"".join(other_boros_svg)}
    {bronx_svg}
    {"".join(bg_paths)}
    {"".join(riv_svg)}
    {"".join(nb_svg)}
    {"".join(upcoming_paths)}
    {"".join(corridor_paths)}
    {"".join(leaders)}
    {"".join(pills)}

    <!-- North arrow + 1-mile scale bar -->
    <g transform="translate(64,154)">
      <circle cx="0" cy="0" r="18" fill="{CARD_BG}" stroke="{BORDER_STRONG}" stroke-width="1" opacity="0.94"/>
      <path d="M 0 -12 L 5 4 L 0 0.5 L -5 4 Z" fill="{INK}"/>
      <text x="0" y="13.5" text-anchor="middle" class="ui" font-size="7.5" font-weight="800" fill="{INK}">N</text>
    </g>
    <g transform="translate(56,872)">
      <rect x="-8" y="-22" width="{one_mile_px+34:.1f}" height="32" rx="5" fill="{CARD_BG}" stroke="{BORDER_STRONG}" stroke-width="0.9" opacity="0.94"/>
      <line x1="0" y1="0" x2="{one_mile_px:.1f}" y2="0" stroke="{INK}" stroke-width="2.2"/>
      <line x1="0" y1="-4.5" x2="0" y2="4.5" stroke="{INK}" stroke-width="1.8"/>
      <line x1="{one_mile_px:.1f}" y1="-4.5" x2="{one_mile_px:.1f}" y2="4.5" stroke="{INK}" stroke-width="1.8"/>
      <text x="{one_mile_px/2:.1f}" y="-8" text-anchor="middle" class="ui" font-size="8.6" font-weight="800" fill="{INK}">1 MILE</text>
    </g>

    {inset_svg}
  </g>
  <rect x="{MX}" y="{MY}" width="{MW}" height="{MH}" rx="10" fill="none" stroke="{BORDER_STRONG}" stroke-width="1.4"/>

  <!-- Legend Bar -->
  <rect x="36" y="920" width="1128" height="72" rx="8" fill="{CARD_BG}" stroke="{BORDER}" stroke-width="1.2"/>
  <text x="58" y="942" class="ui" font-size="9.0" font-weight="800" fill="{MUTED}" letter-spacing="1.1">MAP LEGEND  ·  MEASURED MEDIAN SPEED CHANGE</text>

  <!-- Row of 5 legend swatches -->
  <g transform="translate(58,954)">
    <line x1="0" y1="12" x2="34" y2="12" stroke="{EMERALD}" stroke-width="6" stroke-linecap="round"/>
    <text x="44" y="16" class="ui" font-size="11.2" font-weight="700" fill="{INK}">+13% to +22%  <tspan font-weight="500" fill="{SLATE}">(Busway / center-median)</tspan></text>

    <line x1="276" y1="12" x2="310" y2="12" stroke="{AMBER}" stroke-width="6" stroke-linecap="round"/>
    <text x="320" y="16" class="ui" font-size="11.2" font-weight="700" fill="{INK}">+3% to +13%  <tspan font-weight="500" fill="{SLATE}">(&amp; early Fordham*)</tspan></text>

    <line x1="528" y1="12" x2="562" y2="12" stroke="{ORANGE}" stroke-width="6" stroke-linecap="round"/>
    <text x="572" y="16" class="ui" font-size="11.2" font-weight="700" fill="{INK}">≤ +3%  <tspan font-weight="500" fill="{SLATE}">(Flat curb paint / slower)</tspan></text>

    <line x1="786" y1="12" x2="824" y2="12" stroke="{NAVY}" stroke-width="4" stroke-dasharray="7,4" stroke-linecap="round"/>
    <text x="834" y="16" class="ui" font-size="11.2" font-weight="700" fill="{INK}">Upcoming slow streets  <tspan font-weight="500" fill="{SLATE}">(4 corridors)</tspan></text>
  </g>
  <text x="58" y="984" class="ui" font-size="9.0" font-weight="500" fill="{MUTED}">*Fordham Rd offset lanes opened Dec. 11, 2026 (early Week 1–2 read: +2.8% all day, +8.2% AM rush).  Background thin lines = 42 regular Bronx GTFS bus routes.</text>

  <!-- Source footer -->
  <text x="36" y="1024" class="ui" font-size="10.0" font-weight="500" fill="{MUTED}">Source: Bus-Data-NYC, Cornell Tech Bus Observatory, MTA, NYC Open Data (Borough Boundaries &amp; GTFS). Projection: equirectangular corrected at 40.85°N.</text>
  <text x="1164" y="1024" text-anchor="end" class="ui" font-size="10.0" font-weight="700" fill="{SLATE}">Bronx Bus Upgrade Study</text>
</svg>"""


# ---------------------------------------------------------------------------
# Graphic 3: How to Read Every Corridor's Two Posters (1200x675 -> 2400x1350)
# ---------------------------------------------------------------------------

def draw_callout_card(
    x: float,
    y: float,
    w: float,
    h: float,
    num: int,
    title: str,
    body1: str,
    body2: str,
    accent: str,
    bg: str = CARD_BG,
) -> str:
    return f"""
  <g filter="url(#pillShadow)">
    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" fill="{bg}" stroke="{accent}" stroke-width="1.3"/>
    <circle cx="{x+18:.1f}" cy="{y+20:.1f}" r="10.5" fill="{accent}"/>
    <text x="{x+18:.1f}" y="{y+24:.1f}" text-anchor="middle" class="ui" font-size="10.5" font-weight="800" fill="#FFFFFF">{num}</text>
    <text x="{x+34:.1f}" y="{y+19.5:.1f}" class="ui" font-size="10.6" font-weight="800" fill="{INK}">{esc(title)}</text>
    <text x="{x+12:.1f}" y="{y+38:.1f}" class="ui" font-size="9.4" font-weight="500" fill="{SLATE}">{esc(body1)}</text>
    <text x="{x+12:.1f}" y="{y+51.5:.1f}" class="ui" font-size="9.4" font-weight="500" fill="{SLATE}">{esc(body2)}</text>
  </g>"""


def build_how_to_read_svg(p1_href: str, p2_href: str) -> str:
    # Two 4:5 posters at 336x420 px -> razor-sharp inside 1200x675 (2400x1350 raster)
    pw, ph = 336, 420
    p1x, p1y = 228, 152
    p2x, p2y = 636, 152

    # Key normalized anchor spots measured from actual bx36 poster1/poster2 PNGs:
    p1_kpi_tx, p1_kpi_ty = p1x + 0.044 * pw, p1y + 0.305 * ph
    p1_iso_tx, p1_iso_ty = p1x + 0.255 * pw, p1y + 0.595 * ph
    p1_ft_tx, p1_ft_ty = p1x + 0.040 * pw, p1y + 0.948 * ph

    p2_bef_tx, p2_bef_ty = p2x + 0.960 * pw, p2y + 0.228 * ph
    p2_aft_tx, p2_aft_ty = p2x + 0.960 * pw, p2y + 0.608 * ph
    p2_28_tx, p2_28_ty = p2x + 0.958 * pw, p2y + 0.335 * ph
    p2_8_tx, p2_8_ty = p2x + 0.958 * pw, p2y + 0.720 * ph
    p2_lime_tx, p2_lime_ty = p2x + 0.140 * pw, p2y + 0.705 * ph
    p2_orng_tx, p2_orng_ty = p2x + 0.365 * pw, p2y + 0.768 * ph
    p2_white_y = p2y + 0.888 * ph  # Verified blank white band above footer caption (dark=0.0000)

    # Left callout cards (Poster 1)
    c_l1 = draw_callout_card(
        34, 214, 174, 62, 1,
        "Headline speed gain",
        "Big serif number shows %",
        "faster vs. prior-year trips.",
        EMERALD, "#ECFDF5",
    )
    c_l2 = draw_callout_card(
        34, 342, 174, 62, 2,
        "3D street & lane shape",
        "Real NYC buildings & the",
        "exact painted lane layout.",
        BUS_RED, "#FEF2F2",
    )
    c_l3 = draw_callout_card(
        34, 488, 174, 62, 3,
        "Stretch & launch date",
        "Exact blocks, dates, and",
        "number of trips analyzed.",
        SLATE, CARD_BG,
    )

    # Right callout cards (Poster 2 — pointers 1 & 4 on right margin, 2 & 3 cleanly below Poster 2!)
    c_r1 = draw_callout_card(
        992, 184, 174, 68, 1,
        "Before vs. After",
        "1,000 real trips on top,",
        "1,000 after upgrade below.",
        INK, CARD_BG,
    )
    c_r4 = draw_callout_card(
        992, 368, 174, 68, 4,
        "Big % = stuck share",
        "Trips slower than cutoff",
        "(here: 28% fell to 8%).",
        ORANGE, "#FFF7ED",
    )
    # 2 side-by-side compact pills cleanly BELOW Poster 2 pointing UP into the AFTER graph!
    c_b2 = (
        f'<g filter="url(#pillShadow)">'
        f'<rect x="614" y="590" width="182" height="50" rx="7" fill="#F0FDF4" stroke="{GREEN}" stroke-width="1.3"/>'
        f'<circle cx="631" cy="609" r="9.5" fill="{GREEN}"/>'
        f'<text x="631" y="612.8" text-anchor="middle" class="ui" font-size="9.8" font-weight="800" fill="#FFFFFF">2</text>'
        f'<text x="646" y="612.5" class="ui" font-size="10.0" font-weight="800" fill="{INK}">Steep line = gliding fast</text>'
        f'<text x="625" y="629.5" class="ui" font-size="9.0" font-weight="500" fill="{SLATE}">Quick lime-yellow trips climb up fast.</text>'
        f'</g>'
    )
    c_b3 = (
        f'<g filter="url(#pillShadow)">'
        f'<rect x="808" y="590" width="186" height="50" rx="7" fill="#FFF7ED" stroke="{ORANGE}" stroke-width="1.3"/>'
        f'<circle cx="825" cy="609" r="9.5" fill="{ORANGE}"/>'
        f'<text x="825" y="612.8" text-anchor="middle" class="ui" font-size="9.8" font-weight="800" fill="#FFFFFF">3</text>'
        f'<text x="840" y="612.5" class="ui" font-size="10.0" font-weight="800" fill="{INK}">Flat orange = stuck</text>'
        f'<text x="819" y="629.5" class="ui" font-size="9.0" font-weight="500" fill="{SLATE}">Stalled &gt;8 min behind cars or lights.</text>'
        f'</g>'
    )

    # Matching takeaway tip pill under Poster 1 for clean horizontal balance
    tip_left = (
        f'<rect x="228" y="590" width="336" height="50" rx="7" fill="#F4EFE6" stroke="{BORDER_STRONG}" stroke-width="1.1"/>'
        f'<text x="242" y="611" class="ui" font-size="9.0" font-weight="800" fill="{EMERALD}" letter-spacing="0.8">PRO TIP</text>'
        f'<text x="242" y="627.5" class="ui" font-size="9.6" font-weight="500" fill="{SLATE}">Compare any corridor’s yellow bar to the city’s 20% speed-up goal.</text>'
    )

    # Crisp SVG leader arrows with white halo
    def arrow(d: str, col: str, marker: str) -> str:
        return (
            f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round" opacity="0.88"/>'
            f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" marker-end="url(#{marker})"/>'
        )

    leaders_svg = (
        # Poster 1 left pointers
        arrow(f"M 208 245 C 222 245, 224 {p1_kpi_ty:.1f}, {p1_kpi_tx:.1f} {p1_kpi_ty:.1f}", EMERALD, "arrEmerald")
        + arrow(f"M 208 373 C 232 373, 240 {p1_iso_ty:.1f}, {p1_iso_tx:.1f} {p1_iso_ty:.1f}", BUS_RED, "arrOrange")
        + arrow(f"M 208 519 C 222 519, 222 {p1_ft_ty:.1f}, {p1_ft_tx:.1f} {p1_ft_ty:.1f}", SLATE, "arrSlate")
        # Poster 2 right pointer #1 (BEFORE + AFTER headers — stops cleanly right of "End of the stretch")
        + arrow(f"M 992 218 C 979 218, 978 {p2_bef_ty:.1f}, {p2_bef_tx:.1f} {p2_bef_ty:.1f}", INK, "arrInk")
        + f'<path d="M 992 232 C 983 266, 984 342, 977 {p2_aft_ty:.1f} L {p2_aft_tx:.1f} {p2_aft_ty:.1f}" fill="none" stroke="#FFFFFF" stroke-width="3.6" opacity="0.80"/>'
        + f'<path d="M 992 232 C 983 266, 984 342, 977 {p2_aft_ty:.1f} L {p2_aft_tx:.1f} {p2_aft_ty:.1f}" fill="none" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4,3" marker-end="url(#arrInk)"/>'
        # Poster 2 right pointer #4 (28% and 8% — stops cleanly right of serif numerals)
        + arrow(f"M 992 388 C 978 388, 979 {p2_28_ty:.1f}, {p2_28_tx:.1f} {p2_28_ty:.1f}", ORANGE, "arrOrange")
        + arrow(f"M 992 418 C 978 418, 979 {p2_8_ty:.1f}, {p2_8_tx:.1f} {p2_8_ty:.1f}", ORANGE, "arrOrange")
        # Poster 2 bottom pointer #2: climbs outside left edge of Poster 2, enters cleanly into steep lime bundle!
        + arrow(f"M 622 590 L 622 {p2_lime_ty:.1f} L {p2_lime_tx:.1f} {p2_lime_ty:.1f}", GREEN, "arrEmerald")
        # Poster 2 bottom pointer #3: climbs outside right edge of Poster 2, runs left inside blank gap above footer, steps up cleanly between 8 min & 15!
        + arrow(f"M 982 590 L 982 {p2_white_y:.1f} L {p2x + 0.47 * pw:.1f} {p2_white_y:.1f} L {p2x + 0.47 * pw:.1f} {p2_orng_ty:.1f} L {p2_orng_tx:.1f} {p2_orng_ty:.1f}", ORANGE, "arrOrange")
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">
  {svg_defs_common()}
  <rect width="1200" height="675" fill="{BG_PAPER}"/>
  <rect x="0" y="0" width="1200" height="4" fill="{EMERALD}"/>

  <!-- Header -->
  <text x="34" y="30" class="ui" font-size="10.0" font-weight="800" fill="{SLATE}" letter-spacing="1.4">READER’S GUIDE  ·  LIVE EXAMPLE: BX36 EAST TREMONT AVE BUSWAY</text>
  <text x="34" y="66" class="pf" font-size="33.5" font-weight="700" fill="{INK}" letter-spacing="-0.5">How to Read Every Corridor’s Two Posters in 10 Seconds</text>
  <text x="34" y="90" class="ui" font-size="13.2" font-weight="500" fill="{SLATE}">Using East Tremont Avenue (Bx36 Busway, +18.0% faster) as a live example—every corridor uses this exact format.</text>
  <line x1="34" y1="106" x2="1166" y2="106" stroke="{BORDER}" stroke-width="1.2"/>

  <!-- Section headers above each poster -->
  <rect x="{p1x}" y="120" width="224" height="22" rx="11" fill="{INK}"/>
  <text x="{p1x+112}" y="134.5" text-anchor="middle" class="ui" font-size="9.2" font-weight="800" fill="#FAF6F0" letter-spacing="0.9">POSTER 1  ·  STREET &amp; SPEED GAIN</text>

  <rect x="{p2x}" y="120" width="224" height="22" rx="11" fill="{INK}"/>
  <text x="{p2x+112}" y="134.5" text-anchor="middle" class="ui" font-size="9.2" font-weight="800" fill="#FAF6F0" letter-spacing="0.9">POSTER 2  ·  2,000 REAL BUS TRIPS</text>

  <!-- Subtle vertical divider between Left and Right halves -->
  <line x1="598" y1="120" x2="598" y2="636" stroke="{BORDER_STRONG}" stroke-width="1.1" stroke-dasharray="4,4"/>

  <!-- Framed bx36 posters -->
  <g filter="url(#posterShadow)">
    <rect x="{p1x-3}" y="{p1y-3}" width="{pw+6}" height="{ph+6}" rx="6" fill="#FFFFFF" stroke="{BORDER_STRONG}" stroke-width="1.2"/>
    <image href="{p1_href}" x="{p1x}" y="{p1y}" width="{pw}" height="{ph}" preserveAspectRatio="xMidYMid meet"/>
  </g>
  <g filter="url(#posterShadow)">
    <rect x="{p2x-3}" y="{p2y-3}" width="{pw+6}" height="{ph+6}" rx="6" fill="#FFFFFF" stroke="{BORDER_STRONG}" stroke-width="1.2"/>
    <image href="{p2_href}" x="{p2x}" y="{p2y}" width="{pw}" height="{ph}" preserveAspectRatio="xMidYMid meet"/>
  </g>

  <!-- Callout arrows & cards -->
  {leaders_svg}
  {c_l1}
  {c_l2}
  {c_l3}
  {c_r1}
  {c_r4}
  {c_b2}
  {c_b3}
  {tip_left}

  <!-- Tiny footer -->
  <text x="34" y="661" class="ui" font-size="9.5" font-weight="500" fill="{MUTED}">Example posters from East Tremont Ave (Sept. 19, 2026 busway launch). All 12 Bronx corridors + Brooklyn B41 follow this identical layout.</text>
  <text x="1166" y="661" text-anchor="end" class="ui" font-size="9.5" font-weight="700" fill="{SLATE}">Bronx Bus Upgrade Study</text>
</svg>"""


def render_all() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    PUB_DIR.mkdir(parents=True, exist_ok=True)
    POSTERS_COPY_DIR.mkdir(parents=True, exist_ok=True)

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    # Embedded base64 WebP thumbnails for standalone explainer_how_to_read.svg (sharp at 2400x1350!)
    p1_b64_svg, p1_svg_bytes = image_to_webp_b64(BX36_P1, width=900, quality=88, method=6)
    p2_b64_svg, p2_svg_bytes = image_to_webp_b64(BX36_P2, width=900, quality=88, method=6)
    print(f"Embedded bx36 WebP thumbnails in SVG: P1={p1_svg_bytes//1024}KB, P2={p2_svg_bytes//1024}KB")

    specs = [
        ("street_designs", "explainer_4_street_designs", 1200, 800, build_4_street_designs_svg(data), None),
        ("bronx_map", "explainer_bronx_map", 1200, 1050, build_bronx_map_svg(data), None),
        (
            "how_to_read",
            "explainer_how_to_read",
            1200,
            675,
            build_how_to_read_svg(p1_b64_svg, p2_b64_svg),
            build_how_to_read_svg(BX36_P1.resolve().as_uri(), BX36_P2.resolve().as_uri()),
        ),
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for key, stem, w, h, standalone_svg, html_svg in specs:
            svg_path = FIG_DIR / f"{stem}.svg"
            png_path = FIG_DIR / f"{stem}.png"
            svg_path.write_text(standalone_svg, encoding="utf-8")

            tmp_html = FIG_DIR / f"_{stem}.html"
            tmp_html.write_text(wrap_svg_html(html_svg or standalone_svg, w, h), encoding="utf-8")
            try:
                page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
                page.goto(tmp_html.resolve().as_uri(), wait_until="load")
                page.evaluate("() => document.fonts.ready")
                page.wait_for_timeout(150)
                page.screenshot(path=str(png_path), full_page=False)
                page.close()
            finally:
                tmp_html.unlink(missing_ok=True)

            with Image.open(png_path) as im:
                print(f"Rendered {stem}: PNG {im.size[0]}x{im.size[1]}, SVG {svg_path.stat().st_size//1024}KB")
        browser.close()

    # Encode WebP b64 JSON (width=1100, quality=82, method=6)
    webp_dict: dict[str, str] = {}
    for key, stem, *_ in specs:
        png_path = FIG_DIR / f"{stem}.png"
        data_uri, raw_len = image_to_webp_b64(png_path, width=1100, quality=82, method=6)
        webp_dict[key] = data_uri
        print(f"WebP {key}: {raw_len:,} bytes ({len(data_uri):,} b64 chars)")

        dst = POSTERS_COPY_DIR / f"{stem}.png"
        shutil.copy2(png_path, dst)
        print(f"Copied -> {dst}")

    webp_json_path = PUB_DIR / "explainers_webp_b64.json"
    webp_json_path.write_text(json.dumps(webp_dict), encoding="utf-8")
    print(f"Wrote {webp_json_path} ({webp_json_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    render_all()
