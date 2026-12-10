import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import artifact_advisor as advisor,artifact_handoff as handoff


import test_v18_artifact_handoff as fixtures

class SevenPerks(unittest.TestCase):
    def test_all_elements_focuses_and_boards_get_seven_in_sparse_pve(self):
        for requested in advisor.CONTEXT:
            for subclass in ("Arc","Solar","Void","Stasis","Strand","Prismatic"):
                for focus in ("survival","dps","orbs"):
                    [board]=advisor.rank(subclass,focus,[],owned=(requested,),context=("no_adds",),strict_context=True)
                    plan={"name":board["name"],"status":"conditional","picks":board["picks"]}
                    self.assertEqual(len(board["picks"]),7)
                    self.assertEqual(len({p["name"] for p in board["picks"]}),7)
                    self.assertEqual(set(handoff.stage(plan)["socketOverrides"]),set("0123456"))
                    self.assertTrue(any(p["fit"]=="situational" for p in board["picks"]))
    def test_core_pick_keeps_priority_and_fills_do_not_add_baseline(self):
        [b]=advisor.rank("Void","orbs",[{"type":"Auto Rifle","element":"Kinetic"}],owned=("Hunter's Journal",),context=("orb",),strict_context=True)
        picks={p["name"]:p for p in b["picks"]}
        self.assertEqual(picks["Energy Diffusion Substrate"]["fit"],"core")
        self.assertTrue(any(p["fit"]=="situational" for p in b["picks"]))
        self.assertEqual(b["score"],sum(advisor.REVIEW[n][1][2] for n,p in picks.items() if p["fit"]=="core"))
    def test_partial_plan_is_not_staged(self):
        b,_=fixtures.ArtifactHandoff().setup()
        plan=b["artifact"]
        self.assertEqual(len(handoff.stage(plan)["socketOverrides"]),7)
        plan["picks"].pop()
        self.assertIsNone(handoff.stage(plan))
