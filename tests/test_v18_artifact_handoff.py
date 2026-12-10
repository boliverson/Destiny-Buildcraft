import copy,json,pathlib,sys,tempfile,unittest
from urllib.parse import parse_qs,urlparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import artifact_handoff as art,dim_handoff as dim,private_crucible as pc
from test_v13_dim_handoff import mock

class ArtifactHandoff(unittest.TestCase):
    def setup(self):
        b,data=mock()
        b["mode"]="PvE";b["focus"]="Orb generation"
        b["artifact"]={"name":"Tablet of Ruin","status":"conditional","picks":[
            {"name":"Dielectric","tier":1},{"name":"Hold the Line","tier":1},
            {"name":"Horde Shuttle","tier":2},{"name":"Vile Weave","tier":2},{"name":"Maligned Harvest","tier":2},
            {"name":"Particle Reconstruction","tier":3},{"name":"Heavy Ordnance Regeneration","tier":3}]}
        return b,data

    def test_full_preview_carries_board_and_plugs_separately_from_armor_mods(self):
        b,data=self.setup()
        val=dim.prep(b,*dim.make_index(data))
        dim.validate_import(val)
        p=val["payload"]; self.assertEqual(len(p["equipped"]),10)
        self.assertEqual(p["equipped"][8]["hash"],2453351420)
        a=p["equipped"][9]
        self.assertEqual(a["hash"],3821685388) # active Artifact 2.0, not pre-Monument Tablet
        self.assertEqual(set(a["socketOverrides"].values()),{3585856470,3585856469,2596646301,2596646296,2596646299,1319563991,1319563989})
        self.assertNotIn("id",a)
        self.assertEqual(json.loads(parse_qs(urlparse(dim.url(p)).query)["loadout"][0]),p)
        b["dim_import"]=val
        row=pc.pool({"dim_private":True,"builds":[b]})[0]
        self.assertEqual(row["preview"],p)
        self.assertEqual(row["payload"]["equipped"],p["equipped"][:9])
        self.assertFalse(pc.pool({"builds":[b]}))

    def test_incompatible_or_unknown_perks_do_not_block_gear_import(self):
        b,data=self.setup()
        cases=[{"name":"Unknown Name","tier":2},{"name":"Particle Reconstruction","tier":1},
               {"name":"Dielectric","tier":1}]
        for extra in cases:
            x=copy.deepcopy(b);x["artifact"]["picks"][4]=extra
            out=dim.prep(x,*dim.make_index(data));dim.validate_import(out)
            self.assertEqual(len(out["payload"]["equipped"]),9)
            self.assertTrue(any("Artifact not staged" in y for y in out["missing"]))
        b["mode"]="PvP"
        self.assertEqual(len(dim.prep(b,*dim.make_index(data))["payload"]["equipped"]),9)

    def test_seven_boards_have_legal_full_allocation_and_no_reset(self):
        self.assertEqual(len(art.INDEX),7)
        for name,b in art.INDEX.items():
            self.assertEqual(len(b["perks"]),21)
            by=lambda t:[{"name":n,"tier":t} for n,p in b["perks"].items() if p["tier"]==t]
            picks=by(1)[:2]+by(2)[:3]+by(3)[:2]
            plan={"name":name,"status":"recommended","picks":picks}
            a=art.stage(plan)
            self.assertTrue(art.valid(a))
            self.assertEqual(len(a["socketOverrides"]),7)
            self.assertFalse(art.stage({**plan,"picks":by(2)[:6]}))
            self.assertFalse(art.stage({**plan,"picks":by(1)[:4]+by(3)[:3]}))
            bad=copy.deepcopy(a);bad["socketOverrides"]["7"]=3967741860
            self.assertFalse(art.valid(bad))
