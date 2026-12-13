"""Fill unintended ground gaps and ring the slice with a boundary wall.

Surveyed road, sidewalk and building polygons stay untouched. Building-ring
courtyards already have a facade floor and are not filled again. Enclosed
block interiors and narrow seams between surveyed surfaces get a neutral
ground mesh. The outer map edge gets a low wall, not more city blocks.

Godot (x, y, z) = (east, up, -north). Fill at sidewalk height meets the
curb grade; a road-edge band stays at road height.
"""

from __future__ import annotations

import json
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from meshlib import UP, City, godot_from_en, unit, write_glb
from textures import material_specs, write_textures

ROOT = Path(__file__).resolve().parents[3]
GEO = ROOT / "world" / "geography" / "normalized"
OUT_DIR = ROOT / "world" / "streets" / "generated" / "m03"
GLB = OUT_DIR / "ground_fill.glb"
REPORT = OUT_DIR / "GROUND_REPORT.json"

SEAM_M = 1.5
SIDEWALK_Y = 0.1524
ROAD_Y = 0.0
WALL_HEIGHT = 1.15
WALL_INNER = 0.06
WALL_OUTER = 0.28
BUILDING_BLOCK = 0.04
ROAD_VISUAL_BUFFER = 0.06


def _load(name: str) -> list[Polygon]:
    data = json.loads((GEO / name).read_text())
    shapes = []
    for feature in data["features"]:
        rings = feature["geometry"]["coordinates"]
        outer = [(float(x), float(y)) for x, y in rings[0]]
        holes = [[(float(x), float(y)) for x, y in ring] for ring in rings[1:]]
        polygon = Polygon(outer, holes)
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        shapes.append(polygon)
    return shapes


def _polygons(geom) -> list[Polygon]:
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type == "MultiPolygon":
        return [part for part in geom.geoms if part.area > 0.0]
    if geom.geom_type == "GeometryCollection":
        found = []
        for part in geom.geoms:
            found.extend(_polygons(part))
        return found
    return []


def _exteriors(geom):
    lines = []
    for part in _polygons(geom):
        lines.append(Polygon(part.exterior).boundary)
    return unary_union(lines) if lines else Polygon().boundary


def plan() -> dict:
    """Classify gaps. Does not write files and does not alter source data."""
    buildings = _load("buildings.geojson")
    roads = _load("roadbed.geojson")
    sidewalks = _load("sidewalks.geojson")
    building_union = unary_union(buildings)
    road = unary_union(roads)
    sidewalk = unary_union(sidewalks)
    courtyards = []
    for polygon in buildings:
        for ring in polygon.interiors:
            hole = Polygon(ring)
            if hole.area > 0.5:
                courtyards.append(hole)
    courtyard_union = unary_union(courtyards) if courtyards else Polygon()
    covered = unary_union([building_union, road, sidewalk])
    block = building_union.buffer(BUILDING_BLOCK)
    road_visual = unary_union(_polygons(road.buffer(ROAD_VISUAL_BUFFER).difference(block)))
    sidewalk_visual = unary_union(_polygons(sidewalk.difference(block)))

    holes = []
    for part in _polygons(covered):
        for ring in part.interiors:
            hole = Polygon(ring)
            if hole.area < 0.4:
                continue
            if not courtyard_union.is_empty and courtyard_union.buffer(0.2).covers(hole.representative_point()):
                continue
            holes.append(hole)
    interiors = unary_union(holes) if holes else Polygon()

    closed = covered.buffer(SEAM_M, join_style=2, mitre_limit=2.0).buffer(-SEAM_M, join_style=2, mitre_limit=2.0)
    narrow = closed.difference(covered)
    if not courtyard_union.is_empty:
        narrow = narrow.difference(courtyard_union.buffer(0.08))
    if not interiors.is_empty:
        narrow = narrow.difference(interiors.buffer(0.02))
    outer = _exteriors(covered)
    kept = []
    creep = []
    for piece in _polygons(narrow):
        if piece.area < 0.2:
            continue
        # A concave bite of the map silhouette is not a sidewalk seam.
        far_from_buildings = piece.distance(building_union) > 1.2
        on_the_outer_edge = piece.centroid.distance(outer) < 2.0
        if far_from_buildings and on_the_outer_edge:
            creep.append(piece)
            continue
        kept.append(piece)
    seams = unary_union(kept) if kept else Polygon()
    raw = unary_union([geom for geom in (interiors, seams) if not geom.is_empty])
    occupied = unary_union([road_visual, sidewalk_visual, building_union])
    # A few centimeters under the footprint hides the crack at the wall.
    # Street surfaces are cleared so the new mesh does not sit on the curb.
    gaps = raw.difference(occupied) if not raw.is_empty else Polygon()
    fill = gaps.buffer(0.045).difference(road_visual.buffer(0.008)).difference(sidewalk_visual.buffer(0.008))
    if not courtyard_union.is_empty:
        fill = fill.difference(courtyard_union.buffer(0.12))
    fill = unary_union([part for part in _polygons(fill) if part.area > 0.15])
    road_band = road_visual.buffer(0.35)
    low = fill.intersection(road_band) if not fill.is_empty else Polygon()
    high = fill.difference(road_visual.buffer(0.28)) if not fill.is_empty else Polygon()
    shell = unary_union([building_union, road, sidewalk, fill])
    return {
        "buildings": building_union,
        "courtyards": courtyard_union,
        "road_visual": road_visual,
        "sidewalk_visual": sidewalk_visual,
        "interiors": interiors,
        "seams": seams,
        "creep": unary_union(creep) if creep else Polygon(),
        "fill": fill if not fill.is_empty else Polygon(),
        "high": unary_union(_polygons(high)) if not high.is_empty else Polygon(),
        "low": unary_union([part for part in _polygons(low) if part.area > 0.1]) if not low.is_empty else Polygon(),
        "shell": shell,
        "stats": {
            "seam_m": SEAM_M,
            "courtyard_m2": round(courtyard_union.area, 2),
            "block_interior_m2": round(interiors.area, 2),
            "narrow_seam_m2": round(seams.area, 2),
            "outer_creep_excluded_m2": round(sum(part.area for part in creep), 2),
            "fill_m2": round(fill.area, 2),
            "high_m2": round(high.area, 2),
            "low_m2": round(low.area, 2),
        },
    }


def _triangulate(poly: Polygon, y: float, city: City, node, material: str) -> int:
    poly = poly.buffer(0)
    before = node.triangles
    for part in _polygons(poly):
        if part.area < 0.05:
            continue
        verts = []
        ends = []
        rings = [list(part.exterior.coords)] + [list(ring.coords) for ring in part.interiors]
        for ring in rings:
            if len(ring) > 1 and ring[0] == ring[-1]:
                ring = ring[:-1]
            for east, north in ring:
                verts.append([east, north])
            ends.append(len(verts))
        if len(verts) < 3:
            continue
        array = np.asarray(verts, dtype=np.float32)
        indices = earcut.triangulate_float32(array, np.asarray(ends, dtype=np.uint32))
        for i in range(0, len(indices), 3):
            tri = []
            uvs = []
            for k in indices[i : i + 3]:
                east, north = float(array[k][0]), float(array[k][1])
                tri.append(godot_from_en(east, north, y))
                uvs.append((east / 4.0, north / 4.0))
            city.add_triangle(node, material, tri[0], tri[1], tri[2], uvs[0], uvs[1], uvs[2], UP)
    return node.triangles - before


def _wall(city: City, node, shell) -> float:
    """Low wall just outside the slice. Exterior rings only."""
    length = 0.0
    for part in _polygons(shell):
        coords = list(part.exterior.coords)
        for a, b in zip(coords, coords[1:]):
            dx = b[0] - a[0]
            dy = b[1] - a[1]
            span = float(np.hypot(dx, dy))
            if span < 0.2:
                continue
            # Shapely exteriors are counter-clockwise, so the right-hand
            # normal points out of the slice. Check: square edge (1, 0)
            # yields outward (0, -1).
            outward = unit(np.array([dy / span, -dx / span, 0.0]))
            inward = -outward
            a_in = np.array([a[0], a[1]]) + outward[:2] * WALL_INNER
            b_in = np.array([b[0], b[1]]) + outward[:2] * WALL_INNER
            a_out = np.array([a[0], a[1]]) + outward[:2] * WALL_OUTER
            b_out = np.array([b[0], b[1]]) + outward[:2] * WALL_OUTER

            def g(en, y):
                return godot_from_en(float(en[0]), float(en[1]), y)

            godot_in = unit(godot_from_en(float(inward[0]), float(inward[1]), 0.0))
            godot_out = unit(godot_from_en(float(outward[0]), float(outward[1]), 0.0))
            inner_face = [g(a_in, 0.0), g(b_in, 0.0), g(b_in, WALL_HEIGHT), g(a_in, WALL_HEIGHT)]
            outer_face = [g(a_out, 0.0), g(a_out, WALL_HEIGHT), g(b_out, WALL_HEIGHT), g(b_out, 0.0)]
            top = [g(a_in, WALL_HEIGHT), g(b_in, WALL_HEIGHT), g(b_out, WALL_HEIGHT), g(a_out, WALL_HEIGHT)]
            uvs = [(0.0, 0.0), (span / 2.0, 0.0), (span / 2.0, WALL_HEIGHT / 2.0), (0.0, WALL_HEIGHT / 2.0)]
            top_uvs = [(0.0, 0.0), (span / 2.0, 0.0), (span / 2.0, 0.2), (0.0, 0.2)]
            city.add_quad(node, "boundary", inner_face, uvs, godot_in)
            city.add_quad(node, "boundary", outer_face, uvs, godot_out)
            city.add_quad(node, "boundary", top, top_uvs, UP)
            length += span
    return length


def _curb_faces(city: City, node, high, low) -> int:
    """Close the lip where sidewalk-height fill meets the road band."""
    if high.is_empty or low.is_empty:
        return 0
    before = node.triangles
    for part in _polygons(high):
        rings = [part.exterior] + list(part.interiors)
        for ring in rings:
            coords = list(ring.coords)
            for a, b in zip(coords, coords[1:]):
                mid = Point((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)
                if mid.distance(low) > 0.35:
                    continue
                span = float(np.hypot(b[0] - a[0], b[1] - a[1]))
                if span < 0.15:
                    continue
                pa = godot_from_en(a[0], a[1], ROAD_Y)
                pb = godot_from_en(b[0], b[1], ROAD_Y)
                pc = godot_from_en(b[0], b[1], SIDEWALK_Y)
                pd = godot_from_en(a[0], a[1], SIDEWALK_Y)
                outward = unit(np.cross(pb - pa, pc - pa))
                uvs = [(0.0, 0.0), (span / 2.0, 0.0), (span / 2.0, 0.15), (0.0, 0.15)]
                city.add_quad(node, "lot", [pa, pb, pc, pd], uvs, outward)
    return node.triangles - before


def _ray_samples(planned: dict) -> list[dict]:
    """Points a downward player-height ray should hit. East/north meters."""
    samples = [{"east": 0.0, "north": 0.0, "kind": "surveyed_intersection"}]
    pieces = _polygons(planned["high"]) + _polygons(planned["low"])
    pieces.sort(key=lambda item: -item.area)
    for piece in pieces:
        if piece.area < 30.0:
            continue
        point = piece.representative_point()
        samples.append({"east": round(float(point.x), 2), "north": round(float(point.y), 2), "kind": "fill"})
        if len(samples) >= 4:
            break
    return samples


def build(planned: dict | None = None) -> dict:
    planned = planned or plan()
    images = write_textures()
    materials = material_specs()
    materials["boundary"] = {"texture": "lot", "roughness": 0.92, "double_sided": True, "metallic": 0.0}
    city = City()
    ground = city.add_node("ground_fill")
    high_tris = _triangulate(planned["high"], SIDEWALK_Y, city, ground, "lot")
    low_tris = _triangulate(planned["low"], ROAD_Y, city, ground, "asphalt")
    lip_tris = _curb_faces(city, ground, planned["high"], planned["low"])
    wall = city.add_node("boundary_wall")
    wall_length = _wall(city, wall, planned["shell"])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = write_glb(GLB, city, materials, images)
    stats = dict(planned["stats"])
    stats.update(
        {
            "high_triangles": high_tris,
            "low_triangles": low_tris,
            "lip_triangles": lip_tris,
            "boundary_length_m": round(wall_length, 2),
            "boundary_triangles": wall.triangles,
            "triangles": summary["triangles"],
            "bytes": summary["bytes"],
            "sidewalk_y": SIDEWALK_Y,
            "road_y": ROAD_Y,
            "wall_height_m": WALL_HEIGHT,
            "markings": "not_added",
            "markings_reason": "Normalized centerlines and roadbed have no lane-marking survey. None were invented.",
            "courtyards": "building interior rings keep the existing facade floor; they are not filled again",
            "source_polygons": "unchanged",
            "ray_samples": _ray_samples(planned),
        }
    )
    REPORT.write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    build()
