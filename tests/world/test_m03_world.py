"""M03 ground coverage, boundary, and storefront-slot checks.

    tools/geography/.venv/bin/python -m unittest tests.world.test_m03_world -v
"""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
from pygltflib import GLTF2
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "art" / "m02"))

import ground_continuity  # noqa: E402
import meshlib  # noqa: E402

MARKERS = {
    "PlayerSpawn": (-18.704, 0.1524, -0.438),
    "lukes": (-16.5926, 0.1524, 1.0288),
    "bar_valentina": (-13.1466, 0.1524, 16.5812),
    "sunday_to_sunday": (2.6802, 0.1524, 13.3315),
    "dudleys": (-9.229, 0.1524, 6.5294),
    "kallmeyer": (-20.686, 0.1524, 36.889),
}


class GroundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = ground_continuity.plan()

    def test_fill_covers_gaps_without_covering_surveyed_surfaces(self):
        plan = self.plan
        real = plan["interiors"].difference(plan["buildings"]).difference(plan["road_visual"]).difference(plan["sidewalk_visual"])
        if not plan["seams"].is_empty:
            real = real.union(plan["seams"])
        open_area = real.difference(plan["fill"].buffer(0.05)).area
        self.assertLess(open_area, 1.0, "uncovered gap remains")
        self.assertGreater(plan["fill"].area, 3000.0)
        self.assertLess(plan["fill"].intersection(plan["road_visual"]).area, 0.5)
        self.assertLess(plan["fill"].intersection(plan["sidewalk_visual"]).area, 0.5)
        self.assertLess(plan["fill"].intersection(plan["courtyards"]).area, 0.5)
        inner = plan["buildings"].buffer(-0.12)
        self.assertLess(plan["fill"].intersection(inner).area, 1.0)

    def test_entrances_stay_on_surveyed_ground_inside_the_wall(self):
        shell = self.plan["shell"]
        # The wall follows exterior rings only. Interior lot edges are not the map limit.
        exterior = ground_continuity._exteriors(shell)
        for name, (x, _y, z) in MARKERS.items():
            point = Point(x, -z)
            self.assertTrue(shell.buffer(0.05).covers(point), name)
            self.assertGreater(point.distance(exterior), 1.5, name)
            self.assertFalse(self.plan["fill"].covers(point), name)

    def test_outer_creep_is_not_a_new_block(self):
        self.assertLess(self.plan["creep"].area, 400.0)
        report = json.loads((ROOT / "world/streets/generated/m03/GROUND_REPORT.json").read_text())
        self.assertEqual(report["markings"], "not_added")
        self.assertGreater(report["boundary_length_m"], 500.0)
        self.assertAlmostEqual(report["wall_height_m"], 1.15, places=2)

    def test_fill_mesh_normals_point_up_and_wall_is_separate(self):
        path = ROOT / "world/streets/generated/m03/ground_fill.glb"
        gltf = GLTF2().load(str(path))
        names = [node.name for node in gltf.nodes or []]
        self.assertIn("ground_fill", names)
        self.assertIn("boundary_wall", names)
        blob = gltf.binary_blob() or b""
        ground = next(node for node in gltf.nodes if node.name == "ground_fill")
        for prim in gltf.meshes[ground.mesh].primitives:
            accessor = gltf.accessors[prim.attributes.NORMAL]
            view = gltf.bufferViews[accessor.bufferView]
            start = (view.byteOffset or 0) + (accessor.byteOffset or 0)
            stride = view.byteStride or 12
            for i in range(min(accessor.count, 40)):
                nx, ny, nz = struct_unpack(blob, start + i * stride)
                self.assertGreater(ny, 0.9, (nx, ny, nz))


class StorefrontSlotTests(unittest.TestCase):
    def test_five_slots_face_outward_from_the_footprint_edge(self):
        doc = json.loads((ROOT / "world/buildings/generated/m02/STOREFRONT_SLOTS.json").read_text())
        slots = {slot["business_id"]: slot for slot in doc["slots"]}
        self.assertEqual(set(slots), {"lukes", "bar_valentina", "dudleys", "sunday_to_sunday", "kallmeyer"})
        style = {
            item["bin"]: item
            for item in json.loads((ROOT / "world/buildings/generated/m02/BUILDING_STYLE_REGISTER.json").read_text())["buildings"]
        }
        for business_id, slot in slots.items():
            spun = meshlib.rotate_y(np.array([0.0, 0.0, 1.0]), slot["yaw_y"])
            self.assertAlmostEqual(float(np.linalg.norm(spun)), 1.0, places=5)
            matched = None
            for edge in style[slot["bin"]]["edges"]:
                for business in edge["businesses"]:
                    if business["id"] == business_id:
                        matched = edge
            self.assertIsNotNone(matched, business_id)
            outward = meshlib.godot_from_en(matched["outward_en"][0], matched["outward_en"][1], 0.0)
            outward = outward / np.linalg.norm(outward)
            self.assertGreater(float(np.dot(spun, outward)), 0.99, business_id)
            anchor = np.array(slot["anchor_xyz"])
            self.assertAlmostEqual(float(anchor[1]), 0.0, places=4)
            self.assertGreater(slot["width_m"], 1.4)
            self.assertGreater(slot["triangles"], 0)


def struct_unpack(blob, offset):
    import struct

    return struct.unpack_from("<fff", blob, offset)


if __name__ == "__main__":
    unittest.main()
