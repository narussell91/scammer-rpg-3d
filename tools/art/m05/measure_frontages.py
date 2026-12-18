"""Measure Broome/Orchard frontages and write pilot closure quads.

Surveyed footprints, entrance markers, and source GeoJSON are read only.
Cracks under 0.38 m between adjoining pilot buildings get a visual wall.
Passages at or above 0.70 m stay open. Sidewalk aprons cover only the
strip between a hero street wall and the surveyed sidewalk when that
strip is under 1.85 m. The curb line is not moved.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[3]
GEO = ROOT / "world" / "geography"
REG_PATH = ROOT / "world" / "buildings" / "generated" / "m02" / "BUILDING_STYLE_REGISTER.json"
SLOT_PATH = ROOT / "world" / "buildings" / "generated" / "m02" / "STOREFRONT_SLOTS.json"
BUSINESS_PATH = ROOT / "assets" / "models" / "businesses" / "MANIFEST.json"
PLACEMENT_DOC = ROOT / "docs" / "world" / "m05" / "LOCATION_PLACEMENT.json"
CLOSURE_DOC = ROOT / "world" / "buildings" / "generated" / "m05" / "PILOT_CLOSURES.json"

HERO = {"1005447", "1005274", "1005448"}
PILOT_RADIUS_M = 42.0
MIN_GAP_M = 0.012
MAX_CRACK_M = 0.38
ALLEY_M = 0.70
MIN_OVERLAP_M = 0.35
MAX_APRON_M = 1.85
SIDEWALK_Y = 0.156
PARALLEL = 0.92


def _polys(path: Path) -> list[Polygon]:
    data = json.loads(path.read_text())
    shapes = []
    for feature in data["features"]:
        rings = feature["geometry"]["coordinates"]
        polygon = Polygon(rings[0], rings[1:] if len(rings) > 1 else [])
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        shapes.append(polygon)
    return shapes


def _godot(east: float, north: float, up: float) -> list[float]:
    return [round(float(east), 4), round(float(up), 4), round(float(-north), 4)]


def _unit(vector: np.ndarray) -> np.ndarray:
    scale = float(np.linalg.norm(vector))
    if scale < 1e-9:
        return vector
    return vector / scale


def _relation(a, b, c, d):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    c = np.asarray(c, dtype=np.float64)
    d = np.asarray(d, dtype=np.float64)
    ab = b - a
    length = float(np.linalg.norm(ab))
    cd = d - c
    other = float(np.linalg.norm(cd))
    if length < 0.2 or other < 0.2:
        return None
    tangent = ab / length
    direction = cd / other
    if abs(float(np.dot(tangent, direction))) < PARALLEL:
        return None
    normal = np.array([-tangent[1], tangent[0]])
    offset_c = float(np.dot(c - a, normal))
    offset_d = float(np.dot(d - a, normal))
    if abs(offset_c - offset_d) > 0.08:
        return None
    separation = (abs(offset_c) + abs(offset_d)) * 0.5
    if separation < MIN_GAP_M or separation > MAX_CRACK_M:
        return None
    proj_c = float(np.dot(c - a, tangent))
    proj_d = float(np.dot(d - a, tangent))
    start = max(0.0, min(proj_c, proj_d))
    end = min(length, max(proj_c, proj_d))
    if end - start < MIN_OVERLAP_M:
        return None
    return {
        "tangent": tangent,
        "normal": normal,
        "separation": separation,
        "start": start,
        "end": end,
        "a": a,
        "c": c,
        "direction": direction,
        "other": other,
    }


def _on_segment(origin, direction, length, point):
    parameter = float(np.clip(np.dot(point - origin, direction), 0.0, length))
    return origin + direction * parameter


def _street_samples(edge, sidewalk, road, buildings):
    start = np.asarray(edge["a"], dtype=np.float64)
    end = np.asarray(edge["b"], dtype=np.float64)
    span = end - start
    length = float(np.linalg.norm(span))
    tangent = span / length
    normal = np.asarray(edge["outward_en"], dtype=np.float64)
    samples = []
    cursor = 0.2
    while cursor < length - 0.15:
        point = start + tangent * cursor
        width = None
        blocked = False
        for distance in np.arange(0.05, MAX_APRON_M + 0.001, 0.05):
            probe = Point(*(point + normal * float(distance)))
            if buildings.covers(probe) or road.covers(probe):
                blocked = True
                break
            if sidewalk.covers(probe):
                width = float(distance)
                break
        samples.append((cursor, None if blocked else width))
        cursor += 0.45
    return samples, start, tangent, normal, length


def _apron_quads(edge, sidewalk, road, buildings):
    samples, start, tangent, normal, length = _street_samples(edge, sidewalk, road, buildings)
    quads = []
    run: list[tuple[float, float]] = []

    def flush():
        if len(run) < 2:
            run.clear()
            return
        s0, w0 = run[0]
        s1, w1 = run[-1]
        if s1 - s0 < 0.5:
            run.clear()
            return
        inner = 0.04
        outer0 = max(inner + 0.08, w0 - 0.03)
        outer1 = max(inner + 0.08, w1 - 0.03)
        p0 = start + tangent * s0
        p1 = start + tangent * s1
        corners = [
            _godot(*(p0 + normal * inner), SIDEWALK_Y),
            _godot(*(p1 + normal * inner), SIDEWALK_Y),
            _godot(*(p1 + normal * outer1), SIDEWALK_Y),
            _godot(*(p0 + normal * outer0), SIDEWALK_Y),
        ]
        quads.append(
            {
                "s0_m": round(s0, 3),
                "s1_m": round(s1, 3),
                "width_start_m": round(w0, 3),
                "width_end_m": round(w1, 3),
                "corners": corners,
            }
        )
        run.clear()

    for station, width in samples:
        if width is None:
            flush()
            continue
        if run and abs(width - run[-1][1]) > 0.35:
            flush()
        run.append((station, width))
    flush()
    return quads, samples, length


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def _frontage_metrics(edge, sidewalk, road, buildings):
    samples, _start, _tangent, _normal, _length = _street_samples(edge, sidewalk, road, buildings)
    widths = []
    gaps = []
    for _station, width in samples:
        if width is None:
            continue
        gaps.append(width)
    start = np.asarray(edge["a"], dtype=np.float64)
    end = np.asarray(edge["b"], dtype=np.float64)
    span = end - start
    length = float(np.linalg.norm(span))
    tangent = span / length
    normal = np.asarray(edge["outward_en"], dtype=np.float64)
    for station in (0.25, 0.5, 0.75):
        point = start + tangent * (length * station)
        entered = None
        left = None
        for distance in np.arange(0.0, 14.0, 0.05):
            probe = Point(*(point + normal * float(distance)))
            inside = sidewalk.covers(probe)
            if inside and entered is None:
                entered = float(distance)
            if entered is not None and not inside and left is None:
                left = float(distance)
                break
        if entered is not None and left is not None:
            widths.append(left - entered)
    gap = _median(gaps)
    walk = _median(widths)
    if gap is None:
        status = "no_sidewalk_within_apron_limit"
    elif gap < 0.08:
        status = "sidewalk_meets_building"
    elif gap <= MAX_APRON_M:
        status = "visual_apron"
    else:
        status = "left_open_setback"
    return {
        "sidewalk_gap_m": None if gap is None else round(gap, 3),
        "sidewalk_width_m": None if walk is None else round(walk, 3),
        "available_sidewalk_m": None if walk is None else round(walk, 3),
        "curb_height_m": 0.1524,
        "curb_note": "Surveyed sidewalk outer edge is the curb. This pass does not move it. Height is the project 6 inch estimate.",
        "alignment": status,
    }


def build() -> dict:
    register = json.loads(REG_PATH.read_text())["buildings"]
    by_bin = {item["bin"]: item for item in register}
    sidewalk = unary_union(_polys(GEO / "normalized" / "sidewalks.geojson"))
    road = unary_union(_polys(GEO / "normalized" / "roadbed.geojson"))
    buildings = unary_union(_polys(GEO / "normalized" / "buildings.geojson"))
    locations = json.loads((GEO / "LOCATION_REGISTER.json").read_text())["locations"]
    slots = {item["business_id"]: item for item in json.loads(SLOT_PATH.read_text())["slots"]}
    businesses = {item["business_id"]: item for item in json.loads(BUSINESS_PATH.read_text())["assets"]}

    pilot = []
    for item in register:
        east, north = item["centroid_en"]
        if math.hypot(east, north) <= PILOT_RADIUS_M or item["bin"] in HERO:
            pilot.append(item["bin"])
    pilot_set = set(pilot)

    building_shapes = {}
    for feature in json.loads((GEO / "normalized" / "buildings.geojson").read_text())["features"]:
        rings = feature["geometry"]["coordinates"]
        polygon = Polygon(rings[0], rings[1:] if len(rings) > 1 else [])
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        building_shapes[str(feature["properties"]["bin"])] = polygon

    walls = []
    seen = set()
    preserved = []
    for left in register:
        if left["bin"] not in pilot_set:
            continue
        for i, edge in enumerate(left["edges"]):
            if edge["class"] == "street" or edge["length_m"] < 0.3:
                continue
            start = np.asarray(edge["a"], dtype=np.float64)
            end = np.asarray(edge["b"], dtype=np.float64)
            span = end - start
            length = float(np.linalg.norm(span))
            if length < 0.3:
                continue
            step = 0.22
            samples = []
            station = 0.06
            while station < length - 0.05:
                point = start + span * (station / length)
                best = None
                here = Point(float(point[0]), float(point[1]))
                for other_bin, shape in building_shapes.items():
                    if other_bin == left["bin"] or other_bin not in by_bin:
                        continue
                    distance = float(shape.boundary.distance(here))
                    if best is None or distance < best[0]:
                        nearest = shape.boundary.interpolate(shape.boundary.project(here))
                        best = (distance, other_bin, np.array([nearest.x, nearest.y]))
                samples.append((station, point, best))
                station += step
            tight = [
                sample
                for sample in samples
                if sample[2] is not None and MIN_GAP_M <= sample[2][0] <= MAX_CRACK_M
            ]
            open_run = [
                sample
                for sample in samples
                if sample[2] is not None and sample[2][0] >= ALLEY_M
            ]
            if len(open_run) >= 3 and (not tight or len(open_run) > len(tight)):
                neighbor = open_run[len(open_run) // 2][2][1]
                gap = float(np.median([sample[2][0] for sample in open_run]))
                if left["bin"] in HERO or neighbor in HERO:
                    preserved.append(
                        {
                            "bin": left["bin"],
                            "edge": i,
                            "neighbor_bin": neighbor,
                            "class": edge["class"],
                            "length_m": edge["length_m"],
                            "separation_m": round(gap, 3),
                            "reason": "open_passage_at_or_above_0.70m",
                        }
                    )
            run: list[tuple] = []

            def flush_run():
                if len(run) < 2:
                    run.clear()
                    return
                neighbor = run[0][2][1]
                if any(sample[2][1] != neighbor for sample in run):
                    run.clear()
                    return
                overlap = run[-1][0] - run[0][0]
                if overlap < MIN_OVERLAP_M:
                    run.clear()
                    return
                host_a = run[0][1]
                host_b = run[-1][1]
                near_a = run[0][2][2]
                near_b = run[-1][2][2]
                gap_point = Point(*((host_a + host_b + near_a + near_b) * 0.25))
                if sidewalk.covers(gap_point) or road.covers(gap_point) or buildings.covers(gap_point):
                    run.clear()
                    return
                midpoint = (host_a + host_b) * 0.5
                signature = (
                    tuple(sorted((left["bin"], neighbor))),
                    round(float(midpoint[0]), 1),
                    round(float(midpoint[1]), 1),
                )
                if signature in seen:
                    run.clear()
                    return
                seen.add(signature)
                other = by_bin[neighbor]
                height = min(float(left["height_m"]), float(other["height_m"]))
                brick = left["brick"] if float(left["height_m"]) >= float(other["height_m"]) else other["brick"]
                separation = float(np.median([sample[2][0] for sample in run]))
                walls.append(
                    {
                        "bins": [left["bin"], neighbor],
                        "edges": [i],
                        "separation_m": round(separation, 3),
                        "overlap_m": round(overlap, 3),
                        "height_m": round(height, 3),
                        "brick": brick,
                        "draw_wall": edge["draw_wall"],
                        "bottom": [
                            _godot(*host_a, 0.02),
                            _godot(*host_b, 0.02),
                            _godot(*near_b, 0.02),
                            _godot(*near_a, 0.02),
                        ],
                        "top": [
                            _godot(*host_a, height),
                            _godot(*host_b, height),
                            _godot(*near_b, height),
                            _godot(*near_a, height),
                        ],
                    }
                )
                run.clear()

            current_neighbor = None
            for sample in samples:
                distance = None if sample[2] is None else sample[2][0]
                neighbor = None if sample[2] is None else sample[2][1]
                if distance is None or distance < MIN_GAP_M or distance > MAX_CRACK_M:
                    flush_run()
                    current_neighbor = None
                    continue
                if current_neighbor not in (None, neighbor):
                    flush_run()
                current_neighbor = neighbor
                run.append(sample)
            flush_run()

    unique = []
    for wall in sorted(walls, key=lambda item: item["overlap_m"], reverse=True):
        pair = tuple(sorted(wall["bins"]))
        if any(
            tuple(sorted(other["bins"])) == pair and abs(other["separation_m"] - wall["separation_m"]) < 0.04
            for other in unique
        ):
            continue
        unique.append(wall)
    walls = unique

    aprons = []
    frontages = []
    for bin_id in sorted(HERO):
        building = by_bin[bin_id]
        street_edges = []
        for index, edge in enumerate(building["edges"]):
            if edge["class"] != "street" or edge["length_m"] < 0.8:
                continue
            metrics = _frontage_metrics(edge, sidewalk, road, buildings)
            quads, _samples, _length = _apron_quads(edge, sidewalk, road, buildings)
            record = {
                "bin": bin_id,
                "edge": index,
                "street": edge["street_name"],
                "length_m": edge["length_m"],
                "outward_en": edge["outward_en"],
                **metrics,
            }
            street_edges.append(record)
            if quads and metrics["alignment"] == "visual_apron":
                aprons.append(
                    {
                        "bin": bin_id,
                        "street": edge["street_name"],
                        "edge": index,
                        "quads": quads,
                    }
                )
        corners = []
        long_edges = [edge for edge in building["edges"] if edge["class"] == "street" and edge["length_m"] >= 1.5]
        for left_i, left in enumerate(long_edges):
            for right in long_edges[left_i + 1 :]:
                ends = (np.asarray(left["a"]), np.asarray(left["b"]))
                others = (np.asarray(right["a"]), np.asarray(right["b"]))
                gap = min(float(np.linalg.norm(a - b)) for a in ends for b in others)
                if gap > 2.5:
                    continue
                dot = float(np.dot(left["outward_en"], right["outward_en"]))
                angle = math.degrees(math.acos(max(-1.0, min(1.0, dot))))
                corners.append(
                    {
                        "streets": [left["street_name"], right["street_name"]],
                        "endpoint_gap_m": round(gap, 3),
                        "outward_angle_deg": round(angle, 2),
                    }
                )
        frontages.append({"bin": bin_id, "height_m": building["height_m"], "edges": street_edges, "corners": corners})

    placements = []
    for location in locations:
        business_id = location["business_id"]
        if business_id not in slots:
            continue
        slot = slots[business_id]
        asset = businesses[business_id]
        yaw = float(slot["yaw_y"])
        right = np.array([math.cos(yaw), 0.0, -math.sin(yaw)])
        anchor = np.array(slot["anchor_xyz"], dtype=np.float64)
        door_local = float(asset["door_center_x_m"])
        door = anchor + right * door_local
        bin_id = slot["bin"]
        building = by_bin[bin_id]
        matching = [
            edge
            for edge in frontages
            if edge["bin"] == bin_id
        ]
        street_rows = matching[0]["edges"] if matching else []
        placements.append(
            {
                "location_id": business_id,
                "building_id": location["building_id"],
                "display_name": location["display_name"],
                "address": location["address"],
                "asset_group": "ground",
                "frontage_width_m": slot["width_m"],
                "frontage_height_m": slot["height_m"],
                "anchor_xyz": slot["anchor_xyz"],
                "yaw_y": slot["yaw_y"],
                "front": "+Z",
                "origin": "center of storefront at ground level",
                "door_center_x_m": door_local,
                "door_world_xyz": [round(float(v), 4) for v in door],
                "entrance_marker_xyz": location["entrance_position"],
                "entrance_facing_xyz": location["entrance_facing"],
                "sidewalk": street_rows,
                "existing_asset": asset["path"],
                "notes": "Door offset is the authored storefront's local +X. The entrance marker is the gameplay point and is not moved.",
            }
        )

    placement_doc = {
        "schema_version": "1.0",
        "milestone": "M05",
        "units": "meters",
        "axes": {"+X": "east", "+Y": "up", "-Z": "north"},
        "asset_contract": {
            "format": "GLB or PackedScene",
            "front": "+Z",
            "origin": "center of storefront at ground level",
            "groups": ["ground", "upper", "props"],
            "collision": "authored visuals are not authoritative collision",
        },
        "pilot_bins": sorted(HERO),
        "corner_angles": {item["bin"]: item["corners"] for item in frontages},
        "locations": placements,
        "sidewalk_review": frontages,
        "preserved_passages": [row for row in preserved if row.get("clearance_m", 1) >= ALLEY_M or row.get("separation_m", 1) >= ALLEY_M],
        "assumptions": [
            "Cracks from 0.035 m to 0.38 m between non-street edges are survey slivers, not alleys.",
            "Openings of 0.70 m or more stay open so a person can pass.",
            "Aprons stop at 1.85 m. The Allen Street setback on bin 1005448 is wider and stays open.",
            "Curb height remains the project 0.1524 m estimate. The curb line is the surveyed sidewalk edge.",
        ],
    }
    closure_doc = {
        "schema_version": "1.0",
        "purpose": "Visual only. Surveyed collision footprints are unchanged.",
        "crack_max_m": MAX_CRACK_M,
        "alley_min_m": ALLEY_M,
        "sidewalk_y": SIDEWALK_Y,
        "walls": walls,
        "aprons": aprons,
        "preserved": preserved,
    }
    PLACEMENT_DOC.parent.mkdir(parents=True, exist_ok=True)
    CLOSURE_DOC.parent.mkdir(parents=True, exist_ok=True)
    PLACEMENT_DOC.write_text(json.dumps(placement_doc, indent=2) + "\n")
    CLOSURE_DOC.write_text(json.dumps(closure_doc, indent=2) + "\n")
    summary = {
        "locations": len(placements),
        "walls": len(walls),
        "aprons": len(aprons),
        "apron_quads": sum(len(item["quads"]) for item in aprons),
        "preserved": len(preserved),
        "pilot_bins": len(pilot_set),
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    build()
