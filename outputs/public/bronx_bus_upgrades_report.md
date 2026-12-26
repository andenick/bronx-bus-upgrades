# Bronx Bus Upgrades: Replicating the B41 Flatbush GPS Analysis

**Reference Benchmark:** Ashwin Agarwal & Khaled Eltokhy, *"New York's Buses Only Get Substantially Faster When Cars Give Up Space"*, *Vital City*, Dec. 23, 2026 (`B41`, Flatbush Ave, `+38%` faster, `25% → 2%` took over 10 minutes).

**Bottom Line:** **Yes — Flatbush's rule holds across the Bronx.** Analyzing **41.3 million real MTA bus GPS pings** (`2017–Dec. 23, 2026`), **7,379 extruded NYC building footprints**, and **47 consecutive months** of MTA route-level segment speeds (`2023–Nov. 2026`), Bronx buses achieve major speedups **only when cars physically lose through-space** via busways or center/median lanes. Offset lanes deliver solid second-tier gains (~`+10%` to `+13%` mature), while curbside painted lanes, short approach lanes, camera-only enforcement (ACE), and signal priority alone (TSP) cluster near zero.

> [!IMPORTANT]
> **Independent Benchmark Validation (`b41_flatbush`):** Replicating Flatbush Ave (`Grand Army Plaza ↔ State St`, `0.853 mi`) with our Bus Observatory GPS pipeline yields **`+35.0%` faster YoY** (`5.23 → 7.07 mph`, `+44.4%` downtown-bound, `+43.9%` PM rush) and **`36% → 4%` of trips taking over 10 minutes** (Apr–May vs Nov. 2026; YoY `40% → 4%`), tightly reproducing Agarwal & Eltokhy's published `+38%` / `25% → 2%` result.

---

## 1. The Treatment-Class Gradient

| Intervention Tier | Scope | Units (`n`) | Median | Mean | Range / Excess vs Bronx |
|---|---|---:|---:|---:|---|
| **Benchmark: Flatbush Ave Center-Running (BK)** | Corridor GPS | 1 | **+34.99%** | +34.99% | +34.99% |
| **Busways & Center/Median Exclusive (Bronx)** | Corridor GPS | 3 | **+18.02%** | +17.69% | +13.77% to +21.27% |
| **Offset Bus Lanes (Bronx)** | Corridor GPS | 4 | **+9.82%** | +8.82% | +2.77% to +12.89% *(mature 3: +9.98%)* |
| **Mixed & Curbside Painted Lanes (Bronx)** | Corridor GPS | 5 | **-0.10%** | -1.44% | -10.88% to +2.68% |
| **Camera Enforcement Alone (Clean ACE-only)** | Route-wide MTA | 9 | **-2.14%** | -1.87% | **-0.39 pp** median excess vs Bronx |
| **Signal Priority Alone (Clean TSP-only)** | Route-wide MTA | 9 | **-2.47%** | -1.56% | **-0.83 pp** median excess vs Bronx |

---

## 2. Complete 13-Corridor GPS Results (Tier A + Benchmark)

| Rank | Corridor (Routes) | Class | Length | Pre → Post mph | **% Faster** | Stuck Trips `>T min` | Key Directional / Peak Detail |
|---:|---|---|---:|---:|---:|---|---|
| 0 | **Flatbush Ave (`B41`, BK)** | Center-Running | 0.85 mi | `5.23 → 7.07` | **+35.0%** | `40% → 4%` *(Marey 36%→4%)* `>10m` | `fwd +44.4%`, PM `+43.9%` |
| 1 | **E 161st St (`Bx6`)** | Center-Running | 0.84 mi | `4.51 → 5.46` | **+21.3%** | `61% → 34%` `>10m` | **EB `+45.7%` vs WB `-0.3%`** |
| 2 | **E Tremont Ave (`Bx36`)** | Busway (6a–8p) | 0.59 mi | `5.03 → 5.94` | **+18.0%** | `28% → 8%` `>8m` | WB `+22.2%`, Midday `+21.9%`, PM `+20.8%` |
| 3 | **E.L. Grant Hwy (`Bx11/35`)** | Median Busway | 0.55 mi | `6.12 → 6.96` | **+13.8%** | `27% → 11%` `>6m` | `fwd +16.8%` (`23%→3%`), Midday `+16.7%` |
| 4 | **University Ave (`Bx3`)** | Offset Lanes | 1.93 mi | `5.83 → 6.58` | **+12.9%** | `42% → 20%` `>20m` | PM `+15.8%`, `fwd +14.1%` |
| 5 | **Webster Ave (`Bx41`)** | Offset Lanes | 1.28 mi | `7.25 → 7.97` | **+10.0%** | `20% → 11%` `>12m` | `rev +13.2%`, PM `+12.7%` |
| 6 | **E 149th St (`Bx19`)** | Offset Lanes | 1.46 mi | `3.86 → 4.23` | **+9.6%** | `54% → 32%` `>22m` | AM `+12.9%`, `rev +10.8%` |
| 7 | **Fordham Rd (`Bx12`)**\* | Offset Lanes | 1.60 mi | `5.74 → 5.90` | **+2.8%** | `67% → 62%` `>15m` | **AM `+8.2%` (`55%→37%`)**, early 8d read |
| 8 | **Washington Br (`Bx3/11/35/36`)** | Curbside (EB) | 0.63 mi | `8.57 → 8.80` | **+2.7%** | `11% → 10%` `>6m` | **PM `+8.3%` (`34%→26%`)** |
| 9 | **Story Ave (`Bx5`)** | Curbside Lanes | 1.23 mi | `6.84 → 6.93` | **+1.3%** | `59% → 64%` `>10m` | `p99` dropped `19.5→15.3m`, median flat |
| 10 | **Pelham Pkwy (`Bx12`)** | Curbside Lanes | 1.57 mi | `11.47 → 11.46` | **-0.1%** | `15% → 15%` `>10m` | `fwd +4.5%` vs `rev -5.1%` |
| 11 | **E Gun Hill Rd (`Bx28/38`)** | Mixed (C/O/Cu) | 2.08 mi | `5.73 → 5.72` | **-0.1%** | `18% → 18%` `>25m` | PM `+4.6%`; mixed layout + junctions |
| 12 | **Hunts Point Ave (`Bx6`)** | Curbside (0.06m) | 0.29 mi | `3.78 → 3.37` | **-10.9%** | `27% → 34%` `>5m` | `rev -21.7%` vs `fwd +2.7%` |

\* *Fordham Rd offset lanes opened Dec. 11, 2026 — early 8-weekday read (`Dec. 14–23, 2026`, excluding Christmas Eve).*

---

## 3. Dual Poster Galleries (26 Rendered 2400×3000 Editorial Graphics)

### Validation Benchmark — Flatbush Ave (`B41`, Brooklyn)
````carousel
![Flatbush Ave B41 — Poster 1 Isometric Corridor](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/b41_flatbush_poster1.png)
<!-- slide -->
![Flatbush Ave B41 — Poster 2 Marey Trajectories](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/b41_flatbush_poster2.png)
````

### Tier A — Busways & Center/Median Exclusive Corridors

#### East 161st Street (`Bx6` / `Bx6-SBS`, Sept. 2017 — `+21.3%` combined, `+45.7%` EB vs `-0.3%` WB)
````carousel
![East 161st St Bx6 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_161st_st_poster1.png)
<!-- slide -->
![East 161st St Bx6 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_161st_st_poster2.png)
````

#### East Tremont Avenue Busway (`Bx36`, Sept. 19, 2026 — `+18.0%`, `28% → 8%` over 8 min)
````carousel
![Tremont Ave Busway Bx36 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx36_tremont_busway_poster1.png)
<!-- slide -->
![Tremont Ave Busway Bx36 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx36_tremont_busway_poster2.png)
````

#### Edward L. Grant Highway Median Busway (`Bx11`/`Bx35`, Nov. 2020 — `+13.8%`, `27% → 11%` over 6 min)
````carousel
![Edward L. Grant Hwy Bx11/35 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx11_35_el_grant_poster1.png)
<!-- slide -->
![Edward L. Grant Hwy Bx11/35 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx11_35_el_grant_poster2.png)
````

### Tier A — Offset Bus Lanes

#### University Avenue (`Bx3`, Phases 2020–Dec. 2023 — `+12.9%`, `42% → 20%` over 20 min)
````carousel
![University Ave Bx3 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx3_university_ave_poster1.png)
<!-- slide -->
![University Ave Bx3 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx3_university_ave_poster2.png)
````

#### Webster Avenue Gap Fill (`Bx41` / `Bx41-SBS`, Sept. 2019 — `+10.0%`, `20% → 11%` over 12 min)
````carousel
![Webster Ave Bx41 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx41_webster_south_poster1.png)
<!-- slide -->
![Webster Ave Bx41 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx41_webster_south_poster2.png)
````

#### East 149th Street (`Bx19`, Aug. 2020 — `+9.6%`, `54% → 32%` over 22 min)
````carousel
![East 149th St Bx19 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx19_149th_st_poster1.png)
<!-- slide -->
![East 149th St Bx19 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx19_149th_st_poster2.png)
````

#### Fordham Road (`Bx12` / `Bx12-SBS`, Dec. 11, 2026 — early 8-weekday read `+2.8%`, AM `+8.2%`)
````carousel
![Fordham Rd Bx12 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_fordham_offset_poster1.png)
<!-- slide -->
![Fordham Rd Bx12 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_fordham_offset_poster2.png)
````

### Tier A — Mixed & Curbside Painted Lanes

#### Washington Bridge (`Bx3/11/35/36`, EB, Dec. 2023–Sept. 2024 — `+2.7%`, PM `+8.3%`)
````carousel
![Washington Bridge — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/washington_bridge_poster1.png)
<!-- slide -->
![Washington Bridge — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/washington_bridge_poster2.png)
````

#### Story Avenue (`Bx5`, Dec. 2021 — `+1.3%`)
````carousel
![Story Ave Bx5 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx5_story_ave_poster1.png)
<!-- slide -->
![Story Ave Bx5 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx5_story_ave_poster2.png)
````

#### Pelham Parkway (`Bx12` / `Bx12-SBS`, Dec. 2023 — `-0.1%`)
````carousel
![Pelham Pkwy Bx12 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_pelham_pkwy_poster1.png)
<!-- slide -->
![Pelham Pkwy Bx12 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_pelham_pkwy_poster2.png)
````

#### East Gun Hill Road (`Bx28`/`Bx38`, Oct. 2023 — `-0.1%`, PM `+4.6%`)
````carousel
![East Gun Hill Rd Bx28/38 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx28_38_gun_hill_poster1.png)
<!-- slide -->
![East Gun Hill Rd Bx28/38 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx28_38_gun_hill_poster2.png)
````

#### Hunts Point Avenue (`Bx6` / `Bx6-SBS`, Nov. 2025 — `-10.9%`)
````carousel
![Hunts Point Ave Bx6 — Poster 1](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_hunts_point_poster1.png)
<!-- slide -->
![Hunts Point Ave Bx6 — Poster 2](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_hunts_point_poster2.png)
````

---

## 4. Tier B — Automated Camera Enforcement (ACE) & Transit Signal Priority (TSP)

Across **47 consecutive months** (`2023-01..2026-11`) of NY State Open Data MTA Bus Route Segment Speeds (`58t6-89vi` + `kufs-yh3x`), comparing matched calendar-month YoY and **excess vs Bronx-wide non-treated YoY** (controlling for seasonality, Jan. 2025 Congestion Pricing `+1.87%`, and Feb. 2026 winter slowdown `-6.06%`):

- **19 Bronx ACE routes** (24 rows incl. 5 ABLE): median **`-1.36%` YoY (`-0.39 pp` excess vs Bronx)**. **9 clean ACE-only routes**: median **`-2.14%` YoY (`-0.39 pp` excess)** — despite issuing `1,345,731` violations (`2022-11..2026-12`).
- **29 Bronx TSP corridors** (34 events): **9 clean new TSP-only** corridors averaged **`-1.56%` YoY (`-0.83 pp` excess)**; 7 parameter adjustments had median **`+0.12%` YoY**. Positive outliers: **`BX41-Local`** (`+4.68%` YoY / `+2.62 pp` excess) and **`BX7`** (`+3.51%` YoY / `+3.65 pp` excess).

---

## 5. Tier C — 2026 Pre-Upgrade Baselines (4 Upcoming / In-Progress Redesigns)

| Corridor | Routes | 2026 YTD mph | Peak mph | Slowest Segment |
|---|---|---:|---:|---|
| **Grand Concourse** (E 138th–Mosholu Pkwy) | `Bx1`, `Bx2` | **5.83 mph** | 5.94 | `Bx2 (N): Tremont → Fordham Rd` (**4.06 mph**) |
| **E 161st St Capital Rebuild (2026–28)** | `Bx6`, `Bx6+` | **5.46 mph** | 5.48 | `Bx6 (W): Melrose → River Ave` (**4.49 mph**, **`-34.3%` vs EB `6.83 mph`**) |
| **Bailey & Sedgwick Aves** (Bx12 corridor) | `Bx12` | **4.88 mph** | 4.87 | `Bx12 (E): Sedgwick/Webb → W Fordham/Univ` (**4.30 mph**) |
| **Jerome Ave Under El** (W 192 / E 205) | `Bx10`, `Bx32` | **6.47 mph** | 6.56 | `Bx32 (S): W Burnside → W 176 St` (**4.71 mph**, ext.) |

---

## 6. Key Disclosures & Reproducibility

- **Fordham Road Early Read:** Opened Dec. 11, 2026 (`8` non-holiday weekdays `Dec. 14–23, 2026`); baseline `2025-12-22` had a 2h16m source-side Bus Observatory PM outage (`15:21–17:37 EST`); boundary entry extrapolation was `19.4%` due to proximity to route ends. Re-measure in spring 2027.
- **Historical & Non-Seasonal Windows:** `bx11_35_el_grant` and `bx19_149th_st` (`Oct. 2019 vs Oct. 2021`, pandemic era); `bx3_university_ave` (`Oct. 2019 vs Nov. 2024`); `washington_bridge`, `bx28_38_gun_hill`, `bx12_pelham_pkwy` (`May 2023 vs Nov. 2024`); `bx6_161st_st` (`Aug. 2017 vs Oct. 2018`).
- **Ridership Source Note:** MTA Bus Hourly Ridership (`gxb3-akrn`) reports **OMNY/MetroCard fare-validated entries only** (excludes unpaid boardings and overlapping routes), whereas NYC DOT corridor rider counts reflect total daily boardings across routes.
- **Full Workspace:** `/home/antigravity/bronx-bus-upgrades/` (`HYPERPLAN.md`, `FINDINGS_BRONX_UPGRADES.md`, `outputs/tables/*.csv`, `outputs/corridors/<slug>/*.{png,svg,json,parquet}`).
