import json
import math
import unittest
from pathlib import Path
from pipeline import prepare, ROOT, rank_photos, ring_area, PILOT, distance_bearing
from visual_jobs import build_jobs, verified_image

class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs=prepare(ROOT)

    def test_survey_dimensions_preserved(self):
        self.assertEqual(len(self.specs),5)
        for b in self.specs:
            g=b["geometry"]
            self.assertAlmostEqual(abs(ring_area(g["local_footprint_east_north_m"])),g["footprint_area_m2"],places=1)
            self.assertGreater(g["height_m"],0)
            self.assertEqual(g["crs"],"EPSG:32118")

    def test_stable_ids_and_input_order(self):
        self.assertEqual([b["geography"]["bin"] for b in self.specs],list(PILOT))
        self.assertEqual(self.specs,prepare(ROOT))

    def test_protected_location_rejected(self):
        with self.assertRaisesRegex(ValueError,"Protected"): prepare(ROOT,["1005447"])

    def test_unknown_location_rejected(self):
        with self.assertRaises(ValueError): prepare(ROOT,["9999999"])

    def test_facades_candidate_not_fact(self):
        for b in self.specs:
            self.assertEqual(b["architecture"]["status"],"unobserved")
            self.assertTrue(any(f["street"]=="ORCHARD ST" for f in b["facade_candidates"]))
            self.assertEqual(b["references"],[])
            for f in b["facade_candidates"]: self.assertEqual(f["status"],"candidate_only")

    def test_photo_ranking(self):
        row={"lat":40., "lng":-74., "id":"x","projection":"PLANE","heading":90,
             "visibility":"public","status":"active"}
        pt=[-73.9999,40.]
        good=rank_photos([row],pt)
        self.assertEqual(len(good),1)
        self.assertEqual(good[0]["review_status"],"candidate_not_visually_verified")
        self.assertEqual(rank_photos([dict(row,heading=270)],pt),[])
        self.assertEqual(rank_photos([dict(row,visibility="private")],pt),[])
        self.assertEqual(rank_photos([row],[-73.9,40.]),[])
        self.assertEqual(len(rank_photos([dict(row,projection="SPHERE",heading=270)],pt)),1)

    def test_visual_jobs_blocked(self):
        jobs=build_jobs(self.specs)
        self.assertGreaterEqual(len(jobs),5)
        self.assertTrue(all(j["status"].startswith("blocked") for j in jobs))
        with self.assertRaises(ValueError): verified_image({"provider":"kartaview"})

if __name__=="__main__": unittest.main()
