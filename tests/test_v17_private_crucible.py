import copy,json,pathlib,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff,private_crucible as pc
from test_v13_dim_handoff import mock

class PrivateCrucible(unittest.TestCase):
    def card(self):
        b,data=mock()
        b.update(mode="PvP",focus="Duels")
        b["dim_import"]=dim_handoff.prep(b,*dim_handoff.make_index(data))
        return b
    def test_all_cards_including_pve_and_manual_have_one_entry(self):
        b=self.card()
        pve=copy.deepcopy(b);pve.update(mode="PvE",focus="Survivability")
        partial=copy.deepcopy(b);partial["dim_import"]["payload"]["equipped"].pop()
        incomplete=copy.deepcopy(b);incomplete["dim_import"]["payload"]=None
        duplicate=copy.deepcopy(b);duplicate["name"]="Named variant with identical gear"
        d={"dim_private":True,"builds":[pve,incomplete,partial,b,duplicate]}
        entries=pc.pool(d)
        self.assertEqual([x["card"] for x in entries],list(range(5)))
        self.assertTrue(entries[0]["label"].startswith("PvE"))
        self.assertTrue(entries[3]["label"].startswith("PvP"))
        self.assertEqual([bool(x["payload"]) for x in entries],[True,False,False,True,True])
        self.assertIn("Shadowshot",entries[1]["manual"])
        self.assertFalse(pc.pool(dict(d,dim_private=False)))
        self.assertEqual(len(pc.pool(dict(d,builds=[pve]))),1)
    def test_pdf_draw_passes_full_pool_to_rng_and_no_entries_no_draw(self):
        b=self.card();c=copy.deepcopy(b)
        c["dim_import"]["payload"]["equipped"][0]["id"]="612343882727272737"
        entries=pc.pool({"dim_private":True,"builds":[b,c]})
        self.assertEqual(len(entries),2)
        with patch.object(pc.secrets,"choice",return_value=entries[1]) as pick:
            self.assertEqual(pc.pick(entries),entries[1])
            pick.assert_called_once_with(entries)
        self.assertIsNone(pc.pick([]))
    def test_json_payload_is_not_markup_and_helper_is_offline(self):
        b=self.card()
        b["name"]='test </script><script>alert(1)</script>'
        entries=pc.pool({"dim_private":True,"builds":[b]})
        with tempfile.TemporaryDirectory() as root:
            path=pathlib.Path(root)/"roller.html"
            pc.companion(entries,path)
            h=path.read_text()
        self.assertNotIn('<script>alert(1)',h)
        self.assertIn('Roll any build',h)
        self.assertIn("default-src 'none'",h)
        self.assertIn("let prepared",h)
        self.assertIn(">Open in DIM</a>",h)
        self.assertIn(">Copy DIM link</button>",h)
        self.assertEqual(h.count("target=\"_blank\""),1)
