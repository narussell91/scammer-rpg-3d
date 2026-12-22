"""Offline regression tests for the checked-in interpretive delivery."""
import hashlib,json,struct,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
class StudyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=json.loads((ROOT/"contract_pilot/manifest.json").read_text())
        cls.out=ROOT/"archetype_pilot"
        cls.doc=json.loads((cls.out/"manifest.json").read_text())
    def test_geometry_and_no_observed_features(self):
        self.assertEqual(self.doc["frame"],self.base["frame"])
        self.assertFalse(self.doc["x_upstream"]["production_approved"])
        for old,new in zip(self.base["buildings"],self.doc["buildings"]):
            for key in ("building_id","geo","placement","footprint_en_m","frontage_edges","edges","dimensions","collision"):
                self.assertEqual(old[key],new[key])
            self.assertEqual(new["fire_escape_status"],"unknown")
            self.assertEqual(new["fire_escapes"],[])
            self.assertEqual(new["storefront_slots"],[])
            self.assertEqual(new["confidence"]["facade"],"unknown")
    def test_glb_hash_atlas_and_budget(self):
        keys=set()
        for b in self.doc["buildings"]:
            asset=b["asset"];data=(self.out/asset["model"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(),asset["sha256"])
            self.assertEqual(data[:4],b"glTF")
            self.assertEqual(struct.unpack_from("<I",data,8)[0],len(data))
            n,typ=struct.unpack_from("<II",data,12);self.assertEqual(typ,0x4e4f534a)
            model=json.loads(data[20:20+n])
            primitives=[p for m in model["meshes"] for p in m["primitives"]]
            self.assertEqual(len(primitives),1)
            self.assertEqual(model["accessors"][primitives[0]["indices"]]["count"]//3,asset["triangle_count"])
            self.assertLessEqual(asset["triangle_count"],3000)
            self.assertEqual(len(model["materials"]),1)
            self.assertEqual(len(model["images"]),1)
            keys.add(asset["materials"][0]["shared_key"])
        self.assertEqual(len(keys),1)
    def test_diverse_integer_profiles(self):
        profiles=[b["x_upstream"]["design_profile"] for b in self.doc["buildings"]]
        for k in ("family","stories","bays","shop_bays","entry_side","shop_style"):
            self.assertGreater(len({p[k] for p in profiles}),1)
if __name__=="__main__":unittest.main()
