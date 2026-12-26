#!/usr/bin/env python3
"""Reusable 2D/3D geospatial corridor extractor for all 13 corridors.

Writes /home/antigravity/bronx-bus-upgrades/data/geo/<slug>.json for each corridor in
config/corridors.json.

Sources:
1. GTFS shapes/trips/stops (data/gtfs/<gtfs_zip>) projected to EPSG:2263 (US Survey ft)
   with exact +/-1,200 ft upstream/downstream extension and linear tangent extrapolation.
2. NYC Building Footprints (Socrata 5zhs-2jue) simplified by 2.0 ft and transformed into
   corridor-local (s_ft, d_ft) station-offset coordinates (+d = right of travel direction).
3. Cross-streets: tries OSM Overpass API (polite 1.5s sleep, fallback mirror) and falls
   back automatically to NYC Street Centerline CSCL (Socrata inkn-q76z), always merged
   with GTFS stop cross-street names along the corridor.
4. Existing NYC DOT bus lane segments (data/reference/ycrg_ses3_bx_flatbush.json)
   matched spatially + by orientation along each corridor.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import requests
from pyproj import Transformer
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import substring

BASE = Path("/home/antigravity/bronx-bus-upgrades")
CONFIG_PATH = BASE / "config" / "corridors.json"
GTFS_DIR = BASE / "data" / "gtfs"
BUS_LANES_PATH = BASE / "data" / "reference" / "ycrg_ses3_bx_flatbush.json"
OUT_DIR = BASE / "data" / "geo"

BUILDINGS_URL = "https://data.cityofnewyork.us/resource/5zhs-2jue.json"
CSCL_URL = "https://data.cityofnewyork.us/resource/inkn-q76z.json"
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

EXTEND_FT = 1200.0
BBOX_PAD_DEG = 0.0030  # ~830 ft E-W, ~1090 ft N-S (covers the 500-ft footprint band at corridor ends)
# v2 (Dec 2026): buildings are kept when their FOOTPRINT (not centroid) lies within
# BUILDINGS_MAX_PERP_FT of the corridor centerline. The v1 centroid<=340ft test dropped
# the second row of buildings and deep/large lots, leaving visible holes on Poster 1.
BUILDINGS_MAX_PERP_FT = 500.0
BUILDINGS_PRIORITY_PERP_FT = 280.0
BUILDINGS_LONG_PAD_FT = 200.0
BUILDINGS_MIN_AREA_SQFT = 120.0
BUILDINGS_MAX_COUNT = 3000
PARKS_URL = "https://data.cityofnewyork.us/resource/enfh-gkve.json"
OPEN_SPACE_MAX_PERP_FT = 520.0
OPEN_SPACE_MIN_AREA_SQFT = 4000.0
BUILDINGS_LIMIT = 5000
SIMPLIFY_TOL_FT = 2.0
FALLBACK_HEIGHT_FT = 32.0
MIN_HEIGHT_FT = 10.0
MAX_HEIGHT_FT = 450.0
CROSS_STREET_INTERSECT_BUF_FT = 45.0
STOP_CORRIDOR_MAX_DIST_FT = 180.0

TO_2263 = Transformer.from_crs("EPSG:4326", "EPSG:2263", always_xy=True)
TO_4326 = Transformer.from_crs("EPSG:2263", "EPSG:4326", always_xy=True)

# Global circuit breaker if Overpass is unreachable inside this environment
_OVERPASS_AVAILABLE = True

# Self-exclusion stems per corridor (in addition to normalized corridor_title)
SELF_EXCLUDE_PATTERNS: dict[str, list[str]] = {
    "b41_flatbush": ["FLATBUSH"],
    "bx36_tremont_busway": ["TREMONT"],
    "bx12_fordham_offset": ["FORDHAM"],
    "washington_bridge": ["WASHINGTON BR", "MLK", "KING JR", "181 ST", "UNDERCLIFF", "TRANSMITTER"],
    "bx28_38_gun_hill": ["GUN HILL"],
    "bx12_pelham_pkwy": ["PELHAM PKWY", "PELHAM PARKWAY"],
    "bx3_university_ave": ["UNIVERSITY"],
    "bx5_story_ave": ["STORY"],
    "bx11_35_el_grant": ["EDWARD L GRANT", "E L GRANT", "EL GRANT", "GRANT HWY", "169 ST"],
    "bx19_149th_st": ["149 ST", "E 149"],
    "bx41_webster_south": ["WEBSTER"],
    "bx6_161st_st": ["161 ST", "E 161"],
    "bx6_hunts_point": ["HUNTS POINT"],
}

NOISE_STREET_TOKENS = (
    "PEDESTRIAN",
    "FOOTBRIDGE",
    "WALKWAY",
    "GREENWAY",
    "BIKE PATH",
    "SUBWAY",
    "CONCOURSE CONNECTOR",
    "APPROACH",
    "ON RAMP",
    "OFF RAMP",
    "RAMP",
    "EXIT ",
    "ENTRANCE",
    "TRANSVERSE",
    "INTERCHANGE",
    "LOOP",
    "UNNAMED",
    "DRIVEWAY",
    "ALLEY",
    "SERVICE RD",
    "SERVICE ROAD",
    "SR RD",
    "SR ",
    "S/R",
    "MAINLINE",
    "VIADUCT",
    "OVERPASS",
    "UNDERPASS",
    "PATH",
    "MALL",
    "PROMENADE",
    "ESPLANADE",
    "PLAZA PATH",
    "ZOO ",
    "PARK PATH",
)

NOISE_EXACT_KEYS = {
    "CONN",
    "CONNECTOR",
    "RAMP",
    "PATH",
    "ROAD",
    "AVENUE",
    "STREET",
    "DRIVE",
    "BRIDGE",
    "PLAZA",
    "EXIT",
    "SB",
    "NB",
    "EB",
    "WB",
}

ORDINAL_WORDS = {
    "FIRST": "1",
    "SECOND": "2",
    "THIRD": "3",
    "FOURTH": "4",
    "FIFTH": "5",
    "SIXTH": "6",
    "SEVENTH": "7",
    "EIGHTH": "8",
    "NINTH": "9",
    "TENTH": "10",
    "ELEVENTH": "11",
    "TWELFTH": "12",
}

DIR_MAP = {"EAST": "E", "WEST": "W", "NORTH": "N", "SOUTH": "S"}

SUFFIX_MAP = {
    "AVENUE": "AVE",
    "AV": "AVE",
    "AVE": "AVE",
    "STREET": "ST",
    "STR": "ST",
    "ST": "ST",
    "SAINT": "ST",
    "BOULEVARD": "BLVD",
    "BLVD": "BLVD",
    "ROAD": "RD",
    "RD": "RD",
    "PARKWAY": "PKWY",
    "PKWY": "PKWY",
    "PKY": "PKWY",
    "HIGHWAY": "HWY",
    "HWY": "HWY",
    "EXPRESSWAY": "EXPY",
    "EXPY": "EXPY",
    "EXPWY": "EXPY",
    "DRIVE": "DR",
    "DVWY": "DR",
    "DR": "DR",
    "PLACE": "PL",
    "PL": "PL",
    "TERRACE": "TER",
    "TERR": "TER",
    "TER": "TER",
    "SQUARE": "SQ",
    "SQ": "SQ",
    "PLAZA": "PLAZA",
    "PLZ": "PLAZA",
    "VILLAGE": "VILLAGE",
    "VLG": "VILLAGE",
    "CONCOURSE": "CONCOURSE",
    "CONC": "CONCOURSE",
    "HOSPITAL": "HOSPITAL",
    "HOSP": "HOSPITAL",
    "BRIDGE": "BR",
    "BRDG": "BR",
    "BRG": "BR",
    "BR": "BR",
    "LANE": "LN",
    "LN": "LN",
    "COURT": "CT",
    "CT": "CT",
    "CIRCLE": "CIR",
    "CIR": "CIR",
    "HEIGHTS": "HTS",
    "HTS": "HTS",
    "EXT": "EXT",
    "EXTENSION": "EXT",
    "CONNECTOR": "CONN",
    "CONN": "CONN",
    "NORTH": "N",
    "SOUTH": "S",
    "EAST": "E",
    "WEST": "W",
}

PRETTY_ABBR = {
    "AVE": "Ave",
    "ST": "St",
    "BLVD": "Blvd",
    "RD": "Rd",
    "PKWY": "Pkwy",
    "HWY": "Hwy",
    "EXPY": "Expy",
    "DR": "Dr",
    "PL": "Pl",
    "TER": "Ter",
    "SQ": "Sq",
    "PLAZA": "Plaza",
    "VILLAGE": "Village",
    "CONCOURSE": "Concourse",
    "HOSPITAL": "Hospital",
    "BR": "Br",
    "LN": "Ln",
    "CT": "Ct",
    "CIR": "Cir",
    "HTS": "Hts",
    "EXT": "Ext",
    "CONN": "Conn",
    "OF": "of",
    "E": "E",
    "W": "W",
    "N": "N",
    "S": "S",
    "MLK": "MLK",
    "FDR": "FDR",
    "JR": "Jr",
    "SR": "Sr",
    "II": "II",
    "III": "III",
}

# Known Bronx/Brooklyn nice display names
DISPLAY_OVERRIDES = {
    "1 AVE": "First Ave",
    "2 AVE": "Second Ave",
    "3 AVE": "Third Ave",
    "4 AVE": "Fourth Ave",
    "5 AVE": "Fifth Ave",
    "6 AVE": "Sixth Ave",
    "7 AVE": "Seventh Ave",
    "8 AVE": "Eighth Ave",
    "9 AVE": "Ninth Ave",
    "10 AVE": "Tenth Ave",
    "11 AVE": "Eleventh Ave",
    "DE KALB AVE": "DeKalb Ave",
    "DEKALB AVE": "DeKalb Ave",
    "GRAND CONCOURSE": "Grand Concourse",
    "CROSS BRONX EXPY": "Cross Bronx Expy",
    "MAJOR DEEGAN EXPY": "Major Deegan Expy",
    "BRONX RIVER PKWY": "Bronx River Pkwy",
    "HUTCHINSON RIVER PKWY": "Hutchinson River Pkwy",
    "HENRY HUDSON PKWY": "Henry Hudson Pkwy",
    "HARLEM RIVER DR": "Harlem River Dr",
    "BRUCKNER BLVD": "Bruckner Blvd",
    "WHITE PLAINS RD": "White Plains Rd",
    "SOUTHERN BLVD": "Southern Blvd",
    "EASTERN PKWY": "Eastern Pkwy",
    "ATLANTIC AVE": "Atlantic Ave",
    "LAFAYETTE AVE": "Lafayette Ave",
    "FULTON ST": "Fulton St",
    "STATE ST": "State St",
    "PLAZA ST E": "Plaza St E",
    "PLAZA ST W": "Plaza St W",
    "FLATBUSH AVE EXT": "Flatbush Ave Ext",
    "MLK JR BLVD": "Dr. MLK Jr Blvd",
    "DR MLK JR BLVD": "Dr. MLK Jr Blvd",
    "E TREMONT AVE": "E Tremont Ave",
    "W TREMONT AVE": "W Tremont Ave",
    "W KINGSBRIDGE RD": "W Kingsbridge Rd",
    "E KINGSBRIDGE RD": "E Kingsbridge Rd",
    "ST ANNS AVE": "St Ann's Ave",
    "ST MARKS AVE": "St Marks Ave",
    "ST JOHNS PL": "St John's Pl",
    "OBRIEN AVE": "O'Brien Ave",
    "ONEILL PL": "O'Neill Pl",
    "KINGS COLLEGE PL": "King's College Pl",
    "HALL OF FAME TER": "Hall of Fame Ter",
    "MCLELLAN ST": "McClellan St",
    "MCCLELLAN ST": "McClellan St",
    "CAMBRELENG AVE": "Cambreleng Ave",
    "EL GRANT HWY": "E.L. Grant Hwy",
    "EDWARD L GRANT HWY": "E.L. Grant Hwy",
    "BRONX PARK E": "Bronx Park E",
    "CROTONA PARK E": "Crotona Park E",
    "CROTONA PARK N": "Crotona Park N",
    "CROTONA PARK S": "Crotona Park S",
}

MAJOR_CROSS_KEYS = {
    "GRAND CONCOURSE",
    "WEBSTER AVE",
    "SOUTHERN BLVD",
    "3 AVE",
    "4 AVE",
    "5 AVE",
    "WHITE PLAINS RD",
    "BRONX RIVER PKWY",
    "BRONX RIVER AVE",
    "MAJOR DEEGAN EXPY",
    "CROSS BRONX EXPY",
    "BRUCKNER BLVD",
    "BRUCKNER EXPY",
    "ATLANTIC AVE",
    "JEROME AVE",
    "UNIVERSITY AVE",
    "BOSTON RD",
    "EASTCHESTER RD",
    "W FORDHAM RD",
    "E FORDHAM RD",
    "E TREMONT AVE",
    "W TREMONT AVE",
    "W KINGSBRIDGE RD",
    "E KINGSBRIDGE RD",
    "W BURNSIDE AVE",
    "CLAREMONT PKWY",
    "SOUNDVIEW AVE",
    "ST ANNS AVE",
    "ST MARKS AVE",
    "STATE ST",
    "SEDGWICK AVE",
    "AMSTERDAM AVE",
    "HARLEM RIVER DR",
    "WILLIAMSBRIDGE RD",
    "STILLWELL AVE",
    "RIVER AVE",
    "EXTERIOR ST",
    "PARK AVE",
    "MELROSE AVE",
    "BAINBRIDGE AVE",
    "E 167 ST",
    "W 170 ST",
    "W 181 ST",
    "BURKE AVE",
    "MORRIS AVE",
    "PLAZA ST E",
    "BERGENS ST",
    "BERGEN ST",
    "EL GRANT HWY",
}


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": "bronx-bus-upgrades-geo-extractor/1.0"})
    return s


def http_get_json_with_retry(
    session: requests.Session,
    url: str,
    params: dict[str, Any],
    timeout: int = 35,
    max_retries: int = 4,
) -> Any:
    last_err: Exception | None = None
    for attempt in range(max_retries):
        try:
            r = session.get(url, params=params, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                wait = 1.5 * (2**attempt)
                print(f"    [retry {attempt+1}/{max_retries}] HTTP {r.status_code} on {url}, sleeping {wait:.1f}s")
                time.sleep(wait)
                last_err = RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
                continue
            raise RuntimeError(f"HTTP {r.status_code} on {url}: {r.text[:300]}")
        except (requests.RequestException, ValueError) as exc:
            last_err = exc
            if attempt < max_retries - 1:
                wait = 1.5 * (2**attempt)
                print(f"    [retry {attempt+1}/{max_retries}] {exc.__class__.__name__}: sleeping {wait:.1f}s")
                time.sleep(wait)
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def normalize_street_key(raw: str) -> str:
    s = raw.upper().strip()
    s = s.replace("EASTFORDHAM", "EAST FORDHAM").replace("WESTFORDHAM", "WEST FORDHAM")
    s = s.replace("'", "").replace(".", " ").replace(",", " ").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return ""
    tokens = s.split()
    out: list[str] = []
    for i, tok in enumerate(tokens):
        if i == 0 and tok in DIR_MAP:
            out.append(DIR_MAP[tok])
            continue
        if tok in ORDINAL_WORDS:
            out.append(ORDINAL_WORDS[tok])
            continue
        m = re.fullmatch(r"(\d+)(ST|ND|RD|TH)", tok)
        if m:
            out.append(m.group(1))
            continue
        if tok in SUFFIX_MAP:
            out.append(SUFFIX_MAP[tok])
            continue
        out.append(tok)
    # Collapse e.g. "DR M L KING JR BLVD" -> "DR MLK JR BLVD"
    joined = " ".join(out)
    joined = joined.replace("M L KING", "MLK").replace("MARTIN LUTHER KING", "MLK")
    joined = joined.replace("ED L GRANT", "EDWARD L GRANT")
    joined = joined.replace("DE KALB", "DEKALB")
    joined = joined.replace("CAMBERLENG", "CAMBRELENG")
    joined = joined.replace("ST MARKS", "ST MARKS")
    return joined


def format_street_label(key: str) -> str:
    if key in DISPLAY_OVERRIDES:
        return DISPLAY_OVERRIDES[key]
    tokens = key.split()
    out: list[str] = []
    for i, tok in enumerate(tokens):
        if tok.isdigit():
            # e.g., 161 -> 161st, 1 -> 1st, 2 -> 2nd, 3 -> 3rd
            n = int(tok)
            if 11 <= (n % 100) <= 13:
                suf = "th"
            else:
                suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
            # For numbered streets in Bronx/Manhattan use "161st St"; avenues like "3rd Ave"
            out.append(f"{n}{suf}")
        elif tok in PRETTY_ABBR:
            out.append(PRETTY_ABBR[tok])
        elif tok.startswith("MC") and len(tok) > 3:
            out.append("Mc" + tok[2:].capitalize())
        else:
            out.append(tok.capitalize())
    label = " ".join(out)
    label = label.replace("St Johns", "St John's").replace("St Anns", "St Ann's")
    return label


def is_noise_street(raw_upper: str) -> bool:
    u = raw_upper.upper().strip()
    if len(u) < 3:
        return True
    if u in NOISE_EXACT_KEYS:
        return True
    if any(tok in u for tok in NOISE_STREET_TOKENS):
        return True
    if re.fullmatch(r"(I|US|NY|RT|RTE)[ -]?\d+[A-Z]?", u):
        return True
    # Filter highway shield-like labels such as "I 95", "I-87", "CROSS BRONX EXPY SR"
    if u.startswith(("I-", "I 95", "I 87", "I 278", "I 295", "I 678", "US 1", "US-1", "EXIT")):
        return True
    return False


def is_corridor_self(slug: str, norm_key: str, corridor_title: str) -> bool:
    if not norm_key:
        return True
    title_key = normalize_street_key(corridor_title)
    if norm_key == title_key:
        return True
    # Check exact stripped-direction match against title
    def strip_dir(k: str) -> str:
        parts = k.split()
        if parts and parts[0] in ("E", "W", "N", "S"):
            return " ".join(parts[1:])
        return k

    if strip_dir(norm_key) == strip_dir(title_key):
        return True
    for pat in SELF_EXCLUDE_PATTERNS.get(slug, []):
        p_norm = normalize_street_key(pat)
        # Be careful: "161 ST" must not exclude "1610" (word boundary)
        if re.search(rf"(?<![A-Z0-9]){re.escape(p_norm)}(?![A-Z0-9])", norm_key):
            # Preserve "Washington Ave" on Washington Bridge
            if slug == "washington_bridge" and norm_key == "WASHINGTON AVE":
                continue
            return True
    return False


class GTFSStore:
    def __init__(self, gtfs_dir: Path) -> None:
        self.gtfs_dir = gtfs_dir
        self._cache: dict[str, dict[str, Any]] = {}

    def load(self, zname: str) -> dict[str, Any]:
        if zname in self._cache:
            return self._cache[zname]
        zpath = self.gtfs_dir / zname
        route_shapes: dict[str, set[str]] = defaultdict(set)
        shape_trip_counts: Counter[tuple[str, str]] = Counter()
        shapes_raw: dict[str, list[tuple[int, float, float]]] = defaultdict(list)
        stops: list[dict[str, Any]] = []
        with zipfile.ZipFile(zpath) as z:
            with z.open("trips.txt") as f:
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                    rid = row["route_id"].strip()
                    sid = row["shape_id"].strip()
                    if rid and sid:
                        route_shapes[rid].add(sid)
                        shape_trip_counts[(rid, sid)] += 1
            with z.open("shapes.txt") as f:
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                    sid = row["shape_id"].strip()
                    shapes_raw[sid].append(
                        (
                            int(row["shape_pt_sequence"]),
                            float(row["shape_pt_lon"]),
                            float(row["shape_pt_lat"]),
                        )
                    )
            with z.open("stops.txt") as f:
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                    try:
                        lon = float(row["stop_lon"])
                        lat = float(row["stop_lat"])
                    except (ValueError, KeyError):
                        continue
                    x, y = TO_2263.transform(lon, lat)
                    stops.append(
                        {
                            "stop_id": row["stop_id"].strip(),
                            "stop_name": row["stop_name"].strip(),
                            "lat": lat,
                            "lon": lon,
                            "x": x,
                            "y": y,
                        }
                    )

        shapes_2263: dict[str, LineString] = {}
        for sid, pts in shapes_raw.items():
            if len(pts) < 2:
                continue
            pts.sort(key=lambda t: t[0])
            xy = [TO_2263.transform(lon, lat) for _, lon, lat in pts]
            # Remove consecutive duplicates
            dedup: list[tuple[float, float]] = [xy[0]]
            for p in xy[1:]:
                if math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 0.01:
                    dedup.append(p)
            if len(dedup) >= 2:
                shapes_2263[sid] = LineString(dedup)

        data = {
            "route_shapes": route_shapes,
            "shape_trip_counts": shape_trip_counts,
            "shapes_2263": shapes_2263,
            "stops": stops,
        }
        self._cache[zname] = data
        return data


def _local_tangent(line: LineString, s: float, step: float = 2.0) -> tuple[float, float]:
    total = line.length
    sa = max(0.0, s - step)
    sb = min(total, s + step)
    if sb - sa < 1e-6:
        return (1.0, 0.0)
    pa = line.interpolate(sa)
    pb = line.interpolate(sb)
    tx, ty = pb.x - pa.x, pb.y - pa.y
    n = math.hypot(tx, ty)
    return (tx / n, ty / n) if n > 1e-9 else (1.0, 0.0)


def project_point_sd(
    ext_line: LineString,
    s0_offset_ft: float,
    x: float,
    y: float,
) -> tuple[float, float]:
    """Return (s_ft, d_ft) where s_ft=0 at start_name and +d_ft = RIGHT of travel."""
    s_ext = ext_line.project(Point(x, y))
    p = ext_line.interpolate(s_ext)
    tx, ty = _local_tangent(ext_line, s_ext)
    vx, vy = x - p.x, y - p.y
    # For travel tangent (tx, ty), right-hand unit normal is (ty, -tx)
    d_ft = vx * ty - vy * tx
    return (s_ext - s0_offset_ft, d_ft)


def _end_tangent(coords: list[tuple[float, float]], at_start: bool, window_ft: float = 80.0) -> tuple[float, float]:
    if at_start:
        p0 = coords[0]
        acc = 0.0
        target = coords[1]
        for i in range(1, len(coords)):
            seg = math.hypot(coords[i][0] - coords[i - 1][0], coords[i][1] - coords[i - 1][1])
            acc += seg
            target = coords[i]
            if acc >= window_ft:
                break
        # Vector pointing outward upstream (reverse of travel)
        dx, dy = p0[0] - target[0], p0[1] - target[1]
    else:
        p0 = coords[-1]
        acc = 0.0
        target = coords[-2]
        for i in range(len(coords) - 2, -1, -1):
            seg = math.hypot(coords[i + 1][0] - coords[i][0], coords[i + 1][1] - coords[i][1])
            acc += seg
            target = coords[i]
            if acc >= window_ft:
                break
        dx, dy = p0[0] - target[0], p0[1] - target[1]
    n = math.hypot(dx, dy)
    if n < 1e-9:
        return (0.0, 0.0)
    return (dx / n, dy / n)


def build_extended_line(
    shape_line: LineString,
    s_start: float,
    s_end: float,
    extend_ft: float = EXTEND_FT,
) -> tuple[LineString, float, float, float]:
    """Return (extended_line, s0_offset_ft, extrap_up_ft, extrap_down_ft)."""
    total = shape_line.length
    raw_up = max(0.0, s_start - extend_ft)
    raw_dn = min(total, s_end + extend_ft)
    sub = substring(shape_line, raw_up, raw_dn)
    coords = list(sub.coords)

    need_up = max(0.0, extend_ft - (s_start - raw_up))
    need_dn = max(0.0, extend_ft - (raw_dn - s_end))

    if need_up > 0.1:
        ux, uy = _end_tangent(coords, at_start=True)
        coords.insert(0, (coords[0][0] + ux * need_up, coords[0][1] + uy * need_up))
    if need_dn > 0.1:
        dx, dy = _end_tangent(coords, at_start=False)
        coords.append((coords[-1][0] + dx * need_dn, coords[-1][1] + dy * need_dn))

    ext_line = LineString(coords)
    s0_offset_ft = (s_start - raw_up) + need_up
    return ext_line, s0_offset_ft, need_up, need_dn


def select_best_shape(
    corridor: dict[str, Any],
    gtfs: dict[str, Any],
) -> tuple[str, str, int, LineString, float, float, float, float, bool]:
    """Pick best matching GTFS shape for gtfs_route_ids[0] (fallback to subsequent IDs)."""
    p0 = Point(TO_2263.transform(corridor["start_lon"], corridor["start_lat"]))
    p1 = Point(TO_2263.transform(corridor["end_lon"], corridor["end_lat"]))
    expected_ft = corridor["expected_mi"] * 5280.0

    route_shapes = gtfs["route_shapes"]
    shape_trip_counts = gtfs["shape_trip_counts"]
    shapes_2263 = gtfs["shapes_2263"]

    def search_route(rid: str, max_dist_ft: float) -> list[tuple[Any, ...]]:
        cands = []
        for sid in route_shapes.get(rid, ()):
            line = shapes_2263.get(sid)
            if line is None:
                continue
            d0 = line.distance(p0)
            d1 = line.distance(p1)
            if d0 <= max_dist_ft and d1 <= max_dist_ft:
                s0 = line.project(p0)
                s1 = line.project(p1)
                fwd = s0 < s1
                seg_ft = abs(s1 - s0)
                # Prefer shapes passing close to both, right order, high trip count (mainline),
                # and long total shape. Guard against weird detached segments.
                if seg_ft < 0.25 * expected_ft or seg_ft > 2.0 * expected_ft:
                    continue
                trips = shape_trip_counts[(rid, sid)]
                cands.append(
                    (
                        not fwd,  # prefer forward s0 < s1
                        trips < 25,  # prefer mainline (not rare pullout/deadhead)
                        -trips,
                        -line.length,
                        d0 + d1,
                        rid,
                        sid,
                        trips,
                        line,
                        s0,
                        s1,
                        d0,
                        d1,
                        fwd,
                    )
                )
        return cands

    chosen = None
    for rid in corridor["gtfs_route_ids"]:
        cands = search_route(rid, 600.0)
        if cands:
            cands.sort()
            chosen = cands[0]
            break
    if chosen is None:
        # Relax slightly if needed
        for rid in corridor["gtfs_route_ids"]:
            cands = search_route(rid, 950.0)
            if cands:
                cands.sort()
                chosen = cands[0]
                break
    if chosen is None:
        raise RuntimeError(f"No matching GTFS shape found for {corridor['slug']} ({corridor['gtfs_route_ids']})")

    _, _, _, _, _, rid, sid, trips, line, s0, s1, d0, d1, fwd = chosen
    reversed_flag = False
    if not fwd:
        rev_coords = list(line.coords)[::-1]
        line = LineString(rev_coords)
        s0 = line.project(p0)
        s1 = line.project(p1)
        reversed_flag = True

    return sid, rid, trips, line, s0, s1, d0, d1, reversed_flag


def fetch_buildings_recursive(
    session: requests.Session,
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    depth: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch NYC Building Footprints (5zhs-2jue), splitting bbox if hitting 5000 cap."""
    params = {
        "$select": "the_geom,height_roof,ground_elevation,shape_area,bin",
        "$where": f"within_box(the_geom,{max_lat:.7f},{min_lon:.7f},{min_lat:.7f},{max_lon:.7f})",
        "$limit": BUILDINGS_LIMIT,
    }
    rows = http_get_json_with_retry(session, BUILDINGS_URL, params=params, timeout=40)
    if len(rows) >= BUILDINGS_LIMIT and depth < 4:
        print(f"    Building bbox hit {BUILDINGS_LIMIT} cap at depth {depth}; splitting...")
        if (max_lat - min_lat) >= (max_lon - min_lon):
            mid = 0.5 * (min_lat + max_lat)
            a, ca = fetch_buildings_recursive(session, min_lat, min_lon, mid, max_lon, depth + 1)
            b, cb = fetch_buildings_recursive(session, mid, min_lon, max_lat, max_lon, depth + 1)
        else:
            mid = 0.5 * (min_lon + max_lon)
            a, ca = fetch_buildings_recursive(session, min_lat, min_lon, max_lat, mid, depth + 1)
            b, cb = fetch_buildings_recursive(session, min_lat, mid, max_lat, max_lon, depth + 1)
        merged: dict[str, dict[str, Any]] = {}
        for rec in a + b:
            key = str(rec.get("bin") or "").strip()
            if not key:
                g_str = json.dumps(rec.get("the_geom", {}), sort_keys=True)
                key = hashlib.md5(g_str.encode()).hexdigest()
            merged[key] = rec
        return list(merged.values()), ca + cb
    return rows, len(rows)


def _geom_to_polys_2263(geom: dict[str, Any]) -> list[Polygon]:
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if not coords:
        return []
    polys: list[Polygon] = []
    raw_polys: list[Any] = []
    if gtype == "Polygon":
        raw_polys = [coords]
    elif gtype == "MultiPolygon":
        raw_polys = coords
    else:
        return []

    for rings in raw_polys:
        if not rings or len(rings[0]) < 4:
            continue
        ext_xy = [TO_2263.transform(pt[0], pt[1]) for pt in rings[0]]
        try:
            poly = Polygon(ext_xy)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if isinstance(poly, Polygon) and not poly.is_empty:
                polys.append(poly)
            elif isinstance(poly, MultiPolygon):
                for sub in poly.geoms:
                    if not sub.is_empty:
                        polys.append(sub)
        except Exception:
            continue
    return polys


def process_buildings(
    rows: list[dict[str, Any]],
    ext_line: LineString,
    s0_offset_ft: float,
    length_ft: float,
) -> tuple[list[dict[str, Any]], bool, int]:
    """Filter, simplify, and project NYC building footprints to corridor-local (s, d)."""
    seen_bins: set[str] = set()
    kept: list[dict[str, Any]] = []

    for rec in rows:
        geom = rec.get("the_geom")
        if not geom:
            continue
        bin_id = str(rec.get("bin") or "").strip()
        if bin_id and bin_id in seen_bins:
            continue
        if bin_id:
            seen_bins.add(bin_id)

        polys = _geom_to_polys_2263(geom)
        if not polys:
            continue
        # Keep the largest polygon of a MultiPolygon building footprint (or each >=120 sqft)
        polys = [p for p in polys if p.area >= BUILDINGS_MIN_AREA_SQFT]
        if not polys:
            continue
        poly = max(polys, key=lambda p: p.area)
        area_sqft = float(poly.area)
        if area_sqft < BUILDINGS_MIN_AREA_SQFT:
            continue

        c = poly.centroid
        sc, dc = project_point_sd(ext_line, s0_offset_ft, c.x, c.y)
        # Footprint-based band test: keep if ANY part of the footprint is within the band.
        near_ft = float(poly.distance(ext_line))
        if near_ft > BUILDINGS_MAX_PERP_FT:
            continue
        if sc < -BUILDINGS_LONG_PAD_FT or sc > length_ft + BUILDINGS_LONG_PAD_FT:
            continue

        simp = poly.simplify(SIMPLIFY_TOL_FT, preserve_topology=True)
        if simp.is_empty or not isinstance(simp, Polygon):
            simp = poly
        ext_coords = list(simp.exterior.coords)
        # Drop closing duplicate vertex
        if len(ext_coords) > 1 and math.hypot(ext_coords[0][0] - ext_coords[-1][0], ext_coords[0][1] - ext_coords[-1][1]) < 0.05:
            ext_coords = ext_coords[:-1]
        if len(ext_coords) < 3:
            continue

        # Convert exterior vertices to corridor-local (s, d). If the centerline bends
        # sharply across the building footprint (e.g. bridge ramp corner), use a rigid
        # local frame anchored at the centroid so the building never shears or folds.
        minx, miny, maxx, maxy = simp.bounds
        max_dim = math.hypot(maxx - minx, maxy - miny)
        proj_sd = [project_point_sd(ext_line, s0_offset_ft, x, y) for x, y in ext_coords]
        s_vals = [p[0] for p in proj_sd]
        s_span = max(s_vals) - min(s_vals)
        t_min = _local_tangent(ext_line, max(0.0, min(ext_line.length, min(s_vals) + s0_offset_ft)))
        t_max = _local_tangent(ext_line, max(0.0, min(ext_line.length, max(s_vals) + s0_offset_ft)))
        dot = max(-1.0, min(1.0, t_min[0] * t_max[0] + t_min[1] * t_max[1]))
        bend_deg = math.degrees(math.acos(dot))

        if bend_deg > 25.0 or s_span > max_dim * 1.8 + 40.0:
            tcx, tcy = _local_tangent(ext_line, max(0.0, min(ext_line.length, sc + s0_offset_ft)))
            proj_sd = []
            for x, y in ext_coords:
                vx, vy = x - c.x, y - c.y
                proj_sd.append((sc + vx * tcx + vy * tcy, dc + vx * tcy - vy * tcx))

        poly_sd = [[round(s, 1), round(d, 1)] for s, d in proj_sd]

        # Height & ground elevation
        h_raw = rec.get("height_roof")
        try:
            h = float(h_raw) if h_raw not in (None, "", "null") else 0.0
        except (TypeError, ValueError):
            h = 0.0
        if h <= 0.0:
            h = FALLBACK_HEIGHT_FT
        h = max(MIN_HEIGHT_FT, min(MAX_HEIGHT_FT, h))

        g_raw = rec.get("ground_elevation")
        try:
            g_elev = round(float(g_raw), 1) if g_raw not in (None, "", "null") else None
        except (TypeError, ValueError):
            g_elev = None

        kept.append(
            {
                "bin": bin_id or None,
                "poly_sd": poly_sd,
                "centroid_sd": [round(sc, 1), round(dc, 1)],
                "height_ft": round(h, 1),
                "ground_elev_ft": g_elev,
                "area_sqft": round(area_sqft, 1),
                "_abs_d": near_ft,
            }
        )

    within_280 = sum(1 for b in kept if b["_abs_d"] <= BUILDINGS_PRIORITY_PERP_FT)
    capped = False
    if len(kept) > BUILDINGS_MAX_COUNT:
        capped = True
        priority = [b for b in kept if b["_abs_d"] <= BUILDINGS_PRIORITY_PERP_FT]
        outer = sorted([b for b in kept if b["_abs_d"] > BUILDINGS_PRIORITY_PERP_FT], key=lambda b: b["_abs_d"])
        if len(priority) >= BUILDINGS_MAX_COUNT:
            priority.sort(key=lambda b: b["_abs_d"])
            kept = priority[:BUILDINGS_MAX_COUNT]
        else:
            kept = priority + outer[: BUILDINGS_MAX_COUNT - len(priority)]

    # Sort deterministically by longitudinal s_ft
    kept.sort(key=lambda b: (b["centroid_sd"][0], b["centroid_sd"][1]))
    for b in kept:
        b.pop("_abs_d", None)

    return kept, capped, within_280


def fetch_open_space(
    session: requests.Session,
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
) -> list[dict[str, Any]]:
    """Fetch NYC Parks Properties (enfh-gkve) intersecting the bbox."""
    params = {
        "$select": "multipolygon,signname,name311,typecategory",
        "$where": f"intersects(multipolygon,'POLYGON(({min_lon:.7f} {min_lat:.7f},{max_lon:.7f} {min_lat:.7f},"
        f"{max_lon:.7f} {max_lat:.7f},{min_lon:.7f} {max_lat:.7f},{min_lon:.7f} {min_lat:.7f}))')",
        "$limit": 2000,
    }
    try:
        return http_get_json_with_retry(session, PARKS_URL, params=params, timeout=40) or []
    except Exception as exc:  # pragma: no cover - network fallback
        print(f"    parks fetch failed: {exc}")
        return []


def process_open_space(
    rows: list[dict[str, Any]],
    ext_line: LineString,
    s0_offset_ft: float,
    length_ft: float,
) -> list[dict[str, Any]]:
    """Clip park polygons to the corridor band and project them to corridor-local (s, d)."""
    from shapely.geometry import box as _box

    band = ext_line.buffer(OPEN_SPACE_MAX_PERP_FT, cap_style=2)
    s_lo, s_hi = -0.15 * length_ft, 1.15 * length_ft
    out: list[dict[str, Any]] = []
    for rec in rows:
        geom = rec.get("multipolygon")
        if not geom:
            continue
        name = str(rec.get("signname") or rec.get("name311") or "").strip()
        for poly in _geom_to_polys_2263(geom):
            clipped = poly.intersection(band)
            if clipped.is_empty:
                continue
            parts = list(clipped.geoms) if hasattr(clipped, "geoms") else [clipped]
            for part in parts:
                if not isinstance(part, Polygon) or part.area < OPEN_SPACE_MIN_AREA_SQFT:
                    continue
                # Densify then simplify so long straight park edges follow centerline curvature.
                dens = part.segmentize(60.0) if hasattr(part, "segmentize") else part
                ring = [project_point_sd(ext_line, s0_offset_ft, x, y) for x, y in dens.exterior.coords]
                try:
                    p_sd = Polygon(ring)
                    if not p_sd.is_valid:
                        p_sd = p_sd.buffer(0)
                    p_sd = p_sd.intersection(_box(s_lo, -OPEN_SPACE_MAX_PERP_FT, s_hi, OPEN_SPACE_MAX_PERP_FT))
                except Exception:
                    continue
                sd_parts = list(p_sd.geoms) if hasattr(p_sd, "geoms") else [p_sd]
                for sp in sd_parts:
                    if not isinstance(sp, Polygon) or sp.is_empty or sp.area < OPEN_SPACE_MIN_AREA_SQFT:
                        continue
                    sp = sp.simplify(4.0, preserve_topology=True)
                    coords = list(sp.exterior.coords)[:-1]
                    if len(coords) < 3:
                        continue
                    cx, cy = sp.centroid.x, sp.centroid.y
                    out.append(
                        {
                            "name": name,
                            "type": str(rec.get("typecategory") or ""),
                            "poly_sd": [[round(s, 1), round(d, 1)] for s, d in coords],
                            "centroid_sd": [round(cx, 1), round(cy, 1)],
                            "area_sqft": round(float(sp.area), 1),
                        }
                    )
    out.sort(key=lambda o: -o["area_sqft"])
    return out


def detect_water_span(
    slug: str,
    buildings: list[dict[str, Any]],
    length_ft: float,
) -> dict[str, Any] | None:
    """Detect large building-free gap (such as Harlem River beneath Washington Bridge)."""
    in_corr = sorted(b["centroid_sd"][0] for b in buildings if 0.0 <= b["centroid_sd"][0] <= length_ft)
    if slug == "washington_bridge":
        # Find largest gap along bridge span
        pts = [0.0] + in_corr + [length_ft]
        best_gap = (0.0, 0.0, 0.0)
        for a, b in zip(pts, pts[1:]):
            if b - a > best_gap[0]:
                best_gap = (b - a, a, b)
        if best_gap[0] >= 350.0:
            return {
                "name": "Harlem River",
                "s_start_ft": round(best_gap[1], 1),
                "s_end_ft": round(best_gap[2], 1),
                "gap_ft": round(best_gap[0], 1),
                "note": "Harlem River crossing; sparse buildings mid-span with footprints on Manhattan and Bronx approaches.",
            }
        return {
            "name": "Harlem River",
            "s_start_ft": round(0.28 * length_ft, 1),
            "s_end_ft": round(0.68 * length_ft, 1),
            "gap_ft": round(0.40 * length_ft, 1),
            "note": "Washington Bridge crosses the Harlem River.",
        }
    return None


def _extract_intersections_from_lines(
    named_lines: list[tuple[str, LineString]],
    corridor_line: LineString,
    slug: str,
    corridor_title: str,
    source_tag: str,
) -> dict[str, list[float]]:
    hits: dict[str, list[float]] = defaultdict(list)
    buf = corridor_line.buffer(CROSS_STREET_INTERSECT_BUF_FT)
    length_ft = corridor_line.length

    for raw_name, line in named_lines:
        if is_noise_street(raw_name):
            continue
        key = normalize_street_key(raw_name)
        if not key or is_corridor_self(slug, key, corridor_title):
            continue
        if not line.intersects(buf):
            continue
        # Only count true crossings (not parallel adjacent lanes)
        inter = line.intersection(corridor_line)
        s_pts: list[float] = []
        if not inter.is_empty:
            if inter.geom_type == "Point":
                s_pts.append(corridor_line.project(inter))
            elif inter.geom_type == "MultiPoint":
                s_pts.extend(corridor_line.project(pt) for pt in inter.geoms)
            elif inter.geom_type in ("LineString", "MultiLineString", "GeometryCollection"):
                # Skip long overlaps (parallel segment of same/ramp street)
                if inter.length < 100.0:
                    s_pts.append(corridor_line.project(inter.centroid))
        else:
            # T-intersection terminating within buffer right at the street edge
            d = line.distance(corridor_line)
            if d <= 38.0:
                # Find closest point on corridor_line using endpoints of line
                p_start = Point(line.coords[0])
                p_end = Point(line.coords[-1])
                p_near = p_start if p_start.distance(corridor_line) <= p_end.distance(corridor_line) else p_end
                if p_near.distance(corridor_line) <= 38.0:
                    s_val = corridor_line.project(p_near)
                    # Verify angle isn't nearly parallel
                    if len(line.coords) >= 2:
                        lx0, ly0 = line.coords[0]
                        lx1, ly1 = line.coords[-1]
                        ln = math.hypot(lx1 - lx0, ly1 - ly0)
                        if ln > 10.0:
                            tx, ty = _local_tangent(corridor_line, s_val)
                            cos_a = abs(((lx1 - lx0) * tx + (ly1 - ly0) * ty) / ln)
                            if cos_a < 0.78:  # > ~38 degrees crossing angle
                                s_pts.append(s_val)

        for s_val in s_pts:
            if -25.0 <= s_val <= length_ft + 25.0:
                hits[key].append(max(0.0, min(length_ft, s_val)))
    return hits


def fetch_cross_streets_overpass(
    session: requests.Session,
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    corridor_line: LineString,
    slug: str,
    corridor_title: str,
) -> dict[str, list[float]] | None:
    global _OVERPASS_AVAILABLE
    if not _OVERPASS_AVAILABLE:
        return None
    query = f'[out:json][timeout:12];way["highway"]["name"]({min_lat:.6f},{min_lon:.6f},{max_lat:.6f},{max_lon:.6f});out geom;'
    for url in OVERPASS_URLS:
        try:
            time.sleep(1.5)
            r = session.post(url, data={"data": query}, timeout=14)
            if r.status_code == 200:
                data = r.json()
                named_lines: list[tuple[str, LineString]] = []
                for el in data.get("elements", []):
                    tags = el.get("tags", {})
                    hw = tags.get("highway", "")
                    if hw in ("footway", "path", "steps", "cycleway", "corridor", "pedestrian", "platform"):
                        continue
                    name = tags.get("name", "").strip()
                    geom = el.get("geometry", [])
                    if not name or len(geom) < 2:
                        continue
                    xy = [TO_2263.transform(pt["lon"], pt["lat"]) for pt in geom]
                    named_lines.append((name, LineString(xy)))
                if named_lines:
                    return _extract_intersections_from_lines(named_lines, corridor_line, slug, corridor_title, "overpass")
            else:
                print(f"    Overpass {url} returned HTTP {r.status_code}")
        except requests.ConnectionError as exc:
            print(f"    Overpass unreachable ({exc.__class__.__name__}); disabling Overpass for remaining corridors.")
            _OVERPASS_AVAILABLE = False
            return None
        except Exception as exc:
            print(f"    Overpass {url} failed: {exc}")
    return None


def fetch_cross_streets_cscl(
    session: requests.Session,
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    corridor_line: LineString,
    slug: str,
    corridor_title: str,
) -> dict[str, list[float]]:
    params = {
        "$select": "full_street_name,stname_label,the_geom,trafdir,rw_type",
        "$where": f"within_box(the_geom,{max_lat:.7f},{min_lon:.7f},{min_lat:.7f},{max_lon:.7f})",
        "$limit": 5000,
    }
    rows = http_get_json_with_retry(session, CSCL_URL, params=params, timeout=30)
    named_lines: list[tuple[str, LineString]] = []
    for row in rows:
        trafdir = str(row.get("trafdir") or "").upper()
        if trafdir == "NV":  # non-vehicular pedestrian paths
            continue
        rw = str(row.get("rw_type") or "")
        # rw_type: 1=Street, 2=Highway, 3=Bridge, 4=Tunnel, 6=Path/Trail, 7=Step, 9=Ramp, 10=Alley, 14=Ferry
        if rw in ("6", "7", "9", "10", "12", "14"):
            continue
        name = str(row.get("stname_label") or row.get("full_street_name") or "").strip()
        geom = row.get("the_geom") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates")
        if not name or not coords:
            continue
        parts = [coords] if gtype == "LineString" else (coords if gtype == "MultiLineString" else [])
        for part in parts:
            if len(part) >= 2:
                xy = [TO_2263.transform(pt[0], pt[1]) for pt in part]
                named_lines.append((name, LineString(xy)))
    return _extract_intersections_from_lines(named_lines, corridor_line, slug, corridor_title, "nyc_cscl")


def extract_gtfs_stop_cross_streets(
    stops: list[dict[str, Any]],
    corridor_line: LineString,
    slug: str,
    corridor_title: str,
) -> dict[str, list[float]]:
    """Extract cross-street names from GTFS stop names ('MAIN ST/CROSS ST') near corridor."""
    hits: dict[str, list[float]] = defaultdict(list)
    length_ft = corridor_line.length
    for st in stops:
        p = Point(st["x"], st["y"])
        if corridor_line.distance(p) > STOP_CORRIDOR_MAX_DIST_FT:
            continue
        s_val = corridor_line.project(p)
        if s_val < 0.0 or s_val > length_ft:
            continue
        # Ensure it's not projecting past an endpoint obliquely
        if s_val == 0.0 and corridor_line.distance(p) > 120.0:
            continue
        if s_val == length_ft and corridor_line.distance(p) > 120.0:
            continue
        name = st["stop_name"]
        parts = re.split(r"\s*/\s*|\s+&\s+|\s+AT\s+", name)
        if len(parts) < 2:
            continue
        # Check if at least one part matches the corridor street (avoid picking up perpendicular bus routes' stops!)
        norm_parts = [normalize_street_key(pt) for pt in parts]
        has_self = any(is_corridor_self(slug, nk, corridor_title) for nk in norm_parts if nk)
        if not has_self:
            continue
        for raw_pt, nk in zip(parts, norm_parts):
            if not nk or is_corridor_self(slug, nk, corridor_title):
                continue
            if is_noise_street(raw_pt):
                continue
            hits[nk].append(s_val)
    return hits


def select_well_spaced_cross_streets(
    all_items: list[dict[str, Any]],
    length_ft: float,
    target_min: int = 6,
    target_max: int = 12,
) -> list[dict[str, Any]]:
    """Pick 6-12 cleanly spaced cross-street labels anchored at major arterials & ends."""
    if len(all_items) <= target_max:
        return all_items

    src_rank = {"overpass+gtfs": 3, "nyc_cscl+gtfs": 3, "gtfs_stops": 2, "overpass": 1, "nyc_cscl": 1}

    def priority(item: dict[str, Any]) -> tuple[int, int, int, float]:
        is_major = 1 if item.get("key") in MAJOR_CROSS_KEYS else 0
        is_end = 1 if (item["s_ft"] <= 0.04 * length_ft or item["s_ft"] >= 0.96 * length_ft) else 0
        return (is_major, is_end, src_rank.get(item["source"], 0), -abs(item["s_ft"] - 0.5 * length_ft))

    # Reserve start-most and end-most cross-street (if major or very close to endpoint)
    min_spacing = length_ft / float(target_max - 1)
    selected: list[dict[str, Any]] = []
    for frac in (0.95, 0.80, 0.68, 0.55, 0.42):
        cand_space = min_spacing * frac
        chosen: list[dict[str, Any]] = []
        # Always anchor first & last cross-streets if within 6% of corridor endpoints
        for anchor in (all_items[0], all_items[-1]):
            if anchor["s_ft"] <= 0.06 * length_ft or anchor["s_ft"] >= 0.94 * length_ft:
                if all(abs(anchor["s_ft"] - c["s_ft"]) >= cand_space * 0.6 for c in chosen):
                    chosen.append(anchor)
        ordered = sorted(all_items, key=priority, reverse=True)
        for item in ordered:
            if len(chosen) >= target_max:
                break
            if any(item["key"] == c["key"] for c in chosen):
                continue
            if all(abs(item["s_ft"] - c["s_ft"]) >= cand_space for c in chosen):
                chosen.append(item)
        if len(chosen) >= target_min:
            selected = chosen
            break
    if not selected:
        selected = all_items[:target_max]
    selected.sort(key=lambda d: d["s_ft"])
    return selected


def match_bus_lanes(
    bus_lane_records: list[dict[str, Any]],
    corridor_line: LineString,
    ext_line: LineString,
    s0_offset_ft: float,
    length_ft: float,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Spatially & orientation-match DOT bus lane segments along the corridor."""
    matched: list[dict[str, Any]] = []
    lane_types: set[str] = set()
    open_dates: set[str] = set()

    buf = corridor_line.buffer(120.0)
    for rec in bus_lane_records:
        geom = rec.get("the_geom") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates")
        if not coords:
            continue
        parts = [coords] if gtype == "LineString" else (coords if gtype == "MultiLineString" else [])
        for part in parts:
            if len(part) < 2:
                continue
            xy = [TO_2263.transform(pt[0], pt[1]) for pt in part]
            seg = LineString(xy)
            if not seg.intersects(buf):
                continue
            mid = seg.interpolate(0.5, normalized=True)
            dist = corridor_line.distance(mid)
            if dist > 120.0:
                continue
            # Check orientation alignment (must be roughly parallel to corridor, <= 38 deg)
            s_mid_ext = ext_line.project(mid)
            s_mid = s_mid_ext - s0_offset_ft
            if s_mid < -60.0 or s_mid > length_ft + 60.0:
                continue
            tx, ty = _local_tangent(ext_line, max(0.0, min(ext_line.length, s_mid_ext)))
            sx, sy = xy[-1][0] - xy[0][0], xy[-1][1] - xy[0][1]
            sn = math.hypot(sx, sy)
            if sn < 1.0:
                continue
            cos_a = abs((sx * tx + sy * ty) / sn)
            if cos_a < math.cos(math.radians(38.0)):
                continue

            pts_sd = [project_point_sd(ext_line, s0_offset_ft, x, y) for x, y in xy]
            s_vals = [p[0] for p in pts_sd]
            lt = str(rec.get("lane_type") or "").strip()
            lt1 = str(rec.get("lane_type1") or "").strip()
            od = str(rec.get("open_dates") or "").strip()
            if lt:
                lane_types.add(lt)
            if od:
                open_dates.add(od)

            matched.append(
                {
                    "segmentid": str(rec.get("segmentid") or "").strip(),
                    "street": str(rec.get("street") or "").strip(),
                    "facility": str(rec.get("facility") or "").strip(),
                    "lane_type": lt,
                    "lane_type1": lt1,
                    "open_dates": od,
                    "direction": str(rec.get("direction") or "").strip(),
                    "hours": str(rec.get("hours") or "").strip(),
                    "days": str(rec.get("days") or "").strip(),
                    "s_start_ft": round(min(s_vals), 1),
                    "s_end_ft": round(max(s_vals), 1),
                    "coords_sd": [[round(s, 1), round(d, 1)] for s, d in pts_sd],
                }
            )

    matched.sort(key=lambda r: (r["s_start_ft"], r["direction"], r["segmentid"]))
    return matched, sorted(lane_types), sorted(open_dates)


def extract_corridor(
    corridor: dict[str, Any],
    gtfs_store: GTFSStore,
    bus_lane_records: list[dict[str, Any]],
    session: requests.Session,
    skip_overpass: bool = False,
) -> dict[str, Any]:
    slug = corridor["slug"]
    print(f"\n[{corridor['order']:02d}] Extracting {slug} ({corridor['corridor_title']})...")

    gtfs = gtfs_store.load(corridor["gtfs_zip"])
    sid, rid, trips, shape_line, s_start, s_end, d0, d1, rev = select_best_shape(corridor, gtfs)

    corridor_line = substring(shape_line, s_start, s_end)
    length_ft = float(corridor_line.length)
    length_mi = length_ft / 5280.0

    ext_line, s0_offset_ft, extrap_up, extrap_dn = build_extended_line(shape_line, s_start, s_end, EXTEND_FT)
    s_end_offset_ft = float(ext_line.project(Point(corridor_line.coords[-1])))

    # Sanity check offset alignment
    offset_err = abs((s_end_offset_ft - s0_offset_ft) - length_ft)
    if offset_err > 1.0:
        # Fallback to exact projection on ext_line
        s0_offset_ft = float(ext_line.project(Point(corridor_line.coords[0])))

    corridor_line_2263 = [[round(x, 2), round(y, 2)] for x, y in corridor_line.coords]
    extended_line_2263 = [[round(x, 2), round(y, 2)] for x, y in ext_line.coords]
    corridor_line_wgs84 = [
        [round(lon, 6), round(lat, 6)]
        for x, y in corridor_line.coords
        for lon, lat in [TO_4326.transform(x, y)]
    ]
    extended_line_wgs84 = [
        [round(lon, 6), round(lat, 6)]
        for x, y in ext_line.coords
        for lon, lat in [TO_4326.transform(x, y)]
    ]

    # Overall compass bearing (0=N, 90=E, 180=S, 270=W)
    x0, y0 = corridor_line.coords[0]
    x1, y1 = corridor_line.coords[-1]
    bearing_deg = (math.degrees(math.atan2(x1 - x0, y1 - y0)) + 360.0) % 360.0

    # Bbox around corridor_line_wgs84 padded by ~0.0020 deg
    lons = [p[0] for p in corridor_line_wgs84]
    lats = [p[1] for p in corridor_line_wgs84]
    min_lon, max_lon = min(lons) - BBOX_PAD_DEG, max(lons) + BBOX_PAD_DEG
    min_lat, max_lat = min(lats) - BBOX_PAD_DEG, max(lats) + BBOX_PAD_DEG

    print(
        f"  shape={sid} ({rid}, {trips} trips, rev={rev}) len={length_mi:.3f}mi "
        f"(exp={corridor['expected_mi']:.2f}mi) d0={d0:.0f}ft d1={d1:.0f}ft brg={bearing_deg:.1f}° "
        f"s0_off={s0_offset_ft:.1f}ft"
    )

    # 2. NYC Building Footprints (5zhs-2jue)
    raw_buildings, raw_fetched = fetch_buildings_recursive(session, min_lat, min_lon, max_lat, max_lon)
    buildings, capped, within_280 = process_buildings(raw_buildings, ext_line, s0_offset_ft, length_ft)
    water_span = detect_water_span(slug, buildings, length_ft)
    open_space = process_open_space(
        fetch_open_space(session, min_lat, min_lon, max_lat, max_lon), ext_line, s0_offset_ft, length_ft
    )
    print(f"  buildings: raw={raw_fetched} kept={len(buildings)} (<=280ft: {within_280}, capped={capped})")

    # 3. Cross-streets (Overpass -> NYC CSCL fallback, ALWAYS merged with GTFS stops)
    geom_hits: dict[str, list[float]] | None = None
    geom_source = ""
    if not skip_overpass:
        geom_hits = fetch_cross_streets_overpass(
            session, min_lat, min_lon, max_lat, max_lon, corridor_line, slug, corridor["corridor_title"]
        )
        if geom_hits is not None:
            geom_source = "overpass"
    if geom_hits is None:
        geom_hits = fetch_cross_streets_cscl(
            session, min_lat, min_lon, max_lat, max_lon, corridor_line, slug, corridor["corridor_title"]
        )
        geom_source = "nyc_cscl"

    stop_hits = extract_gtfs_stop_cross_streets(gtfs["stops"], corridor_line, slug, corridor["corridor_title"])
    merged_keys = set(geom_hits.keys()) | set(stop_hits.keys())
    all_cross: list[dict[str, Any]] = []
    for key in merged_keys:
        g_list = geom_hits.get(key, [])
        s_list = stop_hits.get(key, [])
        if g_list and s_list:
            s_med = float(statistics.median(g_list))
            src = f"{geom_source}+gtfs"
        elif g_list:
            s_med = float(statistics.median(g_list))
            src = geom_source
        else:
            s_med = float(statistics.median(s_list))
            src = "gtfs_stops"
        if 0.0 <= s_med <= length_ft:
            all_cross.append(
                {
                    "name": format_street_label(key),
                    "key": key,
                    "s_ft": round(s_med, 1),
                    "s_norm": round(s_med / length_ft, 4) if length_ft > 0 else 0.0,
                    "source": src,
                }
            )
    all_cross.sort(key=lambda d: d["s_ft"])
    # Deduplicate near-identical s_ft with exact same display label (already unique by key)
    curated_cross = select_well_spaced_cross_streets(all_cross, length_ft, target_min=6, target_max=12)
    # Strip helper key in output cross_streets
    cross_out = [{k: v for k, v in d.items() if k != "key"} for d in curated_cross]
    cross_all_out = [{k: v for k, v in d.items() if k != "key"} for d in all_cross]
    print(f"  cross_streets ({geom_source}+gtfs_stops): all={len(cross_all_out)} curated={len(cross_out)}")
    print(f"    labels: {[c['name'] for c in cross_out]}")

    # Project landmarks to (s_ft, d_ft)
    landmarks_out: list[dict[str, Any]] = []
    for lm in corridor.get("landmarks", []):
        lx, ly = TO_2263.transform(lm["lon"], lm["lat"])
        ls, ld = project_point_sd(ext_line, s0_offset_ft, lx, ly)
        landmarks_out.append(
            {
                "name": lm["name"],
                "lat": lm["lat"],
                "lon": lm["lon"],
                "side": lm.get("side"),
                "s_ft": round(ls, 1),
                "d_ft": round(ld, 1),
                "s_norm": round(ls / length_ft, 4) if length_ft > 0 else 0.0,
            }
        )

    # 4. Existing DOT bus lane segment geometries
    bl_segs, lane_types, open_dates = match_bus_lanes(
        bus_lane_records, corridor_line, ext_line, s0_offset_ft, length_ft
    )
    print(f"  bus_lanes: segs={len(bl_segs)} types={lane_types} dates={open_dates}")

    notes: list[str] = []
    if corridor.get("note"):
        notes.append(corridor["note"])
    if water_span:
        notes.append(water_span["note"])
    if extrap_up > 1.0 or extrap_dn > 1.0:
        notes.append(f"Shape linearly extrapolated: upstream={extrap_up:.1f}ft, downstream={extrap_dn:.1f}ft.")
    if not bl_segs:
        notes.append(
            "No matching segments in local DOT bus lane snapshot (e.g., newer corridor upgrade post-snapshot)."
        )

    payload: dict[str, Any] = {
        "slug": slug,
        "order": corridor["order"],
        "borough": corridor["borough"],
        "corridor_short": corridor["corridor_short"],
        "corridor_title": corridor["corridor_title"],
        "route_display": corridor["route_display"],
        "routes": corridor["routes"],
        "direction_mode": corridor["direction_mode"],
        "start_name": corridor["start_name"],
        "end_name": corridor["end_name"],
        "start_lat": corridor["start_lat"],
        "start_lon": corridor["start_lon"],
        "end_lat": corridor["end_lat"],
        "end_lon": corridor["end_lon"],
        "expected_mi": corridor["expected_mi"],
        "length_ft": round(length_ft, 2),
        "length_mi": round(length_mi, 4),
        "bearing_deg": round(bearing_deg, 2),
        "d_sign_convention": "positive_right_of_travel_direction",
        "extension_upstream_ft": EXTEND_FT,
        "extension_downstream_ft": EXTEND_FT,
        "s0_offset_ft": round(s0_offset_ft, 2),
        "s_end_offset_ft": round(s_end_offset_ft, 2),
        "shape_id": sid,
        "shape_route_id": rid,
        "shape_trip_count": trips,
        "shape_reversed": rev,
        "shape_start_dist_ft": round(d0, 1),
        "shape_end_dist_ft": round(d1, 1),
        "shape_extrapolated_upstream_ft": round(extrap_up, 2),
        "shape_extrapolated_downstream_ft": round(extrap_dn, 2),
        "bbox_wgs84": [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)],
        "corridor_line_2263": corridor_line_2263,
        "extended_line_2263": extended_line_2263,
        "corridor_line_wgs84": corridor_line_wgs84,
        "extended_line_wgs84": extended_line_wgs84,
        "cross_streets_source": f"{geom_source}+gtfs_stops",
        "cross_streets": cross_out,
        "cross_streets_all": cross_all_out,
        "landmarks": landmarks_out,
        "buildings_source": "nyc_opendata_5zhs-2jue",
        "buildings_count": len(buildings),
        "buildings_raw_fetched": raw_fetched,
        "buildings_capped": capped,
        "buildings_within_280ft": within_280,
        "buildings": buildings,
        "open_space_source": "nyc_opendata_enfh-gkve",
        "open_space": open_space,
        "water_span": water_span,
        "bus_lanes_source": BUS_LANES_PATH.name,
        "lane_types": lane_types,
        "open_dates": open_dates,
        "bus_lane_segments": bl_segs,
        "notes": notes,
    }
    return payload


def validate_payload(payload: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    slug = payload["slug"]
    exp = payload["expected_mi"]
    got = payload["length_mi"]
    if not (0.75 * exp <= got <= 1.25 * exp):
        errs.append(f"{slug}: length_mi={got:.3f} outside +/-25% of expected_mi={exp:.2f}")
    if not payload.get("extended_line_2263") or len(payload["extended_line_2263"]) < 2:
        errs.append(f"{slug}: empty extended_line_2263")
    if not payload.get("corridor_line_2263") or len(payload["corridor_line_2263"]) < 2:
        errs.append(f"{slug}: empty corridor_line_2263")
    s0 = payload.get("s0_offset_ft")
    if s0 is None or s0 < 0:
        errs.append(f"{slug}: invalid s0_offset_ft={s0}")
    ext_line = LineString(payload["extended_line_2263"])
    c0 = Point(payload["corridor_line_2263"][0])
    s0_check = ext_line.project(c0)
    if abs(s0_check - s0) > 1.0:
        errs.append(f"{slug}: s0_offset_ft mismatch ({s0} vs {s0_check:.2f})")
    if len(payload.get("cross_streets", [])) < 4:
        errs.append(f"{slug}: only {len(payload.get('cross_streets', []))} cross_streets (<4)")
    return errs


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract 2D/3D corridor geospatial JSON files.")
    parser.add_argument("--slug", action="append", help="Optional corridor slug(s) to extract")
    parser.add_argument("--skip-overpass", action="store_true", help="Skip Overpass and use NYC CSCL + GTFS directly")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    corridors = cfg["corridors"]
    if args.slug:
        wanted = set(args.slug)
        corridors = [c for c in corridors if c["slug"] in wanted]
        if not corridors:
            raise SystemExit(f"No matching corridor slugs for {sorted(wanted)}")

    bus_lane_records = json.loads(BUS_LANES_PATH.read_text(encoding="utf-8"))
    gtfs_store = GTFSStore(GTFS_DIR)
    session = make_session()

    all_errors: list[str] = []
    summary: list[dict[str, Any]] = []

    for c in corridors:
        payload = extract_corridor(
            c, gtfs_store, bus_lane_records, session, skip_overpass=args.skip_overpass
        )
        out_path = OUT_DIR / f"{c['slug']}.json"
        out_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        errs = validate_payload(payload)
        all_errors.extend(errs)
        summary.append(
            {
                "order": payload["order"],
                "slug": payload["slug"],
                "shape": payload["shape_id"],
                "len_mi": payload["length_mi"],
                "exp_mi": payload["expected_mi"],
                "pct_diff": (payload["length_mi"] / payload["expected_mi"] - 1.0) * 100.0,
                "s0_off": payload["s0_offset_ft"],
                "brg": payload["bearing_deg"],
                "bldgs": payload["buildings_count"],
                "xstr": len(payload["cross_streets"]),
                "xall": len(payload["cross_streets_all"]),
                "bl_segs": len(payload["bus_lane_segments"]),
                "size_kb": out_path.stat().st_size / 1024.0,
                "ok": len(errs) == 0,
            }
        )

    print("\n" + "=" * 116)
    print(
        f"{'#':>2}  {'Slug':22} {'Shape':10} {'Len':>6} {'Exp':>5} {'Diff':>6} "
        f"{'s0_off':>7} {'Brg':>5} {'Bldgs':>5} {'XSt':>4} {'BL':>3} {'KB':>6}  {'OK'}"
    )
    print("-" * 116)
    for row in summary:
        print(
            f"{row['order']:2d}  {row['slug']:22} {row['shape']:10} {row['len_mi']:6.3f} {row['exp_mi']:5.2f} "
            f"{row['pct_diff']:+5.1f}% {row['s0_off']:7.1f} {row['brg']:5.1f} {row['bldgs']:5d} "
            f"{row['xstr']:2d}/{row['xall']:<2d} {row['bl_segs']:3d} {row['size_kb']:6.1f}  "
            f"{'PASS' if row['ok'] else 'FAIL'}"
        )
    print("=" * 116)

    if all_errors:
        print("\nVALIDATION ERRORS:")
        for e in all_errors:
            print("  -", e)
        raise SystemExit(1)
    print(f"\nAll {len(summary)} corridor geo files extracted and validated successfully in {OUT_DIR}")


if __name__ == "__main__":
    main()
