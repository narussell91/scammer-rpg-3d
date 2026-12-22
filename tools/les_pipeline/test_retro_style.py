import json,unittest
from pathlib import Path
from retro_style import STYLE,STYLE_ID,STYLE_VERSION,concept_prompt,audit_glb
ROOT=Path(__file__).resolve().parent
class RetroStyleTest(unittest.TestCase):
    def test_user_contract(self):
        self.assertEqual((STYLE_ID,STYLE_VERSION),("retro_low_poly_game_asset","1.0.0"))
        self.assertFalse(STYLE["texture_and_shading_profile"]["color_and_lighting"]["pbr"])
        self.assertFalse(STYLE["texture_and_shading_profile"]["color_and_lighting"]["normal_maps"])
    def test_prompt_views_distinct(self):
        asset=concept_prompt("test","brick",view="asset")
        elevation=concept_prompt("test","brick",view="elevation")
        self.assertIn("3/4 perspective",asset)
        self.assertIn("Straight-on orthographic",elevation)
        self.assertIn("no perspective or grid",elevation)
        for text in (asset,elevation):
            self.assertIn("pixelated",text.lower());self.assertIn("PBR",text)
    def test_delivery_style_and_geometry(self):
        orig=json.loads((ROOT/"contract_pilot/manifest.json").read_text())
        out=ROOT/"retro_pilot";doc=json.loads((out/"manifest.json").read_text())
        self.assertEqual(doc["x_upstream"]["style_id"],STYLE_ID)
        self.assertFalse(doc["x_upstream"]["production_approved"])
        for old,new in zip(orig["buildings"],doc["buildings"]):
            for k in ("building_id","geo","placement","edges","dimensions","footprint_en_m","fire_escape_status","fire_escapes","storefront_slots"):
                self.assertEqual(old[k],new[k])
            result=audit_glb(out/new["asset"]["model"])
            self.assertEqual(result["errors"],[])
            self.assertGreaterEqual(result["triangles"],800)
            self.assertLessEqual(result["triangles"],2500)
            self.assertEqual(result["textures"],[[256,256]])
    def test_previous_study_fails_retro_profile(self):
        self.assertTrue(audit_glb(ROOT/"archetype_pilot/models/bin_1005272.glb")["errors"])
if __name__=="__main__":unittest.main()
