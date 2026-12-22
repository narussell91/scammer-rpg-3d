"""Offline reproducibility and delivery integrity checks for M11."""
import collections,copy,hashlib,json,math,unittest
from pathlib import Path
from dressing_layout import layout,load_profiles
from retro_style import audit_glb
ROOT=Path(__file__).resolve().parent
BASE=ROOT/"m10_pilot/manifest.json"
OUT=ROOT/"m11_pilot"
class DressingTests(unittest.TestCase):
    def setUp(self):
        self.doc=json.loads(BASE.read_text());self.profiles=load_profiles()
    def test_repeatable_layout(self):
        a=layout(self.doc,self.profiles);b=layout(self.doc,self.profiles)
        self.assertEqual(a,b);self.assertEqual(len(a),46)
        self.assertEqual(len({r["id"] for r in a}),len(a))
        self.assertEqual(collections.Counter(r["kind"] for r in a)["ac"],12)
    def test_review_only_and_protection(self):
        d=copy.deepcopy(self.doc);d["x_upstream"]["production_approved"]=True
        with self.assertRaises(ValueError):layout(d,self.profiles)
        d=copy.deepcopy(self.doc);d["buildings"][0]["storefront_slots"]=[{}]
        with self.assertRaises(ValueError):layout(d,self.profiles)
    def test_bad_window_rejected(self):
        p=copy.deepcopy(self.profiles);p["buildings"]["bin:1005272"]["ac"]=[[4,0]]
        with self.assertRaises(ValueError):layout(self.doc,p)
    def test_pilot_clearance_zones_and_ironwork_concept(self):
        for r in layout(self.doc,self.profiles):
            if r["kind"] in ("bag","box","hydrant","street_pole"):self.assertGreater(r["outward_m"],2.0)
            if r["kind"]=="ac" and r["building_id"]=="bin:1005272":self.assertEqual(r["parameters"]["bay"],2)
            if r["kind"]=="ac" and r["building_id"]=="bin:1005270":self.assertEqual(r["parameters"]["bay"],0)
            self.assertNotEqual(r["kind"],"fire_escape")
    def test_delivery(self):
        p=json.loads((OUT/"placement.json").read_text());model=OUT/p["model"]
        self.assertFalse(p["production_approved"])
        self.assertEqual(p["base_manifest_sha256"],hashlib.sha256(BASE.read_bytes()).hexdigest())
        self.assertEqual(p["sha256"],hashlib.sha256(model.read_bytes()).hexdigest())
        self.assertEqual(p["records"],layout(self.doc,self.profiles))
        self.assertEqual(audit_glb(model),p["audit"])
        self.assertEqual(p["audit"]["errors"],[])
        self.assertLessEqual(p["audit"]["triangles"],1500)
if __name__=="__main__":unittest.main()
