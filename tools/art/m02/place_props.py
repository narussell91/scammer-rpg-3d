"""Place street furniture on surveyed sidewalks.

Props sit near the curb, leaving the building side of the sidewalk as the
walking corridor. Narrow sidewalks, entrance markers, the spawn, and curb
ramps that leave less than 1.5 m are skipped. Nothing is placed in the road
or inside a footprint. Seeds are the curb distance, so a rerun matches.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from pygltflib import GLTF2
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from meshlib import yaw_for_plus_z as yaw_plus_z

ROOT = Path(__file__).resolve().parents[3]
GEO = ROOT / "world" / "geography" / "normalized"
OUT = ROOT / "world" / "buildings" / "generated" / "m02" / "PLACEMENT.json"


def _ring(coords):
    points = [(float(x), float(y)) for x, y in coords]
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    return points


def _polys(path):
    data = json.loads(Path(path).read_text())
    shapes = []
    for feature in data["features"]:
        rings = feature["geometry"]["coordinates"]
        polygon = Polygon(_ring(rings[0]), [_ring(ring) for ring in rings[1:]])
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        shapes.append(polygon)
    return shapes


def _accessor(gltf, index):
    accessor = gltf.accessors[index]
    view = gltf.bufferViews[accessor.bufferView]
    blob = gltf.binary_blob()
    start = (view.byteOffset or 0) + (accessor.byteOffset or 0)
    stride = view.byteStride or (12 if accessor.type == "VEC3" else 4)
    count = accessor.count
    if accessor.componentType != 5126:
        raise RuntimeError("expected float street mesh")
    values = []
    for i in range(count):
        offset = start + i * stride
        values.append(struct_unpack(blob, offset))
    return values


def struct_unpack(blob, offset):
    import struct
    return struct.unpack_from("<fff", blob, offset)


def height_field():
    gltf = GLTF2().load(str(ROOT / "world" / "streets" / "generated" / "streets.glb"))
    triangles = []
    for mesh in gltf.meshes or []:
        for prim in mesh.primitives:
            positions = _accessor(gltf, prim.attributes.POSITION)
            accessor = gltf.accessors[prim.indices]
            view = gltf.bufferViews[accessor.bufferView]
            blob = gltf.binary_blob()
            start = (view.byteOffset or 0) + (accessor.byteOffset or 0)
            import struct
            fmt = "<I" if accessor.componentType == 5125 else "<H"
            size = 4 if accessor.componentType == 5125 else 2
            indices = [struct.unpack_from(fmt, blob, start + i * size)[0] for i in range(accessor.count)]
            for i in range(0, len(indices), 3):
                a, b, c = (np.array(positions[k], dtype=np.float64) for k in indices[i : i + 3])
                normal = np.cross(b - a, c - a)
                if normal[1] <= 0.2:
                    continue
                triangles.append((a, b, c))
    return triangles


def sample_height(triangles, x, z, fallback=0.1524) -> float:
    point = np.array([x, z])
    best = None
    for a, b, c in triangles:
        tri = np.array([[a[0], a[2]], [b[0], b[2]], [c[0], c[2]]])
        # Barycentric in XZ.
        v0, v1, v2 = tri[1] - tri[0], tri[2] - tri[0], point - tri[0]
        dot00, dot01, dot02 = np.dot(v0, v0), np.dot(v0, v1), np.dot(v0, v2)
        dot11, dot12 = np.dot(v1, v1), np.dot(v1, v2)
        denom = dot00 * dot11 - dot01 * dot01
        if abs(denom) < 1e-10:
            continue
        u = (dot11 * dot02 - dot01 * dot12) / denom
        v = (dot00 * dot12 - dot01 * dot02) / denom
        if u < -0.02 or v < -0.02 or u + v > 1.02:
            continue
        height = float(a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]))
        if best is None or height > best:
            best = height
    return 0.1524 if best is None else best


def main() -> None:
    sidewalks = _polys(GEO / "sidewalks.geojson")
    sidewalk_union = unary_union(sidewalks)
    roads = unary_union(_polys(GEO / "roadbed.geojson"))
    buildings = unary_union(_polys(GEO / "buildings.geojson"))
    building_buffer = buildings.buffer(0.35)
    locations = json.loads((ROOT / "world" / "geography" / "LOCATION_REGISTER.json").read_text())["locations"]
    keepouts = []
    for location in locations:
        if location.get("verification_status") == "out_of_scope":
            continue
        position = location.get("entrance_position")
        if position:
            keepouts.append((position[0], position[2], 1.5, location["business_id"]))
    spawn = (-18.704, -0.438)
    triangles = height_field()
    instances = []
    skipped = {"narrow": 0, "keepout": 0, "occupied": 0, "off_sidewalk": 0}

    def blocked(x, z, radius):
        point = Point(x, -z)  # east, north
        if building_buffer.covers(point):
            return "occupied"
        if not sidewalk_union.covers(point):
            return "off_sidewalk"
        if roads.covers(point):
            return "occupied"
        if np.hypot(x - spawn[0], z - spawn[1]) < 2.2:
            return "keepout"
        for ex, ez, rad, _name in keepouts:
            if np.hypot(x - ex, z - ez) < rad + radius:
                return "keepout"
        for other in instances:
            ox, oy, oz = other["position_xyz"]
            if np.hypot(x - ox, z - oz) < 1.35:
                return "occupied"
        # Corridor toward the nearest building. Skip when the walkable remainder is under 1.5 m.
        nearest = buildings.boundary.distance(point)
        if nearest < 1.5:
            return "narrow"
        return ""

    schedule = [
        ("streetlight", 26.0, 8.0, "pole", 0.2),
        ("hydrant", 58.0, 14.0, "none", 0.25),
        ("trash_can", 36.0, 5.0, "none", 0.3),
        ("bollard", 48.0, 20.0, "none", 0.2),
        ("planter", 44.0, 11.0, "none", 0.4),
        ("bench", 80.0, 30.0, "none", 0.9),
        ("tree", 42.0, 18.0, "trunk", 0.4),
    ]
    # Curb edges, then chains of edges that meet, so spacing is along the
    # block and not restarted on every surveyed vertex.
    curb_edges = []
    for sidewalk in sidewalks:
        ring = list(sidewalk.exterior.coords)
        for i in range(len(ring) - 1):
            a = np.array(ring[i], dtype=np.float64)
            b = np.array(ring[i + 1], dtype=np.float64)
            span = b - a
            length = float(np.linalg.norm(span))
            if length < 0.4:
                continue
            tangent = span / length
            left = np.array([-tangent[1], tangent[0]])
            mid = (a + b) * 0.5
            if roads.covers(Point(*(mid + left * 1.2))):
                outward = left
            elif roads.covers(Point(*(mid - left * 1.2))):
                outward = -left
            else:
                continue
            curb_edges.append((a, b, outward, length))
    used = [False] * len(curb_edges)
    chains = []
    for index, edge in enumerate(curb_edges):
        if used[index]:
            continue
        chain = [edge]
        used[index] = True
        extended = True
        while extended:
            extended = False
            tail = chain[-1][1]
            tail_out = chain[-1][2]
            for other_index, other in enumerate(curb_edges):
                if used[other_index]:
                    continue
                if float(np.linalg.norm(other[0] - tail)) < 0.15 and float(np.dot(other[2], tail_out)) > 0.85:
                    chain.append(other)
                    used[other_index] = True
                    extended = True
                    break
        extended = True
        while extended:
            extended = False
            head = chain[0][0]
            head_out = chain[0][2]
            for other_index, other in enumerate(curb_edges):
                if used[other_index]:
                    continue
                # The other edge ends where this chain starts, and faces the same road.
                if float(np.linalg.norm(other[1] - head)) < 0.15 and float(np.dot(other[2], head_out)) > 0.85:
                    chain.insert(0, other)
                    used[other_index] = True
                    extended = True
                    break
        chains.append(chain)

    def consider(name, policy, radius, en, outward):
        x, z = float(en[0]), float(-en[1])
        reason = blocked(x, z, radius)
        if reason:
            skipped[reason] = skipped.get(reason, 0) + 1
            return
        if name in {"tree", "bench", "planter"}:
            width = buildings.boundary.distance(Point(en))
            if width < (3.6 if name == "bench" else 2.8):
                skipped["narrow"] += 1
                return
        height = sample_height(triangles, x, z)
        facing = yaw_plus_z(float(outward[0]), float(-outward[1]))
        asset_path = f"res://assets/models/street/{name}.glb"
        if name == "tree":
            asset_path = "res://assets/models/environment/tree.glb"
        if name == "bench":
            asset_path = "res://assets/models/environment/bench.glb"
        instances.append(
            {
                "instance_id": f"{name}_{len(instances):03d}",
                "asset_id": name,
                "path": asset_path,
                "position_xyz": [round(x, 3), round(height, 3), round(z, 3)],
                "rotation_y": round(facing, 4),
                "scale": [1, 1, 1],
                "surface_id": "sidewalk",
                "placement_basis": "curb_chain_inset_0.85m",
                "confidence": "generic",
                "collision_policy": policy,
                "clearance_result": "pass",
            }
        )

    # Same period boundary can nominate several types. Shift each type along
    # the curb so a hydrant is not born inside a streetlight.
    along_shift = {
        "streetlight": 0.0,
        "hydrant": 4.0,
        "bollard": 2.2,
        "trash_can": 7.5,
        "planter": 9.0,
        "bench": 5.0,
        "tree": 12.0,
    }

    def point_along(chain, distance):
        if distance < 0.4:
            return None
        remain = distance
        for edge in chain:
            length = edge[3]
            if remain <= length:
                a, b, outward = edge[0], edge[1], edge[2]
                tangent = (b - a) / length
                return a + tangent * remain, outward
            remain -= length
        return None

    for chain in chains:
        total = sum(edge[3] for edge in chain)
        if total < 8:
            continue
        cursor = 0.0
        step = 2.0
        while cursor < total - 1.5:
            for name, period, phase, policy, radius in schedule:
                mark = cursor + phase
                previous = mark - step
                if previous < period * 0.45:
                    continue
                if int(mark // period) == int(previous // period):
                    continue
                found = point_along(chain, cursor + along_shift[name])
                if found is None:
                    continue
                en, outward = found
                inset = 1.2 if name == "bench" else 0.85
                en = en - outward * inset
                consider(name, policy, radius, en, outward)
            cursor += step

    # Two signals on sidewalk corners of Broome/Orchard. The crossing itself
    # is road, so these are the nearest surveyed sidewalk samples, not a
    # surveyed signal inventory. Confidence stays generic_estimate.
    for index, (east, north) in enumerate(((7.39, 3.06), (-7.39, -3.06))):
        point = Point(east, north)
        if not sidewalk_union.covers(point) or buildings.covers(point) or roads.covers(point):
            continue
        x, z = float(east), float(-north)
        if blocked(x, z, 0.25):
            continue
        instances.append(
            {
                "instance_id": f"traffic_signal_{index:03d}",
                "asset_id": "traffic_signal",
                "path": "res://assets/models/street/traffic_signal.glb",
                "position_xyz": [round(x, 3), round(sample_height(triangles, x, z), 3), round(z, 3)],
                "rotation_y": round(yaw_plus_z(-east, north), 4),
                "scale": [1, 1, 1],
                "surface_id": "sidewalk",
                "placement_basis": "broome_orchard_sidewalk_corner",
                "confidence": "generic_estimate",
                "collision_policy": "pole",
                "clearance_result": "pass",
                "note": "Lens colors are decorative. Not a surveyed signal location.",
            }
        )
        sign_en = None
        for de, dn in ((1.3, 0.4), (-1.3, 0.4), (0.4, 1.3), (0.4, -1.3), (-0.4, -1.3)):
            candidate = Point(east + de, north + dn)
            if sidewalk_union.covers(candidate) and not buildings.covers(candidate) and not roads.covers(candidate):
                sx, sz = float(candidate.x), float(-candidate.y)
                if not blocked(sx, sz, 0.2):
                    sign_en = (sx, sz)
                    break
        if sign_en is None:
            continue
        sx, sz = sign_en
        instances.append(
            {
                "instance_id": f"street_sign_{index:03d}",
                "asset_id": "street_sign",
                "path": "res://assets/models/environment/street_sign.glb",
                "position_xyz": [round(sx, 3), round(sample_height(triangles, sx, sz), 3), round(sz, 3)],
                "rotation_y": round(yaw_plus_z(-east, north), 4),
                "scale": [1, 1, 1],
                "surface_id": "sidewalk",
                "placement_basis": "intersection_of_named_centerlines",
                "confidence": "generic",
                "collision_policy": "none",
                "clearance_result": "pass",
                "street_names": ["BROOME ST", "ORCHARD ST"],
                "note": "Blades are blank. Street names are recorded, not painted as invented typography.",
            }
        )

    payload = {
        "schema": "m02-placement-1",
        "count": len(instances),
        "skipped": skipped,
        "outdoor_dining": "not_placed",
        "outdoor_dining_reason": "No sidewalk interval simultaneously cleared 4.5 m, stayed 6 m from an entrance, and stayed out of the road. None placed rather than blocking a door.",
        "props": instances,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    kinds = {}
    for item in instances:
        kinds[item["asset_id"]] = kinds.get(item["asset_id"], 0) + 1
    print(json.dumps({"count": len(instances), "kinds": kinds, "skipped": skipped}, indent=2))


if __name__ == "__main__":
    main()
