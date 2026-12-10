import json,pathlib,re,sys,tempfile,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff as dim
import render_report as rr
from test_v13_dim_handoff import mock

class ManualBrowser(unittest.TestCase):
    def test_hosted_and_downloadable_ignore_legacy_payload(self):
        b,items=mock()
        b.update(mode="PvP",focus="Duels",subclass="Void")
        b["dim_import"]=dim.prep(b,*dim.make_index(items))
        b.pop("subclass_fit")
        b.update(armor="Fixture armor.",weapons="Fixture weapons.",mods="Fixture mods.",rotation="Fixture rotation.",tradeoff="Fixture tradeoff.")
        other=dict(b,mode="PvE",focus="Survivability",name="Alt fixture")
        d={"title":"Fixture", "summary":"Fixture summary","start_here":"Read the setup.",
           "dim_private":True,"builds":[b,other]}
        with tempfile.TemporaryDirectory() as r:
            p=pathlib.Path(r)/"index.html"
            for hosted in (False,True):
                rr.html_report(d,p,hosted=hosted)
                result=p.read_text()
                self.assertNotRegex(result,r"app\.destinyitemmanager\.com|Try It Out in DIM|DIM readiness|crucible-copy")
                self.assertIn("View rolled setup",result)
                self.assertIn("buildcraft:view-setup",result)
                rows=json.loads(re.search(r'id="crucible-pool">([^<]*)</script>',result)[1])
                self.assertEqual(len(rows),2)
                self.assertEqual({row["label"][:3] for row in rows},{"PvP","PvE"})
                self.assertTrue(all(set(row)=={"card","label","family"} for row in rows))
                self.assertIn("69175300001000102",json.dumps(b["dim_import"]))
                self.assertNotIn("69175300001000102",result)
