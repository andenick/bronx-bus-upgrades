# HYPERPLAN: Public Accessibility, Visual Pedagogy & Publishing Blueprint

**Project:** *Why Some Bronx Buses Started Flying — And Others Still Move Slower Than Walking*  
**Parent Study:** [HYPERPLAN.md](HYPERPLAN.md) · [FINDINGS_BRONX_UPGRADES.md](FINDINGS_BRONX_UPGRADES.md)  
**Canonical Public Data:** [`outputs/public/public_story_data.json`](outputs/public/public_story_data.json) (`41.3M` GPS pings · `13` corridors · `47` months MTA speeds · `1,340,616` ACE tickets)

---

## 1. Mission & Core Editorial Problem

Our research pipeline produced rigorous, replicable answers across **12 Bronx bus priority corridors**, **1 Brooklyn benchmark (`B41`, Flatbush Ave)**, **19 Bronx ACE/ABLE camera routes**, **27 unique Bronx TSP corridors**, and **4 upcoming 2026–2028 street redesigns**. Yet raw transport analytics fails most readers for two distinct reasons:

1. **Everyday Bronx riders feel the problem in minutes and missed transfers, not harmonic averages.** Saying a corridor gained `+13.8% harmonic mph` or `−0.39 pp excess YoY` sounds like a consultant's slide deck. Saying *"1 in 4 buses got stuck past 6 minutes — now it's 1 in 9"* or *"you get nearly 19 hours of your year back"* lands instantly at the bus stop.
2. **Outsiders who have never visited New York lack the mental map.** Someone reading from Chicago, London, or Toronto does not know why the Bronx relies on crosstown buses (north–south subways funnel riders toward Manhattan, leaving east–west trips across hills, highways, and river bridges to buses), what "The Hub" or "under the El" means, or how an *offset lane* differs from *curb paint* or a *busway*.

This blueprint turns the technical study into a layered public-interest package that rivals *Vital City* and *The New York Times* Upshot in clarity, warmth, and visual rigor — **without sacrificing a single decimal of analytical honesty.**

---

## 2. Audience Personas & What Each Needs

| Persona | Context & Device | First Question | What Wins Their Trust | Target Layer |
|---|---|---|---|---|
| **1. Everyday Bronx Rider** | Checking on a phone (`360–430 px`) on the `Bx12`, `Bx6`, or `Bx36` during a commute | *"Did my bus actually get faster, or is it just red paint?"* | Neighborhood names, route badges (`Bx12`), "stuck" odds (`1 in 3 → 1 in 25`), minutes saved, calm honesty when a street hasn't improved yet | Scoreboard + Corridor cards + Carousel posters |
| **2. Curious Outsider** | Desktop or phone reader outside NYC (journalist, commuter, urban-planning fan) | *"Why should I care about Bronx buses, and how do these charts work?"* | One-glance borough map, visual diagram of 4 street designs, 10-second chart guide, familiar city anchors (Yankee Stadium, Barclays Center, Bronx Zoo) | Feature story + 3 explainer graphics |
| **3. Advocate / Local Official** | Community board member, DOT planner, council staffer, PTA leader | *"Which street design should we ask for on the Grand Concourse or Jerome Ave?"* | Clear treatment-class gradient (`+35%` BK center / `+18%` BX busways & center / `+9.8%` BX offset / `−0.1%` curb paint), 2026 baseline tables for 4 waiting corridors | Gradient chart + Upcoming corridors + Story |
| **4. Data Nerd / Reporter** | Fact-checker, transit researcher, open-data civic hacker | *"Can I verify `1,340,616` tickets, the `Dec. 22, 2025` outage, and the Brooklyn replication?"* | Exact sample sizes, matched YoY vs. Marey window disclosures, OMNY paid-tap vs. DOT boarding footnotes, reproducible Python scripts & CSV/JSON exports | `<details>` technical appendix + `FINDINGS` + `outputs/tables/` |

---

## 3. Jargon → Plain English Translation Table

Every term in the right column replaces or immediately defines the left column across public copy, UI tooltips, poster captions, and the glossary. Technical terms remain intact inside the collapsible methodology appendix for precision.

| Technical Term | Plain-English Replacement (Main Narrative) | Rider-Friendly Gloss / Example |
|---|---|---|
| **`harmonic mph`** | **Average trip speed (mph)** | *"Distance divided by total travel time across every trip — weighted so slow crawls aren't hidden by one lucky fast bus."* |
| **`Diff-in-Diff excess pp`** | **Gap vs. untreated Bronx buses** | *"Did this route beat the rest of the Bronx during the same month? Positive means it pulled ahead; near zero means it moved with borough-wide traffic."* |
| **`Marey trajectory`** | **Trip-line chart ("steep is fast, flat is stuck")** | *"Every thin line traces one real bus from start to finish. Steep lines zip through; flat sideways wobbles sit in gridlock."* |
| **`offset lane`** | **One lane off the curb** | *"Parked cars and delivery trucks stay next to the sidewalk; the red bus lane moves one lane inward so double-parkers can't block it."* |
| **`busway`** | **Through-car-free bus street** | *"Local deliveries and access are still allowed during daytime hours, but drivers cutting through the neighborhood are routed around."* |
| **`ACE` (and legacy `ABLE`)** | **Bus-mounted enforcement cameras** | *"Cameras on the front of buses photograph vehicles double-parked, blocking bus stops, or sitting in bus lanes. (`ABLE` was the older bus-lane-only predecessor.)"* |
| **`TSP`** | **Smart green lights for buses** | *"Traffic signals that hold a green light a few seconds longer — or turn green sooner — when an approaching bus checks in."* |
| **`SBS` (e.g., `Bx12+`)** | **Express-stop local bus (Select Bus Service)** | *"Fewer stops, pay-before-boarding machines, and longer articulated buses — shown with a `+` sign in MTA data."* |
| **`p90` / `p99`** | **A bad day (1 in 10 rides) / Nightmare jam (1 in 100 rides)** | *"The slowest 1-in-10 or 1-in-100 buses — the trips that make you miss a train or show up late to work."* |
| **`curbside painted lane`** | **Red curb paint** | *"A bus lane painted right next to the sidewalk, where parked cars, delivery vans, and right turns constantly squeeze into it."* |
| **`center-running / median`** | **Middle-of-the-street protected lane** | *"Buses run down the center behind concrete curbs or islands, physically separated from curb parking and double-parkers."* |
| **`corridor vs. route-wide`** | **Upgraded blocks vs. whole bus line** | *"A half-mile busway can fly 18% faster while barely moving the whole 8-mile route average — so we measure both."* |
| **`gxb3-akrn` paid taps vs. DOT corridor boardings** | **Paid fare taps vs. total daily riders** | *"MTA's automated dataset counts only OMNY/MetroCard paid taps on one route; DOT counts all riders across every local and express bus on the street."* |
| **`boundary extrapolation`** | **Short-run estimate at start edge** | *"When a route begins close to the starting line, GPS pings just after the edge estimate the exact entry time."* |

---

## 4. Visual Architecture & Asset Roles

Why pair **static explainer PNGs**, **26 dual-poster renders**, an **interactive WebP-embedded artifact**, and a **static Vanilla website**? Each format solves a different reader bottleneck:

```mermaid
flowchart TD
    A["41.3M GPS pings + 47 mos MTA speeds + ACE/TSP logs"] --> B["public_story_data.json<br/>(single source of truth)"]
    B --> C["3 New Explainer Graphics<br/>(Orient outsiders in 30 sec)"]
    B --> D["26 Dual-Poster Renders<br/>(3D Street + Trip-Line Proof)"]
    B --> E["Static Vanilla Site: site/<br/>(Zero-framework, cellular-fast)"]
    B --> F["Single-File Interactive Artifact<br/>(WebP base64, zero external calls)"]
    C --> G["Public Feature Story<br/>bronx_buses_for_new_yorkers_draft.md"]
    D --> G
```

### 4.1 The 3 New Explainer Graphics (Bridging Outsiders In)
Located in `posters/` alongside the 26 corridor posters:
1. **`explainer_bronx_map.png`** — *Where in New York Is This?* Shows the Bronx inside NYC geography, sketches the north–south subway spine vs. east–west bus lifelines, and color-codes all **12 Bronx corridors** (plus `B41` Brooklyn inset) by street design tier and **4 upcoming redesigns**. Fixes the #1 outsider confusion before a single number appears.
2. **`explainer_4_street_designs.png`** — *The 4 Ways to Build a Bus Lane.* Side-by-side street cross-sections comparing **(1) Red Curb Paint**, **(2) One Lane Off the Curb (Offset)**, **(3) Center/Median Protected Lane**, and **(4) Busway (Through-Cars Diverted)** — showing exactly where delivery trucks, double-parkers, and turning cars end up, paired with each tier's real median speedup (`−0.1%`, `+9.8%`, `+18.0%` / `+35.0%` BK).
3. **`explainer_how_to_read.png`** — *How to Read Every Chart in 10 Seconds.* Annotated mini-guide to both visual grammars: a zoomed callout on **Poster 1** (3D extruded buildings, red lane position, headline speed gain) and **Poster 2** (time along the bottom, distance up the side, chartreuse = on time, coral-orange = stuck past the dashed line, steep = fast, flat = stuck).

### 4.2 Why 26 Corridor Posters (Dual-Poster System)
Every corridor gets **two complementary visual proofs**:
- **Poster 1 (`<slug>_poster1.png`) — "Where & What Changed":** 30° isometric axonometric view built from real NYC `5zhs-2jue` building footprints with landmark callouts (Yankee Stadium, Barclays Center, Bronx Zoo edge) and one headline serif speedup figure (`+35%`, `+21%`, `+18%`, `−11%`). Answers *"Where is this, and how big was the result?"*
- **Poster 2 (`<slug>_poster2.png`) — "What It Feels Like to Ride":** Stacked `BEFORE` / `AFTER` Marey trip-line plots (`1,000` real sampled trips per panel, with headline percentage computed across **all** complete trips). Answers *"Did the slow, miserable rides actually disappear?"*

### 4.3 Why Both a Single-File Interactive Artifact AND Static `site/`
- **Interactive WebP-embedded artifact** (base64-encoded WebP posters from `outputs/public/posters_webp_b64.json`): Runs completely self-contained in sandboxed chat/artifact viewers with **zero external CDN fetches**, instant corridor switching, sortable commuter scoreboard, and side-by-side poster zoom.
- **Static Vanilla HTML/CSS/JS site (`site/`)**: Zero framework, zero bundler, zero tracking cookies, self-hosted fonts (`site/fonts/`), local poster images (`site/posters/`), and one lightweight `site/data.js` bundle. Loads reliably over weak Bronx subway/bus cellular connections and deploys cleanly to any static host.

---

## 5. Progressive-Disclosure Funnel

Readers should be able to **stop at any depth and still walk away with the true finding**:

| Time Spent | Layer | Reader Takeaway |
|---|---|---|
| **5 seconds** | Hero headline + 4-tier verdict bar | Buses fly when cars lose through-space (`+35%` Flatbush BK, `+18%` BX busways/center); paint alone, cameras alone, and lights alone stall near `0%`. |
| **30 seconds** | 3 Explainer graphics (Map → 4 Street Designs → 10-Sec Chart Guide) | Understands Bronx geography, why delivery vans defeat curb paint, and how to read trip-line charts. |
| **2 minutes** | Human-unit Commuter Scoreboard | Sees exact `minutes saved per ride`, `hours back per year`, `odds of getting stuck`, and `pace vs. brisk walking (3.8 mph)` for all 13 corridors. |
| **10 minutes** | Neighborhood stories + 26-poster carousel galleries + ACE/TSP verdict + 4 waiting streets | Experiences *why* E 161st EB soared (`+45.7%`) while WB stalled (`−0.3%`), why Fordham's Week 1–2 read is early (`+8.2%` AM rush), and why `1.34M` tickets didn't fix congestion. |
| **30 minutes** | Collapsible `<details>` appendix + CSV/JSON exports + Python scripts | Audits window dates, pandemic caveats, `Dec. 22, 2025` outage, `19.4%` Fordham boundary extrapolation, `gxb3-akrn` fare-tap caveats, and reproduces every number. |

---

## 6. Accessibility Checklist (WCAG 2.1 AA + Mobile-First)

- **Colorblind-safe chart encoding:** Poster 2 pairs chartreuse (`#d4e346`) and coral-orange (`#ee6c45`) — never pure traffic-light red vs. green. Position relative to the black dashed threshold line (`> T min`), panel headers (`BEFORE`/`AFTER`), and giant numeric callouts ensure meaning never relies on hue alone. UI badges pair color pills with explicit text labels (`Big Win`, `Solid Win`, `Early Week 1–2 Read`, `Mostly Flat`, `Got Slower`).
- **Typography & floor sizes:** Minimum `12px` (`0.75rem`) for micro-labels, captions, and table notes; `15–17px` body copy with `1.6` line height; tabular numerals (`font-variant-numeric: tabular-nums`) in every scoreboard table so `mph`, `%`, and minute columns align cleanly.
- **Mobile `360px` baseline:** Tested against narrow Android screens common on NYC commutes:
  - Horizontal scroll wrappers (`overflow-x: auto`) or stacked card layouts for wide scoreboard tables (never clipped text).
  - Single-column carousel / poster stacking with tap-to-zoom full-resolution inspection.
  - Touch targets `>= 44×44px` on filter pills, tabs, and carousel controls.
- **Contrast:** Body copy `#18181b` on `#fbfaf7` warm paper (`>15:1`); muted captions `>= 4.5:1`; never light gray text over chartreuse/coral highlights.
- **Semantic HTML & Assistive Tech:** Single `<h1>`, logical heading hierarchy (`h2`→`h3`), `<figure>` + `<figcaption>` wrappers, descriptive `alt` text stating the finding (not *"chart of Bx36"* — instead *"East Tremont Bx36 trip-line chart showing trips over 8 minutes falling from 28% to 8%"*), full keyboard tab/arrow navigation, and `prefers-reduced-motion: reduce` respecting scroll/transition settings.
- **Reading level & calm tone:** Main narrative targets **Grade 8–9 Flesch–Kincaid** readability — short active sentences, concrete nouns, everyday analogies (*"about the pace of a fast walk"*), and calm, non-sensational disclosures for early reads and upstream data gaps.
- **No false certainty:** Every early-read (`bx12_fordham_offset`), non-seasonal (`May 2023 → Nov 2024`, `Aug 2017 → Oct 2018`), pandemic-era (`2019 → 2021`), or tiny-segment (`bx6_hunts_point`, `0.06 mi`) corridor carries an explicit, plain-English caveat label right beside its headline stat.

---

## 7. Publishing & Distribution Options

Because `site/` is pure static HTML/CSS/JS with zero server runtime, publishing is fast, free, and resilient:

| Option | Best For | Setup Steps | Pros / Trade-offs |
|---|---|---|---|
| **GitHub Pages** | Open-data / academic / civic repos needing transparent version history | Push repo → *Settings → Pages → Deploy from branch (`main`, `/site` or GH Actions artifact)* | Zero cost, automatic HTTPS, ties directly to reproducible Python scripts & CSVs. Build-free if served directly from `site/`. Note: keep repo public for free Pages on personal accounts. |
| **Cloudflare Pages** | High-traffic viral journalism launch (*Vital City* / Reddit / local press spikes) | Connect repo (or `npx wrangler pages deploy site --project-name=bronx-bus-upgrades`) with blank build command and output directory `site` | Global edge CDN, unlimited static bandwidth, automatic preview URLs for PRs, easy custom headers (`Cache-Control: public, max-age=604800` for `posters/` and `fonts/`). |
| **Self-Contained Artifact HTML** | Email newsletters, embedded previews, offline civic board handouts | Share the single-file interactive HTML with embedded WebP posters | Zero broken links even offline; larger single file (`~3–6 MB` depending on WebP compression) so less ideal for SEO/social cards than `site/`. |

### Pre-Launch Publishing Checklist
- Add Open Graph (`og:title`, `og:description`, `og:image` pointing to a `1200×630` card derived from `explainer_4_street_designs.png` or `b41_flatbush_poster1.png`) and canonical URL meta tags.
- Compress public `site/posters/` as WebP (`q=78–82`) with PNG fallback only if needed; keep full-res SVG/PNG posters downloadable from `outputs/corridors/<slug>/`.
- Include a crisp **"Last updated: Dec. 25, 2026 — Next scheduled refresh: Spring 2027 (Fordham Rd mature read)"** badge in the header/footer so journalists know the snapshot date.
- Zero third-party ad/tracker scripts; optional privacy-friendly pageview counter only if requested.
- Print-friendly `@media print` stylesheet so community board advocates can print a 2-page corridor handout directly from the browser.

---

## 8. Companion Deliverables

- **Public Feature Story (ready for editorial review):** [`outputs/public/bronx_buses_for_new_yorkers_draft.md`](outputs/public/bronx_buses_for_new_yorkers_draft.md)
- **Unified Public Dataset:** [`outputs/public/public_story_data.json`](outputs/public/public_story_data.json)
- **Static Public Website:** `site/` (`data.js`, `fonts/`, `posters/`)
- **Technical Research Plan & Results:** [HYPERPLAN.md](HYPERPLAN.md) · [FINDINGS_BRONX_UPGRADES.md](FINDINGS_BRONX_UPGRADES.md)
