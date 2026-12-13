"""Download the Broome / Orchard slice from NYC Open Data and cache it raw.

The network step is skipped when raw files already exist, unless --fetch is
passed. Gameplay never calls this module.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from crs_util import LOCAL_CRS, SOURCE_NATIVE_CRS, project_lonlat

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "world" / "geography" / "raw"
USER_AGENT = "scammer-rpg-world-pipeline/1.0 (local geographic cache; contact via repository owner)"
FETCH_RADIUS_M = 220.0

DATASETS = {
    "buildings": {
        "socrata_id": "5zhs-2jue",
        "name": "NYC Building Footprints",
        "page": "https://data.cityofnewyork.us/City-Government/Building-Footprints/5zhs-2jue",
        "documentation": "https://github.com/CityOfNewYork/nyc-geo-metadata/blob/master/Metadata/Metadata_BuildingFootprints.md",
        "native_crs": SOURCE_NATIVE_CRS,
        "agency": "Office of Technology and Innovation (OTI)",
    },
    "sidewalks": {
        "socrata_id": "52n9-sdep",
        "name": "NYC Planimetric Database: Sidewalk",
        "page": "https://data.cityofnewyork.us/City-Government/NYC-Planimetric-Database-Sidewalk/52n9-sdep",
        "documentation": "https://github.com/CityOfNewYork/nyc-planimetrics/blob/master/Capture_Rules.md",
        "native_crs": SOURCE_NATIVE_CRS,
        "agency": "Office of Technology and Innovation (OTI)",
    },
    "roadbed": {
        "socrata_id": "i36f-5ih7",
        "name": "NYC Planimetric Database: Roadbed",
        "page": "https://data.cityofnewyork.us/Transportation/NYC-Planimetric-Database-Roadbed/i36f-5ih7",
        "documentation": "https://github.com/CityOfNewYork/nyc-planimetrics/blob/master/Capture_Rules.md",
        "native_crs": SOURCE_NATIVE_CRS,
        "agency": "Office of Technology and Innovation (OTI)",
    },
    "centerlines": {
        "socrata_id": "inkn-q76z",
        "name": "NYC Street Centerline (CSCL)",
        "page": "https://data.cityofnewyork.us/City-Government/Centerline/inkn-q76z",
        "documentation": "https://data.cityofnewyork.us/api/views/inkn-q76z/files/4cff63bb-aeb0-4ca3-adb5-d6027dc133d5",
        "native_crs": SOURCE_NATIVE_CRS,
        "agency": "Office of Technology and Innovation (OTI)",
        "selection_note": (
            "The task names NYC LION. The LION portal entry 2v4z-66xt is a citywide "
            "file, not an extent query. CSCL is the maintained street centerline with "
            "names, address ranges, traffic direction and street width, so it is the "
            "centerline source for this slice. LION geometry is not merged with it."
        ),
    },
}

GEOCODE_QUERIES = [
    ("intersection_search", "Orchard Street & Broome Street, Manhattan, New York"),
    ("lukes", "261 Broome Street, Manhattan, New York"),
    ("bar_valentina", "85 Orchard Street, Manhattan, New York"),
    ("sunday_to_sunday", "88 Orchard Street, Manhattan, New York"),
    ("scarrs", "35 Orchard Street, Manhattan, New York"),
    ("leisure_centre", "48 Hester Street, Manhattan, New York"),
    ("dudleys", "Dudley's Orchard Street Manhattan New York"),
    ("kallmeyer", "Kallmeyer Orchard Street Manhattan New York"),
    ("kallmeyer_address", "83 Orchard Street, Manhattan, New York"),
]


def _session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    return session


def _get_json(session: requests.Session, url: str, params: dict | None = None, timeout: int = 120):
    last_error = None
    for attempt in range(4):
        try:
            response = session.get(url, params=params, timeout=timeout)
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(2.0 * (attempt + 1))
                last_error = f"HTTP {response.status_code}"
                continue
            response.raise_for_status()
            return response, response.json()
        except (requests.RequestException, json.JSONDecodeError) as exc:
            last_error = str(exc)
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def _feature_count(payload) -> int:
    if isinstance(payload, dict):        return len(payload.get("features") or [])
    if isinstance(payload, list):
        return len(payload)
    return 0


def _within_box(north: float, west: float, south: float, east: float) -> str:
    return f"within_box(the_geom, {north:.7f}, {west:.7f}, {south:.7f}, {east:.7f})"


def _bbox_from_seed(longitude: float, latitude: float, radius_m: float) -> dict:
    easting, northing = project_lonlat(longitude, latitude)
    # A lon/lat box that contains the projected square. 1.4 degrees of padding
    # over the meter radius covers axis alignment of the state plane.
    pad = radius_m * 1.35
    corners = [
        (easting - pad, northing - pad),
        (easting - pad, northing + pad),
        (easting + pad, northing - pad),
        (easting + pad, northing + pad),
    ]
    from crs_util import unproject

    lons, lats = [], []
    for e, n in corners:
        lon, lat = unproject(e, n)
        lons.append(lon)
        lats.append(lat)
    return {
        "west": min(lons),
        "east": max(lons),
        "south": min(lats),
        "north": max(lats),
        "seed_longitude": longitude,
        "seed_latitude": latitude,
        "radius_m": radius_m,
    }


def _pick_seed(geocodes: dict) -> tuple[float, float, str]:
    for key in ("lukes", "intersection_search"):
        features = (geocodes.get(key) or {}).get("features") or []
        for feature in features:
            borough = (feature.get("properties") or {}).get("borough")
            coords = (feature.get("geometry") or {}).get("coordinates")
            if borough == "Manhattan" and coords and len(coords) >= 2:
                return float(coords[0]), float(coords[1]), key
    raise RuntimeError("GeoSearch did not return a Manhattan seed point for Broome / Orchard.")


def fetch(force: bool = False) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    session = _session()
    geocode_path = RAW / "geocodes.json"
    if geocode_path.exists() and not force:
        geocodes = json.loads(geocode_path.read_text())
    else:
        geocodes = {}
    missing = [(key, text) for key, text in GEOCODE_QUERIES if force or key not in geocodes]
    for key, text in missing:
        response, payload = _get_json(
            session,
            "https://geosearch.planninglabs.nyc/v2/search",
            {"text": text},
        )
        geocodes[key] = {
            "query": text,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "url": response.url,
            "features": payload.get("features") or [],
        }
        time.sleep(0.2)
    if missing:
        geocode_path.write_text(json.dumps(geocodes, indent=2))

    longitude, latitude, seed_key = _pick_seed(geocodes)
    bbox = _bbox_from_seed(longitude, latitude, FETCH_RADIUS_M)
    where = _within_box(bbox["north"], bbox["west"], bbox["south"], bbox["east"])
    sources = []
    for key, spec in DATASETS.items():
        destination = RAW / f"{key}.geojson"
        meta_path = RAW / f"{key}.meta.json"
        if destination.exists() and not force:
            payload = json.loads(destination.read_text())
            meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            sources.append(meta | {"feature_count": _feature_count(payload), "cache": "reused"})
            continue
        url = f"https://data.cityofnewyork.us/resource/{spec['socrata_id']}.geojson"
        response, payload = _get_json(session, url, {"$where": where, "$limit": 5000})
        count = _feature_count(payload)
        if count >= 5000:
            raise RuntimeError(f"{key} hit the 5000-row page limit; narrow the box before continuing.")
        if count == 0:
            raise RuntimeError(f"{key} returned no features for {where}")
        destination.write_text(json.dumps(payload))
        meta = {
            "id": key,
            "name": spec["name"],
            "socrata_id": spec["socrata_id"],
            "page": spec["page"],
            "documentation": spec["documentation"],
            "agency": spec["agency"],
            "license": (
                "NYC Open Data. The Socrata license field on this dataset is empty. "
                "Use is governed by the NYC Terms of Use "
                "(https://www.nyc.gov/home/terms-of-use.page). "
                "Attribute the City of New York, Office of Technology and Innovation."
            ),
            "native_crs": spec["native_crs"],
            "api_crs": "EPSG:4326",
            "working_crs": LOCAL_CRS,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "request_url": response.url,
            "http_date": response.headers.get("Date"),
            "bbox_wgs84": bbox,
            "where": where,
            "feature_count": count,
            "raw_path": str(destination.relative_to(ROOT)),
            "notes": [spec["selection_note"]] if spec.get("selection_note") else [],
        }
        meta_path.write_text(json.dumps(meta, indent=2))
        sources.append(meta)
        time.sleep(0.3)

    manifest = {
        "task_id": "SCM-M01-WORLD",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "seed": {"longitude": longitude, "latitude": latitude, "geocode_key": seed_key},
        "fetch_bbox_wgs84": bbox,
        "fetch_radius_m": FETCH_RADIUS_M,
        "gameplay_network_access": False,
        "sources": sources,
        "geocodes_path": str(geocode_path.relative_to(ROOT)),
        "not_used": [
            {
                "name": "OpenStreetMap",
                "reason": "Official NYC polygons and NYC GeoSearch covered footprints, streets and the address points used here. OSM geometry was not merged.",
            },
            {
                "name": "NYC LION bulk file",
                "portal_id": "2v4z-66xt",
                "url": "https://www.nyc.gov/content/planning/pages/resources/datasets/lion",
                "reason": "Bulk citywide file. CSCL centerline (inkn-q76z) supplies the same street names, ranges and topology for the clipped extent.",
            },
        ],
    }
    manifest_path = ROOT / "world" / "geography" / "SOURCE_MANIFEST.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"Fetched {sum(s['feature_count'] for s in sources)} features across {len(sources)} layers.")
    print(f"Seed {seed_key} {longitude:.6f}, {latitude:.6f}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", help="Download again even if the raw cache exists.")
    args = parser.parse_args()
    fetch(force=args.fetch)


if __name__ == "__main__":
    main()
