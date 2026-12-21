import math
import unittest
from contract_export import prepare, local, unproject, ROOT, primary
from pipeline import PILOT, read, ring_area

class ContractExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=prepare(ROOT)
    def test_real_manifest_and_exact_footprints(self):
        self.assertFalse(self.doc["synthetic"])
        geo=read(ROOT/"world/geography/normalized/buildings.geojson")["features"]
        for b in self.doc["buildings"]:
            f=next(f for f in geo if f["properties"]["building_id"]==b["building_id"])
            self.assertEqual({tuple(p) for p in b["footprint_en_m"]},{tuple(p) for p in f["geometry"]["coordinates"][0][:-1]})
            self.assertEqual(b["dimensions"]["roof_height_m"],f["properties"]["height_m"])
            self.assertGreater(ring_area(b["footprint_en_m"]),0)
    def test_frontage_anchor_axes_and_dimensions(self):
        for b in self.doc["buildings"]:
            r=b["footprint_en_m"];p=b["placement"];a=p["anchor_en_m"];bearing=p["front_bearing_deg"]
            front=b["frontage_edges"]
            start,end=r[front[0]],r[(front[-1]+1)%len(r)]
            x1,y1=local(start,a,bearing);x2,y2=local(end,a,bearing)
            self.assertAlmostEqual(y1,0,places=7)
            self.assertAlmostEqual(y2,0,places=7)
            self.assertAlmostEqual(x1+x2,0,places=7)
            self.assertLess(x1,x2)
            self.assertLess(sum(local(v,a,bearing)[1] for v in r)*-1,0)
            self.assertEqual(p["base_elevation_m"],0)
    def test_no_unobserved_art_or_projection(self):
        for b in self.doc["buildings"]:
            self.assertEqual(b["fire_escape_status"],"unknown")
            self.assertEqual(b["storefront_slots"],[])
            self.assertEqual(b["fire_escapes"],[])
            self.assertEqual(b["confidence"]["facade"],"unknown")
            self.assertTrue(all(e["max_projection_m"]==0 for e in b["edges"]))
            self.assertEqual(sorted(e["index"] for e in b["edges"]),list(range(len(b["footprint_en_m"]))))
    def test_protected_building_fails_closed(self):
        with self.assertRaises(ValueError): prepare(ROOT,["1005447"])
    def test_origin_inverse(self):
        o=read(ROOT/"world/geography/WORLD_ORIGIN.json")["origin"]
        lon,lat=unproject(o["easting_m"],o["northing_m"])
        self.assertAlmostEqual(lon,o["longitude"],places=7)
        self.assertAlmostEqual(lat,o["latitude"],places=7)
    def test_deterministic(self):
        self.assertEqual(self.doc,prepare(ROOT))
if __name__=="__main__": unittest.main()
