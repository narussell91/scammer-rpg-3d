import copy, json, unittest, hashlib
from pathlib import Path
from architectural_profiles import load_catalog, resolve, choose, GROUPS
from molding import sweep
from retro_style import audit_glb

ROOT=Path(__file__).resolve().parent
class Recorder:
    def __init__(self): self.faces=[]
    def face(self,pts,material):self.faces.append((pts,material))
class Front:
    a=(0,0);t=(1,0);n=(0,1)
    def __init__(self):self.m=Recorder()

class CatalogTests(unittest.TestCase):
    def test_pilot_and_archetypes(self):
        c=load_catalog()
        for sel in c["pilot"].values(): 
            resolved=resolve(c,sel)
            for k in GROUPS:self.assertEqual(resolved[k]["id"],sel[k])
        for family in c["archetypes"]:
            s=choose(c,family,"fixture-101")
            self.assertEqual(s,choose(c,family,"fixture-101"))
            resolve(c,s)

    def test_incompatible_rejected(self):
        c=load_catalog()
        sel=dict(c["pilot"]["bin:1005271"],cornice="italianate")
        with self.assertRaises(ValueError):resolve(c,sel)

    def test_sweep(self):
        c=load_catalog();f=Front();profile=c["profiles"]["stepped"]
        sweep(f,[(0,0),(2,0)],profile,.2,.24,"stone",caps=False)
        self.assertEqual(len(f.m.faces),len(profile)-1)
        self.assertTrue(all(0<=p[1]<=.25 for face,_ in f.m.faces for p in face))
        with self.assertRaises(ValueError):
            sweep(f,[(0,0),(2,0)],profile,.2,.3,"stone")

    def test_sweep_caps_and_curved_path(self):
        c=load_catalog();f=Front()
        sweep(f,[(0,0),(1,.1),(2,0)],c["profiles"]["lip"],.2,.2,"stone")
        self.assertTrue(any(len(pts)==3 for pts,_ in f.m.faces))
        self.assertTrue(all(len(set(pts))==len(pts) for pts,_ in f.m.faces))

    def test_delivery(self):
        source=json.loads((ROOT/"contract_pilot/manifest.json").read_text())
        folder=ROOT/"m10_pilot";doc=json.loads((folder/"manifest.json").read_text())
        self.assertFalse(doc["x_upstream"]["production_approved"])
        for a,b in zip(source["buildings"],doc["buildings"],strict=True):
            for k in ("building_id","geo","placement","dimensions","footprint_en_m","fire_escape_status","fire_escapes","storefront_slots"):
                self.assertEqual(a[k],b[k])
            for old,new in zip(a["edges"],b["edges"],strict=True):
                if old["condition"]=="street" and old["index"] in b["frontage_edges"]:
                    self.assertTrue(0<=new["max_projection_m"]<=.20)
                    self.assertEqual({**old,"max_projection_m":new["max_projection_m"]},new)
                else:self.assertEqual(old,new)
            glb=folder/b["asset"]["model"];audit=audit_glb(glb)
            self.assertEqual(audit["errors"],[])
            self.assertTrue(800<=audit["triangles"]<=2500)
            self.assertEqual(audit["textures"],[[256,256]])
            self.assertEqual(hashlib.sha256(glb.read_bytes()).hexdigest(),b["asset"]["sha256"])
if __name__=="__main__":unittest.main()
