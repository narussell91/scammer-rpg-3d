import unittest
from mapillary_reference_pack import CANDIDATES, cdn_url

class TestReferencePack(unittest.TestCase):
    def test_bounded(self):
        self.assertEqual(len(CANDIDATES),5)
        self.assertLessEqual(len(set(i for v in CANDIDATES.values() for i in v)),8)
    def test_cdn(self):
        self.assertTrue(cdn_url("https://scontent.example.fbcdn.net/path"))
        self.assertTrue(cdn_url("https://images.mapillary.com/path"))
        for url in ["http://mapillary.com/a","https://mapillary.com.bad.test/a","https://foo@mapillary.com/a","https://mapillary.com:81/a","https://127.0.0.1/a"]:
            self.assertFalse(cdn_url(url))
