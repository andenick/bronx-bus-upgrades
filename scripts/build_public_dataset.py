#!/usr/bin/env python3
"""Build unified plain-English public dataset & embedded WebP poster bundle.

Outputs:
  - data/reference/nyc_boroughs_simplified.json
  - outputs/public/public_story_data.json
  - outputs/public/posters_webp_b64.json
"""

from __future__ import annotations

import base64
import io
import json
import math
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
from PIL import Image
from shapely.geometry import shape

ROOT = Path("/home/antigravity/bronx-bus-upgrades")
OUT_PUBLIC = ROOT / "outputs" / "public"
REF_DIR = ROOT / "data" / "reference"
OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
REF_DIR.mkdir(parents=True, exist_ok=True)

WALKING_MPH = 3.8
TRIPS_PER_YEAR_COMMUTER = 500  # 250 weekdays x round trip

# Curated, accurate, jargon-free editorial metadata for each of the 13 corridors.
CORRIDOR_EDITORIAL: dict[str, dict[str, Any]] = {
    "b41_flatbush": {
        "short_title": "Flatbush Ave (Brooklyn Benchmark)",
        "neighborhoods": "Park Slope · Prospect Heights · Downtown Brooklyn",
        "design_group": "dedicated",
        "design_plain": "Center-Running Bus Lanes",
        "design_short": "Center lane",
        "design_badge_tone": "good",
        "verdict_tag": "Proof of Concept",
        "verdict_headline": "Cars gave up the middle lanes—and buses jumped 35% faster.",
        "what_changed": "NYC moved Flatbush Avenue's bus lanes into the center of the street, away from parked cars, deliveries, and cab drop-offs along the curb.",
        "why_it_worked": "Delivery trucks and drop-offs happen at the curb. Putting buses in the middle—where drivers can't double-park—kept the lane clear during afternoon rush (+44%) and downtown-bound trips (+44%).",
        "outsider_context": "Vital City's Dec. 23, 2026 article made this 0.85-mile stretch near Brooklyn's Barclays Center famous (+38% faster, 25%→2% stuck over 10 min). Our independent GPS check matches it closely (+35%, 36%→4% in the chart window).",
        "peak_note": "Evening rush (4–8 p.m.) sped up 43.9%; downtown-bound buses sped up 44.4%.",
        "fwd_dir_word": "Downtown-bound (Grand Army Plaza → State St)",
        "rev_dir_word": "Midwood-bound (State St → Grand Army Plaza)",
        "rider_stat_label": "69,000+ daily corridor riders",
        "is_benchmark": True,
        "early_read": False,
        "caveat": "Benchmark corridor in Brooklyn used to verify our GPS clock against Vital City's published study.",
    },
    "bx6_161st_st": {
        "short_title": "East 161st Street",
        "neighborhoods": "Yankee Stadium · Concourse · Melrose",
        "design_group": "dedicated",
        "design_plain": "One-Way Center Lane (Natural Experiment)",
        "design_short": "Center lane (EB only)",
        "design_badge_tone": "good",
        "verdict_tag": "Biggest Bronx Lesson",
        "verdict_headline": "Eastbound got a center lane (+46%). Westbound didn't (−0.3%).",
        "what_changed": "Between Yankee Stadium and Melrose, NYC built an exclusive center-running/underpass bus lane heading east—but left westbound buses stuck in mixed car traffic.",
        "why_it_worked": "Two sides of the exact same street tell the whole story: eastbound trips taking over 10 minutes fell from 84% to 27%, while westbound stayed flat. Even in 2026, westbound buses crawl at 4.5 mph—barely faster than walking.",
        "outsider_context": "East 161st Street connects Yankee Stadium, Bronx courts, and four subway lines. Because westbound was never separated, NYC broke ground on March 24, 2026 to build a two-way bus-only underpass (finishing around 2028).",
        "peak_note": "Eastbound sped up +45.7%; westbound slipped −0.3%—all on the same half-mile hill.",
        "fwd_dir_word": "Eastbound (River Ave → Melrose / Third Ave)",
        "rev_dir_word": "Westbound (Melrose / Third Ave → River Ave)",
        "rider_stat_label": "25,000+ daily Bx6-SBS riders",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Combined +21.3% hides a dramatic split: +45.7% eastbound with physical separation vs. −0.3% westbound in general traffic.",
    },
    "bx36_tremont_busway": {
        "short_title": "East Tremont Ave Busway",
        "neighborhoods": "Tremont · East Tremont · West Farms",
        "design_group": "dedicated",
        "design_plain": "Busway (Through-Cars Diverted)",
        "design_short": "Busway",
        "design_badge_tone": "good",
        "verdict_tag": "Big Win",
        "verdict_headline": "The Bronx's first busway cut long crawls from 1 in 4 trips to 1 in 12.",
        "what_changed": "On Sept. 19, 2026, NYC restricted through-cars along 0.59 miles of East Tremont Ave (6 a.m.–8 p.m.), leaving local access, deliveries, and buses.",
        "why_it_worked": "Without cut-through car traffic jamming every intersection, buses glide straight past the lights. Westbound trips jumped 22.2%, midday jumped 21.9%, and evening rush sped up 20.8%.",
        "outsider_context": "Think of East Tremont as a busy shopping main street lined with storefronts and subways (2, 5, B, D nearby). Like Manhattan's 14th Street busway, diverting through-cars delivered instant, all-day reliability.",
        "peak_note": "Westbound sped up +22.2%; midday +21.9%; evening rush +20.8%.",
        "fwd_dir_word": "Eastbound (Third Ave → Southern Blvd)",
        "rev_dir_word": "Westbound (Southern Blvd → Third Ave)",
        "rider_stat_label": "39,000 daily Bx36 riders",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Compares fall 2025 vs. fall 2026 weekdays (6 a.m.–8 p.m.), after the Sept. 19, 2026 launch.",
    },
    "bx11_35_el_grant": {
        "short_title": "Edward L. Grant Highway",
        "neighborhoods": "Highbridge · West Concourse",
        "design_group": "dedicated",
        "design_plain": "Center-Median Busway",
        "design_short": "Median busway",
        "design_badge_tone": "good",
        "verdict_tag": "Strong Win",
        "verdict_headline": "A concrete median lane slashed 6+ minute crawls from 27% to 11%.",
        "what_changed": "In November 2020, NYC tucked a protected busway along the left-hand median of Edward L. Grant Highway connecting the Washington Bridge to Jerome Ave.",
        "why_it_worked": "A curb-protected median keeps double-parked cars completely out of the bus's path. Heading from Jerome Ave toward the bridge, trips over 6 minutes fell from 23% to just 3%.",
        "outsider_context": "This half-mile hill is a crucial feeder connecting West Bronx apartment neighborhoods to Manhattan via the Washington Bridge (A/C/1 trains across the Harlem River).",
        "peak_note": "Toward University Ave sped up +16.8% (23% → 3% over 6 min); midday +16.7%.",
        "fwd_dir_word": "Westbound (Jerome Ave / W 167 St → University Ave)",
        "rev_dir_word": "Eastbound (University Ave → Jerome Ave / W 167 St)",
        "rider_stat_label": "Bx11 & Bx35 Highbridge link",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Measured comparing October 2019 (pre-pandemic baseline) vs. October 2021 post-launch.",
    },
    "bx3_university_ave": {
        "short_title": "University Avenue",
        "neighborhoods": "Morris Heights · University Heights · Fordham",
        "design_group": "offset",
        "design_plain": "Offset Bus Lanes + Boarding Islands",
        "design_short": "Offset lane",
        "design_badge_tone": "mid",
        "verdict_tag": "Solid Win",
        "verdict_headline": "Stepping one lane off the curb cut 20-minute crawls in half.",
        "what_changed": "Between 2020 and December 2023, NYC added 'offset' bus lanes along 1.9 miles of University Ave—one lane out from parked cars—plus concrete boarding islands.",
        "why_it_worked": "Curb parking stays intact, so delivery vans stop at the curb instead of blocking the red bus lane. Trips taking over 20 minutes fell from 42% down to 20%, saving over 2.2 minutes per ride.",
        "outsider_context": "University Avenue runs north-south along a steep West Bronx ridge past Bronx Community College and bridges linking to Upper Manhattan.",
        "peak_note": "Evening rush sped up +15.8%; morning rush +15.3%.",
        "fwd_dir_word": "Northbound (Washington Bridge → W Kingsbridge Rd)",
        "rev_dir_word": "Southbound (W Kingsbridge Rd → Washington Bridge)",
        "rider_stat_label": "West Bronx north-south spine",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Built in phases (2020–Dec. 2023); compared October 2019 vs. November 2024.",
    },
    "bx41_webster_south": {
        "short_title": "Webster Avenue",
        "neighborhoods": "Claremont · Tremont · Melrose",
        "design_group": "offset",
        "design_plain": "Offset Bus Lanes (Gap Fill)",
        "design_short": "Offset lane",
        "design_badge_tone": "mid",
        "verdict_tag": "Solid Win",
        "verdict_headline": "Closing a missing 1.3-mile gap gave riders 10% faster trips all day.",
        "what_changed": "In September 2019, NYC filled a long gap in the Webster Avenue bus corridor with offset red lanes between E 167th Street and East Tremont Avenue.",
        "why_it_worked": "By keeping buses one lane clear of curb parking and linking two existing bus-lane stretches into a continuous spine, trips over 12 minutes fell from 20% to 11%.",
        "outsider_context": "Webster Avenue runs parallel to the Metro-North commuter rail line and carries both local Bx41 and express-stop Bx41-SBS buses through the central Bronx.",
        "peak_note": "Southbound sped up +13.2%; evening rush +12.7%.",
        "fwd_dir_word": "Northbound (E 167th St → E Tremont Ave)",
        "rev_dir_word": "Southbound (E Tremont Ave → E 167th St)",
        "rider_stat_label": "Bx41 & Bx41-SBS spine",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Compared October 2018 vs. October 2019 (pre-pandemic).",
    },
    "bx19_149th_st": {
        "short_title": "East 149th Street",
        "neighborhoods": "Mott Haven · The Hub · Longwood",
        "design_group": "offset",
        "design_plain": "Offset Bus Lanes",
        "design_short": "Offset lane",
        "design_badge_tone": "mid",
        "verdict_tag": "Solid Relief",
        "verdict_headline": "Still slow, yet 22+ minute crawls dropped from 54% to 32%.",
        "what_changed": "In August 2020, NYC painted offset red bus lanes across 1.46 miles of congested East 149th Street through The Hub shopping district.",
        "why_it_worked": "Before the lanes, the Bx19 literally crawled at walking speed (3.86 mph) and took ~23 minutes to go 1.46 miles. Moving buses off the curb saved 2 full minutes every trip and cut morning delays 12.9%—though cross-street turning cars keep speeds low.",
        "outsider_context": "'The Hub' at 149th St & Third Ave is the busiest shopping and transfer crossroads in the South Bronx, linking the 2, 4, 5, and 6 subway lines with Lincoln Hospital.",
        "peak_note": "Morning rush sped up +12.9%; westbound +10.8%.",
        "fwd_dir_word": "Eastbound (Exterior St / River Ave → Southern Blvd)",
        "rev_dir_word": "Westbound (Southern Blvd → Exterior St / River Ave)",
        "rider_stat_label": "Bx19 South Bronx crosstown",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Compared August 2017–Oct 2019? Actually Oct 2019 vs. Oct 2021; note heavy pedestrian/intersection friction caps speeds near 4.2 mph.",
    },
    "bx12_fordham_offset": {
        "short_title": "Fordham Road",
        "neighborhoods": "University Heights · Fordham · Belmont",
        "design_group": "offset",
        "design_plain": "Offset Bus Lanes (Brand New)",
        "design_short": "Offset lane (early)",
        "design_badge_tone": "early",
        "verdict_tag": "Early Week 1–2 Read",
        "verdict_headline": "Up +8.2% in morning rush already—only 8 weekdays since launch.",
        "what_changed": "On Dec. 11, 2026, NYC finished offset bus lanes along 1.6 miles of Fordham Road—the busiest bus street in the Bronx (130,000 daily riders, carrying the Bx12 & Bx12-SBS).",
        "why_it_worked": "Drivers and delivery trucks are still adjusting in Week 1–2 before full enforcement settles in. Early mornings are already moving noticeably faster (+8.2%, cutting 15+ min crawls from 55% to 37%), while afternoon shopping crowds keep all-day gains modest (+2.8%) for now.",
        "outsider_context": "Fordham Road is the Bronx's downtown main street—home to Fordham University, the Bronx Zoo edge, Arthur Avenue ('Little Italy'), and the busiest subway-to-bus transfer hub in the borough.",
        "peak_note": "Morning rush (6–10 a.m.) already +8.2% (55% → 37% stuck >15 min); all-day +2.8%.",
        "fwd_dir_word": "Eastbound (Sedgwick Ave → Southern Blvd)",
        "rev_dir_word": "Westbound (Southern Blvd → Sedgwick Ave)",
        "rider_stat_label": "130,000 daily corridor riders",
        "is_benchmark": False,
        "early_read": True,
        "caveat": "Very early snapshot: only 8 non-holiday weekdays after Dec. 11, 2026 (Dec. 14–23, 2026). Baseline Dec. 2025 also had one 2h16m upstream feed outage on Dec. 22, 2025.",
    },
    "washington_bridge": {
        "short_title": "Washington Bridge (EB)",
        "neighborhoods": "Washington Heights (MN) → Highbridge (BX)",
        "design_group": "curb",
        "design_plain": "Curbside Painted Lane (One-Way)",
        "design_short": "Curb lane",
        "design_badge_tone": "flat",
        "verdict_tag": "Modest Rush Relief",
        "verdict_headline": "Barely moved all day (+2.7%), but helped evening rush (+8.3%).",
        "what_changed": "NYC installed a curbside eastbound bus lane across the Washington Bridge span into the Bronx (finalized Sept. 2024) for 5 major routes.",
        "why_it_worked": "Bridges don't have storefronts or double-parked delivery vans, so the curb lane helps when highway ramps back up during evening rush (34%→26% stuck >6 min). Off-peak traffic already moves fast, keeping all-day gains small.",
        "outsider_context": "This historic arch bridge spans the Harlem River linking Upper Manhattan with the West Bronx for 68,000 daily bus riders.",
        "peak_note": "Evening rush (4–8 p.m.) sped up +8.3%; midday dipped −3.5%.",
        "fwd_dir_word": "Eastbound into Bronx (Amsterdam Ave → University Ave)",
        "rev_dir_word": "Eastbound-only lane evaluated",
        "rider_stat_label": "68,000 daily corridor riders",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "One-way eastbound (Bronx-bound) evaluation comparing May 2023 vs. Nov. 2024.",
    },
    "bx5_story_ave": {
        "short_title": "Story Avenue",
        "neighborhoods": "Soundview · Clason Point",
        "design_group": "curb",
        "design_plain": "Curbside Painted Lanes",
        "design_short": "Curb paint",
        "design_badge_tone": "flat",
        "verdict_tag": "Mostly Flat",
        "verdict_headline": "Painted curb lanes trimmed rare meltdowns—but didn't speed up typical rides.",
        "what_changed": "In December 2021, NYC painted curbside red bus lanes along 1.23 miles of Story Avenue in Soundview.",
        "why_it_worked": "Curbside paint alone shares asphalt with parking, drop-offs, and right-turning cars. Median trip times barely budged (+1.3%), even though the very worst 1-in-100 traffic jams dropped from 19.5 to 15.3 minutes.",
        "outsider_context": "Story Avenue is a residential East Bronx arterial linking Soundview apartments and shopping plazas toward the 6 subway line.",
        "peak_note": "Morning rush +5.7%; evening rush −1.7%; worst 1% trips trimmed 19.5 → 15.3 min.",
        "fwd_dir_word": "Eastbound (Bronx River Ave → White Plains Rd)",
        "rev_dir_word": "Westbound (White Plains Rd → Bronx River Ave)",
        "rider_stat_label": "Bx5 Soundview corridor",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Compared October 2021 vs. October 2022. Share over 10 min shifted slightly up (59%→64%) because median sits right near 10 minutes.",
    },
    "bx12_pelham_pkwy": {
        "short_title": "Pelham Parkway",
        "neighborhoods": "Pelham Parkway · Morris Park · Pelham Gardens",
        "design_group": "curb",
        "design_plain": "Curbside Painted Lanes",
        "design_short": "Curb paint",
        "design_badge_tone": "flat",
        "verdict_tag": "No Change",
        "verdict_headline": "Already the fastest stretch here (11.5 mph)—curb paint moved it −0.1%.",
        "what_changed": "In December 2023, NYC added curbside bus lanes along 1.57 miles of Pelham Parkway between White Plains Rd and Stillwell Ave.",
        "why_it_worked": "Wide greenway service roads already let buses cruise near 11.5 mph before paint went down—almost twice as fast as Fordham Road. Curb paint didn't beat the traffic lights.",
        "outsider_context": "Pelham Parkway is a broad tree-lined East Bronx boulevard east of the Bronx Zoo and New York Botanical Garden, carrying the Bx12 toward Co-op City and Orchard Beach.",
        "peak_note": "Eastbound +4.5%, westbound −5.1%—netting out to −0.1%.",
        "fwd_dir_word": "Eastbound (White Plains Rd → Stillwell Ave)",
        "rev_dir_word": "Westbound (Stillwell Ave → White Plains Rd)",
        "rider_stat_label": "Bx12/Bx12-SBS East Bronx link",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Compared May 2023 vs. November 2024.",
    },
    "bx28_38_gun_hill": {
        "short_title": "East Gun Hill Road",
        "neighborhoods": "Norwood · Williamsbridge · Baychester",
        "design_group": "curb",
        "design_plain": "Mixed (Center / Offset / Curb Patches)",
        "design_short": "Mixed patches",
        "design_badge_tone": "flat",
        "verdict_tag": "No Change",
        "verdict_headline": "A patchwork design across busy junctions netted −0.1% all day.",
        "what_changed": "In October 2023, NYC upgraded 2.08 miles of East Gun Hill Road with a patchwork of short center, offset, and curbside lanes.",
        "why_it_worked": "Every time a bus exits a protected patch and hits a crowded junction like White Plains Road or the Bronx River Parkway interchange, it loses the seconds it just gained. Evening rush improved +4.6%, but morning rush fell −5.9%.",
        "outsider_context": "East Gun Hill Road is a major North Bronx crosstown street passing Montefiore Medical Center, connecting the 4, D, 2, and 5 subway lines.",
        "peak_note": "Evening rush +4.6%, morning rush −5.9%, all-day −0.1%.",
        "fwd_dir_word": "Eastbound (Bainbridge Ave → Eastchester Rd)",
        "rev_dir_word": "Westbound (Eastchester Rd → Bainbridge Ave)",
        "rider_stat_label": "Bx28 & Bx38 North Bronx link",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Mixed street layout—not pure curbside paint—compared May 2023 vs. November 2024.",
    },
    "bx6_hunts_point": {
        "short_title": "Hunts Point Avenue",
        "neighborhoods": "Longwood · Hunts Point",
        "design_group": "curb",
        "design_plain": "Tiny Curbside Patch (0.06 mi)",
        "design_short": "0.06 mi patch",
        "design_badge_tone": "bad",
        "verdict_tag": "Got Slower",
        "verdict_headline": "A 300-foot curb strip couldn't beat Bruckner Blvd traffic (−10.9%).",
        "what_changed": "In November 2025, NYC painted a short ~300-foot curbside lane (0.06 mi) along Hunts Point Ave approaching the busy Bruckner Boulevard interchange.",
        "why_it_worked": "A single block of paint can't clear highway-ramp spillover. Eastbound nudged up +2.7%, while westbound plunged −21.7% in Bruckner Blvd queuing—leaving buses crawling slower than a brisk walk (3.37 mph).",
        "outsider_context": "Hunts Point is home to NYC's massive food distribution market, putting heavy tractor-trailer traffic right next to local subway riders transferring at the 6 train.",
        "peak_note": "Eastbound +2.7%; westbound fell −21.7% (overall 3.78 → 3.37 mph).",
        "fwd_dir_word": "Eastbound (E 163rd St / Fox St → Hunts Pt / Garrison Ave)",
        "rev_dir_word": "Westbound (Hunts Pt / Garrison Ave → E 163rd St / Fox St)",
        "rider_stat_label": "Bx6/Bx6-SBS Bruckner crossing",
        "is_benchmark": False,
        "early_read": False,
        "caveat": "Very short 0.29-mile corridor containing a 0.06-mile painted patch; heavily driven by Bruckner Blvd interchange queuing (Nov 2025 vs. Nov 2026).",
    },
}

# Fix the one draft typo in bx19_149th_st caveat cleanly right here:
CORRIDOR_EDITORIAL["bx19_149th_st"]["caveat"] = (
    "Compared October 2019 (pre-pandemic) vs. October 2021; heavy crosswalk and turning-car friction caps speeds near 4.2 mph."
)

# Plain-English descriptions for the 4 upcoming/in-progress Bronx redesign corridors.
UPCOMING_EDITORIAL = [
    {
        "id": "grand_concourse",
        "name": "Grand Concourse",
        "neighborhoods": "Mott Haven · Concourse · Tremont · Fordham",
        "routes": ["BX1", "BX2"],
        "headline_mph": 5.83,
        "slowest_mph": 4.06,
        "slowest_where": "Bx2 heading north, E Tremont Ave → E Fordham Rd",
        "weekday_taps": 10228,
        "status": "Planned Redesign",
        "plain_why": "The Bronx's grand boulevard has wide sidewalks and service roads—yet double-parked cars and turning traffic pin the Bx2 down to 4.1 mph (barely above a brisk walk) past Fordham.",
        "approx_wgs84": [
            [-73.9277, 40.8165], [-73.9255, 40.8240], [-73.9199, 40.8364],
            [-73.9114, 40.8481], [-73.9036, 40.8588], [-73.8975, 40.8659], [-73.8891, 40.8755]
        ],
    },
    {
        "id": "e161st_capital_rebuild",
        "name": "E 161st St (Westbound Rebuild)",
        "neighborhoods": "Melrose · Concourse · Yankee Stadium",
        "routes": ["BX6", "BX6+"],
        "headline_mph": 4.49,
        "slowest_mph": 4.49,
        "slowest_where": "Bx6 heading west, Melrose Ave → River Ave (vs. 6.83 mph eastbound)",
        "weekday_taps": 9925,
        "status": "Under Construction (2026–2028)",
        "plain_why": "Eastbound already has a center lane and flies 52% faster than westbound. NYC broke ground March 24, 2026 to finally give westbound buses their own underpass lane.",
        "approx_wgs84": [
            [-73.9273, 40.8280], [-73.9212, 40.8266], [-73.9137, 40.8251], [-73.9102, 40.8235]
        ],
    },
    {
        "id": "bailey_sedgwick",
        "name": "Bailey & Sedgwick Avenues",
        "neighborhoods": "Kingsbridge Heights · University Heights",
        "routes": ["BX12", "BX12+"],
        "headline_mph": 4.88,
        "slowest_mph": 4.30,
        "slowest_where": "Bx12 eastbound, Sedgwick/Webb Ave → W Fordham Rd/University Ave",
        "weekday_taps": 4083,
        "status": "Next Bottleneck West of Fordham",
        "plain_why": "Just west of the brand-new Fordham Road lanes, Bx12 buses sit in highway-bridge traffic crawling at 4.3 mph heading toward the Major Deegan ramps.",
        "approx_wgs84": [
            [-73.9045, 40.8750], [-73.9080, 40.8690], [-73.9098, 40.8634], [-73.9043, 40.8617]
        ],
    },
    {
        "id": "jerome_ave_under_el",
        "name": "Jerome Ave (Under the 4 Train El)",
        "neighborhoods": "Mount Eden · Burnside · Bedford Park",
        "routes": ["BX10", "BX32"],
        "headline_mph": 6.47,
        "slowest_mph": 4.71,
        "slowest_where": "Bx32 southbound, W Burnside Ave → W 176th St",
        "weekday_taps": 6729,
        "status": "Under Study",
        "plain_why": "Steel elevated-train columns, auto shops, and double-parking squeeze buses beneath the 4 train tracks—slowing the Bx32 down to 4.7 mph between Burnside and 176th.",
        "approx_wgs84": [
            [-73.9145, 40.8482], [-73.9086, 40.8548], [-73.9022, 40.8634],
            [-73.8935, 40.8726], [-73.8842, 40.8806]
        ],
    },
]

NEIGHBORHOOD_LABELS = [
    {"name": "Riverdale", "lon": -73.909, "lat": 40.897},
    {"name": "Fordham", "lon": -73.895, "lat": 40.862},
    {"name": "Norwood / Gun Hill", "lon": -73.874, "lat": 40.879},
    {"name": "Co-op City", "lon": -73.829, "lat": 40.872},
    {"name": "Highbridge", "lon": -73.927, "lat": 40.840},
    {"name": "Tremont", "lon": -73.893, "lat": 40.846},
    {"name": "Pelham Pkwy", "lon": -73.854, "lat": 40.856},
    {"name": "Yankee Stadium", "lon": -73.926, "lat": 40.829},
    {"name": "The Hub / Mott Haven", "lon": -73.916, "lat": 40.816},
    {"name": "Hunts Point", "lon": -73.885, "lat": 40.813},
    {"name": "Soundview", "lon": -73.864, "lat": 40.827},
    {"name": "Throggs Neck", "lon": -73.816, "lat": 40.822},
]


def human_ratio(pct: float) -> str:
    """Turn a percentage (0-100) into an intuitive '1 in N' phrase."""
    if pct is None or math.isnan(pct) or pct <= 0.5:
        return "rarely (under 1%)"
    p = pct / 100.0
    if pct >= 80:
        return f"{round(pct / 10)} in 10 buses"
    if pct >= 60:
        return f"{round(pct / 10)} in 10 buses"
    if pct >= 47:
        return "1 in 2 buses"
    n = max(2, round(1.0 / p))
    return f"1 in {n} buses"


def simplify_coords(coords: list[list[float]], tol: float = 0.00055) -> list[list[float]]:
    """Lightweight Ramer-Douglas-Peucker simplification on [lon, lat] lists."""
    if len(coords) <= 4:
        return [[round(x, 5), round(y, 5)] for x, y in coords]
    arr = np.asarray(coords, dtype=float)

    def rdp(pts: np.ndarray, eps: float) -> np.ndarray:
        if len(pts) < 3:
            return pts
        start, end = pts[0], pts[-1]
        vec = end - start
        norm = np.hypot(vec[0], vec[1])
        if norm == 0:
            dists = np.hypot(pts[1:-1, 0] - start[0], pts[1:-1, 1] - start[1])
        else:
            dists = np.abs(vec[0] * (start[1] - pts[1:-1, 1]) - (start[0] - pts[1:-1, 0]) * vec[1]) / norm
        idx = int(np.argmax(dists)) + 1
        max_d = float(dists[idx - 1])
        if max_d > eps:
            left = rdp(pts[: idx + 1], eps)
            right = rdp(pts[idx:], eps)
            return np.vstack([left[:-1], right])
        return np.vstack([start, end])

    out = rdp(arr, tol)
    return [[round(float(x), 5), round(float(y), 5)] for x, y in out]


def fetch_nyc_boroughs() -> dict[str, Any]:
    out_path = REF_DIR / "nyc_boroughs_simplified.json"
    if out_path.exists():
        print(f"Using cached {out_path.name}")
        return json.loads(out_path.read_text())

    url = "https://data.cityofnewyork.us/resource/gthc-hcne.geojson?$limit=10"
    boroughs: dict[str, list[list[list[float]]]] = {}
    try:
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        gj = r.json()
        for feat in gj.get("features", []):
            name = feat.get("properties", {}).get("boroname", "")
            if name not in {"Bronx", "Manhattan", "Queens", "Brooklyn"}:
                continue
            geom = shape(feat["geometry"]).simplify(0.00055, preserve_topology=True)
            polys = []
            if geom.geom_type == "Polygon":
                polys_raw = [geom]
            else:
                polys_raw = list(geom.geoms)
            for p in polys_raw:
                # Filter out tiny rocks/islets for crisp editorial map
                if name == "Bronx" and p.area < 0.000015:
                    continue
                if name in {"Manhattan", "Queens", "Brooklyn"} and p.area < 0.00008:
                    continue
                ring = [[round(x, 5), round(y, 5)] for x, y in p.exterior.coords]
                if len(ring) >= 4:
                    polys.append(ring)
            boroughs[name] = polys
        payload = {"source": "NYC Open Data Borough Boundaries (gthc-hcne)", "boroughs": boroughs}
        out_path.write_text(json.dumps(payload))
        print(f"Saved {out_path.name}: " + ", ".join(f"{k}={len(v)} polys" for k, v in boroughs.items()))
        return payload
    except Exception as exc:
        print(f"WARN: borough boundary download failed ({exc}); using empty fallback")
        return {"source": "unavailable", "boroughs": {}}


def extract_bronx_bg_lines() -> list[list[list[float]]]:
    """Extract 1 representative shape per major BX route for subtle map context."""
    zpath = ROOT / "data" / "gtfs" / "google_transit_bronx.zip"
    if not zpath.exists():
        return []
    with zipfile.ZipFile(zpath) as z:
        trips = pd.read_csv(z.open("trips.txt"), usecols=["route_id", "shape_id"])
        bx_trips = trips[trips["route_id"].astype(str).str.match(r"^BX\d+\+?$")]
        # Pick the most common shape_id per route_id
        shape_counts = (
            bx_trips.groupby(["route_id", "shape_id"]).size().reset_index(name="n")
            .sort_values("n", ascending=False)
            .drop_duplicates(subset=["route_id"])
        )
        keep_shapes = set(shape_counts["shape_id"].astype(str))
        shapes = pd.read_csv(z.open("shapes.txt"), dtype={"shape_id": str})
        shapes = shapes[shapes["shape_id"].isin(keep_shapes)].sort_values(["shape_id", "shape_pt_sequence"])

    lines: list[list[list[float]]] = []
    for _, grp in shapes.groupby("shape_id"):
        # Only keep points within Bronx bounding box
        pts = grp[
            (grp["shape_pt_lon"].between(-73.94, -73.76))
            & (grp["shape_pt_lat"].between(40.79, 40.92))
        ][["shape_pt_lon", "shape_pt_lat"]].values.tolist()
        if len(pts) >= 6:
            lines.append(simplify_coords(pts, tol=0.0009))
    print(f"Extracted {len(lines)} background Bronx GTFS bus lines")
    return lines


def norm_route(r: str) -> str:
    s = str(r).strip().upper()
    s = s.replace("-SBS", "+").replace(" (SBS)", "+").replace("-LOCAL", "").replace(" LOCAL", "")
    return s


def build_corridors() -> list[dict[str, Any]]:
    cfg = json.loads((ROOT / "config" / "corridors.json").read_text())
    cfg_by_slug = {c["slug"]: c for c in cfg["corridors"]}
    df_sum = pd.read_csv(ROOT / "outputs" / "tables" / "bronx_upgrades_master_summary.csv")
    sum_by_slug = {r["slug"]: r for r in df_sum.to_dict(orient="records")}

    # Order: Benchmark first, then sorted by pct_faster descending
    ordered_slugs = ["b41_flatbush"] + [
        r["slug"]
        for r in sorted(
            [r for r in sum_by_slug.values() if r["slug"] != "b41_flatbush"],
            key=lambda x: x["pct_faster"],
            reverse=True,
        )
    ]

    corridors_out = []
    for rank, slug in enumerate(ordered_slugs):
        c = cfg_by_slug[slug]
        m = json.loads((ROOT / "outputs" / "corridors" / slug / "metrics.json").read_text())
        geo = json.loads((ROOT / "data" / "geo" / f"{slug}.json").read_text())
        ed = CORRIDOR_EDITORIAL[slug]
        row = sum_by_slug[slug]

        mean_pre = float(row["mean_min_pre"])
        mean_post = float(row["mean_min_post"])
        min_saved = round(mean_pre - mean_post, 2)
        hours_saved_yr = round(min_saved * TRIPS_PER_YEAR_COMMUTER / 60.0, 1)

        mph_pre = float(row["harmonic_mph_pre"])
        mph_post = float(row["harmonic_mph_post"])
        walk_pre = round(mph_pre / WALKING_MPH, 2)
        walk_post = round(mph_post / WALKING_MPH, 2)

        stuck_pre = float(row["marey_pct_over_thr_pre"])
        stuck_post = float(row["marey_pct_over_thr_post"])
        yoy_stuck_pre = float(row["yoy_pct_over_thr_pre"])
        yoy_stuck_post = float(row["yoy_pct_over_thr_post"])

        raw_line = geo.get("corridor_line_wgs84", [])
        # Note: check coordinate order in geo json ([lat, lon] vs [lon, lat])
        line_lonlat = []
        for pt in raw_line:
            a, b = float(pt[0]), float(pt[1])
            if abs(a) > 60:  # already lon, lat
                line_lonlat.append([round(a, 5), round(b, 5)])
            else:  # lat, lon -> lon, lat
                line_lonlat.append([round(b, 5), round(a, 5)])

        if not line_lonlat:
            line_lonlat = [
                [round(float(c["start_lon"]), 5), round(float(c["start_lat"]), 5)],
                [round(float(c["end_lon"]), 5), round(float(c["end_lat"]), 5)],
            ]

        mid_idx = len(line_lonlat) // 2
        mid_pt = line_lonlat[mid_idx]

        # Friendly date label
        launch_dt = str(row["launch_date"])
        months = {
            "01": "Jan.", "02": "Feb.", "03": "Mar.", "04": "Apr.",
            "05": "May", "06": "June", "07": "July", "08": "Aug.",
            "09": "Sept.", "10": "Oct.", "11": "Nov.", "12": "Dec.",
        }
        parts = launch_dt.split("-")
        launch_pretty = f"{months.get(parts[1], parts[1])} {int(parts[2])}, {parts[0]}" if len(parts) == 3 else launch_dt

        dc = m.get("directional_comparison", {})
        pc = m.get("period_comparison", {})

        def safe_f(v: Any) -> float | None:
            if v is None or (isinstance(v, float) and math.isnan(v)):
                return None
            return round(float(v), 1)

        corridors_out.append({
            "rank": rank,
            "slug": slug,
            "borough": m["borough"],
            "title": ed["short_title"],
            "official_title": m["corridor_title"],
            "neighborhoods": ed["neighborhoods"],
            "endpoints": f"{m['start_name']} ↔ {m['end_name']}" if m["direction_mode"] == "both" else f"{m['start_name']} → {m['end_name']}",
            "routes": [str(r) for r in m["routes"]],
            "route_display": m["route_display"],
            "design_group": ed["design_group"],
            "design_plain": ed["design_plain"],
            "design_short": ed["design_short"],
            "design_badge_tone": ed["design_badge_tone"],
            "treatment_class": m["treatment_class"],
            "launch_date": launch_dt,
            "launch_pretty": launch_pretty,
            "length_mi": round(float(row["length_mi"]), 2),
            "threshold_min": int(row["threshold_min"]),
            "mph_pre": round(mph_pre, 2),
            "mph_post": round(mph_post, 2),
            "pct_faster": round(float(row["pct_faster"]), 1),
            "marey_pct_faster": round(float(row["marey_pct_faster"]), 1),
            "minutes_pre": round(mean_pre, 1),
            "minutes_post": round(mean_post, 1),
            "minutes_saved": min_saved,
            "hours_saved_yr": hours_saved_yr,
            "walk_ratio_pre": walk_pre,
            "walk_ratio_post": walk_post,
            "stuck_pre_pct": round(stuck_pre, 1),
            "stuck_post_pct": round(stuck_post, 1),
            "yoy_stuck_pre_pct": round(yoy_stuck_pre, 1),
            "yoy_stuck_post_pct": round(yoy_stuck_post, 1),
            "stuck_pre_ratio": human_ratio(stuck_pre),
            "stuck_post_ratio": human_ratio(stuck_post),
            "trips_pre": int(row["n_trips_pre"]),
            "trips_post": int(row["n_trips_post"]),
            "marey_before_label": m["marey_before_label"],
            "marey_after_label": m["marey_after_label"],
            "yoy_label": m["yoy_label"],
            "fwd_dir_word": ed["fwd_dir_word"],
            "rev_dir_word": ed["rev_dir_word"],
            "fwd_pct_faster": safe_f(dc.get("fwd", {}).get("pct_faster")),
            "rev_pct_faster": safe_f(dc.get("rev", {}).get("pct_faster")),
            "am_pct_faster": safe_f(pc.get("AM", {}).get("pct_faster")),
            "midday_pct_faster": safe_f(pc.get("Midday", {}).get("pct_faster")),
            "pm_pct_faster": safe_f(pc.get("PM", {}).get("pct_faster")),
            "verdict_tag": ed["verdict_tag"],
            "verdict_headline": ed["verdict_headline"],
            "what_changed": ed["what_changed"],
            "why_it_worked": ed["why_it_worked"],
            "outsider_context": ed["outsider_context"],
            "peak_note": ed["peak_note"],
            "rider_stat_label": ed["rider_stat_label"],
            "is_benchmark": ed["is_benchmark"],
            "early_read": ed["early_read"],
            "caveat": ed["caveat"],
            "line_wgs84": simplify_coords(line_lonlat, tol=0.00018),
            "mid_wgs84": mid_pt,
            "poster1_rel": f"posters/{slug}_poster1.png",
            "poster2_rel": f"posters/{slug}_poster2.png",
        })
    return corridors_out


def build_ace_tsp_and_routes(corridors: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    df_ace = pd.read_csv(ROOT / "outputs" / "tables" / "tier_b_ace_evaluation.csv")
    df_tsp = pd.read_csv(ROOT / "outputs" / "tables" / "tier_b_tsp_evaluation.csv")
    df_rid = pd.read_csv(ROOT / "outputs" / "tables" / "bronx_route_ridership_2026.csv")
    df_spd = pd.read_csv(ROOT / "outputs" / "tables" / "bronx_route_monthly_speeds.csv")

    # Deduplicated ACE route totals
    dedup_ace = df_ace.drop_duplicates(subset=["route"]).copy()
    clean_ace = df_ace[df_ace["is_clean_ace_only_yoy"] == True].copy()
    ace_summary = {
        "unique_routes": int(len(dedup_ace)),
        "total_violations": int(dedup_ace["ace_violations_total"].sum()),
        "tickets_issued": int(dedup_ace["ace_violations_issued"].sum()),
        "double_parked": int(dedup_ace["ace_viol_double_parked"].sum()),
        "bus_stop": int(dedup_ace["ace_viol_bus_stop"].sum()),
        "bus_lane": int(dedup_ace["ace_viol_bus_lane"].sum()),
        "clean_n": int(len(clean_ace)),
        "clean_median_yoy_pct": round(float(clean_ace["pct_faster_yoy"].median()), 2),
        "clean_median_excess_pp": round(float(clean_ace["excess_pct_faster_yoy"].median()), 2),
        "rows": [
            {
                "route": str(r["route"]),
                "program": str(r["program"]),
                "date": str(r["implementation_date"]),
                "yoy_pct": None if pd.isna(r["pct_faster_yoy"]) else round(float(r["pct_faster_yoy"]), 1),
                "excess_pp": None if pd.isna(r["excess_pct_faster_yoy"]) else round(float(r["excess_pct_faster_yoy"]), 1),
                "tickets": int(r["ace_violations_issued"]) if not pd.isna(r["ace_violations_issued"]) else 0,
                "clean_only": bool(r["is_clean_ace_only_yoy"]),
                "status": str(r["coverage_status"]),
            }
            for r in df_ace.to_dict(orient="records")
        ],
    }

    clean_tsp = df_tsp[df_tsp["is_clean_tsp_only_yoy"] == True].copy()
    tsp_summary = {
        "unique_corridors": int(df_tsp["corridor_name"].nunique()),
        "eval_events": int(len(df_tsp)),
        "clean_n": int(len(clean_tsp)),
        "clean_median_yoy_pct": round(float(clean_tsp["pct_faster_yoy"].median()), 2),
        "clean_median_excess_pp": round(float(clean_tsp["excess_pct_faster_yoy"].median()), 2),
        "rows": [
            {
                "routes": str(r["bus_route_raw"]),
                "corridor": str(r["corridor_name"]),
                "event_type": str(r["event_type"]),
                "date": str(r["event_date"]),
                "yoy_pct": None if pd.isna(r["pct_faster_yoy"]) else round(float(r["pct_faster_yoy"]), 1),
                "excess_pp": None if pd.isna(r["excess_pct_faster_yoy"]) else round(float(r["excess_pct_faster_yoy"]), 1),
                "clean_only": bool(r["is_clean_tsp_only_yoy"]),
            }
            for r in df_tsp.to_dict(orient="records")
        ],
    }

    # Latest 2026 YTD average speed per route
    spd26 = (
        df_spd[df_spd["year"] == 2026]
        .groupby("route_id", as_index=False)
        .agg({"bus_miles": "sum", "bus_hours": "sum"})
    )
    spd26["mph_2026"] = spd26["bus_miles"] / spd26["bus_hours"].replace(0, np.nan)
    spd_map = {str(r["route_id"]).upper(): round(float(r["mph_2026"]), 2) for _, r in spd26.iterrows() if not pd.isna(r["mph_2026"])}
    rid_map = {str(r["route_id"]).upper(): int(round(float(r["avg_weekday_ridership"]))) for _, r in df_rid.iterrows() if not pd.isna(r["avg_weekday_ridership"])}

    # Map route -> corridor slugs, upcoming ids, ace, tsp
    route_keys: set[str] = {"B41"}
    for c in corridors:
        for rt in c["routes"]:
            route_keys.add(norm_route(rt))
    for u in UPCOMING_EDITORIAL:
        for rt in u["routes"]:
            route_keys.add(norm_route(rt))
    for r in dedup_ace["route"]:
        route_keys.add(norm_route(r))
    for r in rid_map:
        if r.startswith("BX") and not r.startswith("BXM"):
            route_keys.add(norm_route(r))

    def sort_key(r: str) -> tuple[int, int, str]:
        if r == "B41":
            return (2, 41, r)
        num_str = "".join(ch for ch in r if ch.isdigit())
        return (0, int(num_str) if num_str else 999, r)

    route_index = []
    for rk in sorted(route_keys, key=sort_key):
        matched_corridors = [
            c["slug"] for c in corridors
            if any(norm_route(rt) == rk for rt in c["routes"])
        ]
        matched_upcoming = [
            u["id"] for u in UPCOMING_EDITORIAL
            if any(norm_route(rt) == rk for rt in u["routes"])
        ]
        ace_hits = [
            r for r in ace_summary["rows"]
            if norm_route(r["route"]) == rk
        ]
        tsp_hits = [
            r for r in tsp_summary["rows"]
            if rk in [norm_route(x.replace("BX", "BX")) for x in r["routes"].replace("/", ",").replace(" ", "").split(",")]
        ]
        # Lookup speed/ridership (handle + vs -SBS)
        mph_val = spd_map.get(rk) or spd_map.get(rk.replace("+", "-SBS"))
        rid_val = rid_map.get(rk) or rid_map.get(rk.replace("+", "-SBS"))

        route_index.append({
            "route": rk,
            "display": rk.replace("+", "-SBS"),
            "is_featured": bool(matched_corridors or matched_upcoming),
            "corridor_slugs": matched_corridors,
            "upcoming_ids": matched_upcoming,
            "has_ace": len(ace_hits) > 0,
            "ace_tickets": max([h["tickets"] for h in ace_hits], default=0),
            "ace_yoy_pct": next((h["yoy_pct"] for h in ace_hits if h["yoy_pct"] is not None), None),
            "has_tsp": len(tsp_hits) > 0,
            "tsp_corridors": list(dict.fromkeys([h["corridor"] for h in tsp_hits]))[:3],
            "mph_2026": mph_val,
            "weekday_taps_2026": rid_val,
        })

    return ace_summary, tsp_summary, route_index


def encode_posters_webp() -> dict[str, str]:
    cfg = json.loads((ROOT / "config" / "corridors.json").read_text())
    out: dict[str, str] = {}
    total_raw = 0
    for c in cfg["corridors"]:
        slug = c["slug"]
        for key, suffix in [("p1", "poster1_corridor.png"), ("p2", "poster2_trajectories.png")]:
            p = ROOT / "outputs" / "corridors" / slug / suffix
            im = Image.open(p).convert("RGB")
            im_r = im.resize((700, 875), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im_r.save(buf, format="WEBP", quality=78, method=6)
            raw = buf.getvalue()
            total_raw += len(raw)
            out[f"{slug}_{key}"] = "data:image/webp;base64," + base64.b64encode(raw).decode("ascii")
    out_path = OUT_PUBLIC / "posters_webp_b64.json"
    out_path.write_text(json.dumps(out))
    print(f"Encoded 26 WebP posters (700x875 q=78): raw={total_raw/1e6:.2f} MB, json={out_path.stat().st_size/1e6:.2f} MB")
    return out


def main() -> None:
    boroughs = fetch_nyc_boroughs()
    bg_lines = extract_bronx_bg_lines()
    corridors = build_corridors()
    ace_summary, tsp_summary, route_index = build_ace_tsp_and_routes(corridors)

    gradient = [
        {"label": "Flatbush Ave (Brooklyn benchmark)", "tier": "Center-running lanes", "pct": 35.0, "n": 1, "tone": "good"},
        {"label": "Bronx busways & center/median lanes", "tier": "Cars lose through-space", "pct": 18.0, "n": 3, "tone": "good"},
        {"label": "Bronx offset lanes (all 4 / mature 3)", "tier": "1 lane off curb", "pct": 9.8, "n": 4, "tone": "mid", "note": "Mature 3 median: +10.0%"},
        {"label": "Bronx curb paint & mixed patches", "tier": "Cars keep space", "pct": -0.1, "n": 5, "tone": "flat"},
        {"label": "Bus cameras alone (ACE-only)", "tier": "No street redesign", "pct": -2.1, "n": 9, "tone": "bad", "note": "−0.39 pp vs. Bronx"},
        {"label": "Smart lights alone (TSP-only)", "tier": "No street redesign", "pct": -2.5, "n": 9, "tone": "bad", "note": "−0.83 pp vs. Bronx"},
    ]

    story_data = {
        "generated_at": "2026-12-25",
        "walking_mph": WALKING_MPH,
        "stats": {
            "total_gps_pings": "41.3 million",
            "total_buildings_3d": sum(len(json.loads(f.read_text())["buildings"]) for f in sorted((Path(__file__).resolve().parents[1] / "data" / "geo").glob("*.json"))),
            "months_mta_speeds": 47,
            "corridors_analyzed": 13,
            "bronx_corridors": 12,
            "ace_unique_routes": ace_summary["unique_routes"],
            "ace_tickets_issued": ace_summary["tickets_issued"],
            "ace_total_violations": ace_summary["total_violations"],
            "tsp_unique_corridors": tsp_summary["unique_corridors"],
            "bronx_car_free_context": "Most Bronx households rely on transit—and because subways mostly run north–south into Manhattan, east–west buses are the borough's lifeline to jobs, schools, hospitals, and subway transfers.",
        },
        "gradient": gradient,
        "corridors": corridors,
        "upcoming": UPCOMING_EDITORIAL,
        "ace": ace_summary,
        "tsp": tsp_summary,
        "route_index": route_index,
        "glossary": [
            {"term": "Busway", "plain": "A busy shopping street where buses, deliveries, and local pickups stay—but through-traffic cars are redirected onto nearby streets during the day (usually 6 a.m.–8 p.m.)."},
            {"term": "Center / Median Lane", "plain": "Red bus lanes built down the middle of a wide avenue instead of the curb, completely away from double-parked delivery trucks and cab drop-offs."},
            {"term": "Offset ('Floating') Lane", "plain": "A red bus lane painted one lane out from the sidewalk so parked cars and trucks stay by the curb instead of blocking buses. Often paired with concrete boarding islands."},
            {"term": "Curbside Red Paint", "plain": "A painted bus lane right next to the sidewalk. Without physical space changes, trucks, ride-shares, and right-turning cars still squeeze right into it."},
            {"term": "ACE (Bus Cameras)", "plain": "Automated Camera Enforcement—cameras mounted on the front of buses that automatically mail tickets to cars blocking bus lanes, bus stops, or double-parking."},
            {"term": "TSP (Smart Traffic Lights)", "plain": "Transit Signal Priority—software that holds a green light a few seconds longer (or turns red lights green earlier) when a bus approaches."},
            {"term": "SBS / '+' Routes", "plain": "Select Bus Service—New York's faster, limited-stop bus lines (marked with a '+' sign, like Bx12-SBS or Bx12+) where riders can board through all doors."},
            {"term": "Brisk Walk (~3.8 mph)", "plain": "A typical fast New York walking pace. Anytime a bus dips near 3.5–4.2 mph, a determined pedestrian can nearly keep up with it block by block."},
        ],
        "map": {
            "boroughs": boroughs,
            "bg_lines": bg_lines,
            "neighborhood_labels": NEIGHBORHOOD_LABELS,
        },
    }

    data_path = OUT_PUBLIC / "public_story_data.json"
    data_path.write_text(json.dumps(story_data))
    print(f"Saved {data_path.name}: {data_path.stat().st_size/1e3:.1f} KB, {len(corridors)} corridors, {len(route_index)} routes")

    encode_posters_webp()


if __name__ == "__main__":
    main()
