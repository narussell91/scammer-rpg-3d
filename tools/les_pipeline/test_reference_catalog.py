import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from reference_catalog import catalog

class TestCatalog(unittest.TestCase):
    def test_provider_merge_is_not_approval(self):
        with TemporaryDirectory() as d:
            dirs=[]
            for provider,host in [("mapillary","www.mapillary.com"),("kartaview","kartaview.org")]:
                root=Path(d)/provider;root.mkdir();dirs.append(root)
                data=b"\xff\xd8\xfftest"
                (root/"42.jpg").write_bytes(data)
                row={"id":"42","provider":provider,"filename":"42.jpg","sha256":hashlib.sha256(data).hexdigest(),"source_url":"https://"+host+"/photo","license":"CC BY-SA","attribution":"Test author","model_upload_approved":True,"review_status":"visually_verified"}
                (root/"references.json").write_text(json.dumps({"references":[row]}))
            doc=catalog(dirs+dirs)
            self.assertEqual(doc["reference_count"],2)
            self.assertTrue(all(not r["model_upload_approved"] for r in doc["references"]))
            self.assertTrue(all(not r["verified_building_ids"] for r in doc["references"]))
            (dirs[0]/"42.jpg").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"hash mismatch"): catalog(dirs)
