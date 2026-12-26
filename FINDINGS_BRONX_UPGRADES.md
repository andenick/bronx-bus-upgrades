# Findings: Replicating the B41 Flatbush GPS Analysis Across All Bronx Bus Upgrades

**Reference Benchmark:** Ashwin Agarwal & Khaled Eltokhy, *"New York's Buses Only Get Substantially Faster When Cars Give Up Space"*, *Vital City*, Dec. 23, 2026 (`B41`, Flatbush Avenue, `+38%` faster, `25% → 2%` trips over 10 min).

**Verdict:** **Yes — Flatbush's rule holds across the Bronx.** Across 41.3 million real MTA bus GPS pings (2017–Dec. 23, 2026) and 47 consecutive months of route-level segment speeds (2023–Nov. 2026), Bronx buses see transformative speedups **only** when cars physically lose through-space via busways or dedicated center/median lanes. Offset lanes deliver solid second-tier gains (~`+10%` to `+13%` mature), while curbside painted lanes, short approach lanes, camera-only enforcement (ACE), and signal priority alone (TSP) cluster around zero.

---

## 1. Benchmark Validation (`b41_flatbush`)

Replicating the Flatbush Ave redesign (`Grand Army Plaza ↔ State Street`, `0.853 mi`, weekdays 6 a.m.–8 p.m., both directions) with our independent Bus Observatory GPS pipeline:

| Metric | Agarwal & Eltokhy (*Vital City*) | Our Independent Pipeline |
|---|---:|---:|
| Stretch length | ~0.8 mi | 0.853 mi |
| YoY speed gain | **+38%** | **+35.0%** (`5.23 → 7.07 mph`) |
| Downtown (`fwd`) / PM Rush | — | **+44.4%** / **+43.9%** |
| Trips > 10 min (Apr–May → Nov 2026) | **25% → 2%** | **36% → 4%** *(YoY: 40% → 4%)* |

Our slightly longer `0.853 mi` stretch (vs ~`0.80 mi`) shifts baseline duration slightly upward (`36%` vs `25%` over 10 min), while the magnitude of speedup and tail-delay collapse match closely.

---

## 2. The Treatment-Class Gradient Across the Bronx

| Intervention Tier | Scope | Units (`n`) | Median | Mean | Range |
|---|---|---:|---:|---:|---|
| **Benchmark: Flatbush Ave Center-Running (BK)** | Corridor GPS | 1 | **+34.99%** | +34.99% | +34.99% |
| **Busways & Center/Median Exclusive (Bronx)** | Corridor GPS | 3 | **+18.02%** | +17.69% | +13.77% to +21.27% |
| **Offset Bus Lanes (Bronx)** | Corridor GPS | 4 | **+9.82%** | +8.82% | +2.77% to +12.89% *(mature 3: +9.98%)* |
| **Mixed & Curbside Painted Lanes (Bronx)** | Corridor GPS | 5 | **-0.10%** | -1.44% | -10.88% to +2.68% |
| **Camera Enforcement Alone (Clean ACE-only)** | Route-wide MTA | 9 | **-2.14%** | -1.87% | *-0.39 pp median excess vs Bronx* |
| **Signal Priority Alone (Clean TSP-only)** | Route-wide MTA | 9 | **-2.47%** | -1.56% | *-0.83 pp median excess vs Bronx* |

---

## 3. Complete Tier A Results — 12 Bronx Upgrades + B41 Benchmark

| Rank | Corridor (Routes) | Class | Length | Pre → Post mph | **% Faster** | Stuck Trips `>T min` | Directional / Peak Standout |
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
| 9 | **Story Ave (`Bx5`)** | Curbside Lanes | 1.23 mi | `6.84 → 6.93` | **+1.3%** | `59% → 64%` `>10m` | Tail `p99` dropped (`19.5→15.3m`), median flat |
| 10 | **Pelham Pkwy (`Bx12`)** | Curbside Lanes | 1.57 mi | `11.47 → 11.46` | **-0.1%** | `15% → 15%` `>10m` | `fwd +4.5%` vs `rev -5.1%` |
| 11 | **E Gun Hill Rd (`Bx28/38`)** | Mixed (C/O/Cu) | 2.08 mi | `5.73 → 5.72` | **-0.1%** | `18% → 18%` `>25m` | PM `+4.6%`; 2.1 mi mixes curb/offset/junctions |
| 12 | **Hunts Point Ave (`Bx6`)** | Curbside (0.06m) | 0.29 mi | `3.78 → 3.37` | **-10.9%** | `27% → 34%` `>5m` | `rev -21.7%` vs `fwd +2.7%` |

\* *Fordham Rd offset lanes opened Dec. 11, 2026 — first 8 full weekdays (`Dec. 14–23, 2026`, excluding Christmas Eve).*

### Signature Natural Experiment: East 161st Street (`Bx6`)
- **2017–2018 launch (GPS):** Eastbound (dedicated center-running lane & bus-only underpass) jumped **+45.7%** (`3.97 → 5.79 mph`, trips `>10m` collapsed `84% → 27%`). Westbound (no underpass lane) was flat at **-0.3%** (`5.20 → 5.18 mph`, `38% → 41%`).
- **2026 persistence (MTA segment speeds, Tier C):** Eight years later, core `Bx6` `River Ave ↔ Melrose Ave` still runs **6.83 mph eastbound vs 4.49 mph westbound (`-34.3%` gap)** — directly validating NYC DOT's 2026–2028 capital rebuild converting the underpass to two-way buses-only.

---

## 4. Tier B: Camera Enforcement (ACE/ABLE) & Signal Priority (TSP)

Evaluated on 47 consecutive months (`2023-01..2026-11`) of NY Open Data MTA Bus Route Segment Speeds (`58t6-89vi` + `kufs-yh3x`), comparing matched calendar-month YoY speed change and **excess vs Bronx-wide non-treated YoY** (controlling for seasonality, Jan. 2025 Congestion Pricing `+1.87%` Bronx YoY, and the Feb. 2026 winter storm `-6.06%` YoY):

- **All 19 Bronx ACE routes** (24 rows incl. 5 ABLE): median **`-1.36%` YoY** (**`-0.39 pp` excess** vs Bronx). **9 clean ACE-only routes**: median **`-2.14%` YoY (`-0.39 pp` excess)** — cameras cleared double-parkers and generated `1,345,731` violations (`2022-11..2026-12`), yet route-wide speed barely budged without physical lane space.
- **29 Bronx TSP corridors** (34 evaluation events): **9 clean new TSP-only** corridors averaged **`-1.56%` YoY (`-0.83 pp` excess)**; 7 parameter adjustments averaged **`+0.12%` YoY**. Notable positive outliers: **`BX41-Local`** (Webster Ave, `2024-12-02` TSP + `2025-01-14` adjustment): **`+4.68%` YoY (`+2.62 pp` excess)**; **`BX7`** (`2026-04-09` TSP, post-ACE): **`+3.51%` YoY (`+3.65 pp` excess)**.
- **Seasonality trap flagged:** Raw ±3m `BX12Local` TSP showed `+13.41%` purely from summer Orchard Beach trips (`~19 mph` across Pelham Bay Park); matched YoY removes this distortion.

---

## 5. Tier C: 2026 Baselines for 4 Upcoming / Under-Construction Bronx Upgrades

| Corridor | Routes | 2026 YTD Avg mph | Peak mph | Slowest Segment |
|---|---|---:|---:|---|
| **Grand Concourse** (E 138th–Mosholu Pkwy) | `Bx1`, `Bx2` | **5.83 mph** (`Bx1` 6.53, `Bx2` 5.40) | 5.94 | `Bx2 (N): Tremont → Fordham Rd` (**4.06 mph**) |
| **E 161st St Capital Rebuild (2026–28)** | `Bx6`, `Bx6+` | **5.46 mph** (`EB 6.83`, `WB 4.49`) | 5.48 | `Bx6 (W): Melrose → River Ave` (**4.49 mph**, `-34.3%` vs EB) |
| **Bailey & Sedgwick Aves** (Bx12 corridor) | `Bx12` | **4.88 mph** (`EB 4.61`, `WB 5.24`) | 4.87 | `Bx12 (E): Sedgwick/Webb → W Fordham/Univ` (**4.30 mph**) |
| **Jerome Ave Under El** (W 192 / E 205) | `Bx10`, `Bx32` | **6.47 mph** (`Bx10` 6.93, `Bx32` 5.68) | 6.56 | `Bx32 (S): W Burnside → W 176 St` (**4.71 mph**, ext.) |

---

## 6. Key Methodological & Data Disclosures

1. **Fordham Road Early Post-Launch Read & Dec. 22, 2025 Outage:** Fordham's offset lanes opened Dec. 11, 2026, leaving **8 full non-holiday weekdays (`Dec. 14–23, 2026`)** before Christmas Eve; re-measure in spring 2027 once curb compliance settles. In the baseline window, `2025-12-22` had a 2h16m source-side Bus Observatory outage (`15:21–17:37 EST`). Also `bx12_fordham_offset` had `19.4%` boundary entry extrapolation (vs `0.2%–1.3%` on typical corridors) due to route-end proximity.
2. **Pandemic & Non-Seasonal Windows:** `bx11_35_el_grant` and `bx19_149th_st` compare pre-COVID `Oct. 2019` vs `Oct. 2021`. `bx3_university_ave` compares `Oct. 2019` vs `Nov. 2024` (full 3-phase buildout). `washington_bridge`, `bx28_38_gun_hill`, and `bx12_pelham_pkwy` compare `May 2023` vs `Nov. 2024` (spring vs fall). `bx6_161st_st` compares `Aug. 2017` vs `Oct. 2018`.
3. **Ridership Units (`gxb3-akrn`):** MTA Bus Hourly Ridership (`gxb3-akrn`) counts **OMNY and MetroCard fare-validated entries only** (excluding unpaid boardings / fare evasion and overlapping Bee-Line/local routes), which is why single-route figures (e.g., `Bx12+` 13,738 paid weekday entries) are much lower than NYC DOT's total corridor rider figures (`130,000` Fordham Rd, `39,000` Bx36 Tremont).
4. **Gun Hill Road Mixed Design:** Classified as `Mixed (Center / Offset / Curb)` because its 2.08-mile corridor blends short center segments with offset/curbside paint and major junctions rather than continuous physical separation.
