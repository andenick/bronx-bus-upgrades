# Bronx Bus Upgrades: Why Some Buses Started Flying — And Others Didn't

An open, reproducible check of **41.3 million real MTA bus GPS pings** (2017–Dec. 23, 2026) and **47 consecutive months** of route-level speed data testing whether Brooklyn's Flatbush Avenue rule — *buses only get substantially faster when cars physically give up space* — holds across **all 12 completed physical Bronx bus priority upgrades**, **19 camera-enforced routes (`ACE`/`ABLE`)**, **27 smart-signal corridors (`TSP`)**, and **4 upcoming 2026–2028 redesigns**.

Inspired by Ashwin Agarwal & Khaled Eltokhy's Dec. 23, 2026 *Vital City* analysis of the `B41` on Flatbush Avenue (`+38%` faster, `25% → 2%` trips over 10 min).

---

## Start Here (Plain-English Reader Guide)

Never visited the Bronx? Don't know what *harmonic mph* or *Marey trajectories* mean? Start with the public-facing package:

- **Feature Story:** [`outputs/public/bronx_buses_for_new_yorkers_draft.md`](outputs/public/bronx_buses_for_new_yorkers_draft.md) — *Why Some Bronx Buses Started Flying — And Others Still Move Slower Than Walking* (plain-English guide, human-unit commuter scoreboard, 13 dual-poster neighborhood galleries, glossary, and collapsible methodology appendix).
- **Accessibility & Publishing Blueprint:** [HYPERPLAN_PUBLIC_ACCESSIBILITY.md](HYPERPLAN_PUBLIC_ACCESSIBILITY.md) — audience personas, Jargon → Plain English translation table, progressive-disclosure UX, WCAG/mobile checklist, and GitHub/Cloudflare Pages hosting notes.
- **Public Dataset:** [`outputs/public/public_story_data.json`](outputs/public/public_story_data.json) & [`outputs/public/posters_webp_b64.json`](outputs/public/posters_webp_b64.json).
- **Technical Research Plan & Full Results:** [HYPERPLAN.md](HYPERPLAN.md) · [FINDINGS_BRONX_UPGRADES.md](FINDINGS_BRONX_UPGRADES.md).

### Headline Verdict

| What Changed | Scope | Median Speed Change |
|---|---|---:|
| **Flatbush Ave center lanes** (`B41`, Brooklyn benchmark) | Corridor GPS (`n=1`) | **+35.0%** (`5.23 → 7.07 mph`) |
| **Bronx busways & center/median lanes** | Corridor GPS (`n=3`) | **+18.0%** *(E 161st EB `+45.7%` vs. WB `−0.3%`)* |
| **Bronx offset lanes** (1 lane off the curb) | Corridor GPS (`n=4`) | **+9.8%** *(mature 3: `+10.0%`)* |
| **Bronx curb paint & mixed patches** | Corridor GPS (`n=5`) | **−0.1%** |
| **Bus cameras alone** (clean `ACE`-only) | Route-wide MTA (`n=9`) | **−2.1% YoY** *(`−0.39 pp` vs. Bronx)* |
| **Smart green lights alone** (clean new `TSP`-only) | Route-wide MTA (`n=9`) | **−2.5% YoY** *(`−0.83 pp` vs. Bronx)* |

*Across **19 unique Bronx routes**, ACE cameras issued **`1,340,616` tickets** out of **`2,357,624` total violations logged** (`1,271,695` double-parking, `590,086` bus-stop blocking, `495,843` bus-lane blocking) — proving tickets alone don't replace protected asphalt.*

---

## Quick Preview of `site/`

`site/` is a zero-framework, static Vanilla HTML/CSS/JS site with self-hosted fonts and local poster assets (`site/index.html`, `site/styles.css`, `site/app.js`, `site/data.js`, `site/fonts/`, `site/posters/`):

```bash
python3 -m http.server 8000 --directory site
```

Open `http://localhost:8000` in your browser to explore the interactive scoreboard, filters, and corridor posters locally — or deploy `site/` directly to **GitHub Pages** or **Cloudflare Pages** (no build command required; see [HYPERPLAN_PUBLIC_ACCESSIBILITY.md](HYPERPLAN_PUBLIC_ACCESSIBILITY.md)).

---

## Repository Structure

- `config/corridors.json` — canonical 13-corridor registry and 14 analysis windows
- `data/pings/*.parquet` — 14 ZSTD-compressed GPS windows (**41.3M** Bronx + `B41` pings, 2017–Dec. 23, 2026)
- `data/geo/*.json` — 13 `EPSG:2263` ±1,200 ft extended GTFS centerlines, **7,379** NYC `5zhs-2jue` building footprints (v2 footprint band ≤500 ft) + NYC Parks `enfh-gkve` open space, CSCL+GTFS cross-streets
- `data/macro/*.parquet` — 47-month MTA route segment speeds (`2023-01..2026-11`), 2026 weekday OMNY/MetroCard ridership (`gxb3-akrn`), ACE violations (`kh8p-hcbm`)
- `src/` — `corridors.py`, `extract_geo.py`, `trajectory_engine.py`, `render_poster1_isometric.py`, `render_poster2_marey.py`
- `scripts/` — `download_historical_gps.py`, `download_gps_spring_fall.py`, `fetch_winter_windows.py`, `fetch_macro_data.py`, `analyze_tier_b_c.py`, `build_synthesis.py`, `build_public_dataset.py`, `verify_all.py`
- `outputs/corridors/<slug>/` — `metrics.json`, `trajectories_sample.json`, `trip_durations.parquet`, `poster1_corridor.{png,svg}`, `poster2_trajectories.{png,svg}`
- `outputs/tables/` — `bronx_upgrades_master_summary.csv`, `treatment_class_gradient.csv`, `tier_b_ace_evaluation.csv`, `tier_b_tsp_evaluation.csv`, `tier_c_upcoming_baselines.csv`, `tier_c_segment_details_2026.csv`, `bronx_route_monthly_speeds.csv`, `bronx_route_ridership_2026.csv`, `tier_b_c_summary.json`
- `outputs/public/` — `public_story_data.json`, `posters_webp_b64.json`, `bronx_buses_for_new_yorkers_draft.md`
- `site/` — static Vanilla web experience ready to host

---

## Quick Reproduction

```bash
python3 src/corridors.py
python3 src/extract_geo.py
python3 src/trajectory_engine.py --slug bx36_tremont_busway
python3 src/render_poster1_isometric.py --slug bx36_tremont_busway
python3 src/render_poster2_marey.py --slug bx36_tremont_busway
python3 scripts/build_synthesis.py
python3 scripts/build_public_dataset.py
python3 scripts/verify_all.py
```

---

## Key Data & Caveat Notes

- **Fordham Rd (`bx12_fordham_offset`):** Offset lanes opened **Dec. 11, 2026** — an early **8-weekday read** (`Dec. 14–23, 2026`, excl. Christmas Eve): `+2.8%` all-day, **`+8.2%` morning rush (7–10 a.m.)**. Baseline `Dec. 22, 2025` had one `2h16m` upstream Bus Observatory feed gap (`15:21–17:37 EST`). Scheduled for spring 2027 refresh.
- **East 161st St (`bx6_161st_st`):** Combined `+21.3%` masks **`+45.7%` eastbound** (center lane & underpass) vs. **`−0.3%` westbound** (mixed traffic). In 2026 YTD logs, EB still leads `6.83` vs. `4.49 mph` WB; the two-way underpass rebuild broke ground **March 24, 2026** (through 2028).
- **Ridership units:** MTA `gxb3-akrn` counts **OMNY/MetroCard paid fare taps on one route only**, which are lower than NYC DOT's total daily corridor boardings (e.g., `130,000` Fordham Rd, `39,000` `Bx36` Tremont).
- **Windows:** Non-seasonal/pandemic comparisons (`2019→2021`, `May 2023→Nov. 2024`, `Aug. 2017→Oct. 2018`) are explicitly labeled in both `FINDINGS_BRONX_UPGRADES.md` and the public feature story.

## Reproducing on your machine

```bash
git lfs install && git clone https://github.com/andenick/bronx-bus-upgrades && cd bronx-bus-upgrades
pip install pandas pyarrow shapely pyproj requests pillow numpy playwright
python3 scripts/verify_all.py          # all paths resolve relative to the repo
```

- All scripts resolve paths from the repo root. Optional environment variables:
  `BRONX_ARTIFACT_DIR` (where the public guide/explainer copies are published; defaults to `outputs/public/` and `site/posters/`),
  `BRONX_SCRATCH_DIR` (Playwright screenshots; defaults to `outputs/ui_checks/`), and
  `ISOLATION_REPO` (an optional unrelated repo that `verify_all.py` confirms was left untouched; skipped if absent).
- The 35 `*.parquet` files (raw GPS pings, per-corridor trip durations, macro speeds) are stored with **Git LFS**.
- `site/` is fully offline (local fonts, no CDNs). The two single-file HTML pages in `outputs/public/`
  (`bronx_buses_public_guide.html`, `bronx_bus_upgrades_explorer.html`) embed all data and images but load
  Tailwind from a CDN (`gstatic.com`), so their styling needs an internet connection.
