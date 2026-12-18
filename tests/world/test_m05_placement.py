"""Placement manifest, pilot closures, and the authored scene stay in scope."""

from __future__ import annotations

import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs" / "world" / "m05" / "LOCATION_PLACEMENT.json"
CLOSURES = ROOT / "world" / "buildings" / "generated" / "m05" / "PILOT_CLOSURES.json"
SCENE = ROOT / "world" / "lower_east_side" / "authored_placements.tscn"
WORLD = ROOT / "world" / "lower_east_side" / "broome_orchard.tscn"
SLOTS = ROOT / "world" / "buildings" / "generated" / "m02" / "STOREFRONT_SLOTS.json"


class PlacementManifest(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(MANIFEST.read_text())
        self.closures = json.loads(CLOSURES.read_text())

    def test_five_locations_match_surveyed_slots(self):
        slots = {row["business_id"]: row for row in json.loads(SLOTS.read_text())["slots"]}
        locations = {row["location_id"]: row for row in self.doc["locations"]}
        self.assertEqual(set(locations), set(slots))
        for business_id, slot in slots.items():
            row = locations[business_id]
            self.assertEqual(row["building_id"], "bin:" + slot["bin"])
            self.assertEqual(row["frontage_width_m"], slot["width_m"])
            self.assertEqual(row["anchor_xyz"], slot["anchor_xyz"])
            self.assertEqual(row["front"], "+Z")
            self.assertGreater(row["sidewalk"][0]["available_sidewalk_m"], 1.5)

    def test_corner_is_a_right_angle(self):
        corners = self.doc["corner_angles"]["1005447"]
        broome_orchard = [
            corner
            for corner in corners
            if set(corner["streets"]) == {"BROOME ST", "ORCHARD ST"}
        ]
        self.assertEqual(len(broome_orchard), 1)
        self.assertAlmostEqual(broome_orchard[0]["outward_angle_deg"], 90.0, delta=1.0)

    def test_cracks_are_sealed_and_the_alley_stays_open(self):
        for wall in self.closures["walls"]:
            self.assertGreaterEqual(wall["separation_m"], 0.012)
            self.assertLessEqual(wall["separation_m"], 0.38)
            self.assertGreaterEqual(wall["overlap_m"], 0.35)
        alley = [
            row
            for row in self.closures["preserved"]
            if row.get("bin") == "1005447" and row.get("neighbor_bin") == "1005448" and row.get("edge") == 2
        ]
        self.assertEqual(len(alley), 1)
        self.assertGreater(alley[0]["separation_m"], 1.2)
        self.assertLess(alley[0]["separation_m"], 1.5)

    def test_aprons_do_not_invent_a_wide_setback(self):
        streets = {(row["bin"], row["street"]) for row in self.closures["aprons"]}
        self.assertIn(("1005447", "ORCHARD ST"), streets)
        self.assertIn(("1005448", "ORCHARD ST"), streets)
        self.assertNotIn(("1005448", "ALLEN ST"), streets)
        self.assertNotIn(("1005447", "BROOME ST"), streets)
        for apron in self.closures["aprons"]:
            for quad in apron["quads"]:
                self.assertLessEqual(quad["width_start_m"], 1.85)
                self.assertLessEqual(quad["width_end_m"], 1.85)

    def test_authored_scene_is_outside_the_generator_output(self):
        text = SCENE.read_text()
        self.assertIn('location_id = "lukes"', text)
        self.assertIn('asset_group = "ground"', text)
        self.assertIn('asset_group = "upper"', text)
        self.assertIn('asset_group = "props"', text)
        self.assertIn("storefront_lukes", text)
        self.assertIn("planter_152", text)
        self.assertIn("urban_seed:28", text)
        self.assertIn("corner_roof_tower.tscn", text)
        self.assertNotIn("generated", str(SCENE.relative_to(ROOT)))
        world = WORLD.read_text()
        self.assertIn("fog_density = 0.0024", world)
        self.assertIn("res://world/lower_east_side/authored_placements.tscn", world)
        for business, position in {
            "lukes": "-16.592600, 0.152400, 1.028800",
            "kallmeyer": "-20.686000, 0.152400, 36.889000",
        }.items():
            self.assertIn(position, world)

    def test_lukes_basis_points_plus_z_at_the_street(self):
        # Godot Basis(UP, yaw) sends local +Z to (sin yaw, 0, cos yaw).
        yaw = 2.769955
        forward = (math.sin(yaw), 0.0, math.cos(yaw))
        text = SCENE.read_text()
        self.assertIn("-18.0865, 0, 1.2515", text)
        self.assertAlmostEqual(forward[0], 0.363142, delta=1e-4)
        self.assertAlmostEqual(forward[2], -0.931734, delta=1e-4)


if __name__ == "__main__":
    unittest.main()
