"""Extrude normalized footprints and street polygons into a Blender mesh spec.

Vertices are Blender meters: +X east, +Y north, +Z up. Godot collision and
camera poses are converted with the single documented mapping.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import unary_union

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "geography"))

from crs_util import to_godot, yaw_for_forward  # noqa: E402
from geometry_ops import (  # noqa: E402
    extrude_footprint,
    iter_polygons,
    polygonal_parts,
    ramp_mesh,
    surface_mesh,
)

ROOT = Path(__file__).resolve().parents[2]
NORM = ROOT / "world" / "geography" / "normalized"
SIDEWALK_Y = 0.1524
ROAD_Y = 0.0
RAMP_INNER_Y = SIDEWALK_Y
RAMP_OUTER_Y = 0.02


def _load(name: str) -> dict:
    return json.loads((NORM / name).read_text())


def _stable_color(building_id: str) -> tuple[float, float, float, float]:
    value = 2166136261
    for character in building_id:
        value ^= ord(character)
        value = (value * 16777619) & 0xFFFFFFFF
    grey = 0.46 + 0.14 * ((value % 7) / 6.0)
    warm = 0.02 * ((value >> 8) % 3)
    return (round(grey + warm, 3), round(grey, 3), round(max(0.2, grey - warm), 3), 1.0)


def _darker(color: tuple[float, float, float, float], scale: float) -> tuple[float, float, float, float]:
    return (color[0] * scale, color[1] * scale, color[2] * scale, 1.0)


def _parts_of(geom) -> list[Polygon]:
    return polygonal_parts(geom)


def _split_sidewalk(sidewalk: Polygon):
    for width in (1.0, 0.65, 0.4):
        inner = sidewalk.buffer(-width)
        if not inner.is_empty and inner.area > sidewalk.area * 0.12:
            return inner, sidewalk.difference(inner), width
    return sidewalk, Polygon(), 0.0


def _street_axis(features: list[dict], key: str, prefer_positive: str) -> tuple[float, float]:
    lines = []
    for feature in features:
        if feature["properties"].get("street_key") != key:
            continue
        geom = shape(feature["geometry"])
        lines.extend([geom] if geom.geom_type == "LineString" else list(geom.geoms))
    if not lines:
        raise RuntimeError(f"Missing centerline for {key}")
    line = max(lines, key=lambda item: item.length)
    origin = Point(0, 0)
    start = line.interpolate(max(0.0, line.project(origin) - 8.0))
    end = line.interpolate(min(line.length, line.project(origin) + 8.0))
    dx, dy = end.x - start.x, end.y - start.y
    if prefer_positive == "east" and dx < 0:
        dx, dy = -dx, -dy
    if prefer_positive == "north" and dy < 0:
        dx, dy = -dx, -dy
    length = math.hypot(dx, dy)
    return dx / length, dy / length


def _on_surface(poly, east: float, north: float) -> bool:
    return poly.covers(Point(east, north))


def _pose(name: str, east: float, north: float, up: float, look_east: float, look_north: float, look_up: float, up_vector: tuple[float, float, float], projection: str, ortho_size: float | None = None) -> dict:
    position = to_godot(east, north, up)
    target = to_godot(look_east, look_north, look_up)
    pose = {
        "id": name,
        "position": [round(v, 3) for v in position],
        "look_at": [round(v, 3) for v in target],
        "up": list(up_vector),
        "projection": projection,
    }
    if ortho_size is not None:
        pose["ortho_size"] = ortho_size
    return pose


def build() -> dict:
    building_features = _load("buildings.geojson")["features"]
    road_features = _load("roadbed.geojson")["features"]
    sidewalk_features = _load("sidewalks.geojson")["features"]
    centerlines = _load("centerlines.geojson")["features"]
    entrances = json.loads((NORM / "entrance_edges.json").read_text())
    origin = json.loads((ROOT / "world" / "geography" / "WORLD_ORIGIN.json").read_text())
    locations = json.loads((ROOT / "world" / "geography" / "LOCATION_REGISTER.json").read_text())["locations"]

    buildings = []
    for feature in building_features:
        props = feature["properties"]
        if not props.get("extrude", True):
            continue
        for part in _parts_of(shape(feature["geometry"])):
            buildings.append((props, part))
    if not buildings:
        raise RuntimeError("No building footprints to extrude.")

    objects = []
    collision_buildings = []
    by_id: dict[str, list] = {}
    for props, part in buildings:
        by_id.setdefault(props["building_id"], []).append(part)

    triangle_count = 0
    for props, part in buildings:
        others = [other for other_props, other in buildings if other_props["building_id"] != props["building_id"] and other.distance(part) < 1.0]
        blockers = unary_union(others) if others else None
        color = _stable_color(props["building_id"])
        storefront = None
        luke = entrances.get("lukes") or {}
        if luke.get("building_id") == props["building_id"]:
            storefront = [LineString(edge) for edge in luke.get("edge_coords") or []]
        safe_id = props["part_id"].replace(":", "_")
        parts = extrude_footprint(
            part,
            float(props["base_y_m"]),
            float(props["roof_y_m"]),
            safe_id,
            color,
            _darker(color, 0.72),
            blockers=blockers,
            storefront_edges=storefront,
        )
        godot_triangles = []
        for mesh in parts:
            objects.append(_spec(mesh, "buildings"))
            triangle_count += len(mesh.faces)
            godot_triangles.extend(_flat(mesh.godot_triangles()))
        collision_buildings.append(
            {
                "id": safe_id,
                "building_id": props["building_id"],
                "triangles": [round(value, 4) for value in godot_triangles],
            }
        )

    building_union = unary_union([part for _props, part in buildings])
    block = building_union.buffer(0.04)
    road = unary_union([shape(feature["geometry"]) for feature in road_features]).difference(block)
    sidewalk = unary_union([shape(feature["geometry"]) for feature in sidewalk_features]).difference(block)
    road = unary_union(iter_polygons(road))
    sidewalk = unary_union(iter_polygons(sidewalk))
    road_visual = unary_union(iter_polygons(road.buffer(0.06).difference(block)))

    frontage_parts = []
    bounds = building_union.bounds
    clip = box(bounds[0] - 1, bounds[1] - 1, bounds[2] + 1, bounds[3] + 1)
    gap = clip.difference(road).difference(sidewalk).difference(building_union)
    for piece in iter_polygons(gap):
        if piece.area < 0.8 or piece.area > 180:
            continue
        if piece.distance(sidewalk) > 0.4:
            continue
        if piece.distance(building_union) > 3.0:
            continue
        frontage_parts.extend(iter_polygons(piece))

    courtyard_parts = []
    for _props, part in buildings:
        for ring in part.interiors:
            hole = Polygon(ring)
            if hole.area < 2.0:
                continue
            uncovered = hole.difference(road).difference(sidewalk)
            courtyard_parts.extend(piece for piece in iter_polygons(uncovered) if piece.area > 1.5)

    ground_meshes = []
    road_color = (0.23, 0.24, 0.25, 1.0)
    side_color = (0.56, 0.54, 0.50, 1.0)
    ramp_color = (0.47, 0.46, 0.43, 1.0)
    front_color = (0.50, 0.49, 0.46, 1.0)
    for index, piece in enumerate(iter_polygons(road_visual)):
        mesh = surface_mesh(piece, f"road_{index}", "road", road_color, ROAD_Y)
        if mesh:
            ground_meshes.append(mesh)
    plateau, ramp, ramp_width = _split_sidewalk(sidewalk)
    for index, piece in enumerate(iter_polygons(plateau)):
        mesh = surface_mesh(piece, f"sidewalk_{index}", "sidewalk", side_color, SIDEWALK_Y)
        if mesh:
            ground_meshes.append(mesh)
    if not ramp.is_empty:
        for index, piece in enumerate(iter_polygons(ramp)):
            mesh = ramp_mesh(piece, plateau, sidewalk, f"curb_ramp_{index}", ramp_color, RAMP_INNER_Y, RAMP_OUTER_Y)
            if mesh:
                ground_meshes.append(mesh)
    for index, piece in enumerate(frontage_parts):
        mesh = surface_mesh(piece, f"frontage_{index}", "sidewalk_frontage", front_color, SIDEWALK_Y)
        if mesh:
            ground_meshes.append(mesh)
    for index, piece in enumerate(courtyard_parts):
        mesh = surface_mesh(piece, f"courtyard_{index}", "courtyard_provisional", (0.38, 0.40, 0.36, 1.0), 0.0)
        if mesh:
            ground_meshes.append(mesh)

    collision_ground = []
    grouped: dict[str, list[float]] = {}
    for mesh in ground_meshes:
        objects.append(_spec(mesh, "streets"))
        triangle_count += len(mesh.faces)
        grouped.setdefault(mesh.material, [])
        grouped[mesh.material].extend(_flat(mesh.godot_triangles()))
    for material, triangles in grouped.items():
        collision_ground.append(
            {
                "id": material,
                "surface_class": material,
                "triangles": [round(value, 4) for value in triangles],
            }
        )

    spec = {
        "coordinate_space": "blender_z_up_y_north_x_east_meters",
        "mapping_to_godot": "gltf_export (x, y, z) = (blender_x, blender_z, -blender_y), which is Godot (east, up, south)",
        "objects": objects,
    }
    generated_buildings = ROOT / "world" / "buildings" / "generated"
    generated_streets = ROOT / "world" / "streets" / "generated"
    generated_buildings.mkdir(parents=True, exist_ok=True)
    generated_streets.mkdir(parents=True, exist_ok=True)
    spec_path = generated_buildings / "mesh_spec.json"
    spec_path.write_text(json.dumps(spec))
    collision = {"buildings": collision_buildings, "ground": collision_ground}
    collision_path = NORM / "collision.json"
    collision_path.write_text(json.dumps(collision))

    broome = _street_axis(centerlines, "BROOME", "east")
    orchard = _street_axis(centerlines, "ORCHARD", "north")
    luke_poly = unary_union(by_id[(entrances.get("lukes") or {})["building_id"]])
    poses = _capture_poses(origin, locations, broome, orchard, road, building_union, luke_poly)
    probes = _probes(origin, locations, broome, orchard, road, sidewalk, luke_poly)
    (NORM / "capture_poses.json").write_text(json.dumps({"poses": poses}, indent=2))
    (NORM / "navigation_probes.json").write_text(json.dumps(probes, indent=2))

    metrics = {
        "building_count": len({props["building_id"] for props, _part in buildings}),
        "building_part_count": len(buildings),
        "mesh_object_count": len(objects),
        "triangle_count": triangle_count,
        "material_names": sorted({item["material"] for item in objects}),
        "ramp_width_m": ramp_width,
        "frontage_polygon_count": len(frontage_parts),
        "courtyard_polygon_count": len(courtyard_parts),
        "road_building_overlap_m2": round(road.intersection(building_union).area, 3),
        "sidewalk_building_overlap_m2": round(sidewalk.intersection(building_union).area, 3),
    }
    (NORM / "mesh_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    return metrics


def _spec(mesh, group: str) -> dict:
    return {
        "name": mesh.name,
        "group": group,
        "material": mesh.material,
        "base_color": list(mesh.color),
        "vertices": [[round(value, 4) for value in vertex] for vertex in mesh.vertices],
        "faces": [list(face) for face in mesh.faces],
        "uvs": [[round(value, 4) for value in uv] for uv in mesh.uvs],
    }


def _flat(triangles: list[tuple[float, float, float]]) -> list[float]:
    values = []
    for x, y, z in triangles:
        values.extend((x, y, z))
    return values


def _capture_poses(origin, locations, broome, orchard, road, buildings, luke_poly) -> list[dict]:
    extent = origin["extent"]["local_bounds_east_north_m"]
    span = max(extent["width_east_m"], extent["depth_north_m"]) + 30
    poses = [
        _pose("v02_overhead", 0, 0, span, 0, 0, 0, (0, 0, -1), "orthogonal", span),
    ]
    for name, axis, sign in (
        ("v03_orchard_north", orchard, 1),
        ("v04_orchard_south", orchard, -1),
        ("v05_broome_east", broome, 1),
        ("v06_broome_west", broome, -1),
    ):
        placed = None
        for distance in (16, 12, 22, 8):
            east = axis[0] * distance * sign
            north = axis[1] * distance * sign
            if _on_surface(road, east, north) and buildings.distance(Point(east, north)) > 1.5:
                placed = (east, north, distance)
                break
        if placed is None:
            east = axis[0] * 10 * sign
            north = axis[1] * 10 * sign
            placed = (east, north, 10)
        east, north, distance = placed
        look_e = -axis[0] * distance * sign
        look_n = -axis[1] * distance * sign
        poses.append(_pose(name, east, north, 1.65, look_e, look_n, 1.4, (0, 1, 0), "perspective"))

    luke = next(item for item in locations if item["business_id"] == "lukes")
    entrance = luke["entrance_position"]
    facing = luke["entrance_facing"]
    camera_e = entrance[0] + facing[0] * 6.0
    camera_n = -entrance[2] - facing[2] * 6.0
    poses.append(_pose("v08_lukes", camera_e, camera_n, 1.65, entrance[0], -entrance[2], 1.5, (0, 1, 0), "perspective"))
    spawn = origin["player_spawn"]["position_godot"]
    # Stand in the street, on the outside of the facade, looking back at the spawn.
    # Stepping backward along the facade runs into the next building.
    facing = luke["entrance_facing"]
    out_east = facing[0]
    out_north = -facing[2]
    spawn_east = spawn[0]
    spawn_north = -spawn[2]
    camera_east = spawn_east + out_east * 7.0
    camera_north = spawn_north + out_north * 7.0
    for distance in (7.0, 5.0, 9.0, 4.0, 12.0):
        trial = Point(spawn_east + out_east * distance, spawn_north + out_north * distance)
        if not buildings.covers(trial):
            camera_east, camera_north = trial.x, trial.y
            break
    poses.append(
        _pose(
            "v09_spawn",
            camera_east,
            camera_north,
            1.7,
            spawn_east,
            spawn_north,
            0.4,
            (0, 1, 0),
            "perspective",
        )
    )
    geom = luke_poly if luke_poly.geom_type == "Polygon" else max(luke_poly.geoms, key=lambda item: item.area)
    corner = min(geom.exterior.coords, key=lambda coord: coord[0] * coord[0] + coord[1] * coord[1])
    corner_east, corner_north = float(corner[0]), float(corner[1])
    span = math.hypot(corner_east, corner_north) or 1.0
    toward_origin_east, toward_origin_north = -corner_east / span, -corner_north / span
    side_east, side_north = -toward_origin_north, toward_origin_east
    view_east, view_north = toward_origin_east * 16.0, toward_origin_north * 16.0
    for distance in (22.0, 18.0, 14.0, 26.0):
        found = False
        for lateral in (6.0, 4.0, -4.0, 0.0):
            trial = Point(
                corner_east + toward_origin_east * distance + side_east * lateral,
                corner_north + toward_origin_north * distance + side_north * lateral,
            )
            if not buildings.covers(trial) and road.buffer(0.5).covers(trial):
                view_east, view_north = trial.x, trial.y
                found = True
                break
        if found:
            break
    poses.append(_pose("v07_corner", view_east, view_north, 8.0, corner_east, corner_north, 10.0, (0, 1, 0), "perspective"))
    return poses


def _probes(origin, locations, broome, orchard, road, sidewalk, luke_poly) -> dict:
    spawn = origin["player_spawn"]["position_godot"]

    def road_point(axis, sign, distance):
        east = axis[0] * distance * sign
        north = axis[1] * distance * sign
        if road.buffer(0.2).covers(Point(east, north)):
            godot = to_godot(east, north, 0.2)
            return [round(godot[0], 3), round(godot[1], 3), round(godot[2], 3)]
        return None

    crossings = []
    for axis, sign, label in (
        (orchard, 1, "orchard_north"),
        (orchard, -1, "orchard_south"),
        (broome, 1, "broome_east"),
        (broome, -1, "broome_west"),
    ):
        for distance in (8, 16, 24):
            point = road_point(axis, sign, distance)
            if point:
                crossings.append({"id": f"{label}_{distance}", "position": point})
                break
    luke = next(item for item in locations if item["business_id"] == "lukes")
    center = luke_poly.representative_point()
    inside = [round(to_godot(center.x, center.y, 1.0)[0], 3), 1.0, round(to_godot(center.x, center.y, 1.0)[2], 3)]
    return {
        "spawn": spawn,
        "forward": origin["player_spawn"]["forward_godot"],
        "road_targets": crossings,
        "inside_lukes": inside,
        "lukes_entrance": luke["entrance_position"],
        "sidewalk_y": SIDEWALK_Y,
        "road_y": ROAD_Y,
    }


def main() -> None:
    build()


if __name__ == "__main__":
    main()
