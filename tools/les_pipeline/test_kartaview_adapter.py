import unittest
import base64
from kartaview_adapter import normalize, photo_rows, cdn_allowed, delivery_url, select, acquire, AdapterError

class TestAdapter(unittest.TestCase):
    def row(self):
        return {"id":"42","lat":"40.7181","lng":"-73.9903","sequenceId":"123","sequenceIndex":100,"sequence":{"userId":8}}
    def test_normalize(self):
        r=normalize(self.row())
        self.assertEqual(r["creator_id"],"8")
        self.assertEqual(r["sequence_index"],100)
        self.assertEqual(r["source_url"],"https://kartaview.org/details/123/100")
    def test_private(self):
        self.assertIsNone(normalize({**self.row(),"visibility":"private"}))
    def test_malformed(self):
        self.assertIsNone(normalize({**self.row(),"lat":"nan"}))
        self.assertIsNone(normalize({**self.row(),"sequenceIndex":-1}))
    def test_shape(self):
        with self.assertRaises(AdapterError): photo_rows({"status":{"apiCode":401}})
        self.assertEqual(photo_rows({"status":{"apiCode":600},"result":{"data":[self.row()]}}),[self.row()])
    def test_cdn(self):
        self.assertTrue(cdn_allowed("https://storage.googleapis.com/kartaview-public/a"))
        self.assertTrue(cdn_allowed("https://storage.openstreetcam.org/a"))
        self.assertFalse(cdn_allowed("https://kartaview.org.evil.net/a"))
        self.assertFalse(cdn_allowed("https://storage.googleapis.com/unrelated/a"))
        self.assertFalse(cdn_allowed("http://kartaview.org/a"))
    def test_delivery_url(self):
        legacy="https://storage9.openstreetcam.org/files/photo/2018/12/8/th/1312265_8d271_1594.jpg"
        expected="https://cdn.kartaview.org/insecure/aHR0cHM6Ly9zdG9yYWdlOS5vcGVuc3RyZWV0Y2FtLm9yZy9maWxlcy9waG90by8yMDE4LzEyLzgvdGgvMTMxMjI2NV84ZDI3MV8xNTk0LmpwZw=="
        self.assertEqual(delivery_url(legacy),expected)
        self.assertEqual(base64.urlsafe_b64decode(expected.rsplit("/",1)[1]).decode(),legacy)
        for url in ("https://evil.example/files/photo/a.jpg","https://storage9.openstreetcam.org/other.jpg",legacy+"?secret=value","https://storage9.openstreetcam.org/files/photo/../a.jpg"):
            with self.assertRaises(AdapterError): delivery_url(url)
    def test_select(self):
        r=normalize(self.row())
        target={"geo":{"anchor_lonlat":r["position"]}}
        self.assertEqual(select([r],[target]),[r])
        self.assertEqual(select([r],[{"geo":{"anchor_lonlat":[0,0]}}]),[])
