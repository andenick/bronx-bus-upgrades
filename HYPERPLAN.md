# HYPERPLAN: Replicating the B41 Flatbush GPS Speed & Trajectory Analysis Across All Bronx Bus Upgrades

**Reference Benchmark:** Ashwin Agarwal & Khaled Eltokhy, *"New York's Buses Only Get Substantially Faster When Cars Give Up Space"*, *Vital City*, December 23, 2026 (`B41`, Flatbush Avenue, Grand Army Plaza ↔ State Street, `+38%` faster, `25% → 2%` trips over 10 minutes).

**Core Empirical Question:** Does Flatbush's rule — *buses only get substantially faster when cars physically give up space* — hold across the entire history of **Bronx bus priority upgrades (2017–December 2026)**?

---

## 1. Complete Inventory of Bronx Bus Upgrades

### Tier A — 12 Completed Physical Corridor Upgrades + 1 Validation Benchmark (Full Dual-Poster GPS Analysis)

| # | Slug | Corridor | Routes | Treatment Class | Launch Date | Analysis Windows (YoY / Pre-Post) |
|---|------|----------|--------|-----------------|-------------|-----------------------------------|
| 0 | `b41_flatbush` | Flatbush Ave (GAP ↔ State St) | B41 | Center-Running / Median | Nov 2026 | `win_2025_nov` vs `win_2026_nov` (Marey: `win_2026_spr` vs `win_2026_nov`) |
| 1 | `bx36_tremont_busway` | E Tremont Ave (Third Ave ↔ Southern Blvd) | Bx36 | Busway (6am–8pm) | Sept 19, 2026 | `win_2025_nov` vs `win_2026_nov` (Marey: `win_2026_spr` vs `win_2026_nov`) |
| 2 | `bx12_fordham_offset` | Fordham Rd (Sedgwick Ave ↔ Southern Blvd) | Bx12 / Bx12-SBS | Offset Bus Lanes | Dec 11, 2026 | `win_2025_dec` vs `win_2026_dec` (early post-launch, 9 weekdays) |
| 3 | `washington_bridge` | Washington Bridge (Amsterdam → University, EB) | Bx3/11/35/36 | Curbside Bus Lanes (Bridge) | Sept 16, 2024 | `win_2023_may` vs `win_2024_nov` |
| 4 | `bx28_38_gun_hill` | E Gun Hill Rd (Bainbridge ↔ Eastchester) | Bx28 / Bx38 | Center-Running / Median (mixed) | Oct 31, 2023 | `win_2023_may` vs `win_2024_nov` |
| 5 | `bx12_pelham_pkwy` | Pelham Pkwy (White Plains Rd ↔ Stillwell) | Bx12 / Bx12-SBS | Curbside Bus Lanes | Dec 27, 2023 | `win_2023_may` vs `win_2024_nov` |
| 6 | `bx3_university_ave` | University Ave (Washington Br ↔ W Kingsbridge) | Bx3 | Offset Bus Lanes (3 phases) | 2020–Dec 2023 | `win_2019_oct` vs `win_2024_nov` |
| 7 | `bx5_story_ave` | Story Ave (Bronx River Ave ↔ White Plains Rd) | Bx5 | Curbside Bus Lanes | Dec 3, 2021 | `win_2021_oct` vs `win_2022_oct` |
| 8 | `bx11_35_el_grant` | E.L. Grant Hwy (W 167 St ↔ University Ave) | Bx11 / Bx35 | Center-Running / Median (Left) | Nov 13, 2020 | `win_2019_oct` vs `win_2021_oct` |
| 9 | `bx19_149th_st` | E 149th St (Exterior/River ↔ Southern Blvd) | Bx19 | Offset Bus Lanes (mixed) | Aug 5, 2020 | `win_2019_oct` vs `win_2021_oct` |
| 10 | `bx41_webster_south` | Webster Ave (E 167 St ↔ E Tremont Ave) | Bx41 / Bx41-SBS | Offset Bus Lanes (gap fill) | Sept 21, 2019 | `win_2018_oct` vs `win_2019_oct` |
| 11 | `bx6_161st_st` | E 161st St (River Ave ↔ Melrose/Third Ave) | Bx6 / Bx6-SBS | Center-Running / Median | Sept 3, 2017 | `win_2017_aug` vs `win_2018_oct` |
| 12 | `bx6_hunts_point` | Hunts Point Ave (Fox St ↔ Garrison Ave) | Bx6 / Bx6-SBS | Curbside Bus Lanes (short) | Nov 12, 2025 | `win_2025_oct` vs `win_2026_nov` |

### Tier B — Automated Camera Enforcement (ACE/ABLE) & Transit Signal Priority (TSP)
- **Tier B1:** All **19 Bronx ACE/ABLE route activations** (`data.ny.gov` `ki2b-sg5y`: `BX12+`, `BX41+`, `BX19`, `BX35`, `BX36`, `BX28`, `BX38`, `BX6+`, `BX5`, `BX3`, `BX7`, `BX20`, `BX22`, `BX2`, `BX15`, `BX9`, `BX11`, `BX17`, `BX21`). Evaluated over ±3-month windows and matched seasonal YoY months (where covered) from MTA Bus Route Segment Speeds (`58t6-89vi` 2023–2024 + `kufs-yh3x` 2025–Nov 2026).
- **Tier B2:** All **Bronx Transit Signal Priority (TSP) corridors** (`data.cityofnewyork.us` `iufa-jszv`) activated or parameter-adjusted inside 2023–2026.

### Tier C — 4 Upcoming / Under-Construction Bronx Priority Corridors (2026 Pre-Upgrade Baselines)
1. **Grand Concourse (E 138th St ↔ Mosholu Pkwy)** — `Bx1`, `Bx2` (proposed bus priority)
2. **E 161st St / Yankee Stadium Two-Way Underpass Capital Rebuild (2026–2028)** — `Bx6`, `Bx6+` (groundbreaking March 24, 2026)
3. **Bailey & Sedgwick Aves (W 225th St ↔ Hall of Fame Terr)** — `Bx12` (safety & bus accessibility proposal)
4. **Jerome Ave Bus Stops Under El (W 192nd St & E 205th St)** — `Bx10`, `Bx32` (concrete boarding islands)

---

## 2. Spatial-Temporal Trajectory Methodology

Because historical `trip_id` values from 2017–2025 cannot be joined to a single static 2026 GTFS `trips.txt`, every ping is localized purely in geometry:

1. **Corridor Centerline (`EPSG:2263`, US Survey Feet):**
   - Extract the true street centerline along the matching GTFS route shape between `(start_lat, start_lon)` and `(end_lat, end_lon)` with `L_ft` length, then extend `±1,200 ft` upstream and downstream so entry (`s = 0`) and exit (`s = L_ft`) are cleanly bracketed.
2. **Trip Run Segmentation & Filtering:**
   - Local timezone: `America/New_York`, weekdays Mon–Fri, `06:00 <= local_hour < 20:00`.
   - Group pings by `(local_date, vehicle_id, trip_id)`; split into separate runs when consecutive gap `> 25 min`.
   - Retain pings within `250 ft` orthogonal distance of the extended corridor line.
   - Project each ping to along-corridor distance `s_ft`. Determine run direction by linear slope/endpoint delta; drop non-matching directions on directional corridors (`washington_bridge` eastbound); flip `s_ft := L_ft - s_ft` for reverse runs when `direction_mode == "both"`.
   - Monotonic filter (`250 ft` backtrack tolerance) removes GPS jitter and layover loops.
   - Complete traversal requirement: `min(s_ft) <= 0.08 * L_ft`, `max(s_ft) >= 0.92 * L_ft`, max internal gap `<= 240 s`, `>= 3` pings (note: handles edge GPS sparse days gracefully while guarding against fake jumps).
   - Linearly interpolate `t_entry` at `s = 0` and `t_exit` at `s = L_ft`. Exclude layover/impossible glitches (`speed > 35 mph` or `duration_min > 45 min`).
3. **Key Metrics:**
   - `harmonic_mph = (N * L_mi) / (sum(duration_min) / 60.0)`
   - `pct_faster = (harmonic_mph_post / harmonic_mph_pre - 1.0) * 100.0` (identical to `(mean_tt_pre / mean_tt_post - 1.0) * 100.0`)
   - `travel_time_change_pct = (mean_tt_post / mean_tt_pre - 1.0) * 100.0`
   - `pct_over_threshold = mean(duration_min > threshold_min) * 100.0`
   - Sampled Marey plot: `min(1000, n_pre, n_post)` seeded random complete trips per panel (fast trips `#d4e346` drawn first; `>T min` trips `#ee6c45` drawn on top).

---

## 3. Data Sources & Pitfall Controls

- **Cornell Tech Bus Observatory (`busobservatory-lake` S3, 2023–Dec 25, 2026):** Compacted files end at ~18:03 UTC (~1–2 PM NYC local). Every window always pulls `start..end+1 day`, filters strictly by `America/New_York` local date/hour, and deduplicates `(trip_id, vehicle_id, ts_utc)`.
- **Bus-Data-NYC (`nycbuspositions` S3, 2017–2024):** Streamed `.csv.xz` daily files filtered on-the-fly to `BX*` routes.
- **NYC Building Footprints (`5zhs-2jue`):** Real building polygons with `height_roof` extruded into crisp 30° isometric axonometric illustrations (`Poster 1`).
- **SBS Route Normalization:** Both `BX12`/`BX12+`, `BX6`/`BX6+`, `BX41`/`BX41+` are captured together after stripping prefixes (`MTA NYCT_`, `MTABC_`).
- **Confounding Disclosures:** Seasonal YoY comparisons are prioritized wherever data allow; pandemic-era (2020–2021) and non-seasonal pre/post comparisons (e.g., May 2023 → Nov 2024, Aug 2017 → Oct 2018) and Fordham's early 9-weekday read (Dec 14–24, 2026) are explicitly labeled on every chart and table.

---

## 4. Multi-Agent Execution DAG

- **Wave 1 (6 Parallel Subagents — disjoint output roots):**
  1. `gps-2025-2026-winter` → `data/pings/{win_2025_nov,win_2026_nov,win_2025_dec,win_2026_dec}.parquet`
  2. `gps-2023-2026-spring-fall` → `data/pings/{win_2026_spr,win_2025_oct,win_2026_oct,win_2024_nov,win_2023_may}.parquet`
  3. `gps-2017-2022-historical` → `data/pings/{win_2017_aug,win_2018_oct,win_2019_oct,win_2021_oct,win_2022_oct}.parquet`
  4. `macro-ace-tsp-analyst` → `data/macro/*.parquet` + `outputs/tables/{tier_b_ace_evaluation,tier_b_tsp_evaluation,tier_c_upcoming_baselines,bronx_route_monthly_speeds}.csv`
  5. `geospatial-3d-extractor` → `data/geo/<slug>.json` (13 corridors)
  6. `trajectory-and-poster-engine` → `src/{trajectory_engine,render_poster1_isometric,render_poster2_marey}.py`
- **Gate:** Validate `b41_flatbush` benchmark (`> +25%` faster, `>10 min` collapse).
- **Wave 2 (4 Parallel Subagents — disjoint `outputs/corridors/<slug>/`):**
  - 2A: `b41_flatbush`, `bx36_tremont_busway`, `bx12_fordham_offset`, `bx6_hunts_point`
  - 2B: `washington_bridge`, `bx28_38_gun_hill`, `bx12_pelham_pkwy`
  - 2C: `bx3_university_ave`, `bx5_story_ave`, `bx11_35_el_grant`
  - 2D: `bx19_149th_st`, `bx41_webster_south`, `bx6_161st_st`
- **Wave 3 (QA, Synthesis & Artifacts):** Visual PNG inspection, `FINDINGS_BRONX_UPGRADES.md`, `bronx_upgrades_master_summary.csv`, `bronx_bus_upgrades_explorer.html`, `bronx_bus_upgrades_report.md`, and `scripts/verify_all.py`.
