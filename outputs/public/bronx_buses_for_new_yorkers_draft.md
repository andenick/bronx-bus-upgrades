# Why Some Bronx Buses Started Flying — And Others Still Move Slower Than Walking

Walk briskly down East 149th Street in the South Bronx — about 3.8 mph, a 16-minute mile — and you will match a city bus carrying forty people to work, to Lincoln Hospital, or to the train. On Hunts Point Avenue, near the Bruckner Boulevard ramps, you will beat it outright.

Every crowded city fights the same battle: how do you speed up buses without spending billions on a subway? On December 23, 2026, Ashwin Agarwal and Khaled Eltokhy's *Vital City* analysis of Brooklyn's Flatbush Avenue showed that moving the `B41` into the middle of the street boosted speeds **38%** and nearly erased 10-minute crawls (`25% → 2%`). Their rule was simple: **buses only get substantially faster when cars give up space.**

To test whether that rule holds across nearly a decade of real streets, we checked **41.3 million MTA bus GPS pings** (2017–Dec. 23, 2026) and **47 months** of route-wide speed logs. We chose the Bronx because it is New York's purest bus test lab: most households rely on transit, subways run **north–south** into Manhattan, and **east–west buses** knit together jobs, schools, hospitals, and river bridges.

Flatbush wasn't a fluke. **Across 12 Bronx street upgrades, 19 camera-enforced routes, and 27 smart-signal corridors, buses sped up sharply only when cars lost room to block them.** Red curb paint stalled at **−0.1%**. Smart traffic lights and **1.34 million camera tickets** alone didn't speed up whole routes either.

![Map of Bronx Bus Upgrades](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/explainer_bronx_map.png)

*Subways slice north–south toward Manhattan; buses carry east–west life across the Bronx. Colored lines mark 12 completed upgrades, the Brooklyn benchmark, and 4 corridors still waiting.*

---

## The 4 Ways to Build a Bus Lane (and Why Paint Loses)

"Bus lane" hides four very different street designs:

1. **Red Curb Paint (`−0.1%` median, 5 Bronx curb/mixed projects):** Painted beside the sidewalk where delivery trucks, drop-offs, and right turns live. Buses constantly swerve around blockers.
2. **One Lane Off the Curb (`+9.8%` median, all 4; `+10.0%` mature 3):** Curb parking stays put; the red lane steps one lane inward so delivery vans stop clear of buses.
3. **Center or Median Lane (`+18.0%` median, 3 Bronx busways/center lanes; `+35.0%` Flatbush):** Buses move to the middle behind concrete curbs — completely away from curb double-parkers.
4. **Busway:** Daytime through-cars (6 a.m.–8 p.m.) are diverted while deliveries and local access stay open — like Manhattan's 14th Street, and now East Tremont Avenue.

![The 4 Ways to Build a Bus Lane](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/explainer_4_street_designs.png)

*Four street cross-sections: the closer buses sit to the curb, the more delivery vans and drop-offs trap them.*

---

## How to Read the Visualizations in 10 Seconds

Every street below gets two matching pictures:

- **Picture 1 (3D Street View):** Real New York buildings show *where* the bus lane sits on the block, paired with one big speedup number.
- **Picture 2 (Trip-Line Chart):** Each thin line is **one real bus trip** from start (bottom) to finish (top), left to right in minutes. **Steep means fast; flat sideways wobbles mean stuck.** Chartreuse finished on time; coral-orange crossed the dashed limit.

![How to Read the Visualizations in 10 Seconds](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/explainer_how_to_read.png)

*Watch for the orange tangle shrinking from BEFORE (top) to AFTER (bottom).*

---

## The Commuter Scoreboard

Here is every corridor in human units: **minutes saved per ride**, **hours back per year** (500 weekday round-trips), **odds of getting stuck**, and **pace vs. brisk walking** (3.8 mph):

| Corridor (Route) | Design | Speed Change | Saved / Ride | Hrs / Yr | Stuck Odds (`>T min`) | vs. Walk |
|---|---|---:|---:|---:|---|---|
| **Flatbush Ave, BK** (`B41`, 0.85 mi) | Center lane | **+35.0%** (`5.23→7.07`) | **2.5 min** | **+21.1** | 1 in 3 → 1 in 25 (`36%→4%`, `>10m`)\* | 1.38×→1.86× |
| **East 161st St** (`Bx6`, 0.84 mi) | Center (EB only) | **+21.3%**\*\* (`4.51→5.46`) | **2.0 min** | **+16.4** | 6 in 10 → 1 in 3 (`61%→34%`, `>10m`) | 1.19×→1.44× |
| **East Tremont Ave** (`Bx36`, 0.59 mi) | Busway | **+18.0%** (`5.03→5.94`) | **1.1 min** | **+9.0** | 1 in 4 → 1 in 12 (`28%→8%`, `>8m`) | 1.32×→1.56× |
| **E.L. Grant Hwy** (`Bx11/35`, 0.55 mi) | Median busway | **+13.8%** (`6.12→6.96`) | **0.7 min** | **+5.4** | 1 in 4 → 1 in 9 (`27%→11%`, `>6m`) | 1.61×→1.83× |
| **University Ave** (`Bx3`, 1.93 mi) | Offset lane | **+12.9%** (`5.83→6.58`) | **2.3 min** | **+18.9** | 1 in 2 → 1 in 5 (`42%→20%`, `>20m`) | 1.53×→1.73× |
| **Webster Ave** (`Bx41`, 1.28 mi) | Offset lane | **+10.0%** (`7.25→7.97`) | **1.0 min** | **+8.0** | 1 in 5 → 1 in 9 (`20%→11%`, `>12m`) | 1.91×→2.10× |
| **East 149th St** (`Bx19`, 1.46 mi) | Offset lane | **+9.7%** (`3.85→4.23`) | **2.0 min** | **+16.7** | 1 in 2 → 1 in 3 (`54%→32%`, `>22m`) | 1.01×→1.11× |
| **Fordham Rd** (`Bx12`, 1.60 mi) | Offset (early) | **+2.8%**\*\*\* (`5.74→5.90`) | **0.5 min** | **+3.8** | 6 in 10 → 6 in 10 (`67%→62%` YoY, `>15m`) | 1.51×→1.55× |
| **Washington Br EB** (`Bx3/11/35/36`, 0.63 mi) | Curb lane | **+2.7%** (`8.57→8.80`) | **0.1 min** | **+0.9** | 1 in 9 → 1 in 10 (`12%→10%`, `>6m`) | 2.26×→2.32× |
| **Story Ave** (`Bx5`, 1.23 mi) | Curb paint | **+1.3%** (`6.84→6.93`) | **0.1 min** | **+1.1** | 1 in 2 → 6 in 10 (`59%→64%`, `>10m`) | 1.80×→1.82× |
| **Pelham Pkwy** (`Bx12`, 1.57 mi) | Curb paint | **−0.1%** (`11.47→11.46`) | **0.0 min** | **−0.1** | 1 in 7 → 1 in 7 (`15%→15%`, `>10m`) | 3.02×→3.02× |
| **East Gun Hill Rd** (`Bx28/38`, 2.08 mi) | Mixed patches | **−0.1%** (`5.73→5.72`) | **0.0 min** | **−0.2** | 1 in 6 → 1 in 5 (`18%→18%`, `>25m`) | 1.51×→1.51× |
| **Hunts Point Ave** (`Bx6`, 0.29 mi) | 0.06 mi patch | **−10.9%** (`3.78→3.37`) | **−0.6 min** | **−4.8** | 1 in 4 → 1 in 3 (`27%→34%`, `>5m`) | 1.00×→0.89× |

\* *Flatbush `36%→4%` is the Apr.–May → Nov. 2026 chart window; YoY (`Nov. 2025→2026`) is `39.7%→4.0%`.*  
\*\* *East 161st St splits **+45.7% eastbound** vs. **−0.3% westbound**.*  
\*\*\* *Fordham Rd launched **Dec. 11, 2026** (8 weekdays: `Dec. 14–23`); AM rush (7–10 a.m.) is already **+8.2%** (`55%→37%` `>15m`).*

---

## Neighborhood by Neighborhood

### The Brooklyn Proof

**Flatbush Avenue (`B41`, Park Slope · Downtown Brooklyn)** — Moving bus lanes off the curb near Barclays Center (Nov. 1, 2026) jumped speeds **+35.0% YoY** (`+43.9%` PM rush, `+44.4%` downtown) and crushed 10+ minute crawls from **35.9% → 4.0%** (**39.7% → 4.0%** YoY), confirming *Vital City*'s `+38%` benchmark.

````carousel
![Flatbush Avenue B41 3D street map showing center-running bus lanes and +35% speed gain](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/b41_flatbush_poster1.png)

**Proof:** Center lanes cut free of deliveries lifted speeds **+35.0%** (`5.23 → 7.07 mph`).
<!-- slide -->
![Flatbush Avenue B41 trip-line chart showing trips over 10 minutes falling from 36% to 4%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/b41_flatbush_poster2.png)

**Proof:** Orange 10+ min crawls collapsed from **1 in 3 buses to 1 in 25**.
````

### Where Cars Gave Up Space (Busways & Center Lanes)

**East 161st Street (`Bx6`, Yankee Stadium · Melrose)** — The Bronx's sharpest natural experiment. In Sept. 2017, **eastbound** got a center lane and bus-only underpass (**+45.7%**, `84%→27%` `>10m`); **westbound** stayed in car traffic (**−0.3%**, `38%→41%`). In 2026 logs, eastbound still flies at **6.83 mph** vs. **4.49 mph** westbound. A two-way underpass rebuild broke ground **March 24, 2026** (through 2028).

````carousel
![East 161st Street Bx6 3D street map showing center bus lane and +21% combined gain](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_161st_st_poster1.png)

**Proof:** Combined **+21.3%** hides **+45.7% eastbound** vs. **−0.3% westbound** on one hill.
<!-- slide -->
![East 161st Street Bx6 trip-line chart showing trips over 10 minutes dropping from 61% to 34%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_161st_st_poster2.png)

**Proof:** Eastbound delays plunged; westbound stays jammed until the 2028 rebuild finishes.
````

**East Tremont Ave Busway (`Bx36`, Tremont · West Farms)** — The Bronx's first busway (Sept. 19, 2026) diverted daytime through-cars along 0.59 miles of crowded shopping street carrying **39,000 daily `Bx36` riders**. Speeds leaped **+18.0%** (`+22.2%` westbound, `+21.9%` midday, `+20.8%` PM rush).

````carousel
![East Tremont Avenue Bx36 3D street map showing the Bronx's first busway and +18% gain](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx36_tremont_busway_poster1.png)

**Proof:** Diverting cut-through cars sped up the `Bx36` **+18.0%** while keeping local deliveries open.
<!-- slide -->
![East Tremont Avenue Bx36 trip-line chart showing trips over 8 minutes falling from 28% to 8%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx36_tremont_busway_poster2.png)

**Proof:** Crawls over 8 minutes dropped from **1 in 4 buses to 1 in 12** (`28% → 8%`).
````

**Edward L. Grant Highway (`Bx11 / Bx35`, Highbridge)** — A curb-protected median busway (Nov. 2020) linking the Washington Bridge to Jerome Ave jumped **+13.8%** (`6.12 → 6.96 mph`). Westbound toward the bridge, trips `>6m` plummeted from **23% to 3%**.

````carousel
![Edward L. Grant Highway Bx11 and Bx35 3D street map showing median busway](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx11_35_el_grant_poster1.png)

**Proof:** A concrete median blocks double-parkers — **+16.8%** faster toward the bridge.
<!-- slide -->
![Edward L. Grant Highway Bx11 and Bx35 trip-line chart showing trips over 6 minutes dropping from 27% to 11%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx11_35_el_grant_poster2.png)

**Proof:** Slow trips over 6 minutes fell from **27% to 11%** (`1 in 4 → 1 in 9`).
````

### One Lane Off the Curb (Offset Lanes)

**University Avenue (`Bx3`, Morris Heights · Fordham)** — Completed in phases by Dec. 2023 past Bronx Community College, 1.93 miles of offset lanes and boarding islands jumped **+12.9%** and returned **18.9 hours a year** to daily commuters.

````carousel
![University Avenue Bx3 3D street map showing offset lanes and boarding islands](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx3_university_ave_poster1.png)

**Proof:** Stepping one lane inward preserved parking and still saved **2.3 minutes a ride**.
<!-- slide -->
![University Avenue Bx3 trip-line chart showing trips over 20 minutes dropping from 42% to 20%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx3_university_ave_poster2.png)

**Proof:** Trips over 20 minutes were cut in half (**42% → 20%**).
````

**Webster Avenue (`Bx41`, Claremont · Tremont)** — Filling a missing 1.28-mile gap beside Metro-North tracks (Sept. 2019) lifted speeds **+10.0%** (`+13.2%` southbound) and shrank worst 1-in-100 jams from **24.0 to 15.4 minutes**.

````carousel
![Webster Avenue Bx41 3D street map showing offset gap-fill bus lanes](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx41_webster_south_poster1.png)

**Proof:** Linking two disconnected stretches delivered steady **+10.0%** all-day gains.
<!-- slide -->
![Webster Avenue Bx41 trip-line chart showing trips over 12 minutes falling from 20% to 11%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx41_webster_south_poster2.png)

**Proof:** Slow 12+ minute trips dropped from **1 in 5 to 1 in 9** (`20% → 11%`).
````

**East 149th Street (`Bx19`, The Hub · Longwood)** — Before Aug. 2020 offset lanes, buses crawled through the South Bronx's busiest crossroads at **3.85 mph** — walking pace. They climbed to **4.23 mph (+9.7%)**, saving **2 minutes a ride** (`+12.9%` AM rush), though turning cars keep speeds low.

````carousel
![East 149th Street Bx19 3D street map showing offset bus lanes through The Hub](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx19_149th_st_poster1.png)

**Proof:** Offset lanes broke the walking-speed floor (**+9.7%**) despite heavy shopping traffic.
<!-- slide -->
![East 149th Street Bx19 trip-line chart showing trips over 22 minutes dropping from 54% to 32%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx19_149th_st_poster2.png)

**Proof:** Crawls over 22 minutes fell from **more than half (54%) to under a third (32%)**.
````

**Fordham Road (`Bx12`, University Heights · Belmont) — *Early Read*** — Carrying **130,000 daily riders** past Fordham University and Arthur Avenue, offset lanes opened **Dec. 11, 2026** — just **8 weekdays** before this snapshot (`Dec. 14–23`). All-day speed is up **+2.8%** (`5.74 → 5.90 mph`), while **morning rush (7–10 a.m.) is already +8.2%** (`55% → 37%` stuck `>15m`). Note: our Dec. 2025 baseline had one brief `2h16m` upstream feed gap on **Dec. 22, 2025**; we will re-measure in spring 2027.

````carousel
![Fordham Road Bx12 3D street map showing brand-new December 2026 offset lanes](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_fordham_offset_poster1.png)

**Proof:** Eight weekdays in, drivers are still adjusting — early **+8.2%** morning gains lead the way.
<!-- slide -->
![Fordham Road Bx12 trip-line chart comparing spring 2026 against first 8 weekdays of December 2026](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_fordham_offset_poster2.png)

**Proof:** Holiday crowds hold all-day `>15m` near **62%**, hiding sharp early morning relief.
````

### Where Red Paint Alone Wasn't Enough

**Washington Bridge EB (`Bx3/11/35/36`)** — No storefronts sit on this Harlem River bridge (**68,000 daily riders**), so Sept. 2024's curb lane helps during evening ramp backups (**+8.3%**, `34%→26%` `>6m`) while leaving all-day speed near flat (**+2.7%**).

````carousel
![Washington Bridge eastbound 3D street map showing curbside bridge lane](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/washington_bridge_poster1.png)

**Proof:** Useful at evening rush (**+8.3%**), modest all day (**+2.7%**).
<!-- slide -->
![Washington Bridge eastbound trip-line chart showing trips over 6 minutes at 12% before and 10% after](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/washington_bridge_poster2.png)

**Proof:** Off-peak crossings already moved swiftly, keeping `>6m` trips flat (**11.5% → 10.2%**).
````

**Story Avenue (`Bx5`, Soundview)** — Dec. 2021 curbside paint shares asphalt with parking and right turns. Typical speeds barely moved (**+1.3%**), though rare 1-in-100 jams trimmed from **19.5 to 15.3 minutes**.

````carousel
![Story Avenue Bx5 3D street map showing curbside painted bus lanes](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx5_story_ave_poster1.png)

**Proof:** Shared curb paint yielded just **+1.3%** on typical trips.
<!-- slide -->
![Story Avenue Bx5 trip-line chart showing trips over 10 minutes at 59% before and 64% after](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx5_story_ave_poster2.png)

**Proof:** Most rides still hover near 10 minutes (**59% → 64%** over the dashed line).
````

**Pelham Parkway (`Bx12`, Morris Park)** — Wide tree-lined service roads east of the Bronx Zoo already ran **11.47 mph** before Dec. 2023 curb paint. Speed change: **−0.1%** (`11.47 → 11.46 mph`).

````carousel
![Pelham Parkway Bx12 3D street map showing curbside lanes on wide parkway](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_pelham_pkwy_poster1.png)

**Proof:** Paint couldn't outrun red lights on an already brisk parkway (**−0.1%**).
<!-- slide -->
![Pelham Parkway Bx12 trip-line chart showing trips over 10 minutes flat at 15%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx12_pelham_pkwy_poster2.png)

**Proof:** Mirror-image curves: **1 in 7** buses over 10 minutes both years.
````

**East Gun Hill Road (`Bx28 / Bx38`, Norwood · Baychester)** — Oct. 2023's 2.08-mile mix of short center, offset, and curb patches breaks at busy junctions near Montefiore Hospital and the Bronx River Parkway: **−0.1%** all-day (PM `+4.6%`, AM `−5.9%`).

````carousel
![East Gun Hill Road Bx28 and Bx38 3D street map showing mixed bus-lane patchwork](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx28_38_gun_hill_poster1.png)

**Proof:** Gaps between protected blocks erased the gains (**−0.1%**).
<!-- slide -->
![East Gun Hill Road Bx28 and Bx38 trip-line chart showing trips over 25 minutes flat at 18%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx28_38_gun_hill_poster2.png)

**Proof:** Unchanged distribution (**18.0% → 18.3%** past 25 minutes).
````

**Hunts Point Avenue (`Bx6`, Hunts Point)** — Near New York's massive food market, a **300-foot (`0.06-mile`) curb strip** painted Nov. 2025 met Bruckner Boulevard tractor-trailer queues. Westbound dropped **−21.7%**, dragging speeds down **−10.9%** (`3.78 → 3.37 mph`) — slower than walking.

````carousel
![Hunts Point Avenue Bx6 3D street map showing tiny 300-foot curbside patch](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_hunts_point_poster1.png)

**Proof:** One block of paint cannot beat highway spillover (**−10.9%**).
<!-- slide -->
![Hunts Point Avenue Bx6 trip-line chart showing trips over 5 minutes rising from 27% to 34%](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/51c7cdfe-c81e-4c75-824e-fe0aa2d77bd2/posters/bx6_hunts_point_poster2.png)

**Proof:** Slow 5+ minute crawls *grew* from **1 in 4 to 1 in 3 buses**.
````

---

## 1.34 Million Camera Tickets, Smart Traffic Lights, and Still No Speedup

Whenever a street redesign faces pushback, someone suggests keeping the car lanes and using tech instead. We checked **47 months** of MTA speeds (2023–Nov. 2026), comparing treated routes against untreated Bronx buses in the exact same calendar month:

- **Bus-mounted cameras (`ACE`):** Across **19 unique Bronx routes**, cameras logged **2,357,624 total violations** (including warnings and exempt vehicles) and issued **1,340,616 tickets** — **1,271,695** double-parking, **590,086** bus-stop blocking, **495,843** bus-lane blocking. Yet on the **9 clean camera-only routes**, median speed moved **−2.1% YoY** (**−0.39 pp** vs. the Bronx). Tickets clear bad parking; they don't create a lane.
- **Smart green lights (`TSP`):** Across **27 unique Bronx street corridors** (`29` route-corridor entries, `34` events), the **9 clean new signal-priority corridors** ran **−2.5% median YoY** (**−0.83 pp** vs. the Bronx), though `Bx41` local (**+4.7%**) and `Bx7` (**+3.5%**) saw real wins. Green lights help only once buses aren't stuck in line. *(A naive 3-month check makes summer `Bx12` beach runs look `+13.4%` faster — matched calendar months erase that mirage.)*

---

## 4 Bronx Streets Still Waiting for Their Turn

MTA's automated counts below track **OMNY/MetroCard paid taps only** (lower than DOT's total corridor riders), highlighting four corridors ready for real space:

1. **Grand Concourse (`Bx1/Bx2`, planned):** **5.83 mph** avg (`10,228` daily paid taps). Northbound `Bx2` past Fordham crawls at **4.06 mph** despite wide service roads.
2. **East 161st St Westbound (`Bx6`, under construction 2026–2028):** **4.49 mph WB vs. 6.83 mph EB** (`9,925` taps). Two-way underpass rebuild broke ground March 24, 2026.
3. **Bailey & Sedgwick Aves (`Bx12`, next west of Fordham):** **4.88 mph** avg (`4,083` taps); eastbound hits **4.30 mph** approaching highway ramps.
4. **Jerome Ave Under the 4 Train El (`Bx10/Bx32`, under study):** Elevated steel columns and double-parking (`6,729` taps) pin southbound `Bx32` to **4.71 mph** (`6.47 mph` avg).

Whether you ride the `Bx12` in Fordham, the #22 in Chicago, or the 38 in London, paint is a polite request — and traffic rarely listens. **Give buses protected space, and riders get hours back.**

---

## Plain-English Glossary

- **Brisk walk (`3.8 mph`):** ~16-minute mile — our pace yardstick.
- **Busway / Center lane / Offset / Curb paint:** Through-cars diverted; protected middle lane; one lane off the curb; red stripe beside sidewalk.
- **ACE / ABLE:** Bus-mounted cameras ticketing illegal parking/blocking (`ABLE` = earlier bus-lane-only version).
- **TSP:** Smart lights holding greens longer for approaching buses.
- **SBS (`+`):** Express-stop buses with off-board fare payment.
- **Paid taps vs. DOT riders:** OMNY/MetroCard taps on one route vs. all corridor boardings.

<details>
<summary><strong>For Data Nerds &amp; Journalists: How We Checked 41.3 Million Pings</strong></summary>

- **Data:** Cornell Tech Bus Observatory (2023–Dec. 23, 2026) + Bus-Data-NYC (2017–2024), **41.3M** Bronx/`B41` pings, 14 weekday windows (`06:00–20:00 America/New_York`), deduplicated on `(trip_id, vehicle_id, ts_utc)`, SBS prefixes normalized (`BX12`/`BX12+`, etc.).
- **Geometry & Speed:** Corridors projected in `EPSG:2263` US Survey Feet with `±1,200 ft` buffers; runs split on `>25 min` gaps, `<=250 ft` orthogonal/backtrack tolerance, complete traversals (`0.08–0.92 L`, max gap `<=240 s`, `>=3` pings), excluding `>35 mph` or `>45 min`. **Harmonic mph** = `(N × L_mi) / (sum(min)/60)`. Marey charts plot `min(1,000, n_pre, n_post)` seeded trips (`seed=42`); percentages use *all* trips (`n = 1,049–3,272`).
- **Tier B:** 47 months (`2023-01..2026-11`) MTA segment speeds (`58t6-89vi` + `kufs-yh3x`), matched-month YoY and **Diff-in-Diff excess pp** vs. untreated Bronx routes (controlling for Jan. 2025 Congestion Pricing `+1.87%` and Feb. 2026 storms `−6.06%`). ACE violations: `kh8p-hcbm` / `ki2b-sg5y`; TSP: `iufa-jszv`.
- **Disclosures:** `bx12_fordham_offset` covers 8 post-launch weekdays (`Dec. 14–23, 2026`), has `19.4%` boundary-entry extrapolation, and its Dec. 2025 baseline has one `2h16m` upstream feed outage (`Dec. 22, 2025, 15:21–17:37 EST`). Non-seasonal/pandemic windows: `Oct. 2019→2021` (`el_grant`, `149th`), `Oct. 2019→Nov. 2024` (`university`), `May 2023→Nov. 2024` (`washington_bridge`, `gun_hill`, `pelham_pkwy`), `Aug. 2017→Oct. 2018` (`161st`). `bx19_149th_st` exact `+9.647%` displays as `+9.7%` in the public dataset.

</details>
