"""Project the cached NYC slice into local meters and write the registers.

Coordinates in the normalized GeoJSON files are local easting/northing meters
relative to the Broome / Orchard centerline intersection. They are not
longitude and latitude. Godot conversion happens later, in one place.
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box, mapping, shape
from shapely.ops import nearest_points, unary_union

from crs_util import (
    INTERNATIONAL_FOOT_M,
    LOCAL_CRS,
    REJECTED_UTM,
    SOURCE_NATIVE_CRS,
    WGS84,
    crs_name,
    project_lonlat,
    project_lonlat_arrays,
    project_to_state_feet,
    state_feet_to_meters,
    to_godot,
    unproject,
    yaw_for_forward,
)
from geometry_ops import clean_polygonal, outward_unit, polygonal_parts

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "world" / "geography" / "raw"
NORM = ROOT / "world" / "geography" / "normalized"
SELECT_RADIUS_M = 95.0
SIDEWALK_HEIGHT_M = 0.1524
PROVISIONAL_HEIGHT_M = 11.0
SKYBRIDGE_CODE = 2110

BUSINESSES = [
    {
        "id": "lukes",
        "display_name": "Luke's NYC",
        "geocode_key": "lukes",
        "housenumber": "261",
        "street": "BROOME",
        "priority": "P0",
    },
    {
        "id": "bar_valentina",
        "display_name": "Bar Valentina",
        "geocode_key": "bar_valentina",
        "housenumber": "85",
        "street": "ORCHARD",
    },
    {
        "id": "sunday_to_sunday",
        "display_name": "Sunday to Sunday",
        "geocode_key": "sunday_to_sunday",
        "housenumber": "88",
        "street": "ORCHARD",
    },
    {
        "id": "dudleys",
        "display_name": "Dudley's",
        "geocode_key": "bar_valentina",
        "housenumber": "85",
        "street": "ORCHARD",
        "address_point": {"longitude": -73.9903664, "latitude": 40.7180802, "label": "OSM node Dudleys, 85 Orchard Street"},
    },
    {
        "id": "kallmeyer",
        "display_name": "Kallmeyer",
        "geocode_key": "kallmeyer_address",
        "housenumber": "83",
        "street": "ORCHARD",
    },
    {
        "id": "scarrs",
        "display_name": "Scarr's Pizza",
        "geocode_key": "scarrs",
        "housenumber": "35",
        "street": "ORCHARD",
    },
    {
        "id": "leisure_centre",
        "display_name": "Leisure Centre",
        "geocode_key": "leisure_centre",
        "housenumber": "48",
        "street": "HESTER",
    },
]


def _load_features(name: str) -> list[dict]:
    payload = json.loads((RAW / f"{name}.geojson").read_text())
    if isinstance(payload, dict):
        return payload.get("features") or []
    return payload


def _project_absolute(geom):
    def _fn(coords):
        east, north = project_lonlat_arrays(coords[:, 0], coords[:, 1])
        out = np.array(coords, copy=True)
        out[:, 0] = east
        out[:, 1] = north
        return out

    return shapely.transform(geom, _fn)


def _translate(geom, origin_e: float, origin_n: float):
    return shapely.transform(geom, lambda coords: np.column_stack((coords[:, 0] - origin_e, coords[:, 1] - origin_n)))


def _published_sources(business_id: str) -> list[dict]:
    catalog = {
        "dudleys": [
            {
                "name": "Dudley's website",
                "url": "https://www.dudleysnyc.com/",
                "retrieved_at": "2026-12-13",
                "claim": "85 Orchard Street, corner of Orchard and Broome.",
            },
            {
                "name": "OpenStreetMap",
                "url": "https://www.openstreetmap.org/node/3147863534",
                "license": "ODbL",
                "latitude": 40.7180802,
                "longitude": -73.9903664,
                "claim": "Node named Dudleys at 85 Orchard Street. Used only as an address point, not as building geometry.",
            },
        ],
        "bar_valentina": [
            {
                "name": "Bar Valentina website",
                "url": "https://barvalentinanyc.com/",
                "retrieved_at": "2026-12-13",
                "claim": "85 Orchard Street. Same street number Dudley's publishes.",
            }
        ],
        "kallmeyer": [
            {
                "name": "Kallmeyer website",
                "url": "https://kallmeyer.nyc/pages/contact-sub-store-info",
                "retrieved_at": "2026-12-13",
                "claim": "83 Orchard Street, New York, NY 10002.",
            },
            {
                "name": "OpenStreetMap",
                "url": "https://www.openstreetmap.org/node/12729319288",
                "license": "ODbL",
                "latitude": 40.7178508,
                "longitude": -73.9904843,
                "claim": "Node named Kallmeyer at 83 Orchard Street. Address point only.",
            },
        ],
    }
    return catalog.get(business_id, [])


def _published_note(business_id: str) -> str:
    notes = {
        "lukes": "CSCL left range 259-265 on Broome contains 261, and the footprint is on that side of the centerline.",
        "dudleys": "Dudley's own site and an OSM node place the business at 85 Orchard, on the corner with Broome. The marker is on the Orchard face of the shared corner footprint.",
        "bar_valentina": "Bar Valentina's site also publishes 85 Orchard Street. The marker uses that address. It is not a separately surveyed door from Dudley's.",
        "kallmeyer": "Kallmeyer's site publishes 83 Orchard Street. NYC PAD BIN 1005448 is the next building south of the corner BIN.",
        "sunday_to_sunday": "Placement uses the PAD geocode for the candidate address 88 Orchard Street. The business website was not checked.",
    }
    return notes.get(business_id, "")


def _street_key(value: str | None) -> str:
    parts = (value or "").upper().replace(".", " ").replace("-", " ").split()
    drop = {"STREET", "ST", "AVENUE", "AVE", "BOULEVARD", "BLVD", "PLACE", "PL", "ROAD", "RD", "LANE", "LN"}
    return " ".join(part for part in parts if part not in drop)


def _as_int(value):
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _building_id(props: dict) -> str:
    bin_value = _as_int(props.get("bin"))
    if bin_value and bin_value % 1000000 != 0:
        return f"bin:{bin_value}"
    doitt = _as_int(props.get("doitt_id"))
    if doitt is not None:
        return f"doitt:{doitt}"
    return f"object:{_as_int(props.get('objectid'))}"


def _height(props: dict) -> tuple[float, str, float | None]:
    raw = props.get("height_roof")
    try:
        feet = float(raw)
    except (TypeError, ValueError):
        feet = 0.0
    if feet > 0:
        return feet * INTERNATIONAL_FOOT_M, "nyc_height_roof_feet", feet
    return PROVISIONAL_HEIGHT_M, "provisional_missing_height_roof_11m", None


def _lines_named(features: list[dict], origin_e: float, origin_n: float, key: str) -> list[LineString]:
    lines = []
    for feature in features:
        props = feature.get("properties") or {}
        if _street_key(props.get("street_name") or props.get("full_street_name")) != key:
            continue
        geom = _translate(_project_absolute(shape(feature["geometry"])), origin_e, origin_n)
        if geom.geom_type == "LineString":
            lines.append(geom)
        elif geom.geom_type == "MultiLineString":
            lines.extend(list(geom.geoms))
    return lines


def _intersection_point(centerline_features: list[dict], hint_lon: float, hint_lat: float) -> tuple[float, float]:
    absolute = []
    for feature in centerline_features:
        props = feature.get("properties") or {}
        key = _street_key(props.get("street_name") or props.get("full_street_name"))
        if key not in {"BROOME", "ORCHARD"}:
            continue
        geom = _project_absolute(shape(feature["geometry"]))
        absolute.append((key, geom))
    broome = unary_union([geom for key, geom in absolute if key == "BROOME"])
    orchard = unary_union([geom for key, geom in absolute if key == "ORCHARD"])
    if broome.is_empty or orchard.is_empty:
        raise RuntimeError("Broome or Orchard centerline is missing from the CSCL extract.")
    cross = broome.intersection(orchard)
    hint_e, hint_n = project_lonlat(hint_lon, hint_lat)
    points = []
    if cross.is_empty:
        # Centerlines sometimes stop at the intersection box instead of crossing.
        points.append(broome.interpolate(broome.project(orchard.representative_point())))
        distance = broome.distance(orchard)
        if distance > 25:
            raise RuntimeError(f"Broome and Orchard centerlines do not meet (gap {distance:.1f} m).")
    elif cross.geom_type == "Point":
        points = [cross]
    elif cross.geom_type == "MultiPoint":
        points = list(cross.geoms)
    elif cross.geom_type == "GeometryCollection":
        points = [geom for geom in cross.geoms if geom.geom_type == "Point"]
        if not points:
            points = [cross.representative_point()]
    else:
        points = [cross.representative_point()]
    points.sort(key=lambda point: point.distance(Point(hint_e, hint_n)))
    return float(points[0].x), float(points[0].y)


def _range_contains(low, high, number: int) -> bool:
    try:
        lo = int(str(low).strip())
        hi = int(str(high).strip())
    except (TypeError, ValueError):
        return False
    if lo > hi:
        lo, hi = hi, lo
    if lo == 0 and hi == 0:
        return False
    # CSCL ranges are same-parity. 67-89 must not swallow even 88.
    if (lo % 2) == (hi % 2) and (number % 2) != (lo % 2):
        return False
    return lo <= number <= hi


def _left_of(line: LineString, point: Point) -> float:
    a = line.coords[0]
    b = line.coords[-1]
    return (b[0] - a[0]) * (point.y - a[1]) - (b[1] - a[1]) * (point.x - a[0])


def _choose_geocode(features: list[dict], spec: dict) -> dict | None:
    chosen = None
    for feature in features:
        props = feature.get("properties") or {}
        if props.get("borough") not in (None, "Manhattan"):
            continue
        label = f"{props.get('name') or ''} {props.get('label') or ''}".upper()
        street = (props.get("street") or "").upper()
        if spec.get("housenumber") and str(props.get("housenumber")) != spec["housenumber"]:
            continue
        if spec.get("street") and spec["street"] not in street and spec["street"] not in label:
            continue
        if spec.get("name_token") and spec["name_token"] not in label:
            continue
        chosen = feature
        break
    return chosen


def _address_evidence(centerlines: list[dict], origin_e: float, origin_n: float, number: int, street: str, building_point: Point) -> dict:
    matches = []
    for feature in centerlines:
        props = feature.get("properties") or {}
        if _street_key(props.get("street_name") or props.get("full_street_name")) != street:
            continue
        side = None
        if _range_contains(props.get("l_low_hn"), props.get("l_high_hn"), number):
            side = "left"
        elif _range_contains(props.get("r_low_hn"), props.get("r_high_hn"), number):
            side = "right"
        if side is None:
            continue
        geom = _translate(_project_absolute(shape(feature["geometry"])), origin_e, origin_n)
        line = geom if geom.geom_type == "LineString" else max(list(geom.geoms), key=lambda item: item.length)
        signed = _left_of(line, building_point)
        side_ok = (side == "left" and signed > 0) or (side == "right" and signed < 0)
        matches.append(
            {
                "physicalid": props.get("physicalid"),
                "full_street_name": props.get("full_street_name"),
                "side": side,
                "left_range": [props.get("l_low_hn"), props.get("l_high_hn")],
                "right_range": [props.get("r_low_hn"), props.get("r_high_hn")],
                "building_on_address_side": side_ok,
                "distance_m": round(float(line.distance(building_point)), 2),
                "streetwidth_raw": props.get("streetwidth"),
            }
        )
    matches.sort(key=lambda item: item["distance_m"])
    return {"matches": matches[:4], "confirmed": bool(matches and matches[0]["building_on_address_side"])}


def _storefront_edges(poly: Polygon, street: LineString, max_distance_m: float = 16.0) -> list[LineString]:
    edges = []
    coords = list(poly.exterior.coords)
    for index in range(len(coords) - 1):
        a = (float(coords[index][0]), float(coords[index][1]))
        b = (float(coords[index + 1][0]), float(coords[index + 1][1]))
        edge = LineString([a, b])
        if edge.length < 0.4 or edge.distance(street) > max_distance_m:
            continue
        normal = outward_unit(a, b)
        midpoint = edge.interpolate(0.5)
        nearest = street.interpolate(street.project(midpoint))
        toward = (nearest.x - midpoint.x, nearest.y - midpoint.y)
        length = math.hypot(*toward)
        if length < 1e-6:
            continue
        toward = (toward[0] / length, toward[1] / length)
        if normal[0] * toward[0] + normal[1] * toward[1] > 0.45:
            edges.append(edge)
    return edges


def _entrance(poly: Polygon, street: LineString, address_point: Point, sidewalks=None) -> dict | None:
    edges = _storefront_edges(poly, street)
    if not edges:
        return None
    target_edge = min(edges, key=lambda edge: edge.distance(address_point))
    located = target_edge.interpolate(target_edge.project(address_point))
    a, b = target_edge.coords[0], target_edge.coords[-1]
    normal = outward_unit((a[0], a[1]), (b[0], b[1]))
    east = float(located.x) + normal[0] * 0.75
    north = float(located.y) + normal[1] * 0.75
    if sidewalks is not None and not sidewalks.is_empty:
        stepped = _pull_onto_sidewalk(east, north, normal, sidewalks)
        east, north = float(stepped.x), float(stepped.y)
    godot = to_godot(east, north, SIDEWALK_HEIGHT_M)
    facing = to_godot(normal[0], normal[1], 0.0)
    flen = math.hypot(facing[0], facing[2])
    if flen > 0:
        facing = (facing[0] / flen, 0.0, facing[2] / flen)
    return {
        "east": east,
        "north": north,
        "godot": [round(v, 4) for v in godot],
        "facing_godot": [round(v, 4) for v in facing],
        "yaw": yaw_for_forward(facing[0], facing[2]),
        "edges": edges,
        "normal_east_north": normal,
    }


def _write_geojson(path: Path, features: list[dict], space: str) -> None:
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "coordinate_space": space,
                "note": "Horizontal coordinates are local meters, not longitude/latitude.",
                "features": features,
            },
            indent=2,
        )
    )


def _feature(geom, properties: dict) -> dict:
    return {"type": "Feature", "properties": properties, "geometry": mapping(geom)}


def normalize() -> dict:
    NORM.mkdir(parents=True, exist_ok=True)
    repairs: list[dict] = []
    geocodes = json.loads((RAW / "geocodes.json").read_text())
    lukes_features = (geocodes.get("lukes") or {}).get("features") or []
    lukes_feature = _choose_geocode(lukes_features, BUSINESSES[0])
    if lukes_feature is None:
        raise RuntimeError("261 Broome Street did not geocode in Manhattan.")
    hint_lon, hint_lat = lukes_feature["geometry"]["coordinates"][:2]
    centerline_features = _load_features("centerlines")
    origin_e, origin_n = _intersection_point(centerline_features, hint_lon, hint_lat)
    origin_lon, origin_lat = unproject(origin_e, origin_n)

    feet_e, feet_n = project_to_state_feet(origin_lon, origin_lat)
    feet_as_m = state_feet_to_meters(feet_e, feet_n)
    datum_residual_m = math.hypot(feet_as_m[0] - origin_e, feet_as_m[1] - origin_n)

    building_records = []
    building_features = []
    polygons_for_union = []
    ground_values = []
    for feature in _load_features("buildings"):
        props = feature.get("properties") or {}
        absolute = _project_absolute(shape(feature["geometry"]))
        local = _translate(absolute, origin_e, origin_n)
        if not local.intersects(Point(0, 0).buffer(SELECT_RADIUS_M)):
            continue
        parts = clean_polygonal(local, repairs, _building_id(props))
        if not parts:
            continue
        height_m, height_method, height_ft = _height(props)
        ground_ft = props.get("ground_elevation")
        try:
            ground_ft_value = float(ground_ft)
        except (TypeError, ValueError):
            ground_ft_value = None
        if ground_ft_value is not None:
            ground_values.append(ground_ft_value)
        feature_code = _as_int(props.get("feature_code"))
        record = {
            "building_id": _building_id(props),
            "bin": None if _building_id(props).startswith("doitt:") else _building_id(props).split(":")[1],
            "doitt_id": None if _as_int(props.get("doitt_id")) is None else str(_as_int(props.get("doitt_id"))),
            "base_bbl": props.get("base_bbl"),
            "mappluto_bbl": props.get("mappluto_bbl"),
            "name": props.get("name") or None,
            "feature_code": feature_code,
            "geom_source": props.get("geom_source"),
            "construction_year": _as_int(props.get("construction_year")),
            "last_status_type": props.get("last_status_type"),
            "height_roof_ft": height_ft,
            "height_m": round(height_m, 3),
            "height_method": height_method,
            "ground_elevation_ft": ground_ft_value,
            "extrude": feature_code != SKYBRIDGE_CODE,
            "part_count": len(parts),
            "footprint_area_m2": round(sum(part.area for part in parts), 2),
            "source": "nyc_building_footprints_5zhs-2jue",
        }
        record["bin"] = str(_as_int(props.get("bin"))) if _as_int(props.get("bin")) else None
        for index, part in enumerate(parts):
            polygons_for_union.append(part)
            part_id = record["building_id"] if len(parts) == 1 else f"{record['building_id']}:{index}"
            building_features.append(
                _feature(
                    part,
                    {
                        **record,
                        "part_id": part_id,
                        "part_index": index,
                    },
                )
            )
        building_records.append(record)

    if len(building_records) < 8:
        raise RuntimeError(f"Only {len(building_records)} buildings intersect the {SELECT_RADIUS_M:.0f} m radius.")

    ground_median = statistics.median(ground_values) if ground_values else None
    ground_span_m = None
    if ground_values:
        ground_span_m = (max(ground_values) - min(ground_values)) * INTERNATIONAL_FOOT_M
    # NAVD88 ground here spans about 8 feet and is stored in whole feet.
    # Sidewalk polygons have no elevation, so bases share y=0 unless the
    # slice is clearly sloped by more than 3 m.
    flatten = ground_span_m is None or ground_span_m <= 3.0
    for record in building_records:
        if flatten or record["ground_elevation_ft"] is None or ground_median is None:
            record["base_y_m"] = 0.0
            record["base_method"] = "flattened_to_reference_ground"
        else:
            record["base_y_m"] = round((record["ground_elevation_ft"] - ground_median) * INTERNATIONAL_FOOT_M, 3)
            record["base_method"] = "relative_to_median_ground_elevation"
        record["roof_y_m"] = round(record["base_y_m"] + record["height_m"], 3)
    for feature in building_features:
        match = next(item for item in building_records if item["building_id"] == feature["properties"]["building_id"])
        feature["properties"]["base_y_m"] = match["base_y_m"]
        feature["properties"]["base_method"] = match["base_method"]
        feature["properties"]["roof_y_m"] = match["roof_y_m"]

    building_union = unary_union(polygons_for_union)
    minx, miny, maxx, maxy = building_union.bounds
    clip = box(minx - 3.0, miny - 3.0, maxx + 3.0, maxy + 3.0)

    def _clipped_polygons(layer: str) -> list[Polygon]:
        parts = []
        for feature in _load_features(layer):
            local = _translate(_project_absolute(shape(feature["geometry"])), origin_e, origin_n)
            if not local.intersects(clip):
                continue
            clipped = local.intersection(clip)
            ident = f"{layer}:{feature.get('properties', {}).get('source_id') or feature.get('properties', {}).get('physicalid')}"
            parts.extend(clean_polygonal(clipped, repairs, ident))
        return parts

    road_parts = _clipped_polygons("roadbed")
    sidewalk_parts = _clipped_polygons("sidewalks")
    if not road_parts or not sidewalk_parts:
        raise RuntimeError("Roadbed or sidewalk polygons are missing inside the building extent.")
    near_origin = Point(0, 0).buffer(30)
    road_union = unary_union(road_parts)
    if road_union.intersection(near_origin).area < 80:
        raise RuntimeError("Roadbed polygons do not cover the intersection. The layer may be the wrong surface.")

    centerline_out = []
    broome_lines = _lines_named(centerline_features, origin_e, origin_n, "BROOME")
    orchard_lines = _lines_named(centerline_features, origin_e, origin_n, "ORCHARD")
    for feature in centerline_features:
        props = feature.get("properties") or {}
        local = _translate(_project_absolute(shape(feature["geometry"])), origin_e, origin_n)
        if not local.intersects(clip):
            continue
        kept = local.intersection(clip)
        centerline_out.append(
            _feature(
                kept,
                {
                    "physicalid": props.get("physicalid"),
                    "street_name": props.get("street_name"),
                    "full_street_name": props.get("full_street_name"),
                    "street_key": _street_key(props.get("street_name")),
                    "l_low_hn": props.get("l_low_hn"),
                    "l_high_hn": props.get("l_high_hn"),
                    "r_low_hn": props.get("r_low_hn"),
                    "r_high_hn": props.get("r_high_hn"),
                    "streetwidth_raw": props.get("streetwidth"),
                    "trafdirectory": props.get("trafdirectory") or props.get("trafdir"),
                    "borocode": props.get("boroughcode"),
                },
            )
        )

    locations = []
    entrance_edges = {}
    for spec in BUSINESSES:
        payload = geocodes.get(spec["geocode_key"]) or {}
        feature = _choose_geocode(payload.get("features") or [], spec)
        location = {
            "business_id": spec["id"],
            "display_name": spec["display_name"],
            "address": None,
            "building_id": None,
            "latitude": None,
            "longitude": None,
            "local_position": None,
            "entrance_position": None,
            "entrance_facing": None,
            "sources": [],
            "verification_status": "unresolved",
            "confidence": "unknown",
            "notes": "",
        }
        if feature is None:
            location["notes"] = "NYC GeoSearch did not return a Manhattan feature matching the address or name token. No coordinate was invented."
            locations.append(location)
            continue
        props = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"][:2]
        point_source = "nyc_geosearch"
        if spec.get("address_point"):
            lon = spec["address_point"]["longitude"]
            lat = spec["address_point"]["latitude"]
            point_source = spec["address_point"].get("label", "override")
        east, north = project_lonlat(lon, lat)
        local_point = Point(east - origin_e, north - origin_n)
        pad = ((props.get("addendum") or {}).get("pad") or {})
        bin_text = pad.get("bin")
        building_id = f"bin:{int(bin_text)}" if bin_text and str(bin_text).isdigit() else None
        record = next((item for item in building_records if item["building_id"] == building_id), None)
        in_extent = local_point.within(clip) or (record is not None)
        location.update(
            {
                "address": props.get("label"),
                "latitude": lat,
                "longitude": lon,
                "local_position": [round(to_godot(local_point.x, local_point.y, 0.0)[0], 3), 0.0, round(to_godot(local_point.x, local_point.y, 0.0)[2], 3)],
                "sources": [
                    {
                        "name": "NYC GeoSearch / PAD",
                        "url": "https://geosearch.planninglabs.nyc/",
                        "query": payload.get("query"),
                        "gid": props.get("gid"),
                        "match_type": props.get("match_type"),
                        "pad_bin": bin_text,
                        "pad_bbl": pad.get("bbl"),
                        "retrieved_from": "world/geography/raw/geocodes.json",
                    }
                ],
            }
        )
        if not in_extent or record is None:
            location["verification_status"] = "out_of_scope"
            location["confidence"] = "medium" if props.get("housenumber") else "low"
            location["building_id"] = building_id
            location["notes"] = "Address geocoded, but its footprint is outside the milestone intersection slice. Not instantiated."
            locations.append(location)
            continue
        location["building_id"] = record["building_id"]
        poly = unary_union(
            [
                shape(item["geometry"])
                for item in building_features
                if item["properties"]["building_id"] == record["building_id"]
            ]
        )
        street_name = spec.get("street")
        street_lines = broome_lines if street_name == "BROOME" else orchard_lines if street_name == "ORCHARD" else []
        street = unary_union(street_lines) if street_lines else None
        evidence = {}
        if spec.get("housenumber") and street_name:
            evidence = _address_evidence(centerline_features, origin_e, origin_n, int(spec["housenumber"]), street_name, poly.representative_point())
            location["address_range_evidence"] = evidence
        footprint = poly if poly.geom_type == "Polygon" else max(polygonal_parts(poly), key=lambda item: item.area)
        sidewalk_union = unary_union(sidewalk_parts)
        entrance = _entrance(footprint, street, local_point, sidewalk_union) if street is not None else None
        if entrance is None:
            location["verification_status"] = "estimated"
            location["confidence"] = "low"
            location["notes"] = "Footprint is inside the slice, but no street-facing edge could be tied to the named street."
        else:
            location["entrance_position"] = entrance["godot"]
            location["entrance_facing"] = entrance["facing_godot"]
            location["verification_status"] = "estimated"
            location["confidence"] = "medium" if evidence.get("confirmed") else "low"
            entrance_edges[spec["id"]] = {
                "building_id": record["building_id"],
                "edge_coords": [
                    [[round(float(x), 4), round(float(y), 4)] for x, y in edge.coords]
                    for edge in entrance["edges"]
                ],
            }
            location["notes"] = (
                "Building BIN comes from NYC PAD via GeoSearch. "
                "The entrance marker is the footprint edge that faces the named street and is nearest the address point, "
                "moved outward onto the sidewalk. The door itself was not surveyed. "
                + _published_note(spec["id"])
            )
            location["sources"].extend(_published_sources(spec["id"]))
        locations.append(location)

    # Stable spawn: beside Luke's entrance when that entrance exists, otherwise a sidewalk point near the origin.
    lukes = next(item for item in locations if item["business_id"] == "lukes")
    spawn = _spawn_from_entrance(lukes, unary_union(sidewalk_parts), building_union)

    extent = {
        "select_radius_m": SELECT_RADIUS_M,
        "local_bounds_east_north_m": {
            "min_east": round(minx, 3),
            "min_north": round(miny, 3),
            "max_east": round(maxx, 3),
            "max_north": round(maxy, 3),
            "width_east_m": round(maxx - minx, 3),
            "depth_north_m": round(maxy - miny, 3),
        },
        "building_count": len(building_records),
        "corner_policy": "Buildings intersecting a 95 m radius are kept as complete footprints, so the bbox can exceed the radius.",
    }

    origin_doc = {
        "crs_epsg": LOCAL_CRS,
        "crs_name": crs_name(LOCAL_CRS),
        "crs_reason": (
            "NYC building footprints are surveyed in EPSG:2263 (NAD83 / New York Long Island, US survey feet). "
            "EPSG:32118 is that state-plane projection in meters. "
            f"EPSG:26918 ({crs_name(REJECTED_UTM)}) was the proposed candidate and would have been metrically fine "
            "at this scale, but it is a different projection from the city survey."
        ),
        "rejected_candidate_crs": REJECTED_UTM,
        "source_native_crs": SOURCE_NATIVE_CRS,
        "api_horizontal_crs": WGS84,
        "units": "meters",
        "godot_axes": {"+X": "east", "+Y": "up", "-Z": "north"},
        "origin": {
            "name": "Intersection of Broome Street and Orchard Street centerlines",
            "method": "Intersection of CSCL centerline geometries whose street name is Broome or Orchard, nearest the NYC GeoSearch point for 261 Broome Street.",
            "easting_m": origin_e,
            "northing_m": origin_n,
            "longitude": origin_lon,
            "latitude": origin_lat,
        },
        "formula": {
            "local_east_m": "easting_m - origin.easting_m",
            "local_north_m": "northing_m - origin.northing_m",
            "godot_x": "local_east_m",
            "godot_y": "height_above_reference_ground_m",
            "godot_z": "-(local_north_m)",
        },
        "inverse": {
            "local_east_m": "godot_x",
            "local_north_m": "-godot_z",
            "easting_m": "origin.easting_m + godot_x",
            "northing_m": "origin.northing_m - godot_z",
            "longitude_latitude": "inverse of EPSG:32118",
        },
        "state_plane_agreement_m": round(datum_residual_m, 4),
        "state_plane_agreement_note": (
            "Origin converted WGS84 -> EPSG:32118 compared with WGS84 -> EPSG:2263 converted by the US survey foot. "
            "A sub-centimeter residual means the meter projection matches the native state plane."
        ),
        "reference_ground": {
            "source": "Median NYC building ground_elevation in this slice, NAVD88 feet.",
            "median_ground_elevation_ft": ground_median,
            "span_m": None if ground_span_m is None else round(ground_span_m, 3),
            "flattened": flatten,
            "local_y": 0.0,
            "assumption": (
                "Building bases share y=0. Recorded NAVD88 ground elevations differ by only a few feet "
                "across the slice and the planimetric sidewalks have no height, so a sloped grade is not modeled. "
                "Each building's ground_elevation_ft remains in the register."
                if flatten
                else "Building bases use ground elevation relative to the slice median."
            ),
        },
        "vertical": {
            "height_source": "NYC Building Footprints height_roof, feet above ground elevation.",
            "feet_to_meters": INTERNATIONAL_FOOT_M,
            "provisional_height_m": PROVISIONAL_HEIGHT_M,
            "sidewalk_height_m": SIDEWALK_HEIGHT_M,
            "sidewalk_height_basis": "Estimated 6 inch NYC curb. Not a surveyed per-block measurement. Crossings are sloped so the curb does not block a pedestrian.",
            "road_height_m": 0.0,
        },
        "player_spawn": spawn,
        "extent": extent,
    }

    _write_geojson(NORM / "buildings.geojson", building_features, "local_east_north_meters")
    _write_geojson(NORM / "roadbed.geojson", [_feature(part, {"class": "roadbed"}) for part in road_parts], "local_east_north_meters")
    _write_geojson(NORM / "sidewalks.geojson", [_feature(part, {"class": "sidewalk"}) for part in sidewalk_parts], "local_east_north_meters")
    _write_geojson(NORM / "centerlines.geojson", centerline_out, "local_east_north_meters")
    (NORM / "entrance_edges.json").write_text(json.dumps(entrance_edges, indent=2))
    (NORM / "repairs.json").write_text(json.dumps(repairs, indent=2))
    (ROOT / "world" / "geography" / "WORLD_ORIGIN.json").write_text(json.dumps(origin_doc, indent=2))
    (ROOT / "world" / "geography" / "BUILDING_REGISTER.json").write_text(json.dumps({"buildings": building_records}, indent=2))
    (ROOT / "world" / "geography" / "LOCATION_REGISTER.json").write_text(json.dumps({"locations": locations}, indent=2))
    _draw_reference(
        building_features,
        road_parts,
        sidewalk_parts,
        centerline_out,
        locations,
        ROOT / "docs" / "world" / "screenshots" / "v01_overhead_geographic_reference.png",
    )
    manifest_path = ROOT / "world" / "geography" / "SOURCE_MANIFEST.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        manifest["supplementary_points"] = [
            {
                "name": "OpenStreetMap POI nodes",
                "license": "Open Database License (ODbL)",
                "attribution": "© OpenStreetMap contributors",
                "url": "https://www.openstreetmap.org/copyright",
                "use": "Address points for Dudley's and Kallmeyer only. No OSM geometry was merged into footprints, roads or sidewalks.",
                "nodes": ["3147863534", "12729319288"],
            }
        ]
        manifest["not_used"] = [
            item for item in manifest.get("not_used", []) if item.get("name") != "OpenStreetMap"
        ]
        manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"Buildings {len(building_records)}; extent {extent['local_bounds_east_north_m']}")
    print(f"Origin {origin_lat:.7f}, {origin_lon:.7f}; ground flatten={flatten} span_m={ground_span_m}")
    for location in locations:
        print(f"  {location['business_id']}: {location['verification_status']} {location['confidence']} {location.get('building_id')}")
    return origin_doc


def _pull_onto_sidewalk(east: float, north: float, normal: tuple[float, float], sidewalks):
    point = Point(east, north)
    if sidewalks.covers(point):
        return point
    for step in (0.35, 0.7, 1.05, 1.4, 1.8):
        candidate = Point(east + normal[0] * step, north + normal[1] * step)
        if sidewalks.covers(candidate):
            return candidate
    if point.distance(sidewalks) <= 1.8:
        return nearest_points(point, sidewalks)[1]
    return point


def _spawn_from_entrance(lukes: dict, sidewalks, buildings) -> dict:
    entrance = lukes.get("entrance_position")
    facing = lukes.get("entrance_facing")
    if entrance and facing:
        # Move along the facade so the player stands beside the door.
        east = entrance[0]
        north = -entrance[2]
        nx, nz = facing[0], facing[2]
        normal_east, normal_north = nx, -nz
        tangent = (-normal_north, normal_east)
        for distance in (2.5, 3.5, 1.6, 5.0):
            for sign in (1.0, -1.0):
                candidate = Point(
                    east + tangent[0] * distance * sign + normal_east * 0.6,
                    north + tangent[1] * distance * sign + normal_north * 0.6,
                )
                if sidewalks.covers(candidate) and buildings.distance(candidate) > 1.0:
                    return _spawn_doc(candidate, f"sidewalk beside the estimated Luke's entrance, {distance:.1f} m along the facade")
    # Fallback: a sidewalk sample near the origin, clear of buildings.
    for radius in (6, 10, 14, 18):
        for angle in range(0, 360, 15):
            rad = math.radians(angle)
            candidate = Point(math.cos(rad) * radius, math.sin(rad) * radius)
            if sidewalks.covers(candidate) and buildings.distance(candidate) > 1.0:
                return _spawn_doc(candidate, "sidewalk sample near the intersection; Luke's entrance offset was not on the sidewalk")
    raise RuntimeError("No sidewalk point near the intersection is clear of buildings.")


def _spawn_doc(point: Point, method: str) -> dict:
    # Face the intersection.
    dx = -point.x
    dz = point.y  # godot z of the direction toward origin: to_godot(dx_east, dx_north) z = -dx_north, dx_north = -point.y, so z = point.y
    # Direction toward origin in east/north is (-point.x, -point.y).
    # Godot direction: x = -point.x, z = -(-point.y) = point.y.
    length = math.hypot(-point.x, point.y)
    if length < 1e-6:
        forward = (0.0, 0.0, -1.0)
    else:
        forward = (-point.x / length, 0.0, point.y / length)
    godot = to_godot(point.x, point.y, SIDEWALK_HEIGHT_M)
    return {
        "position_godot": [round(godot[0], 4), round(godot[1], 4), round(godot[2], 4)],
        "forward_godot": [round(v, 4) for v in forward],
        "rotation_y": round(yaw_for_forward(forward[0], forward[2]), 6),
        "surface": "sidewalk",
        "surface_y_m": SIDEWALK_HEIGHT_M,
        "method": method,
    }


def _draw_reference(buildings, roads, sidewalks, centerlines, locations, path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    geoms = [shape(feature["geometry"]) for feature in buildings]
    geoms.extend(roads)
    geoms.extend(sidewalks)
    bounds = unary_union(geoms).bounds
    minx, miny, maxx, maxy = bounds
    ppm = 7.0
    pad = 70
    width = int((maxx - minx) * ppm) + pad * 2
    height = int((maxy - miny) * ppm) + pad * 2
    image = Image.new("RGB", (width, height), (28, 32, 36))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()

    def conv(x, y):
        return (pad + (x - minx) * ppm, pad + (maxy - y) * ppm)

    def paint(poly, fill, outline=None):
        if poly.geom_type == "Polygon":
            draw.polygon([conv(x, y) for x, y in poly.exterior.coords], fill=fill, outline=outline)
        elif poly.geom_type == "MultiPolygon":
            for part in poly.geoms:
                paint(part, fill, outline)

    for poly in sidewalks:
        paint(poly, (150, 146, 138))
    for poly in roads:
        paint(poly, (58, 62, 68))
    for feature in buildings:
        paint(shape(feature["geometry"]), (92, 96, 102), (40, 42, 46))
    for feature in centerlines:
        geom = shape(feature["geometry"])
        lines = [geom] if geom.geom_type == "LineString" else list(getattr(geom, "geoms", []))
        color = (240, 200, 80) if feature["properties"].get("street_key") in {"BROOME", "ORCHARD"} else (120, 140, 160)
        for line in lines:
            draw.line([conv(x, y) for x, y in line.coords], fill=color, width=2)
    ox, oy = conv(0, 0)
    draw.ellipse((ox - 5, oy - 5, ox + 5, oy + 5), fill=(220, 70, 60))
    for location in locations:
        if location.get("verification_status") == "out_of_scope" or not location.get("entrance_position"):
            continue
        ex, _ey, ez = location["entrance_position"]
        px, py = conv(ex, -ez)
        draw.rectangle((px - 4, py - 4, px + 4, py + 4), outline=(255, 176, 64))
        draw.text((px + 6, py - 6), location["business_id"], fill=(255, 210, 140), font=font)
    # North arrow and scale. Local +north is up in this image.
    draw.line((pad, height - 36, pad, height - 78), fill=(240, 240, 240), width=2)
    draw.polygon([(pad, height - 84), (pad - 5, height - 72), (pad + 5, height - 72)], fill=(240, 240, 240))
    draw.text((pad + 8, height - 84), "N", fill=(240, 240, 240), font=font)
    scale_m = 20
    draw.line((pad, height - 24, pad + scale_m * ppm, height - 24), fill=(240, 240, 240), width=3)
    draw.text((pad, height - 20), "20 m", fill=(240, 240, 240), font=font)
    draw.text((pad, 12), "V01 geographic reference — NYC footprints, planimetric roadbed and sidewalks", fill=(235, 235, 235), font=font)
    draw.text((pad, 28), "Python preview of source geometry. Not a Godot render. North is up. Origin is the centerline intersection.", fill=(190, 190, 190), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def main() -> None:
    normalize()


if __name__ == "__main__":
    main()
