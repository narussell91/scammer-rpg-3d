"""Upstream-side checks. Needs jsonschema and pyproj, not Godot.

    python3 -m unittest discover -s tests/les_pipeline -p 'test_*.py'
"""

import copy
import json
import math
import sys
import unittest
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/geography"))
from crs_util import project_lonlat, unproject  # noqa: E402

FIX = ROOT / "tests/les_pipeline/fixtures"
SYS = ROOT / "systems/les_pipeline"


def load(path):
    return json.loads(Path(path).read_text())


def edit(doc, case):
    doc = copy.deepcopy(doc)
    *parents, last = case["at"].strip("/").split("/")
    node = doc
    for key in parents:
        node = node[int(key)] if isinstance(node, list) else node[key]
    last = int(last) if isinstance(node, list) else last
    if case.get("remove"):
        del node[last]
    else:
        node[last] = case["set"]
    return doc


class Contract(unittest.TestCase):
    def setUp(self):
        self.schema = jsonschema.Draft202012Validator(load(SYS / "building_manifest.schema.json"))
        self.block = load(FIX / "synthetic_block_01.json")

    def test_valid_manifests(self):
        for name in ["synthetic_block_01.json", "slot_02_replacement.json"]:
            self.assertEqual([e.message for e in self.schema.iter_errors(load(FIX / name))], [], name)
        overrides = jsonschema.Draft202012Validator(load(SYS / "authored_overrides.schema.json"))
        self.assertEqual(list(overrides.iter_errors(load(FIX / "authored_overrides.json"))), [])

    def test_invalid_cases_agree_with_schema(self):
        for case in load(FIX / "invalid_cases.json")["cases"]:
            with self.subTest(case["name"]):
                self.assertEqual(self.schema.is_valid(edit(self.block, case)), not case["schema"])

    def test_geo_vectors_match_pyproj(self):
        for v in load(FIX / "geo_vectors.json")["vectors"]:
            e, n = project_lonlat(*v["lonlat"])
            self.assertLess(math.dist((e, n), v["en"]), 0.0005)

    def test_no_real_ids_in_fixtures(self):
        self.assertTrue(self.block["synthetic"])
        self.assertTrue(all(b["building_id"].startswith("syn:") for b in self.block["buildings"]))


def write_vectors():
    """python3 tests/les_pipeline/test_contract.py --write-vectors"""
    o = load(ROOT / "world/geography/WORLD_ORIGIN.json")["origin"]
    rows = []
    for de, dn in [(0, 0), (-21.4, -13.364), (500, 0), (0, 500), (-1500, 900), (3000, -2500), (-4000, -4000)]:
        lon, lat = unproject(o["easting_m"] + de, o["northing_m"] + dn)
        rows.append({"lonlat": [lon, lat], "en": list(project_lonlat(lon, lat))})
    (FIX / "geo_vectors.json").write_text(json.dumps({"source": "pyproj EPSG:4326 -> EPSG:32118 via tools/geography/crs_util.py", "vectors": rows}, indent=1) + "\n")


if __name__ == "__main__":
    if "--write-vectors" in sys.argv:
        write_vectors()
    else:
        unittest.main()
