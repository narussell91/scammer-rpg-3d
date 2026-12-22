import unittest
from kartaview_diverse import select_diverse

class DiversityTest(unittest.TestCase):
    def test_diversity_and_limit(self):
        def row(i,seq,x):
            return {"id":str(i),"sequence_id":seq,"sequence_index":i*4,
                    "position":[-73.99+x/84300,40.718],"processed":"BLURRED"}
        sites=[("a",[-73.99,40.718]),("b",[-73.989,40.718])]
        rows=[row(i,"a",i*10) for i in range(12)]+[row(20+i,"b",80+i*10) for i in range(4)]
        result=select_diverse(rows,sites,10)
        self.assertLessEqual(len(result),10)
        self.assertEqual({r["sequence_id"] for r in result},{"a","b"})
        self.assertLessEqual(sum(r["sequence_id"]=="a" for r in result),7)
    def test_reject_unprocessed_and_far(self):
        r={"id":"1","sequence_id":"1","sequence_index":0,"position":[-73.99,40.718],"processed":"RAW"}
        self.assertEqual(select_diverse([r], [("a",r["position"])]),[])
        self.assertEqual(select_diverse([{**r,"processed":"BLURRED"}],[("far",[0,0])]),[])
