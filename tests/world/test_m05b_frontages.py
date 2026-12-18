import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tools/art/m02"))
import build_facades as f


class Frontages(unittest.TestCase):
    def test_fill(self):
        styles = set()
        for n in range(196, 8001, 7):
            length = n/100
            parts = f._intervals((0,length),[],{},n)
            self.assertEqual(parts, f._intervals((0,length),[],{},n))
            cursor = 0
            for lo,hi,_,_,style in parts:
                self.assertAlmostEqual(cursor,lo)
                self.assertGreaterEqual(hi-lo,1.96)
                self.assertLessEqual(hi-lo,7)
                cursor = hi
                styles.add(style)
            self.assertAlmostEqual(cursor,length)
        self.assertEqual(len(styles),4)

    def test_alignment(self):
        slots = {s["business_id"]:s for s in json.loads((f.OUTPUT.parent/"STOREFRONT_SLOTS.json").read_text())["slots"]}
        rows = {s["business_id"]:s for s in json.loads((ROOT/"assets/models/businesses/MANIFEST.json").read_text())["assets"]}
        seen = set()
        for building in json.loads(f.REGISTER.read_text())["buildings"]:
            for edge in building["edges"]:
                for item in edge["businesses"]:
                    key = item["id"]
                    slot, row = slots[key], rows[key]
                    seen.add(key)
                    origin, tangent, _, length = f._frame(edge)
                    expected = origin + tangent * length * item["t"]
                    actual = np.array(slot["anchor_xyz"]) + tangent * row["door_center_x_m"]
                    self.assertLess(np.linalg.norm(expected-actual),.025,key)
                    self.assertEqual(row["width_m"],slot["width_m"])
                    self.assertEqual(row["height_m"],slot["height_m"])
                    self.assertGreater(row["width_m"]/2-abs(row["door_center_x_m"]),.82)
                    self.assertTrue((ROOT/row["path"][6:]).is_file())
                    if key == "lukes":
                        scene = (ROOT/"world/lower_east_side/authored_placements.tscn").read_text()
                        self.assertIn(row["path"],scene)
                        self.assertIn(", ".join(f"{v:g}" for v in slot["anchor_xyz"])+")",scene)
        self.assertEqual(seen,set(f.FIT))


if __name__ == "__main__":
    unittest.main()
