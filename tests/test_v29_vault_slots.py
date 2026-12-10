from pathlib import Path
from unittest.mock import patch
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from vault_slots import resolve,ambiguous,label_names
from render_report import decision_lines,decision_title

class ShowSelectedSlots(unittest.TestCase):
    def setUp(self):
        fixture={"1":[{"extended barrel"},{"steady rounds","accurized rounds"},
                      {"ambitious assassin","impromptu ammunition"},{"pugilist"}]}
        p=patch("vault_slots.index",return_value=fixture)
        p.start(); self.addCleanup(p.stop)
        self.copy=dict(hash=1,power=550,type="Submachine Gun",
                       all_selected=["Adaptive Frame","Extended Barrel","Steady Rounds",
                                     "Ambitious Assassin","Pugilist","Carrion Munitions","Triumphant Pulse"],
                       all_options=["Impromptu Ammunition","Accurized Rounds"])
    def test_only_starred_choices(self):
        self.assertEqual(resolve(self.copy),("Extended Barrel","Steady Rounds","Ambitious Assassin","Pugilist"))
        item={"copy":self.copy,"notes":["Impromptu Ammunition"],"check":{"grade":"S"}}
        self.assertEqual(decision_title(item),"Power 550")
        self.assertEqual(decision_lines(item),["Barrel: Extended Barrel · Mag: Steady Rounds",
                                               "Trait 1: Ambitious Assassin · Trait 2: Pugilist"])
    def test_missing_slot_is_never_inferred_from_alternates(self):
        self.copy["all_selected"].remove("Ambitious Assassin")
        self.assertIsNone(resolve(self.copy)[2])
        self.assertTrue(ambiguous(self.copy,[self.copy]))
    def test_only_visible_power_and_four_slots_disambiguate(self):
        peer=dict(self.copy,masterwork="Range (tier 10)")
        self.assertFalse(ambiguous(self.copy,[self.copy]))
        self.assertTrue(ambiguous(self.copy,[self.copy,peer]))
        self.assertFalse(ambiguous(self.copy,[self.copy,dict(peer,power=540)]))
    def test_weapon_specific_labels(self):
        self.assertEqual(label_names({"type":"Sword"})[:2],("Blade","Guard"))
        self.assertEqual(label_names({"type":"Combat Bow"})[:2],("Bowstring","Arrow"))
