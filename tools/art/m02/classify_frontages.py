"""Classify every footprint edge of the 71-building slice.

Geographic polygons stay in east/north meters. Nothing in this file writes
back to the source GeoJSON. Outward normals are chosen by a point test
against the polygon, not by assuming ring winding.

Party walls are edges whose outward probe lands in a neighboring footprint.
Street walls are edges whose outward probe lands in the surveyed roadbed or
sidewalk. Everything else is an exposed side, a rear, or a courtyard hole.
Long edges are split where that answer changes.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[3]
GEO = ROOT / "world" / "geography"
OUT = ROOT / "world" / "buildings" / "generated" / "m02"
BUSINESS_SHOP = {
    "lukes": "shop_green",
    "bar_valentina": "shop_burgundy",
    "dudleys": "shop_black",
    "sunday_to_sunday": "shop_cream",
    "kallmeyer": "shop_navy",
}
BRICKS = ("brick_red", "brick_brown", "brick_buff", "brick_dark")
SHOPS = ("shop_green", "shop_burgundy", "shop_navy", "shop_black", "shop_cream")


def _ring(coords) -> list[tuple[float, float]]:
    points = [(float(x), float(y)) for x, y in coords]
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    return points


def _unit2(vector: np.ndarray) -> np.ndarray:
    scale = float(np.linalg.norm(vector))
    if scale < 1e-9:
        return vector
    return vector / scale


def outward_normal(a: np.ndarray, b: np.ndarray, polygon: Polygon) -> np.ndarray:
    tangent = _unit2(b - a)
    left = np.array([-tangent[1], tangent[0]], dtype=np.float64)
    mid = (a + b) * 0.5
    for distance in (0.2, 0.08, 0.45):
        left_in = polygon.covers(Point(mid + left * distance))
        right_in = polygon.covers(Point(mid - left * distance))
        if left_in and not right_in:
            return -left
        if right_in and not left_in:
            return left
    # Degenerate sliver. Prefer the side that leaves the polygon sooner.
    left_dist = polygon.boundary.distance(Point(mid + left))
    right_dist = polygon.boundary.distance(Point(mid - left))
    return left if left_dist > right_dist else -left


def _party(mid, outward, host: int, shapes: list[Polygon], tree: STRtree):
    # The probe has to land in the neighbor AND the edge has to lie on that
    # neighbor. A 0.45 m probe at a corner can enter the next building
    # without this edge being the shared wall; hiding it then leaves a gap
    # nobody else draws.
    here = Point(float(mid[0]), float(mid[1]))
    for distance in (0.2, 0.45):
        probe = Point(mid + outward * distance)
        for hit in tree.query(probe):
            index = int(hit)
            if index == host:
                continue
            shape = shapes[index]
            if shape.covers(probe) and shape.boundary.distance(here) <= 0.30:
                return index
    return None


def _street(mid, outward, roads: Polygon, sidewalks: Polygon) -> bool:
    for distance in (0.7, 1.6, 4.0, 9.0):
        probe = Point(*(mid + outward * distance))
        if roads.covers(probe) or sidewalks.covers(probe):
            return True
    return False


def _clearance(mid, outward, host: int, shapes, tree) -> float:
    for distance in np.arange(0.4, 14.0, 0.4):
        probe = Point(*(mid + outward * float(distance)))
        for hit in tree.query(probe):
            index = int(hit)
            if index != host and shapes[index].covers(probe):
                return float(distance)
    return 14.0


def _split(a, b, classify) -> list[tuple]:
    length = float(np.linalg.norm(b - a))
    if length < 1.25:
        kind, neighbor = classify((a + b) * 0.5)
        return [(a, b, kind, neighbor)]
    steps = max(2, int(length / 0.8))
    samples = []
    for i in range(steps + 1):
        t = i / steps
        point = a * (1 - t) + b * t
        kind, neighbor = classify(point)
        samples.append((point, kind, neighbor))
    # A shared corner vertex is not a party wall. If only the endpoint
    # touches the neighbor, keep the class of the sample just inside the edge.
    if (samples[0][1], samples[0][2]) != (samples[1][1], samples[1][2]):
        samples[0] = (samples[0][0], samples[1][1], samples[1][2])
    if (samples[-1][1], samples[-1][2]) != (samples[-2][1], samples[-2][2]):
        samples[-1] = (samples[-1][0], samples[-2][1], samples[-2][2])
    runs = [[samples[0]]]
    for sample in samples[1:]:
        previous = runs[-1][-1]
        if sample[1] != previous[1] or sample[2] != previous[2]:
            # Do not seed the new run with the previous class. That label
            # was sticking to the rest of the edge and hiding whole facades.
            runs.append([sample])
        else:
            runs[-1].append(sample)
    segments = []
    cursor = a
    for run in runs:
        end = run[-1][0]
        kind, neighbor = run[0][1], run[0][2]
        if float(np.linalg.norm(end - cursor)) < 0.35 and segments:
            previous = segments[-1]
            segments[-1] = (previous[0], end, previous[2], previous[3])
            cursor = end
            continue
        segments.append((cursor, end, kind, neighbor))
        cursor = end
    if not segments:
        kind, neighbor = classify((a + b) * 0.5)
        return [(a, b, kind, neighbor)]
    segments[0] = (a, segments[0][1], segments[0][2], segments[0][3])
    segments[-1] = (segments[-1][0], b, segments[-1][2], segments[-1][3])
    return segments


def _fit_floors(height: float, archetype: str) -> dict:
    notes = []
    if height < 6.5:
        return {
            "ground_height_m": round(height, 3),
            "upper_floors": 0,
            "upper_floor_height_m": 0.0,
            "floor_notes": ["single_storey_envelope"],
        }
    if archetype == "commercial_loft":
        ground_target, upper_target = 4.2, 3.3
    elif archetype == "exception":
        ground_target, upper_target = 3.6, 3.2
    else:
        ground_target, upper_target = 3.7, 3.0
    ground = min(4.5, max(3.2, min(ground_target, height * 0.34)))
    remaining = height - ground
    count = max(1, int(round(remaining / upper_target)))
    floor_h = remaining / count
    while floor_h > 3.45 and count < 14:
        count += 1
        floor_h = remaining / count
    while floor_h < 2.6 and count > 1:
        count -= 1
        floor_h = remaining / count
    if floor_h < 2.6 or floor_h > 3.45:
        notes.append(f"upper_floor_fitted_to_envelope_{floor_h:.2f}m")
    # Roof deck stays on the registered height. Parapet is trim above it.
    drift = abs(ground + count * floor_h - height)
    if drift > 0.02:
        notes.append(f"height_residual_{drift:.3f}m")
    return {
        "ground_height_m": round(ground, 3),
        "upper_floors": count,
        "upper_floor_height_m": round(floor_h, 3),
        "floor_notes": notes,
    }


def _archetype(edges: list[dict], height: float, year: int, area: float) -> tuple[str, str]:
    street = [edge for edge in edges if edge["class"] == "street"]
    lengths = [edge["length_m"] for edge in street]
    longest = max(lengths) if lengths else 0.0
    if year >= 1990 or height > 40 or area > 1500:
        return "exception", "year_height_or_area_outside_tenement_pattern"
    if not street:
        return "exception", "no_street_frontage"
    meaningful = [edge for edge in street if edge["length_m"] >= 4.0]
    names = {edge["street_name"] for edge in meaningful if edge["street_name"]}
    # A corner needs two real frontages. A 0.3 m chamfer, or two jogs on the
    # same street, is not a second storefront.
    different_directions = False
    if len(meaningful) >= 2:
        first = meaningful[0]["outward_en"]
        for other in meaningful[1:]:
            dot = first[0] * other["outward_en"][0] + first[1] * other["outward_en"][1]
            if dot < 0.45:
                different_directions = True
    if len(meaningful) >= 2 and (len(names) >= 2 or (not names and different_directions)):
        return "corner_mixed_use", ""
    if longest < 6.2 or height < 8.0:
        return "narrow_tenement", ""
    if longest >= 16 and height >= 16:
        return "commercial_loft", ""
    if longest < 7.6 and height < 14:
        return "residential_tenement", ""
    return "midblock_mixed_use", ""


def _street_name(mid, outward, tangent, lines) -> str | None:
    best = None
    best_distance = 28.0
    for line, name, direction in lines:
        if abs(float(np.dot(direction, tangent))) < 0.62:
            continue
        distance = line.distance(Point(mid))
        if distance >= best_distance:
            continue
        projected = line.interpolate(line.project(Point(mid)))
        vector = np.array([projected.x - mid[0], projected.y - mid[1]])
        scale = float(np.linalg.norm(vector))
        if scale < 0.05 or float(np.dot(vector / scale, outward)) > 0.25:
            best = name
            best_distance = distance
    return best


def _load():
    buildings = json.loads((GEO / "normalized" / "buildings.geojson").read_text())
    roads = json.loads((GEO / "normalized" / "roadbed.geojson").read_text())
    sidewalks = json.loads((GEO / "normalized" / "sidewalks.geojson").read_text())
    centerlines = json.loads((GEO / "normalized" / "centerlines.geojson").read_text())
    register = json.loads((GEO / "BUILDING_REGISTER.json").read_text())["buildings"]
    locations = json.loads((GEO / "LOCATION_REGISTER.json").read_text())["locations"]
    return buildings, roads, sidewalks, centerlines, register, locations


def _polygons_from(collection, buffer_m=0.0):
    shapes = []
    for feature in collection["features"]:
        geometry = feature["geometry"]
        if geometry["type"] == "Polygon":
            rings = geometry["coordinates"]
            shell = _ring(rings[0])
            holes = [_ring(ring) for ring in rings[1:]]
            polygon = Polygon(shell, holes)
        else:
            raise RuntimeError(f"unsupported {geometry['type']}")
        if buffer_m:
            polygon = polygon.buffer(buffer_m)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        shapes.append(polygon)
    return shapes


def classify() -> dict:
    buildings, roads, sidewalks, centerlines, register_rows, locations = _load()
    features = buildings["features"]
    if len(features) != 71:
        raise RuntimeError(f"expected 71 footprints, found {len(features)}")
    shapes = []
    records = []
    for feature in features:
        geometry = feature["geometry"]
        rings = geometry["coordinates"]
        shell = _ring(rings[0])
        holes = [_ring(ring) for ring in rings[1:]]
        polygon = Polygon(shell, holes)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        shapes.append(polygon)
        records.append((feature, shell, holes, polygon))
    tree = STRtree(shapes)
    road_union = unary_union(_polygons_from(roads))
    sidewalk_union = unary_union(_polygons_from(sidewalks))
    lines = []
    for feature in centerlines["features"]:
        coords = feature["geometry"]["coordinates"]
        line = LineString(coords)
        if line.length < 1:
            continue
        direction = _unit2(np.array(coords[-1], dtype=np.float64) - np.array(coords[0], dtype=np.float64))
        lines.append((line, feature["properties"]["full_street_name"], direction))
    by_id = {row["building_id"]: row for row in register_rows}
    entrances = []
    for location in locations:
        if location.get("verification_status") == "out_of_scope":
            continue
        position = location.get("entrance_position")
        if not position:
            continue
        # entrance_position is Godot (x, y, z). East = x, north = -z.
        entrances.append(
            {
                "id": location["business_id"],
                "building_id": location["building_id"],
                "east": position[0],
                "north": -position[2],
                "shop": BUSINESS_SHOP.get(location["business_id"], "shop_black"),
            }
        )

    output = []
    for index, (feature, shell, holes, polygon) in enumerate(records):
        props = feature["properties"]
        building_id = props["building_id"]
        registered = by_id.get(building_id)
        if registered is None:
            raise RuntimeError(f"{building_id} missing from BUILDING_REGISTER")
        if abs(float(registered["height_m"]) - float(props["height_m"])) > 0.02:
            raise RuntimeError(f"{building_id} height drifted from the register")
        height = float(props["height_m"])
        year = int(props.get("construction_year") or 0)
        bin_id = str(props["bin"])
        edges = []

        def consume(ring, hole):
            count = len(ring)
            for i in range(count):
                a = np.array(ring[i], dtype=np.float64)
                b = np.array(ring[(i + 1) % count], dtype=np.float64)
                if float(np.linalg.norm(b - a)) < 0.05:
                    continue
                normal = outward_normal(a, b, polygon)

                def classify_point(point, normal=normal, hole=hole):
                    neighbor = _party(point, normal, index, shapes, tree)
                    if neighbor is not None:
                        return "party", neighbor
                    if hole:
                        return "courtyard", None
                    if _street(point, normal, road_union, sidewalk_union):
                        return "street", None
                    return "exposed", None

                for start, end, kind, neighbor in _split(a, b, classify_point):
                    segment = end - start
                    length = float(np.linalg.norm(segment))
                    if length < 0.05:
                        continue
                    tangent = _unit2(segment)
                    mid = (start + end) * 0.5
                    # Recompute the normal on the subsegment so a split cannot
                    # inherit a normal from a kink that was not actually merged.
                    normal_here = outward_normal(start, end, polygon)
                    clearance = _clearance(mid, normal_here, index, shapes, tree) if kind != "party" else 0.0
                    neighbor_bin = None
                    neighbor_height = None
                    draw = True
                    if neighbor is not None:
                        neighbor_bin = records[neighbor][0]["properties"]["bin"]
                        neighbor_height = float(records[neighbor][0]["properties"]["height_m"])
                        if neighbor_height > height + 0.05:
                            draw = False
                        elif abs(neighbor_height - height) <= 0.05 and str(neighbor_bin) < bin_id:
                            draw = False
                    street = None
                    if kind == "street":
                        street = _street_name(mid, normal_here, tangent, lines)
                    edges.append(
                        {
                            "a": [round(float(start[0]), 4), round(float(start[1]), 4)],
                            "b": [round(float(end[0]), 4), round(float(end[1]), 4)],
                            "length_m": round(length, 3),
                            "class": kind,
                            "hole": hole,
                            "outward_en": [round(float(normal_here[0]), 5), round(float(normal_here[1]), 5)],
                            "clearance_m": round(clearance, 2),
                            "street_name": street,
                            "neighbor_bin": neighbor_bin,
                            "neighbor_height_m": neighbor_height,
                            "draw_wall": draw,
                            "businesses": [],
                        }
                    )

        consume(shell, False)
        for hole in holes:
            consume(hole, True)

        # Project in-scope entrances onto this building's drawn street edges.
        for entrance in entrances:
            if entrance["building_id"] != building_id:
                continue
            point = np.array([entrance["east"], entrance["north"]], dtype=np.float64)
            best_i = None
            best_d = 6.0
            best_t = 0.0
            for edge_index, edge in enumerate(edges):
                if edge["class"] != "street":
                    continue
                a = np.array(edge["a"], dtype=np.float64)
                b = np.array(edge["b"], dtype=np.float64)
                span = b - a
                denom = float(np.dot(span, span))
                if denom < 1e-8:
                    continue
                t = float(np.clip(np.dot(point - a, span) / denom, 0.0, 1.0))
                closest = a + span * t
                distance = float(np.linalg.norm(point - closest))
                if distance < best_d:
                    best_d = distance
                    best_i = edge_index
                    best_t = t
            if best_i is None:
                continue
            edges[best_i]["businesses"].append(
                {
                    "id": entrance["id"],
                    "t": round(best_t, 4),
                    "distance_m": round(best_d, 3),
                    "shop": entrance["shop"],
                }
            )
        for edge in edges:
            edge["businesses"].sort(key=lambda item: item["t"])

        archetype, reason = _archetype(edges, height, year, float(props["footprint_area_m2"]))
        floors = _fit_floors(height, archetype)
        # One fire escape, on the longest street facade that can hold a flight.
        escape_index = None
        if archetype not in {"exception"} and floors["upper_floors"] >= 2:
            candidates = [
                i
                for i, edge in enumerate(edges)
                if edge["class"] == "street" and edge["draw_wall"] and edge["length_m"] >= (5.6 if archetype == "narrow_tenement" else 6.8)
            ]
            if candidates:
                escape_index = max(candidates, key=lambda i: edges[i]["length_m"])
        centroid = polygon.centroid
        distance = float(np.hypot(centroid.x, centroid.y))
        named = any(edge["businesses"] for edge in edges)
        tier = 0 if distance < 48 or named or bin_id in {"1005447", "1005448"} else 1
        brick = BRICKS[(int(bin_id) * 17) % len(BRICKS)]
        shop = SHOPS[(int(bin_id) * 13 + 1) % len(SHOPS)]
        exceptions = list(floors["floor_notes"])
        if reason:
            exceptions.append(reason)
        output.append(
            {
                "building_id": building_id,
                "bin": bin_id,
                "archetype": archetype,
                "tier": tier,
                "height_m": height,
                "roof_y_m": float(props["roof_y_m"]),
                "area_m2": float(props["footprint_area_m2"]),
                "construction_year": year,
                "centroid_en": [round(float(centroid.x), 3), round(float(centroid.y), 3)],
                "brick": brick,
                "shop": shop,
                "ground_height_m": floors["ground_height_m"],
                "upper_floors": floors["upper_floors"],
                "upper_floor_height_m": floors["upper_floor_height_m"],
                "fire_escape_edge": escape_index,
                "exceptions": exceptions,
                "source_vertices": len(shell) + sum(len(hole) for hole in holes),
                "edges": edges,
            }
        )

    ids = [item["building_id"] for item in output]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate building id in classification")
    missing = set(by_id) - set(ids)
    if missing:
        raise RuntimeError(f"classification missed {sorted(missing)}")
    return {
        "schema": "m02-style-register-1",
        "source": "world/geography/normalized/buildings.geojson",
        "source_unchanged": True,
        "building_count": len(output),
        "buildings": output,
    }


def write_plot(register: dict, path: Path) -> None:
    palette = {"street": "#c45c26", "party": "#8d8a84", "exposed": "#2f5d8c", "courtyard": "#2f8c78"}
    xs = []
    ys = []
    for building in register["buildings"]:
        for edge in building["edges"]:
            xs.extend((edge["a"][0], edge["b"][0]))
            ys.extend((edge["a"][1], edge["b"][1]))
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span = max(max_x - min_x, max_y - min_y)
    scale = 900 / span

    def px(e, n):
        return (e - min_x) * scale + 30, (max_y - n) * scale + 30

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(span*scale)+60}" height="{int(span*scale)+80}" style="background:#f4f1ea">',
        '<text x="30" y="22" font-family="sans-serif" font-size="14">Frontage classes, north up. Orange street, gray party, blue exposed, green courtyard.</text>',
    ]
    for building in register["buildings"]:
        for edge in building["edges"]:
            x0, y0 = px(*edge["a"])
            x1, y1 = px(*edge["b"])
            color = palette[edge["class"]]
            width = 3.2 if edge["class"] == "street" else 1.4
            lines.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{color}" stroke-width="{width}"/>')
    lines.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def main() -> None:
    register = classify()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "BUILDING_STYLE_REGISTER.json"
    target.write_text(json.dumps(register, indent=2) + "\n")
    write_plot(register, ROOT / "docs" / "world" / "m02" / "frontage_classes.svg")
    counts = {}
    for building in register["buildings"]:
        counts[building["archetype"]] = counts.get(building["archetype"], 0) + 1
    classes = {}
    for building in register["buildings"]:
        for edge in building["edges"]:
            classes[edge["class"]] = classes.get(edge["class"], 0) + 1
    print(json.dumps({"buildings": 71, "archetypes": counts, "edges": classes, "path": str(target)}, indent=2))


if __name__ == "__main__":
    main()
