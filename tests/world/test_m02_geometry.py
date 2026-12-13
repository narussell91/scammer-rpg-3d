"""M02 geography, asset, and placement checks.

Run from the repo root:

    tools/geography/.venv/bin/python -m unittest tests.world.test_m02_geometry -v
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
import unittest
from pathlib import Path

import numpy as np
from pygltflib import GLTF2
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "art" / "m02"))
sys.path.insert(0, str(ROOT / "tools" / "geography"))

import classify_frontages  # noqa: E402
import crs_util  # noqa: E402
import meshlib  # noqa: E402
import place_props  # noqa: E402

HASHES = {
    "world/geography/normalized/buildings.geojson": "8d30c021ec1b376a9fc4767d0d006d8d28d2784b197d04d08a118db6fa564557",
    "world/geography/normalized/entrance_edges.json": "fd8c58076c854a30d63d8db0a5e08d2f58305ba03d29a41290b812b511aa0bfc",
    "world/geography/BUILDING_REGISTER.json": "634a19d0dac5f4835749c98a32dedfd3e1d4414d1411311f673017c75325620c",
    "world/geography/LOCATION_REGISTER.json": "081f1ddb2989e151aa794038e16cdcef5d8c68d8d08098952b1ab2d215ee449f",
    "world/geography/WORLD_ORIGIN.json": "6ab385e80dfe256577c63308d00ea1b07fa63936a237fd25c1a541aae19bbcfc",
    "world/geography/normalized/mesh_metrics.json": "12cb5c66d5c7fd1709f695ec77c71454f1c7502fe8802170e37368d5e11b8b15",
}

MARKERS = {
    "PlayerSpawn": (-18.704, 0.1524, -0.438),
    "lukes": (-16.5926, 0.1524, 1.0288),
    "bar_valentina": (-13.1466, 0.1524, 16.5812),
    "sunday_to_sunday": (2.6802, 0.1524, 13.3315),
    "dudleys": (-9.229, 0.1524, 6.5294),
    "kallmeyer": (-20.686, 0.1524, 36.889),
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _vec3(gltf, blob, accessor_index):
    accessor = gltf.accessors[accessor_index]
    view = gltf.bufferViews[accessor.bufferView]
    start = (view.byteOffset or 0) + (accessor.byteOffset or 0)
    stride = view.byteStride or 12
    if accessor.componentType != 5126:
        raise AssertionError("position accessor is not float")
    points = []
    for i in range(accessor.count):
        points.append(struct.unpack_from("<fff", blob, start + i * stride))
    return points


def _rotate(rotation, point):
    """glTF node quaternion (x, y, z, w) applied to a position. Identity if unset."""
    if not rotation:
        return point
    x, y, z, w = (float(v) for v in rotation)
    u = np.array([x, y, z], dtype=np.float64)
    v = np.array(point, dtype=np.float64)
    spun = v + 2.0 * w * np.cross(u, v) + 2.0 * np.cross(u, np.cross(u, v))
    return (float(spun[0]), float(spun[1]), float(spun[2]))


def _triangles(gltf, prim) -> int:
    return gltf.accessors[prim.indices].count // 3


class FrameTests(unittest.TestCase):
    def test_prop_plus_z_yaw_matches_the_only_helper(self):
        # (dx, dz) = (1, 0) -> pi/2, and that yaw takes local +Z to world +X.
        yaw = meshlib.yaw_for_plus_z(1.0, 0.0)
        self.assertAlmostEqual(yaw, math.pi / 2, places=6)
        spun = meshlib.rotate_y(np.array([0.0, 0.0, 1.0]), yaw)
        self.assertAlmostEqual(float(spun[0]), 1.0, places=5)
        self.assertAlmostEqual(float(spun[2]), 0.0, places=5)
        self.assertAlmostEqual(place_props.yaw_plus_z(1.0, 0.0), yaw, places=9)

    def test_player_minus_z_yaw_is_a_different_helper(self):
        # Camera and player face -Z. yaw -pi/2 points -Z along +X.
        yaw = crs_util.yaw_for_forward(1.0, 0.0)
        self.assertAlmostEqual(yaw, -math.pi / 2, places=6)
        spun = meshlib.rotate_y(np.array([0.0, 0.0, -1.0]), yaw)
        self.assertAlmostEqual(float(spun[0]), 1.0, places=5)
        self.assertAlmostEqual(float(spun[2]), 0.0, places=5)

    def test_east_north_round_trip(self):
        self.assertEqual(crs_util.to_godot(3.0, 4.0, 5.0), (3.0, 5.0, -4.0))
        self.assertEqual(crs_util.from_godot(3.0, 5.0, -4.0), (3.0, 4.0, 5.0))
        got = meshlib.godot_from_en(3.0, 4.0, 5.0)
        self.assertTrue(np.allclose(got, (3.0, 5.0, -4.0)))
        self.assertEqual(meshlib.en_from_godot(got), (3.0, 4.0, 5.0))

    def test_outward_normal_on_a_square_ignores_winding_guess(self):
        square = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)])
        normal = classify_frontages.outward_normal(
            np.array([0.0, 0.0]), np.array([4.0, 0.0]), square
        )
        self.assertTrue(np.allclose(normal, (0.0, -1.0), atol=1e-6))


class SourceTests(unittest.TestCase):
    def test_source_hashes_unchanged(self):
        for relative, expected in HASHES.items():
            self.assertEqual(_sha(ROOT / relative), expected, relative)

    def test_marker_transforms_unchanged(self):
        text = (ROOT / "world/lower_east_side/broome_orchard.tscn").read_text()
        for name, origin in MARKERS.items():
            needle = f'[node name="{name}"'
            start = text.find(needle)
            self.assertGreaterEqual(start, 0, name)
            window = text[start : start + 500]
            transform = window.split("Transform3D(", 1)[1].split(")", 1)[0]
            values = [float(part) for part in transform.split(",")]
            self.assertEqual(len(values), 12, name)
            for got, want in zip(values[-3:], origin):
                self.assertAlmostEqual(got, want, places=4, msg=name)
        visual = text.split('name="BuildingVisual"', 1)[1][:400]
        self.assertIn("visible = false", visual)
        # Buildings, Streets, and the M03 ground/boundary fill.
        self.assertEqual(text.count("authoritative_collision"), 3)
        self.assertIn('groups=["authoritative_collision"]', text)

    def test_seventy_one_ids_and_registered_heights(self):
        geo = json.loads((ROOT / "world/geography/normalized/buildings.geojson").read_text())
        bins = [feature["properties"]["bin"] for feature in geo["features"]]
        self.assertEqual(len(bins), 71)
        self.assertEqual(len(set(bins)), 71)
        register = json.loads((ROOT / "world/geography/BUILDING_REGISTER.json").read_text())
        heights = {item["bin"]: item["height_m"] for item in register["buildings"]}
        style = json.loads((ROOT / "world/buildings/generated/m02/BUILDING_STYLE_REGISTER.json").read_text())
        manifest = json.loads((ROOT / "world/buildings/generated/m02/FACADE_MANIFEST.json").read_text())
        style_bins = [item["bin"] for item in style["buildings"]]
        manifest_bins = [item["bin"] for item in manifest["buildings"]]
        self.assertEqual(sorted(style_bins), sorted(bins))
        self.assertEqual(sorted(manifest_bins), sorted(bins))
        for item in style["buildings"]:
            self.assertAlmostEqual(item["height_m"], heights[item["bin"]], places=3)
            self.assertAlmostEqual(item["roof_y_m"], heights[item["bin"]], places=3)


class FrontageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        geo = json.loads((ROOT / "world/geography/normalized/buildings.geojson").read_text())
        cls.polygons = {}
        for feature in geo["features"]:
            rings = feature["geometry"]["coordinates"]
            polygon = Polygon([(c[0], c[1]) for c in rings[0]], [[(c[0], c[1]) for c in hole] for hole in rings[1:]])
            if not polygon.is_valid:
                polygon = polygon.buffer(0)
            cls.polygons[feature["properties"]["bin"]] = polygon
        cls.style = {
            item["bin"]: item
            for item in json.loads(
                (ROOT / "world/buildings/generated/m02/BUILDING_STYLE_REGISTER.json").read_text()
            )["buildings"]
        }

    def test_outward_normals_leave_the_footprint(self):
        for bin_id, spec in self.style.items():
            polygon = self.polygons[bin_id]
            for edge in spec["edges"]:
                a = np.array(edge["a"], dtype=np.float64)
                b = np.array(edge["b"], dtype=np.float64)
                outward = np.array(edge["outward_en"], dtype=np.float64)
                self.assertAlmostEqual(float(np.linalg.norm(outward)), 1.0, places=3, msg=bin_id)
                mid = (a + b) * 0.5
                self.assertFalse(polygon.covers(Point(*(mid + outward * 0.08))), f"{bin_id} outward is inside")
                self.assertTrue(polygon.covers(Point(*(mid - outward * 0.08))), f"{bin_id} inward missed the footprint")

    def test_public_edges_are_drawn_and_party_walls_have_an_owner(self):
        for bin_id, spec in self.style.items():
            for edge in spec["edges"]:
                if edge["class"] in {"street", "exposed", "courtyard"}:
                    self.assertTrue(edge["draw_wall"], f"{bin_id} {edge['class']} dropped")
                if edge["class"] != "party" or edge["draw_wall"]:
                    continue
                neighbor = edge.get("neighbor_bin")
                self.assertTrue(neighbor, f"{bin_id} party wall has no neighbor")
                self.assertIn(neighbor, self.style)
                mid = (np.array(edge["a"]) + np.array(edge["b"])) * 0.5
                owned = False
                for other in self.style[neighbor]["edges"]:
                    if other["class"] != "party" or not other["draw_wall"]:
                        continue
                    if _segment_distance(mid, np.array(other["a"]), np.array(other["b"])) < 0.35:
                        owned = True
                        break
                self.assertTrue(owned, f"{bin_id} party edge is not drawn by {neighbor}")


class FacadeMeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "world/buildings/generated/m02/facades.glb"
        data = path.read_bytes()
        if data[:4] != b"glTF":
            raise AssertionError("facades.glb missing magic")
        gltf = GLTF2().load(str(path))
        blob = gltf.binary_blob() or b""
        cls.by_bin = {}
        cls.triangle_total = 0
        for node in gltf.nodes or []:
            if node.mesh is None or not str(node.name).startswith("bin_"):
                continue
            points = []
            for prim in gltf.meshes[node.mesh].primitives:
                points.extend(_vec3(gltf, blob, prim.attributes.POSITION))
                cls.triangle_total += _triangles(gltf, prim)
                material = gltf.materials[prim.material]
                textured = material.pbrMetallicRoughness and material.pbrMetallicRoughness.baseColorTexture
                if textured is not None:
                    texcoord = getattr(prim.attributes, "TEXCOORD_0", None)
                    if texcoord is None:
                        raise AssertionError(f"{node.name} textured primitive has no UV")
            cls.by_bin[node.name[4:]] = points
        cls.png = 0
        for image in gltf.images or []:
            view = gltf.bufferViews[image.bufferView]
            start = view.byteOffset or 0
            if blob[start : start + 8] == b"\x89PNG\r\n\x1a\n":
                cls.png += 1
        if gltf.samplers:
            sampler = gltf.samplers[0]
            cls.sampler = (sampler.magFilter, sampler.minFilter, sampler.wrapS, sampler.wrapT)
        else:
            cls.sampler = None

    def test_facade_glb_covers_every_building(self):
        style = json.loads((ROOT / "world/buildings/generated/m02/BUILDING_STYLE_REGISTER.json").read_text())
        self.assertEqual(set(self.by_bin), {item["bin"] for item in style["buildings"]})
        self.assertGreater(self.png, 0)
        self.assertEqual(self.sampler, (9729, 9987, 10497, 10497))
        manifest = json.loads((ROOT / "world/buildings/generated/m02/FACADE_MANIFEST.json").read_text())
        self.assertEqual(self.triangle_total, sum(item["triangles"] for item in manifest["buildings"]))
        self.assertLess(self.triangle_total, 200000)

    def test_footprints_and_roof_heights(self):
        geo = json.loads((ROOT / "world/geography/normalized/buildings.geojson").read_text())
        style = {
            item["bin"]: item
            for item in json.loads(
                (ROOT / "world/buildings/generated/m02/BUILDING_STYLE_REGISTER.json").read_text()
            )["buildings"]
        }
        cells = {}
        for bin_id, points in self.by_bin.items():
            for x, y, z in points:
                self.assertTrue(math.isfinite(x) and math.isfinite(y) and math.isfinite(z), bin_id)
                key = (int(math.floor(x / 0.05)), int(math.floor(z / 0.05)))
                cells.setdefault(key, []).append((x, z))
            ys = [point[1] for point in points]
            roof = float(style[bin_id]["roof_y_m"])
            self.assertGreaterEqual(min(ys), -0.02, bin_id)
            self.assertLess(min(abs(y - roof) for y in ys), 0.05, bin_id)
            limit = roof + 0.36
            if int(bin_id) % 5 == 0 and roof >= 12 and float(style[bin_id]["area_m2"]) >= 80:
                limit = roof + 2.6
            self.assertLessEqual(max(ys), limit, bin_id)
        for feature in geo["features"]:
            bin_id = feature["properties"]["bin"]
            for ring in feature["geometry"]["coordinates"]:
                for coord in ring:
                    x, z = float(coord[0]), float(-coord[1])
                    self.assertTrue(_near(cells, x, z, 0.02), f"{bin_id} vertex {(x, z)} left the mesh")


class LibraryTests(unittest.TestCase):
    def test_twenty_seven_assets(self):
        found = []
        for manifest_path in (
            ROOT / "assets/models/street/ASSET_MANIFEST.json",
            ROOT / "assets/models/environment/ASSET_MANIFEST.json",
        ):
            manifest = json.loads(manifest_path.read_text())
            self.assertIsInstance(manifest, list)
            found.extend(manifest)
        self.assertEqual(len(found), 27)
        ids = [item["asset_id"] for item in found]
        self.assertEqual(len(ids), len(set(ids)))
        for item in found:
            path = ROOT / item["path"]
            data = path.read_bytes()
            self.assertEqual(data[:4], b"glTF", item["path"])
            gltf = GLTF2().load(str(path))
            blob = gltf.binary_blob() or b""
            triangles = 0
            mins = np.array([1e9, 1e9, 1e9])
            maxs = np.array([-1e9, -1e9, -1e9])
            for node in gltf.nodes or []:
                if node.mesh is None:
                    continue
                for prim in gltf.meshes[node.mesh].primitives:
                    triangles += _triangles(gltf, prim)
                    for point in _vec3(gltf, blob, prim.attributes.POSITION):
                        x, y, z = _rotate(node.rotation, point)
                        mins = np.minimum(mins, (x, y, z))
                        maxs = np.maximum(maxs, (x, y, z))
            self.assertEqual(triangles, item["triangle_count"], item["asset_id"])
            self.assertLessEqual(triangles, item["triangle_budget"], item["asset_id"])
            self.assertGreater(triangles, 0)
            self.assertGreaterEqual(float(mins[1]), -0.05, item["asset_id"])
            self.assertGreater(float(maxs[1]), float(mins[1]))


class PlacementTests(unittest.TestCase):
    def test_props_sit_on_the_sidewalk_and_clear_doors(self):
        payload = json.loads((ROOT / "world/buildings/generated/m02/PLACEMENT.json").read_text())
        props = payload["props"]
        self.assertGreater(len(props), 40)
        self.assertLess(len(props), 280)
        self.assertEqual(payload["outdoor_dining"], "not_placed")
        kinds = {}
        for prop in props:
            kinds[prop["asset_id"]] = kinds.get(prop["asset_id"], 0) + 1
            self.assertIn(prop["collision_policy"], {"pole", "trunk", "none"})
        self.assertGreater(kinds.get("streetlight", 0), 8)
        self.assertLess(kinds.get("streetlight", 0), 80)
        self.assertGreater(kinds.get("hydrant", 0), 0)
        self.assertEqual(kinds.get("traffic_signal", 0), 2)
        self.assertEqual(kinds.get("street_sign", 0), 2)
        sidewalks = place_props._polys(place_props.GEO / "sidewalks.geojson")
        from shapely.ops import unary_union

        sidewalk = unary_union(sidewalks)
        roads = unary_union(place_props._polys(place_props.GEO / "roadbed.geojson"))
        buildings = unary_union(place_props._polys(place_props.GEO / "buildings.geojson"))
        entrances = [(name, MARKERS[name][0], MARKERS[name][2]) for name in MARKERS if name != "PlayerSpawn"]
        spawn = MARKERS["PlayerSpawn"]
        points = []
        for prop in props:
            x, y, z = prop["position_xyz"]
            self.assertGreaterEqual(y, -0.05, prop["instance_id"])
            self.assertLess(y, 0.6, prop["instance_id"])
            point = Point(x, -z)
            self.assertTrue(sidewalk.covers(point), prop["instance_id"])
            self.assertFalse(buildings.covers(point), prop["instance_id"])
            self.assertFalse(roads.covers(point), prop["instance_id"])
            self.assertGreater(math.hypot(x - spawn[0], z - spawn[2]), 2.15, prop["instance_id"])
            for name, ex, ez in entrances:
                self.assertGreater(math.hypot(x - ex, z - ez), 1.45, f"{prop['instance_id']} vs {name}")
            points.append((x, z, prop["collision_policy"], prop["asset_id"]))
        for i, (x, z, policy, asset) in enumerate(points):
            for ox, oz, _policy, _asset in points[i + 1 :]:
                self.assertGreater(math.hypot(x - ox, z - oz), 1.15, asset)


def _segment_distance(point, a, b) -> float:
    span = b - a
    length2 = float(np.dot(span, span))
    if length2 < 1e-8:
        return float(np.linalg.norm(point - a))
    t = float(np.clip(np.dot(point - a, span) / length2, 0.0, 1.0))
    return float(np.linalg.norm(point - (a + span * t)))


def _near(cells, x, z, tol) -> bool:
    ix = int(math.floor(x / 0.05))
    iz = int(math.floor(z / 0.05))
    limit = tol * tol
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            for px, pz in cells.get((ix + dx, iz + dz), ()):
                if (px - x) ** 2 + (pz - z) ** 2 <= limit:
                    return True
    return False


if __name__ == "__main__":
    unittest.main()
