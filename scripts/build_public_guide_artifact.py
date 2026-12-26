#!/usr/bin/env python3
"""Assemble self-contained generative_ui HTML artifact: bronx_buses_public_guide.html.

Embeds:
  - public_story_data.json (plain-English metrics, routes, ACE/TSP, upcoming, map polygons)
  - posters_webp_b64.json (all 26 700x875 WebP corridor posters as data-URIs)
  - explainers_webp_b64.json (3 1100px WebP explainer graphics as data-URIs)

Follows Antigravity generative_ui constraints strictly:
  - Allowlisted gstatic Tailwind CSS only
  - Semantic CSS variables (--background, --card, --border, --foreground, --muted-foreground, etc.)
  - Minimum 12px (text-xs) text everywhere, including SVG labels
  - Responsive 360px+ mobile to desktop widescreen
  - Zero external CDN or file:// image dependencies
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIR = ROOT / "outputs" / "public"
# Output dir: set BRONX_ARTIFACT_DIR to publish elsewhere (defaults to outputs/public/)
ARTIFACT_DIR = Path(os.environ.get("BRONX_ARTIFACT_DIR") or (ROOT / "outputs" / "public"))
OUT_HTML = ARTIFACT_DIR / "bronx_buses_public_guide.html"

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Bronx Buses for Everyone — Plain-English Rider &amp; Outsider Guide</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    html { scroll-behavior: smooth; }
    .tabular-nums { font-variant-numeric: tabular-nums lining-nums; }
    .poster-frame img { display: block; width: 100%; height: auto; border-radius: 0.5rem; }
    .svg-corridor { cursor: pointer; transition: stroke-width 0.15s ease, opacity 0.15s ease; }
    .svg-corridor:hover { opacity: 1; }
    details summary::-webkit-details-marker { display: none; }
    details summary { list-style: none; }
    .lightbox-backdrop { background: color-mix(in srgb, var(--background) 92%, transparent); backdrop-filter: blur(4px); }
    .no-scrollbar::-webkit-scrollbar { display: none; }
    .no-scrollbar { -ms-overflow-style: none; scrollbar-width: none; }
  </style>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased m-0 p-0">

  <!-- Sticky compact top nav -->
  <nav aria-label="Section navigation" class="sticky top-0 z-30 bg-[var(--background)] border-b border-[var(--border)]">
    <div class="max-w-6xl mx-auto px-3 sm:px-6 h-12 flex items-center justify-between gap-3">
      <a href="#top" class="text-xs font-bold tracking-wide whitespace-nowrap text-[var(--foreground)] shrink-0">
        BRONX BUS GUIDE
      </a>
      <div class="flex items-center gap-1.5 sm:gap-2 overflow-x-auto no-scrollbar whitespace-nowrap text-xs">
        <a href="#find-my-bus" class="px-2.5 py-1 rounded-md hover:bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition">Find My Bus</a>
        <a href="#street-guide" class="px-2.5 py-1 rounded-md hover:bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition">60-Sec Guide</a>
        <a href="#map-section" class="px-2.5 py-1 rounded-md hover:bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition">Map</a>
        <a href="#gallery" class="px-2.5 py-1 rounded-md hover:bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition">All 13 Streets</a>
        <a href="#cameras-upcoming" class="px-2.5 py-1 rounded-md hover:bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition">Cameras &amp; Next</a>
        <a href="#methods" class="px-2.5 py-1 rounded-md hover:bg-[var(--card)] text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition">Methods</a>
      </div>
    </div>
  </nav>

  <main id="top" class="max-w-6xl mx-auto px-3 sm:px-6 py-6 sm:py-8 space-y-10 min-w-0">

    <!-- 1. Hero -->
    <header class="space-y-5 border-b border-[var(--border)] pb-8">
      <div class="space-y-3 max-w-4xl">
        <p class="text-xs font-semibold uppercase tracking-widest text-[var(--muted-foreground)]">
          Public Guide · 41.3 Million Real Bus GPS Pings (2017–Dec. 2026) · Bronx &amp; Brooklyn
        </p>
        <h1 class="text-2xl sm:text-4xl font-bold tracking-tight leading-tight">
          Why some Bronx buses started flying — and others still crawl slower than walking
        </h1>
        <p class="text-sm sm:text-base text-[var(--muted-foreground)] leading-relaxed max-w-3xl">
          Inspired by <em>Vital City</em>’s viral report on Brooklyn’s Flatbush Avenue (<strong>+38% faster</strong> once cars gave up space), we tracked every major Bronx bus upgrade from 2017 through December 2026. Pick your route below to see what actually happened on your street—in plain English, minutes saved, and real trip maps.
        </p>
      </div>

      <!-- 4 plain-English headline cards -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">Brooklyn proof (B41 Flatbush)</div>
          <div class="text-2xl sm:text-3xl font-bold tabular-nums text-[var(--success)]">+35.0%</div>
          <div class="text-xs text-[var(--muted-foreground)]">Stuck &gt;10m: 1 in 3 → 1 in 25</div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">Bronx busways &amp; center lanes</div>
          <div class="text-2xl sm:text-3xl font-bold tabular-nums text-[var(--success)]">+18.0%</div>
          <div class="text-xs text-[var(--muted-foreground)]">Median of 3 streets (+14% to +21%)</div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">Offset “floating” bus lanes</div>
          <div class="text-2xl sm:text-3xl font-bold tabular-nums text-[var(--warning)]">+9.8%</div>
          <div class="text-xs text-[var(--muted-foreground)]">Median of 4 (mature 3: +10.0%)</div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">Curb paint, cameras &amp; lights</div>
          <div class="text-2xl sm:text-3xl font-bold tabular-nums text-[var(--error)]">−0.1%</div>
          <div class="text-xs text-[var(--muted-foreground)]">1.34M camera tickets, ~0 gain</div>
        </div>
      </div>

      <!-- Brisk walking speed benchmark strip -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 class="text-sm font-semibold">How fast is a Bronx bus compared with just walking?</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Dashed line = brisk New York walking pace (<strong>3.8 mph</strong>). Click any bar to inspect that street.</p>
          </div>
          <span class="text-xs px-2 py-0.5 rounded border border-[var(--border)] bg-[var(--content)] text-[var(--muted-foreground)]">After upgrade (2026 / post-launch)</span>
        </div>
        <div id="walkCompareBars" class="space-y-2"></div>
      </div>
    </header>

    <!-- 2. Find My Bronx Bus -->
    <section id="find-my-bus" class="space-y-4 scroll-mt-16">
      <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div class="space-y-1">
          <h2 class="text-xl sm:text-2xl font-bold tracking-tight">Find My Bronx Bus</h2>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)]">Tap a major route pill—or search any Bronx bus—to see minutes saved, stuck-bus odds, and both visual posters.</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <label for="allRouteSelect" class="sr-only">Choose any Bronx route</label>
          <select id="allRouteSelect" class="text-xs px-3 py-2 rounded-lg bg-[var(--card)] border border-[var(--border)] text-[var(--foreground)] min-w-0 max-w-full">
            <option value="">All 52 routes…</option>
          </select>
        </div>
      </div>

      <!-- Horizontal scrollable featured route pills -->
      <div id="routePills" class="flex items-center gap-2 overflow-x-auto pb-1 no-scrollbar" role="group" aria-label="Featured bus routes"></div>

      <!-- Active corridor selector (shown when a route covers multiple corridors) -->
      <div id="multiCorridorBar" class="hidden flex-wrap items-center gap-2"></div>

      <!-- Commuter Result Card -->
      <div id="commuterCard" class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-4 sm:p-6 space-y-5"></div>
    </section>

    <!-- 3. New to NYC? 60-Second Street Guide -->
    <section id="street-guide" class="space-y-5 scroll-mt-16 pt-2 border-t border-[var(--border)]">
      <div class="space-y-1 max-w-3xl">
        <h2 class="text-xl sm:text-2xl font-bold tracking-tight">New to New York? The 60-Second Guide</h2>
        <p class="text-xs sm:text-sm text-[var(--muted-foreground)] leading-relaxed">
          Most Bronx households don’t own a car. Because New York’s subways run mostly <strong>north–south into Manhattan</strong>, east–west buses are how 1.4 million Bronx residents reach jobs, hospitals, schools, and subway transfers. These two visual guides explain everything in under a minute.
        </p>
      </div>

      <div class="grid grid-cols-1 gap-5">
        <figure class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-3 sm:p-4 space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2 px-1">
            <figcaption class="text-sm font-semibold">1. Four Ways to Build a Bus Lane—and Why Paint Alone Loses</figcaption>
            <button type="button" data-zoom-explainer="street_designs" data-zoom-title="Four Ways to Build a Bus Lane" class="text-xs px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--background)] hover:bg-[var(--content)] text-[var(--foreground)] cursor-pointer">Tap to zoom</button>
          </div>
          <img id="imgExplainerDesigns" alt="Four-panel street cross-section diagram comparing busways (+18%), center lanes (+14% to +35%), offset lanes (+10%), and curbside paint or cameras alone (near 0%)." class="w-full h-auto rounded-lg cursor-zoom-in border border-[var(--border)]" />
        </figure>

        <figure class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-3 sm:p-4 space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2 px-1">
            <figcaption class="text-sm font-semibold">2. How to Read Each Street’s Two Posters in 10 Seconds</figcaption>
            <button type="button" data-zoom-explainer="how_to_read" data-zoom-title="How to Read Each Street's Two Posters in 10 Seconds" class="text-xs px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--background)] hover:bg-[var(--content)] text-[var(--foreground)] cursor-pointer">Tap to zoom</button>
          </div>
          <img id="imgExplainerHowToRead" alt="Annotated 10-second reading guide around East Tremont Avenue Bx36 Poster 1 (3D street view) and Poster 2 (2,000 real bus trips)." class="w-full h-auto rounded-lg cursor-zoom-in border border-[var(--border)]" />
        </figure>
      </div>

      <!-- Plain-English quick glossary -->
      <div class="space-y-2">
        <h3 class="text-sm font-semibold">Quick Street Glossary (No Transit Degree Needed)</h3>
        <div id="glossaryGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3"></div>
      </div>
    </section>

    <!-- 4. Interactive Bronx Corridor Map -->
    <section id="map-section" class="space-y-4 scroll-mt-16 pt-2 border-t border-[var(--border)]">
      <div class="flex flex-wrap items-end justify-between gap-3">
        <div class="space-y-1">
          <h2 class="text-xl sm:text-2xl font-bold tracking-tight">Where Buses Sped Up—and Where They Still Crawl</h2>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)]">Click any colored corridor on the interactive map to jump straight to its plain-English story and posters.</p>
        </div>
        <div class="flex items-center gap-1.5 text-xs bg-[var(--card)] border border-[var(--border)] rounded-lg p-1">
          <button type="button" id="btnMapInteractive" class="px-2.5 py-1 rounded-md font-semibold cursor-pointer">Interactive Map</button>
          <button type="button" id="btnMapPrint" class="px-2.5 py-1 rounded-md font-semibold cursor-pointer">Annotated Print Map</button>
        </div>
      </div>

      <div id="mapInteractiveWrap" class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-3 sm:p-4 space-y-3">
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-[var(--muted-foreground)]">
          <span class="flex items-center gap-1.5"><span class="inline-block w-3.5 h-1.5 rounded bg-[var(--success)]"></span> Big win (+13% to +22%)</span>
          <span class="flex items-center gap-1.5"><span class="inline-block w-3.5 h-1.5 rounded bg-[var(--warning)]"></span> Offset lane (+3% to +13%)</span>
          <span class="flex items-center gap-1.5"><span class="inline-block w-3.5 h-1.5 rounded bg-[var(--error)]"></span> Curb paint / mixed (≤ +3%)</span>
          <span class="flex items-center gap-1.5"><span class="inline-block w-3.5 h-0 border-t-2 border-dashed border-[var(--primary)]"></span> Upcoming slow street</span>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
          <div class="lg:col-span-2 w-full overflow-x-auto rounded-xl border border-[var(--border)] bg-[var(--content)] relative">
            <svg id="bronxInteractiveSvg" viewBox="0 0 760 540" class="w-full h-auto block min-w-[320px]" role="img" aria-label="Interactive map of Bronx bus upgrade corridors and 4 upcoming slow streets"></svg>
          </div>
          <div id="mapSideDetail" class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-4 space-y-3 min-w-0"></div>
        </div>
      </div>

      <div id="mapPrintWrap" class="hidden bg-[var(--card)] border border-[var(--border)] rounded-2xl p-3 sm:p-4 space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2 px-1">
          <span class="text-xs text-[var(--muted-foreground)]">Annotated print edition with neighborhood labels, river names, and Brooklyn B41 Flatbush inset</span>
          <button type="button" data-zoom-explainer="bronx_map" data-zoom-title="Where Bronx Buses Sped Up — Annotated Map" class="text-xs px-2.5 py-1 rounded-md border border-[var(--border)] bg-[var(--background)] hover:bg-[var(--content)] cursor-pointer">Tap to zoom</button>
        </div>
        <img id="imgExplainerMap" alt="Annotated editorial map of the Bronx showing all 12 upgraded bus corridors, 4 upcoming slow corridors, and a Brooklyn inset for Flatbush Ave B41." class="w-full h-auto rounded-lg cursor-zoom-in border border-[var(--border)]" />
      </div>
    </section>

    <!-- 5. All 13 Streets Dual-Poster Gallery -->
    <section id="gallery" class="space-y-4 scroll-mt-16 pt-2 border-t border-[var(--border)]">
      <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div class="space-y-1">
          <h2 class="text-xl sm:text-2xl font-bold tracking-tight">All 13 Streets — Every Visual Poster (26 Total)</h2>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)]">Every street pairs a 3D building-by-building view (left) with 2,000 real weekday bus trips (right). Tap any poster to enlarge.</p>
        </div>
        <div id="galleryFilters" class="flex items-center gap-1.5 overflow-x-auto no-scrollbar whitespace-nowrap text-xs">
          <button type="button" data-gfilter="all" class="gf-btn px-3 py-1.5 rounded-lg border border-[var(--border)] font-semibold cursor-pointer">All 13</button>
          <button type="button" data-gfilter="dedicated" class="gf-btn px-3 py-1.5 rounded-lg border border-[var(--border)] font-semibold cursor-pointer">Busway / Center (4)</button>
          <button type="button" data-gfilter="offset" class="gf-btn px-3 py-1.5 rounded-lg border border-[var(--border)] font-semibold cursor-pointer">Offset (4)</button>
          <button type="button" data-gfilter="curb" class="gf-btn px-3 py-1.5 rounded-lg border border-[var(--border)] font-semibold cursor-pointer">Curb / Mixed (5)</button>
        </div>
      </div>
      <div id="galleryGrid" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
    </section>

    <!-- 6. Cameras, Smart Lights & Upcoming Streets -->
    <section id="cameras-upcoming" class="space-y-5 scroll-mt-16 pt-2 border-t border-[var(--border)]">
      <div class="space-y-1 max-w-3xl">
        <h2 class="text-xl sm:text-2xl font-bold tracking-tight">What Didn’t Work Alone — and Which 4 Streets Are Next</h2>
        <p class="text-xs sm:text-sm text-[var(--muted-foreground)]">Enforcement cameras and green-light software sound smart, but without taking space back from cars they rarely move the needle.</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-5 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h3 class="text-base font-bold">1.34 Million Camera Tickets, Zero Speedup</h3>
            <span class="text-xs font-semibold px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--border)] text-[var(--error)] tabular-nums">−0.39 pp vs. Bronx</span>
          </div>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)] leading-relaxed">
            Across <strong>19 Bronx routes</strong>, front-mounted bus cameras (ACE) logged <strong>2.36 million violations</strong> and mailed <strong>1,340,616 tickets</strong>—mostly for double-parking (1.27M), blocked bus stops (590K), and blocked bus lanes (496K). On the 9 routes that got <em>cameras without new street space</em>, speeds still slipped <strong>−2.1%</strong> (−0.39 percentage points vs. the rest of the Bronx).
          </p>
          <p class="text-xs text-[var(--muted-foreground)]"><strong>Why:</strong> A mailed fine doesn’t move a box truck out of the way for the bus trapped behind it right now.</p>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-5 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h3 class="text-base font-bold">Smart Traffic Lights Alone Don’t Clear Traffic</h3>
            <span class="text-xs font-semibold px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--border)] text-[var(--error)] tabular-nums">−0.83 pp vs. Bronx</span>
          </div>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)] leading-relaxed">
            Transit Signal Priority (TSP) across <strong>29 Bronx route-corridor entries</strong> (27 street names, 34 events) holds green lights a few seconds longer for approaching buses. On the 9 clean new rollouts without cameras or bus-lane changes, speeds moved <strong>−2.5%</strong> (−0.83 pp vs. the Bronx; all 14 clean events incl. retunings: −1.4%, −0.65 pp). Two bright exceptions stood out: <strong>Bx41-Local (+2.6 pp)</strong> and <strong>Bx7 (+3.7 pp)</strong>.
          </p>
          <p class="text-xs text-[var(--muted-foreground)]"><strong>Why:</strong> Holding a green light doesn’t help if three rows of stuck cars are blocking the intersection ahead.</p>
        </div>
      </div>

      <!-- 4 Upcoming slow streets -->
      <div class="space-y-3">
        <h3 class="text-base font-bold">4 Bronx Streets Still Crawling Near Walking Speed (2026 Baselines)</h3>
        <div id="upcomingGrid" class="grid grid-cols-1 sm:grid-cols-2 gap-3"></div>
      </div>
    </section>

    <!-- 7. Collapsible Technical Appendix -->
    <section id="methods" class="scroll-mt-16 pt-2 border-t border-[var(--border)]">
      <details class="bg-[var(--card)] border border-[var(--border)] rounded-2xl overflow-hidden group">
        <summary class="px-5 py-4 cursor-pointer flex items-center justify-between gap-3 hover:bg-[var(--content)] transition">
          <div>
            <h2 class="text-sm sm:text-base font-bold">For Data Nerds, Journalists &amp; Planners: Methods &amp; Full Data Tables</h2>
            <p class="text-xs text-[var(--muted-foreground)]">41.3M raw GPS pings, 7,379 NYC 3D building footprints, 47 months of MTA route speeds, caveats, and exact numbers.</p>
          </div>
          <span class="text-xs font-semibold px-2.5 py-1 rounded border border-[var(--border)] bg-[var(--background)] shrink-0">Expand / Collapse</span>
        </summary>
        <div class="px-5 pb-5 pt-2 border-t border-[var(--border)] space-y-5 text-xs">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-1">
              <div class="font-semibold">GPS Sources (2017–Dec. 23, 2026)</div>
              <p class="text-[var(--muted-foreground)] leading-relaxed">10.1M pings from Bus-Data-NYC S3 (2017–2022) + 31.2M pings from Cornell Tech Bus Observatory (2023–Dec. 2026), weekday 6 a.m.–8 p.m. only.</p>
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-1">
              <div class="font-semibold">Fair Apples-to-Apples Clock</div>
              <p class="text-[var(--muted-foreground)] leading-relaxed">Every bus is timed entering and leaving the exact same corridor line (linear interpolation, monotonic backtrack filter). Speed = total distance ÷ total bus hours.</p>
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-1">
              <div class="font-semibold">Honest Caveats</div>
              <p class="text-[var(--muted-foreground)] leading-relaxed">Fordham Rd opened Dec. 11, 2026 (only 8 non-holiday weekdays measured; Dec. 22, 2025 had one 2h16m feed gap). MTA ridership counts paid taps, lower than DOT total boardings.</p>
            </div>
          </div>

          <div class="space-y-2">
            <h3 class="font-semibold text-sm">All 13 Corridors — Complete Numbers</h3>
            <div class="overflow-x-auto border border-[var(--border)] rounded-lg">
              <table class="w-full text-left border-collapse text-xs">
                <thead class="bg-[var(--content)] text-[var(--muted-foreground)] border-b border-[var(--border)]">
                  <tr>
                    <th class="py-2 px-3 font-semibold">Corridor</th>
                    <th class="py-2 px-2 font-semibold">Routes</th>
                    <th class="py-2 px-2 font-semibold">Design</th>
                    <th class="py-2 px-2 font-semibold text-right">Len</th>
                    <th class="py-2 px-2 font-semibold text-right">Pre → Post mph</th>
                    <th class="py-2 px-2 font-semibold text-right">% Faster</th>
                    <th class="py-2 px-2 font-semibold text-right">Min Saved</th>
                    <th class="py-2 px-2 font-semibold text-right">Stuck &gt;T</th>
                    <th class="py-2 px-3 font-semibold">Launch</th>
                  </tr>
                </thead>
                <tbody id="methodsCorridorBody" class="divide-y divide-[var(--border)]"></tbody>
              </table>
            </div>
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div class="space-y-2">
              <h3 class="font-semibold text-sm">ACE Camera Routes (19 Unique Routes, 24 Program Rows)</h3>
              <div class="overflow-x-auto border border-[var(--border)] rounded-lg max-h-64 overflow-y-auto">
                <table class="w-full text-left border-collapse text-xs">
                  <thead class="bg-[var(--content)] text-[var(--muted-foreground)] border-b border-[var(--border)] sticky top-0">
                    <tr>
                      <th class="py-1.5 px-2.5">Route</th>
                      <th class="py-1.5 px-2">Prog</th>
                      <th class="py-1.5 px-2 text-right">Tickets</th>
                      <th class="py-1.5 px-2 text-right">YoY %</th>
                      <th class="py-1.5 px-2 text-right">vs BX</th>
                      <th class="py-1.5 px-2">Clean</th>
                    </tr>
                  </thead>
                  <tbody id="methodsAceBody" class="divide-y divide-[var(--border)]"></tbody>
                </table>
              </div>
            </div>
            <div class="space-y-2">
              <h3 class="font-semibold text-sm">TSP Smart-Light Corridors (Sample &amp; Evaluated Events)</h3>
              <div class="overflow-x-auto border border-[var(--border)] rounded-lg max-h-64 overflow-y-auto">
                <table class="w-full text-left border-collapse text-xs">
                  <thead class="bg-[var(--content)] text-[var(--muted-foreground)] border-b border-[var(--border)] sticky top-0">
                    <tr>
                      <th class="py-1.5 px-2.5">Routes</th>
                      <th class="py-1.5 px-2">Corridor</th>
                      <th class="py-1.5 px-2 text-right">YoY %</th>
                      <th class="py-1.5 px-2 text-right">vs BX</th>
                      <th class="py-1.5 px-2">Clean</th>
                    </tr>
                  </thead>
                  <tbody id="methodsTspBody" class="divide-y divide-[var(--border)]"></tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </details>
    </section>

    <footer class="border-t border-[var(--border)] pt-5 pb-4 text-xs text-[var(--muted-foreground)] flex flex-wrap items-center justify-between gap-2">
      <span>Replication of Ashwin Agarwal &amp; Khaled Eltokhy (<em>Vital City</em>, Dec. 23, 2026) · Sources: Bus-Data-NYC, Cornell Tech Bus Observatory, MTA, NYC Open Data.</span>
      <span>Built for everyday New Yorkers &amp; curious outsiders · All 26 posters + 3 guides embedded inline.</span>
    </footer>
  </main>

  <!-- Zoom Lightbox Modal -->
  <div id="lightbox" class="fixed inset-0 z-50 hidden items-center justify-center p-3 sm:p-6 lightbox-backdrop" role="dialog" aria-modal="true" aria-labelledby="lightboxTitle">
    <div class="bg-[var(--card)] border border-[var(--border)] rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col overflow-hidden shadow-xl">
      <div class="flex items-center justify-between gap-3 px-4 py-3 border-b border-[var(--border)]">
        <div id="lightboxTitle" class="text-sm font-semibold truncate">Poster view</div>
        <button type="button" id="lightboxClose" class="text-xs font-semibold px-3 py-1 rounded-md border border-[var(--border)] bg-[var(--background)] hover:bg-[var(--content)] cursor-pointer">Close (Esc)</button>
      </div>
      <div class="p-3 overflow-auto flex-1 flex items-center justify-center bg-[var(--content)]">
        <img id="lightboxImg" alt="" class="max-w-full max-h-[78vh] w-auto h-auto rounded-lg" />
      </div>
      <div id="lightboxCaption" class="px-4 py-2.5 border-t border-[var(--border)] text-xs text-[var(--muted-foreground)]"></div>
    </div>
  </div>

  <script>
    const DATA = __PUBLIC_STORY_DATA__;
    const POSTERS = __POSTERS_WEBP_B64__;
    const EXPLAINERS = __EXPLAINERS_WEBP_B64__;

    const FEATURED_ROUTES = ['BX36','BX6','BX12','BX12+','BX19','BX3','BX41','BX41+','BX11','BX35','BX5','BX28','BX38','BX1','BX2','BX10','BX32','B41'];

    let state = {
      selectedRoute: 'BX36',
      selectedCorridor: 'bx36_tremont_busway',
      galleryFilter: 'all',
      mapView: 'interactive'
    };

    const bySlug = Object.fromEntries(DATA.corridors.map(c => [c.slug, c]));
    const byRoute = Object.fromEntries(DATA.route_index.map(r => [r.route, r]));
    const upcomingById = Object.fromEntries(DATA.upcoming.map(u => [u.id, u]));

    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    }

    function fmtPct(v) {
      if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
      const n = Number(v);
      return (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n).toFixed(1) + '%';
    }

    function toneClass(tone) {
      if (tone === 'good') return 'text-[var(--success)]';
      if (tone === 'mid' || tone === 'early') return 'text-[var(--warning)]';
      return 'text-[var(--error)]';
    }

    function openLightbox(src, title, caption) {
      const lb = document.getElementById('lightbox');
      document.getElementById('lightboxImg').src = src;
      document.getElementById('lightboxImg').alt = title;
      document.getElementById('lightboxTitle').textContent = title;
      document.getElementById('lightboxCaption').textContent = caption || '';
      lb.classList.remove('hidden');
      lb.classList.add('flex');
    }

    function closeLightbox() {
      const lb = document.getElementById('lightbox');
      lb.classList.add('hidden');
      lb.classList.remove('flex');
    }

    function corridorColor(c) {
      if (c.is_benchmark) return 'var(--primary, #1E3A5F)';
      if (c.pct_faster >= 13) return 'var(--success, #0F766E)';
      if (c.pct_faster >= 2.75) return 'var(--warning, #B45309)';
      return 'var(--error, #B9382C)';
    }

    function renderWalkingBars() {
      const picks = ['b41_flatbush', 'bx36_tremont_busway', 'bx6_161st_st', 'bx3_university_ave', 'bx12_fordham_offset', 'bx19_149th_st', 'bx6_hunts_point'];
      const maxMph = 9.0;
      const walkPct = (DATA.walking_mph / maxMph) * 100;
      const el = document.getElementById('walkCompareBars');
      el.innerHTML = picks.map(slug => {
        const c = bySlug[slug];
        const w = Math.min(100, (c.mph_post / maxMph) * 100);
        const barColor = c.mph_post >= 5.8 ? 'var(--success, #0F766E)' : c.mph_post >= 4.2 ? 'var(--warning, #B45309)' : 'var(--error, #B9382C)';
        return `
          <button type="button" data-pick-slug="${esc(slug)}" class="w-full text-left grid grid-cols-[140px_1fr_76px] sm:grid-cols-[210px_1fr_92px] items-center gap-2 text-xs py-1 px-1.5 rounded-lg hover:bg-[var(--content)] transition cursor-pointer">
            <span class="font-medium truncate">${esc(c.title.replace(' (Brooklyn Benchmark)',' (BK)'))}</span>
            <span class="relative h-4 rounded bg-[var(--content)] border border-[var(--border)] overflow-hidden">
              <span class="block h-full rounded-r" style="width:${w.toFixed(1)}%; background:${barColor};"></span>
              <span class="absolute top-0 bottom-0 border-l-2 border-dashed border-[var(--foreground)] opacity-60" style="left:${walkPct.toFixed(1)}%;" title="Brisk walk 3.8 mph"></span>
            </span>
            <span class="text-right tabular-nums font-semibold">${c.mph_post.toFixed(1)} mph</span>
          </button>
        `;
      }).join('');
      el.querySelectorAll('[data-pick-slug]').forEach(btn => {
        btn.addEventListener('click', () => {
          selectCorridor(btn.dataset.pickSlug, true);
        });
      });
    }

    function renderRoutePills() {
      const pills = document.getElementById('routePills');
      pills.innerHTML = FEATURED_ROUTES.map(rt => {
        const active = state.selectedRoute === rt;
        return `<button type="button" data-route="${esc(rt)}" class="shrink-0 px-3 py-1.5 rounded-full text-xs font-bold border transition cursor-pointer ${
          active
            ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]'
            : 'bg-[var(--card)] text-[var(--foreground)] border-[var(--border)] hover:bg-[var(--content)]'
        }">${esc(rt.replace('+','-SBS'))}</button>`;
      }).join('');
      pills.querySelectorAll('[data-route]').forEach(b => {
        b.addEventListener('click', () => selectRoute(b.dataset.route));
      });

      const sel = document.getElementById('allRouteSelect');
      sel.innerHTML = '<option value="">All 52 routes…</option>' + DATA.route_index.map(r => {
        const tag = r.corridor_slugs.length ? ' (physical upgrade)' : r.upcoming_ids.length ? ' (upcoming)' : r.has_ace ? ' (camera only)' : '';
        return `<option value="${esc(r.route)}" ${state.selectedRoute===r.route?'selected':''}>${esc(r.display)}${tag}</option>`;
      }).join('');
      sel.onchange = () => { if (sel.value) selectRoute(sel.value); };
    }

    function selectRoute(rt) {
      state.selectedRoute = rt;
      const info = byRoute[rt];
      if (info && info.corridor_slugs.length > 0) {
        if (!info.corridor_slugs.includes(state.selectedCorridor)) {
          state.selectedCorridor = info.corridor_slugs[0];
        }
      } else {
        state.selectedCorridor = null;
      }
      renderRoutePills();
      renderCommuterCard();
      renderInteractiveMap();
    }

    function selectCorridor(slug, scroll) {
      const c = bySlug[slug];
      if (!c) return;
      state.selectedCorridor = slug;
      state.selectedRoute = c.routes[0] || '';
      renderRoutePills();
      renderCommuterCard();
      renderInteractiveMap();
      if (scroll) {
        document.getElementById('find-my-bus').scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    function renderCommuterCard() {
      const multiBar = document.getElementById('multiCorridorBar');
      const card = document.getElementById('commuterCard');
      const info = byRoute[state.selectedRoute] || { route: state.selectedRoute, display: state.selectedRoute, corridor_slugs: [], upcoming_ids: [] };

      if (info.corridor_slugs && info.corridor_slugs.length > 1) {
        multiBar.classList.remove('hidden');
        multiBar.classList.add('flex');
        multiBar.innerHTML = `<span class="text-xs text-[var(--muted-foreground)] font-medium">Upgrades on ${esc(info.display)}:</span>` +
          info.corridor_slugs.map(slug => {
            const c = bySlug[slug];
            const active = state.selectedCorridor === slug;
            return `<button type="button" data-multi-slug="${esc(slug)}" class="px-2.5 py-1 rounded-lg text-xs font-semibold border cursor-pointer ${
              active ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]' : 'bg-[var(--card)] border-[var(--border)] text-[var(--foreground)]'
            }">${esc(c.title)} (${fmtPct(c.pct_faster)})</button>`;
          }).join('');
        multiBar.querySelectorAll('[data-multi-slug]').forEach(b => {
          b.addEventListener('click', () => {
            state.selectedCorridor = b.dataset.multiSlug;
            renderCommuterCard();
            renderInteractiveMap();
          });
        });
      } else {
        multiBar.classList.add('hidden');
        multiBar.classList.remove('flex');
        multiBar.innerHTML = '';
      }

      if (state.selectedCorridor && bySlug[state.selectedCorridor]) {
        const c = bySlug[state.selectedCorridor];
        const savedText = c.minutes_saved > 0.05
          ? `Saves ${c.minutes_saved.toFixed(1)} min / ride`
          : c.minutes_saved < -0.05
            ? `${Math.abs(c.minutes_saved).toFixed(1)} min slower`
            : `Roughly unchanged`;
        const yrText = c.hours_saved_yr >= 1
          ? `≈ ${c.hours_saved_yr.toFixed(0)} hrs back / year`
          : c.hours_saved_yr <= -1
            ? `≈ ${Math.abs(c.hours_saved_yr).toFixed(0)} hrs lost / year`
            : `≈ 0 hrs changed / year`;

        const p1 = POSTERS[c.slug + '_p1'];
        const p2 = POSTERS[c.slug + '_p2'];

        card.innerHTML = `
          <div class="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border)] pb-4">
            <div class="space-y-1.5 min-w-0">
              <div class="flex flex-wrap items-center gap-2 text-xs">
                <span class="font-bold px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--border)]">${esc(c.route_display)}</span>
                <span class="font-semibold px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--border)] ${toneClass(c.design_badge_tone)}">${esc(c.verdict_tag)}</span>
                <span class="text-[var(--muted-foreground)]">${esc(c.design_plain)}</span>
                ${c.early_read ? `<span class="font-semibold px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--warning)] text-[var(--warning)]">Early 8-weekday snapshot</span>` : ''}
              </div>
              <h3 class="text-xl sm:text-2xl font-bold tracking-tight">${esc(c.title)}</h3>
              <p class="text-xs text-[var(--muted-foreground)]">${esc(c.neighborhoods)} · ${esc(c.endpoints)} · ${c.length_mi.toFixed(2)} mi · Opened ${esc(c.launch_pretty)}</p>
            </div>
            <div class="text-left sm:text-right shrink-0">
              <div class="text-3xl sm:text-4xl font-bold tabular-nums ${toneClass(c.design_badge_tone)}">${fmtPct(c.pct_faster)}</div>
              <div class="text-xs text-[var(--muted-foreground)]">${c.pct_faster >= 0 ? 'faster' : 'slower'} on weekdays (6a–8p)</div>
            </div>
          </div>

          <p class="text-sm sm:text-base font-medium leading-snug">${esc(c.verdict_headline)}</p>

          <!-- Human-unit stat trio -->
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5 space-y-1">
              <div class="text-xs text-[var(--muted-foreground)]">Speed vs. brisk walking (3.8 mph)</div>
              <div class="text-lg font-bold tabular-nums">${c.mph_pre.toFixed(2)} → ${c.mph_post.toFixed(2)} mph</div>
              <div class="text-xs text-[var(--muted-foreground)]">Now ${c.walk_ratio_post.toFixed(1)}× walking speed (${esc(c.rider_stat_label)})</div>
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5 space-y-1">
              <div class="text-xs text-[var(--muted-foreground)]">Typical ride time (${c.length_mi.toFixed(2)} mi)</div>
              <div class="text-lg font-bold tabular-nums">${c.minutes_pre.toFixed(1)} → ${c.minutes_post.toFixed(1)} min</div>
              <div class="text-xs font-medium ${c.minutes_saved > 0.05 ? 'text-[var(--success)]' : c.minutes_saved < -0.05 ? 'text-[var(--error)]' : 'text-[var(--muted-foreground)]'}">${esc(savedText)} · ${esc(yrText)}</div>
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5 space-y-1">
              <div class="text-xs text-[var(--muted-foreground)]">Odds stuck over ${c.threshold_min} min</div>
              <div class="text-lg font-bold tabular-nums">${c.stuck_pre_pct.toFixed(0)}% → ${c.stuck_post_pct.toFixed(0)}%</div>
              <div class="text-xs text-[var(--muted-foreground)]">${esc(c.stuck_pre_ratio)} → ${esc(c.stuck_post_ratio)}</div>
            </div>
          </div>

          <!-- Plain English context -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs sm:text-sm leading-relaxed">
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5 space-y-1.5">
              <div class="text-xs font-semibold uppercase tracking-wide text-[var(--muted-foreground)]">What changed &amp; why</div>
              <p>${esc(c.what_changed)}</p>
              <p class="text-[var(--muted-foreground)]">${esc(c.why_it_worked)}</p>
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5 space-y-1.5">
              <div class="text-xs font-semibold uppercase tracking-wide text-[var(--muted-foreground)]">Rush hour &amp; outsider context</div>
              <p><strong>${esc(c.peak_note)}</strong></p>
              <p class="text-[var(--muted-foreground)]">${esc(c.outsider_context)}</p>
              <p class="text-xs text-[var(--muted-foreground)] pt-1 border-t border-[var(--border)]"><em>Note:</em> ${esc(c.caveat)}</p>
            </div>
          </div>

          <!-- Side-by-side Poster 1 & Poster 2 -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
            <figure class="space-y-1.5 poster-frame">
              <img src="${p1}" data-zoom-poster="${esc(c.slug)}_p1" data-zoom-title="${esc(c.title)} — 3D Street &amp; Building View" data-zoom-cap="${esc(c.what_changed)}" alt="${esc(c.title)} isometric 3D corridor poster showing ${esc(c.design_plain)} and ${fmtPct(c.pct_faster)} speed change." class="border border-[var(--border)] cursor-zoom-in" />
              <figcaption class="text-xs text-[var(--muted-foreground)]"><strong>Left — Street View:</strong> Real NYC buildings &amp; exact bus-lane shape. Tap to zoom.</figcaption>
            </figure>
            <figure class="space-y-1.5 poster-frame">
              <img src="${p2}" data-zoom-poster="${esc(c.slug)}_p2" data-zoom-title="${esc(c.title)} — 2,000 Real Weekday Bus Trips" data-zoom-cap="${esc(c.marey_before_label)} vs ${esc(c.marey_after_label)} · Stuck over ${c.threshold_min} min: ${c.stuck_pre_pct.toFixed(0)}% → ${c.stuck_post_pct.toFixed(0)}%." alt="${esc(c.title)} Marey trajectory chart plotting 2,000 real weekday bus trips before and after." class="border border-[var(--border)] cursor-zoom-in" />
              <figcaption class="text-xs text-[var(--muted-foreground)]"><strong>Right — 2,000 Trips:</strong> Steep lines = gliding fast; flat orange shelves = stuck in traffic. Tap to zoom.</figcaption>
            </figure>
          </div>
        `;
        card.querySelectorAll('[data-zoom-poster]').forEach(img => {
          img.addEventListener('click', () => {
            openLightbox(POSTERS[img.dataset.zoomPoster], img.dataset.zoomTitle, img.dataset.zoomCap);
          });
        });
        return;
      }

      // Route has no Tier A physical corridor upgrade — show clear honest status!
      const upList = (info.upcoming_ids || []).map(id => upcomingById[id]).filter(Boolean);
      card.innerHTML = `
        <div class="space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-3">
            <div>
              <div class="flex flex-wrap items-center gap-2 text-xs mb-1">
                <span class="font-bold px-2 py-0.5 rounded bg-[var(--content)] border border-[var(--border)]">${esc(info.display)}</span>
                <span class="text-[var(--muted-foreground)]">${upList.length ? 'Upcoming / in-progress corridor' : 'No recent physical bus-lane redesign'}</span>
              </div>
              <h3 class="text-xl font-bold">${esc(info.display)}: ${upList.length ? esc(upList[0].name) : 'Still sharing streets with regular traffic'}</h3>
            </div>
            ${info.mph_2026 ? `<div class="text-right"><div class="text-2xl font-bold tabular-nums">${info.mph_2026.toFixed(1)} mph</div><div class="text-xs text-[var(--muted-foreground)]">2026 avg speed</div></div>` : ''}
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5">
              <div class="text-[var(--muted-foreground)]">Paid weekday taps (2026)</div>
              <div class="text-lg font-bold tabular-nums mt-0.5">${info.weekday_taps_2026 ? info.weekday_taps_2026.toLocaleString() : '—'}</div>
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5">
              <div class="text-[var(--muted-foreground)]">Bus cameras (ACE)</div>
              <div class="text-lg font-bold tabular-nums mt-0.5">${info.has_ace ? (info.ace_tickets ? info.ace_tickets.toLocaleString() + ' tickets' : 'Active') : 'None'}</div>
              ${info.ace_yoy_pct !== null && info.ace_yoy_pct !== undefined ? `<div class="text-[var(--muted-foreground)]">YoY speed: ${fmtPct(info.ace_yoy_pct)}</div>` : ''}
            </div>
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-3.5">
              <div class="text-[var(--muted-foreground)]">Smart lights (TSP)</div>
              <div class="text-sm font-bold mt-0.5">${info.has_tsp ? esc(info.tsp_corridors.join(', ')) : 'None logged'}</div>
            </div>
          </div>
          ${upList.map(u => `
            <div class="bg-[var(--background)] border border-[var(--border)] rounded-xl p-4 space-y-1.5 text-xs sm:text-sm">
              <div class="font-semibold">${esc(u.name)} — <span class="text-[var(--primary)]">${esc(u.status)}</span></div>
              <p class="text-[var(--muted-foreground)]">${esc(u.plain_why)}</p>
              <p><strong>Slowest stretch:</strong> ${esc(u.slowest_where)} (<span class="tabular-nums font-bold text-[var(--error)]">${u.slowest_mph.toFixed(1)} mph</span> — near walking speed).</p>
            </div>
          `).join('')}
          <p class="text-xs text-[var(--muted-foreground)]"><strong>Bottom line:</strong> Without physical street space (like a busway or center lane), cameras and signal tweaks alone rarely beat car congestion. Try tapping <strong>BX36</strong> or <strong>BX6</strong> above to see what happens when buses get their own space.</p>
        </div>
      `;
    }

    function renderGlossary() {
      document.getElementById('glossaryGrid').innerHTML = DATA.glossary.map(g => `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-3.5 space-y-1">
          <div class="text-xs font-bold">${esc(g.term)}</div>
          <p class="text-xs text-[var(--muted-foreground)] leading-relaxed">${esc(g.plain)}</p>
        </div>
      `).join('');
    }

    function renderInteractiveMap() {
      const svg = document.getElementById('bronxInteractiveSvg');
      const W = 760, H = 540;
      const minLon = -73.945, maxLon = -73.770, minLat = 40.793, maxLat = 40.916;
      const cosLat = Math.cos((40.855 * Math.PI) / 180);
      const sx = (W - 40) / ((maxLon - minLon) * cosLat);
      const sy = (H - 40) / (maxLat - minLat);
      const scale = Math.min(sx, sy);
      const offX = (W - (maxLon - minLon) * cosLat * scale) / 2;
      const offY = (H - (maxLat - minLat) * scale) / 2;
      const proj = ([lon, lat]) => [
        offX + (lon - minLon) * cosLat * scale,
        H - offY - (lat - minLat) * scale
      ];
      const polyPath = ring => ring.map((pt, i) => {
        const [x, y] = proj(pt);
        return (i === 0 ? 'M' : 'L') + x.toFixed(1) + ',' + y.toFixed(1);
      }).join(' ') + (ring.length > 2 ? ' Z' : '');
      const linePath = pts => pts.map((pt, i) => {
        const [x, y] = proj(pt);
        return (i === 0 ? 'M' : 'L') + x.toFixed(1) + ',' + y.toFixed(1);
      }).join(' ');

      const boroughs = (DATA.map.boroughs && DATA.map.boroughs.boroughs) || {};
      let parts = [];

      // Subtle background boroughs
      ['Manhattan', 'Queens'].forEach(bn => {
        (boroughs[bn] || []).forEach(ring => {
          parts.push(`<path d="${polyPath(ring)}" fill="var(--background, #FAF7F2)" stroke="var(--border, #D6D3CD)" stroke-width="1" opacity="0.65" />`);
        });
      });
      // Bronx main shape
      (boroughs['Bronx'] || []).forEach(ring => {
        parts.push(`<path d="${polyPath(ring)}" fill="var(--card, #FFFFFF)" stroke="var(--muted-foreground, #57534E)" stroke-width="1.3" opacity="0.96" />`);
      });
      // Subtle Bronx GTFS grid
      (DATA.map.bg_lines || []).forEach(pts => {
        parts.push(`<path d="${linePath(pts)}" fill="none" stroke="var(--border, #D6D3CD)" stroke-width="1" opacity="0.7" />`);
      });

      // Neighborhood labels (>=12px per generative_ui!)
      const shownLabels = ['Riverdale', 'Fordham', 'Co-op City', 'Yankee Stadium', 'The Hub / Mott Haven', 'Hunts Point', 'Soundview', 'Pelham Pkwy'];
      (DATA.map.neighborhood_labels || []).filter(l => shownLabels.includes(l.name)).forEach(l => {
        const [x, y] = proj([l.lon, l.lat]);
        parts.push(`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="12" fill="var(--muted-foreground, #57534E)" text-anchor="middle" opacity="0.82" style="pointer-events:none;font-weight:500;">${esc(l.name.replace(' / Mott Haven',''))}</text>`);
      });

      // Upcoming corridors dashed
      DATA.upcoming.forEach(u => {
        parts.push(`<path d="${linePath(u.approx_wgs84)}" fill="none" stroke="var(--primary, #1E3A5F)" stroke-width="4" stroke-dasharray="6,5" stroke-linecap="round" opacity="0.85" class="svg-corridor" data-map-upcoming="${esc(u.id)}"><title>${esc(u.name)} — ${u.slowest_mph.toFixed(1)} mph slowest</title></path>`);
      });

      // Upgraded Bronx corridors (exclude Brooklyn B41 from Bronx bounding box; show pill button below!)
      DATA.corridors.filter(c => !c.is_benchmark).forEach(c => {
        const active = state.selectedCorridor === c.slug;
        const col = corridorColor(c);
        const d = linePath(c.line_wgs84);
        parts.push(`<path d="${d}" fill="none" stroke="transparent" stroke-width="18" stroke-linecap="round" class="svg-corridor" data-map-slug="${esc(c.slug)}"><title>${esc(c.title)}: ${fmtPct(c.pct_faster)} (${esc(c.design_short)})</title></path>`);
        parts.push(`<path d="${d}" fill="none" stroke="${col}" stroke-width="${active ? 8 : 5}" stroke-linecap="round" opacity="${active ? 1 : 0.88}" style="pointer-events:none;" />`);
        if (active) {
          const [mx, my] = proj(c.mid_wgs84);
          parts.push(`<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="7" fill="var(--background, #FAF7F2)" stroke="${col}" stroke-width="3" style="pointer-events:none;" />`);
        }
      });

      svg.innerHTML = parts.join('');
      svg.querySelectorAll('[data-map-slug]').forEach(el => {
        el.addEventListener('click', () => {
          state.selectedCorridor = el.dataset.mapSlug;
          state.selectedRoute = bySlug[el.dataset.mapSlug].routes[0];
          renderRoutePills();
          renderCommuterCard();
          renderInteractiveMap();
        });
      });
      svg.querySelectorAll('[data-map-upcoming]').forEach(el => {
        el.addEventListener('click', () => {
          renderMapSideUpcoming(el.dataset.mapUpcoming);
        });
      });

      renderMapSideCorridor(state.selectedCorridor || 'bx36_tremont_busway');
    }

    function renderMapSideCorridor(slug) {
      const c = bySlug[slug] || bySlug['bx36_tremont_busway'];
      const side = document.getElementById('mapSideDetail');
      side.innerHTML = `
        <div class="text-xs font-semibold uppercase tracking-wide text-[var(--muted-foreground)]">Selected on map</div>
        <div>
          <div class="text-base font-bold leading-snug">${esc(c.title)}</div>
          <div class="text-xs text-[var(--muted-foreground)]">${esc(c.route_display)} · ${esc(c.design_plain)}</div>
        </div>
        <div class="flex items-baseline gap-2">
          <span class="text-3xl font-bold tabular-nums ${toneClass(c.design_badge_tone)}">${fmtPct(c.pct_faster)}</span>
          <span class="text-xs text-[var(--muted-foreground)]">(${c.mph_pre.toFixed(1)} → ${c.mph_post.toFixed(1)} mph)</span>
        </div>
        <p class="text-xs text-[var(--muted-foreground)] leading-relaxed">${esc(c.verdict_headline)}</p>
        <div class="flex flex-wrap gap-2 pt-1">
          <button type="button" id="btnJumpCorridor" class="text-xs font-semibold px-3 py-1.5 rounded-lg bg-[var(--primary)] text-[var(--primary-foreground)] cursor-pointer">Open full posters</button>
          <button type="button" id="btnJumpB41" class="text-xs font-semibold px-3 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] cursor-pointer">View Brooklyn B41</button>
        </div>
      `;
      document.getElementById('btnJumpCorridor').onclick = () => selectCorridor(c.slug, true);
      document.getElementById('btnJumpB41').onclick = () => selectCorridor('b41_flatbush', true);
    }

    function renderMapSideUpcoming(id) {
      const u = upcomingById[id];
      if (!u) return;
      document.getElementById('mapSideDetail').innerHTML = `
        <div class="text-xs font-semibold uppercase tracking-wide text-[var(--primary)]">Upcoming slow street</div>
        <div>
          <div class="text-base font-bold leading-snug">${esc(u.name)}</div>
          <div class="text-xs text-[var(--muted-foreground)]">${esc(u.routes.join(', ').replaceAll('+','-SBS'))} · ${esc(u.status)}</div>
        </div>
        <div class="flex items-baseline gap-2">
          <span class="text-3xl font-bold tabular-nums text-[var(--error)]">${u.slowest_mph.toFixed(1)} mph</span>
          <span class="text-xs text-[var(--muted-foreground)]">slowest stretch</span>
        </div>
        <p class="text-xs text-[var(--muted-foreground)] leading-relaxed">${esc(u.plain_why)}</p>
        <p class="text-xs"><strong>Bottleneck:</strong> ${esc(u.slowest_where)}</p>
      `;
    }

    function renderGallery() {
      const filters = document.querySelectorAll('.gf-btn');
      filters.forEach(b => {
        const active = b.dataset.gfilter === state.galleryFilter;
        b.className = `gf-btn px-3 py-1.5 rounded-lg border font-semibold cursor-pointer ${
          active ? 'bg-[var(--primary)] text-[var(--primary-foreground)] border-[var(--primary)]' : 'bg-[var(--card)] border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--content)]'
        }`;
      });
      const list = DATA.corridors.filter(c => state.galleryFilter === 'all' || c.design_group === state.galleryFilter);
      const grid = document.getElementById('galleryGrid');
      grid.innerHTML = list.map(c => `
        <article class="bg-[var(--card)] border border-[var(--border)] rounded-2xl p-4 space-y-3 flex flex-col">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-1.5 text-xs mb-0.5">
                <span class="font-bold">${esc(c.route_display)}</span>
                <span class="text-[var(--muted-foreground)]">· ${esc(c.design_short)}</span>
              </div>
              <h3 class="text-base font-bold leading-snug">${esc(c.title)}</h3>
            </div>
            <div class="text-right shrink-0">
              <div class="text-xl font-bold tabular-nums ${toneClass(c.design_badge_tone)}">${fmtPct(c.pct_faster)}</div>
              <div class="text-xs text-[var(--muted-foreground)] tabular-nums">${c.stuck_pre_pct.toFixed(0)}%→${c.stuck_post_pct.toFixed(0)}% &gt;${c.threshold_min}m</div>
            </div>
          </div>
          <p class="text-xs text-[var(--muted-foreground)] leading-relaxed">${esc(c.verdict_headline)}</p>
          <div class="grid grid-cols-2 gap-2.5 mt-auto">
            <img src="${POSTERS[c.slug + '_p1']}" data-g-zoom="${esc(c.slug)}_p1" data-g-title="${esc(c.title)} — Street View" data-g-cap="${esc(c.what_changed)}" alt="${esc(c.title)} Poster 1 isometric street view" class="w-full h-auto rounded-lg border border-[var(--border)] cursor-zoom-in" loading="lazy" />
            <img src="${POSTERS[c.slug + '_p2']}" data-g-zoom="${esc(c.slug)}_p2" data-g-title="${esc(c.title)} — 2,000 Trips" data-g-cap="Stuck over ${c.threshold_min} min: ${c.stuck_pre_pct.toFixed(0)}% → ${c.stuck_post_pct.toFixed(0)}%" alt="${esc(c.title)} Poster 2 Marey trajectories" class="w-full h-auto rounded-lg border border-[var(--border)] cursor-zoom-in" loading="lazy" />
          </div>
          <div class="flex items-center justify-between gap-2 pt-1 border-t border-[var(--border)] text-xs">
            <span class="text-[var(--muted-foreground)] tabular-nums">${c.minutes_pre.toFixed(1)} → ${c.minutes_post.toFixed(1)} min · ${esc(c.launch_pretty)}</span>
            <button type="button" data-g-open="${esc(c.slug)}" class="font-semibold text-[var(--link)] hover:underline cursor-pointer">Full breakdown →</button>
          </div>
        </article>
      `).join('');

      grid.querySelectorAll('[data-g-zoom]').forEach(img => {
        img.addEventListener('click', () => openLightbox(POSTERS[img.dataset.gZoom], img.dataset.gTitle, img.dataset.gCap));
      });
      grid.querySelectorAll('[data-g-open]').forEach(btn => {
        btn.addEventListener('click', () => selectCorridor(btn.dataset.gOpen, true));
      });
    }

    function renderUpcoming() {
      document.getElementById('upcomingGrid').innerHTML = DATA.upcoming.map(u => `
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-2">
          <div class="flex items-start justify-between gap-2">
            <div>
              <div class="text-xs font-semibold text-[var(--primary)]">${esc(u.status)}</div>
              <h4 class="text-sm sm:text-base font-bold">${esc(u.name)}</h4>
              <div class="text-xs text-[var(--muted-foreground)]">${esc(u.routes.join(' / ').replaceAll('+','-SBS'))} · ${esc(u.neighborhoods)}</div>
            </div>
            <div class="text-right shrink-0">
              <div class="text-xl font-bold tabular-nums text-[var(--error)]">${u.slowest_mph.toFixed(1)} mph</div>
              <div class="text-xs text-[var(--muted-foreground)]">slowest block</div>
            </div>
          </div>
          <p class="text-xs text-[var(--muted-foreground)] leading-relaxed">${esc(u.plain_why)}</p>
          <div class="text-xs pt-1 border-t border-[var(--border)] text-[var(--muted-foreground)]">
            Bottleneck: <span class="text-[var(--foreground)] font-medium">${esc(u.slowest_where)}</span>
          </div>
        </div>
      `).join('');
    }

    function renderMethodsTables() {
      document.getElementById('methodsCorridorBody').innerHTML = DATA.corridors.map(c => `
        <tr>
          <td class="py-1.5 px-3 font-medium whitespace-nowrap">${esc(c.title)}</td>
          <td class="py-1.5 px-2 whitespace-nowrap">${esc(c.route_display)}</td>
          <td class="py-1.5 px-2 whitespace-nowrap text-[var(--muted-foreground)]">${esc(c.design_short)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${c.length_mi.toFixed(2)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums whitespace-nowrap">${c.mph_pre.toFixed(2)} → ${c.mph_post.toFixed(2)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums font-semibold ${toneClass(c.design_badge_tone)}">${fmtPct(c.pct_faster)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${c.minutes_saved > 0 ? '+' : ''}${c.minutes_saved.toFixed(2)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums whitespace-nowrap">${c.stuck_pre_pct.toFixed(0)}%→${c.stuck_post_pct.toFixed(0)}% (&gt;${c.threshold_min}m)</td>
          <td class="py-1.5 px-3 whitespace-nowrap text-[var(--muted-foreground)]">${esc(c.launch_date)}</td>
        </tr>
      `).join('');

      document.getElementById('methodsAceBody').innerHTML = DATA.ace.rows.map(r => `
        <tr>
          <td class="py-1.5 px-2.5 font-medium">${esc(r.route)}</td>
          <td class="py-1.5 px-2 text-[var(--muted-foreground)]">${esc(r.program)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${r.tickets.toLocaleString()}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${fmtPct(r.yoy_pct)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${r.excess_pp === null ? '—' : (r.excess_pp > 0 ? '+' : '') + r.excess_pp.toFixed(1) + ' pp'}</td>
          <td class="py-1.5 px-2">${r.clean_only ? 'Yes' : 'No'}</td>
        </tr>
      `).join('');

      document.getElementById('methodsTspBody').innerHTML = DATA.tsp.rows.slice(0, 34).map(r => `
        <tr>
          <td class="py-1.5 px-2.5 font-medium whitespace-nowrap">${esc(r.routes)}</td>
          <td class="py-1.5 px-2 text-[var(--muted-foreground)] max-w-[200px] truncate">${esc(r.corridor)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${fmtPct(r.yoy_pct)}</td>
          <td class="py-1.5 px-2 text-right tabular-nums">${r.excess_pp === null ? '—' : (r.excess_pp > 0 ? '+' : '') + r.excess_pp.toFixed(1) + ' pp'}</td>
          <td class="py-1.5 px-2">${r.clean_only ? 'Yes' : 'No'}</td>
        </tr>
      `).join('');
    }

    function setMapView(mode) {
      state.mapView = mode;
      const inter = mode === 'interactive';
      document.getElementById('mapInteractiveWrap').classList.toggle('hidden', !inter);
      document.getElementById('mapPrintWrap').classList.toggle('hidden', inter);
      document.getElementById('btnMapInteractive').className = `px-2.5 py-1 rounded-md font-semibold cursor-pointer ${inter ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'text-[var(--muted-foreground)]'}`;
      document.getElementById('btnMapPrint').className = `px-2.5 py-1 rounded-md font-semibold cursor-pointer ${!inter ? 'bg-[var(--primary)] text-[var(--primary-foreground)]' : 'text-[var(--muted-foreground)]'}`;
    }

    // Boot
    (function init() {
      const imgD = document.getElementById('imgExplainerDesigns');
      const imgH = document.getElementById('imgExplainerHowToRead');
      const imgM = document.getElementById('imgExplainerMap');
      imgD.src = EXPLAINERS.street_designs;
      imgH.src = EXPLAINERS.how_to_read;
      imgM.src = EXPLAINERS.bronx_map;
      imgD.onclick = () => openLightbox(EXPLAINERS.street_designs, 'Four Ways to Build a Bus Lane', 'Why physical street space delivers +10% to +35% gains while curbside paint, cameras, and signals alone cluster near 0%.');
      imgH.onclick = () => openLightbox(EXPLAINERS.how_to_read, 'How to Read Each Street’s Two Posters in 10 Seconds', 'Illustrated guide using East Tremont Ave (Bx36 Busway, +18.0% faster).');
      imgM.onclick = () => openLightbox(EXPLAINERS.bronx_map, 'Where Bronx Buses Sped Up — Annotated Map', 'All 12 Bronx corridor upgrades, 4 upcoming slow streets, and Brooklyn’s Flatbush Ave B41 benchmark.');

      document.querySelectorAll('[data-zoom-explainer]').forEach(btn => {
        btn.addEventListener('click', () => {
          const k = btn.dataset.zoomExplainer;
          openLightbox(EXPLAINERS[k], btn.dataset.zoomTitle, '');
        });
      });

      document.getElementById('lightboxClose').addEventListener('click', closeLightbox);
      document.getElementById('lightbox').addEventListener('click', e => {
        if (e.target.id === 'lightbox') closeLightbox();
      });
      document.addEventListener('keydown', e => {
        if (e.key === 'Escape') closeLightbox();
      });

      document.getElementById('btnMapInteractive').addEventListener('click', () => setMapView('interactive'));
      document.getElementById('btnMapPrint').addEventListener('click', () => setMapView('print'));

      document.querySelectorAll('.gf-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          state.galleryFilter = btn.dataset.gfilter;
          renderGallery();
        });
      });

      renderWalkingBars();
      renderRoutePills();
      renderCommuterCard();
      renderGlossary();
      renderInteractiveMap();
      setMapView('interactive');
      renderGallery();
      renderUpcoming();
      renderMethodsTables();

      window.addEventListener('themechange', () => {
        renderInteractiveMap();
      });
    })();
  </script>
</body>
</html>
"""


def main() -> None:
    story = json.loads((PUBLIC_DIR / "public_story_data.json").read_text())
    posters = json.loads((PUBLIC_DIR / "posters_webp_b64.json").read_text())
    explainers = json.loads((PUBLIC_DIR / "explainers_webp_b64.json").read_text())

    # Strip nothing essential; compact JSON separators for smaller artifact
    html = (
        HTML_TEMPLATE
        .replace("__PUBLIC_STORY_DATA__", json.dumps(story, separators=(",", ":")))
        .replace("__POSTERS_WEBP_B64__", json.dumps(posters, separators=(",", ":")))
        .replace("__EXPLAINERS_WEBP_B64__", json.dumps(explainers, separators=(",", ":")))
    )
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
