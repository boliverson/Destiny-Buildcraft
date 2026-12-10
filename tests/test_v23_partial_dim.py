import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff as dim,render_report as rr,private_crucible as pc
from test_v18_artifact_handoff import ArtifactHandoff
from test_v13_dim_handoff import mock

class PartialPreview(unittest.TestCase):
    def test_incomplete_armor_keeps_verified_artifact_but_not_mods(self):
        b,data=ArtifactHandoff().setup()
        b.update(mode="PvE",focus="Boss damage")
        b["armor_copies"][0]="Fixture Exotic helmet · Assumed access, not in DIM"
        b["armor_mods"]={"Legs":{"mods":["Better Already"],"stat_mod":"Health Mod"}}
        b["dim_import"]=v=dim.prep(b,*dim.make_index(data))
        dim.validate_import(v)
        p=v["payload"]
        self.assertEqual(dim.gear_count(p),7)
        self.assertTrue(dim.has_artifact(p))
        self.assertEqual(len(p["equipped"][-1]["socketOverrides"]),7)
        self.assertFalse(p["clearSpace"])
        self.assertNotIn("parameters",p)
        self.assertIn("Finish setup in DIM or in game",rr.try_panel(b))
        self.assertIn("Check Collections",rr.try_panel(b))
        [entry]=pc.pool({"dim_private":True,"builds":[b]})
        self.assertIsNone(entry["payload"])
        self.assertNotIn("preview",entry)
        self.assertEqual(entry["partialPreview"],p)
        self.assertIn("Fixture Exotic helmet",entry["notice"])

    def test_subclass_only_is_real_preview_but_empty_is_not(self):
        b,_=mock()
        v=dim.prep(b,*dim.make_index({}))
        dim.validate_import(v)
        self.assertEqual(dim.gear_count(v["payload"]),0)
        self.assertEqual(len(v["payload"]["equipped"]),1)
        b["subclass_fit"]["grenade"]="Not mapped"
        v=dim.prep(b,*dim.make_index({}))
        dim.validate_import(v)
        self.assertIsNone(v["payload"])
