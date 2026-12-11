import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"refresh"))
from test_v43_bungie_inventory import fixture
from rank_report import generate
from service import RecentExplore
import inventory
import pvp_synergy
import shortlist
import subclass_advisor


class PvPTests(TestCase):
    def test_discovers_real_weapon_candidates_without_changing_general_shortlist(self):
        capture,defs=fixture()
        defs["301"]["itemTypeDisplayName"]="Sidearm"
        inv=inventory.normalize_bungie(capture,defs)
        weapons=[shortlist.item(w,"weapon",w["Category"]) for w in inv.rows["weapon"]]
        rule="Mechaneer's Tricksleeves"
        plain=shortlist.weapon_candidates(weapons,"Void","duels",0,"mixed",set())
        additions={rule:[]}
        self.assertEqual(plain,shortlist.weapon_candidates(weapons,"Solar","duels",0,"mixed",set(),synergy_pool=additions))
        self.assertEqual(additions[rule][0]["pieces"][0]["type"],"Sidearm")
        self.assertEqual(len(additions[rule][0]["pieces"]),3)
        self.assertFalse(any(w["exotic"] for w in additions[rule][0]["pieces"]))
        # Wrong weapon type never qualifies even if its element matches.
        self.assertFalse(pvp_synergy.matches(rule,{**weapons[0],"type":"Pulse Rifle"}))

    def test_interaction_competes_with_full_build_and_not_a_natural_element_match(self):
        armor={"score":100,"pieces":[{"name":"Mechaneer's Tricksleeves","exotic":True,"availability":"exported"}],
               "recognized_sets":{}}
        tied=[{"type":kind,"name":kind,"availability":"exported","ammo":ammo,"perk_cues":[]}
              for kind,ammo in [("Pulse Rifle","primary"),("Shotgun","special"),("Machine Gun","heavy")]]
        general={"score":100,"pieces":tied}
        extra={"score":97,"pieces":[{**tied[0],"name":"Test Sidearm","type":"Sidearm"},*tied[1:]],
               "interaction_only":["Mechaneer's Tricksleeves"]}
        args=("Hunter","Void","duels",[armor],[general,extra],(),"mixed",None,(),2)
        with patch.object(subclass_advisor,"advise",return_value={"subclass_score":0}):
            got=subclass_advisor.rank(*args,pvp_interactions=True)
            self.assertEqual(got[0]["weapon_index"],1)
            self.assertIn("Test Sidearm",got[0]["pvp_synergy"])
            extra["score"]=90
            got=subclass_advisor.rank(*args,pvp_interactions=True)
            self.assertEqual(got[0]["weapon_index"],0)
            armor["pieces"][0]["name"]="Different Exotic"
            got=subclass_advisor.rank(*args,pvp_interactions=True)
            self.assertEqual([r["weapon_index"] for r in got],[0])
        self.assertEqual(pvp_synergy.fit(armor,extra,"duels"),(0,""))

    def test_memo_skips_only_generic_pass_and_keeps_report_and_exact_recipes(self):
        capture,defs=fixture()
        with TemporaryDirectory() as folder:
            paths=[Path(folder)/name for name in ("capture.json","defs.json")]
            for path,doc in zip(paths,(capture,defs)):path.write_text(json.dumps(doc))
            def rank(sub,memo):
                return generate(paths[0],"Hunter",sub,"pvp",fixture_items=paths[1],pvp_cache=memo,gear_links=True)
            baseline=rank("Solar",{})
            memo={}
            with patch.object(shortlist,"weapon_candidates",wraps=shortlist.weapon_candidates) as ranker:
                rank("Void",memo)
                self.assertEqual(sum(not kw.get("matrix") for _,kw in (x for x in ranker.call_args_list)),3)
                ranker.reset_mock()
                result=rank("Solar",json.loads(json.dumps(memo)))
                self.assertFalse(any(not call.kwargs.get("matrix") for call in ranker.call_args_list))
            self.assertEqual(baseline,result)

    def test_memo_does_not_return_on_changed_capture_class_or_mode(self):
        memo=RecentExplore()
        memo.put((b"capture","Hunter","pvp"),b"memo")
        self.addCleanup(memo.expiry.cancel)
        self.assertEqual(memo.get((b"capture","Hunter","pvp")),b"memo")
        for key in ((b"other","Hunter","pvp"),(b"capture","Titan","pvp"),(b"capture","Hunter","both")):
            self.assertIsNone(memo.get(key))
