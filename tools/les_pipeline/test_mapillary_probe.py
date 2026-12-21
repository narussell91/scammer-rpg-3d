import io
import json
import unittest
from pathlib import Path
from urllib.error import HTTPError
from mapillary_probe import rank, fetch, primary_targets, bbox_for, report, ProbeError

ROOT=Path(__file__).resolve().parent
TARGET={"building_id":"bin:1005273","anchor_lonlat":[-74,40.7],"front_bearing_deg":270}

def row(pid,lon,heading=90,pano=False):
    return {"id":pid,"computed_geometry":{"type":"Point","coordinates":[lon,40.7]},
            "computed_compass_angle":heading,"is_pano":pano,"captured_at":1728000000000}

class FakeOpener:
    def __init__(self,payload): self.payload=payload;self.req=None
    def open(self,req,timeout):
        self.req=req
        return io.BytesIO(json.dumps(self.payload).encode())

class ProbeTests(unittest.TestCase):
    def test_direction_and_dedup(self):
        rows=[row("1",-74.00015),row("2",-73.99985,270),row("3",-74.00015,270),
              row("4",-74.00015,270,True),row("1",-74.00015)]
        r=rank(rows,TARGET)
        self.assertEqual({x["image_id"] for x in r},{"1","4"})
        self.assertTrue(all(x["status"]=="candidate_not_visually_verified" for x in r))
    def test_missing_heading(self):
        r=rank([row("1",-74.00015,None),row("2",-74.00015,None,True)],TARGET)
        self.assertEqual([x["image_id"] for x in r],["2"])
    def test_invalid_coordinates_and_id(self):
        self.assertEqual(rank([row("bad",-74.00015),row("1",float("nan"))],TARGET),[])
    def test_credentials_header_never_query(self):
        op=FakeOpener({"data":[]})
        self.assertEqual(fetch([-74,40,-73.999,40.001],"test-secret",op),([],False))
        self.assertNotIn("test-secret",op.req.full_url)
        self.assertEqual(op.req.get_header("Authorization"),"OAuth test-secret")
    def test_error_is_redacted(self):
        class ErrorOpener:
            def open(self,*args,**kwargs):
                raise HTTPError("https://test.invalid/?token=test-secret",403,"test-secret",{},None)
        with self.assertRaises(ProbeError) as e: fetch([-74,40,-73.999,40.001],"test-secret",ErrorOpener())
        self.assertEqual(str(e.exception),"Mapillary returned HTTP 403")
    def test_missing_key(self):
        with self.assertRaises(ProbeError): fetch([], "", FakeOpener({}))
    def test_report_is_not_reference_approval(self):
        m=json.loads((ROOT/"contract_pilot/manifest.json").read_text())
        targets=primary_targets(m);self.assertEqual(len(targets),5)
        bbox=bbox_for(targets)
        doc=report(targets,[],False,bbox)
        self.assertFalse(doc["coverage_verified"]);self.assertEqual(doc["model_calls"],0)
        self.assertEqual(doc["photos_downloaded"],0)
        self.assertTrue(all(b["status"]=="no_ranked_candidates" for b in doc["buildings"]))
    def test_truncation_flag(self):
        op=FakeOpener({"data":[],"paging":{"next":"https://test/?token=secret"}})
        self.assertEqual(fetch([-74,40,-73.999,40.001],"test-secret",op),([],True))

if __name__=="__main__": unittest.main()
