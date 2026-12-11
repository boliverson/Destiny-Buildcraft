import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_v44_refresh import fixture
from rank_report import generate, element_note
import shortlist


def weapon(name, slot, ammo, element, exotic=False, perks=(), kind="Pulse Rifle"):
    return dict(name=name,slot=slot,ammo=ammo,element=element,exotic=exotic,
                perks=[{"name":p,"selected":True} for p in perks],power=400,
                availability="exported",tier=5,duel_stats={},archetype=None,type=kind)


class Synergy(unittest.TestCase):
    def bank(self, sub, perk):
        return [weapon("Matched primary","KineticSlot","primary",sub,perks=(perk,)),
                weapon("Generic special","KineticSlot","special","Kinetic"),
                weapon("Neutral special","Energy","special","Solar",perks=("Attrition Orbs","Heal Clip"),kind="Grenade Launcher"),
                weapon("Trinity Ghoul","Energy","primary","Arc",True,kind="Combat Bow"),
                weapon("Damage heavy","Power","heavy","Void",perks=("bait and switch",),kind="Rocket Launcher")]

    def lead(self, bank, sub, focus, pinned=""):
        rows,_=shortlist.weapon_candidates(bank,sub,focus,0,"ranged",set(),required_weapon=pinned)
        return rows[0]["pieces"]

    def test_repeatable_matching_weapon_beats_generic_add_clear_in_both_dark_subclasses(self):
        for sub,perk in (("Stasis","Headstone"),("Strand","Hatchling")):
            for focus in ("survival","orbs"):
                with self.subTest(sub=sub,focus=focus):
                    lead=self.lead(self.bank(sub,perk),sub,focus)
                    self.assertEqual([w["name"] for w in lead],["Matched primary","Neutral special","Damage heavy"])

    def test_no_match_fallback_and_explicit_pin_are_legal(self):
        bank=self.bank("Stasis","Headstone")
        lead=self.lead(bank[1:],"Stasis","survival")
        self.assertIn("Trinity Ghoul",[w["name"] for w in lead])
        why=element_note(lead,"Stasis","PvE")
        self.assertIn("No Stasis Primary or Special",why)
        self.assertIn("Trinity Ghoul (Arc)",why)
        self.assertIn("Precision final blows",why)
        pinned=self.lead(bank,"Stasis","orbs","Trinity Ghoul")
        self.assertIn("Trinity Ghoul",[w["name"] for w in pinned])

    def test_dark_weapon_in_kinetic_slot_has_actual_element_in_report(self):
        capture,items=fixture()
        for raw in items.values():
            if raw.get("itemType") in (2,3):
                raw.update(equippable=True,allowActions=True,nonTransferrable=False)
                raw["inventory"]["tierType"]=5
        first=capture["vault"][0]
        capture["components"]["instances"][first["itemInstanceId"]]["damageType"]=6
        items["301"]["displayProperties"]["name"]="Fixture Stasis primary"
        with TemporaryDirectory() as folder:
            x=Path(folder); c=x/"capture.json"; i=x/"definitions.json"
            c.write_text(json.dumps(capture));i.write_text(json.dumps(items))
            r=generate(c,"Hunter","Stasis","pve",fixture_items=i,include_art=False,weapon="Fixture Stasis primary")
        self.assertEqual(r["builds"],1)
        self.assertIn('<strong>Fixture Stasis primary</strong><small class="gear-note">Stasis</small>',r["html"])
        self.assertIn("Stasis option for matching-element triggers",r["html"])


if __name__=="__main__":
    unittest.main()
