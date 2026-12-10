"""Check the overview describes recommended components without implying staged gear."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from dim_handoff import readiness
from render_report import gear_groups, gear_tiles, vault_roll_html


class CardLayout(unittest.TestCase):
    def test_overview_uses_named_slots_and_actual_staging_not_list_order(self):
        b={
            "weapons":"Kinetic: Primary; Energy: Test Exotic (Solar; a trait); Heavy: Launcher.",
            "weapon_copies":[
                "Launcher · Vault · Heavy",
                "Test Exotic · Collections · Energy · Assumed access",
                "Primary · Vault · Kinetic",
            ],
            "armor":"Helmet: Helm; Arms: Grips; Chest: Vest; Legs: Boots; Class item: Cloak.",
            "dim_import":{"readiness":readiness(
                {"Power":"Launcher","KineticSlot":"Primary","Helmet":"Helm"},"included","manual","manual",
                {"Energy":("Test Exotic","collections")})},
        }
        groups=gear_groups(b)
        self.assertEqual([len(g[1]) for g in groups],[3,5])
        self.assertEqual(
            [(name,note) for _,name,note in groups[0][1]],
            [("Primary",""),("Test Exotic","Check Collections"),("Launcher","")])
        tiles=gear_tiles(b)
        self.assertIn("Check Collections",tiles)
        self.assertIn("Cloak",tiles)
        self.assertNotIn("Assumed access",tiles)

    def test_unnamed_and_conflicting_slots_are_not_guessed(self):
        b={"weapon_copies":["Mystery weapon","Other Rocket · Vault · Heavy"],
           "weapons":"Heavy: First Rocket."}
        rows=gear_groups(b)[0][1]
        self.assertTrue(all(name=="Not specified" for _,name,_ in rows))

    def test_vault_roll_grid_preserves_selected_slots_and_warning(self):
        v={"hash":1,"power":550,"type":"Submachine Gun",
           "all_selected":["Extended Barrel","Steady Rounds","Ambitious Assassin","Pugilist","Carrion Munitions"]}
        slots={"1":[{"extended barrel"},{"steady rounds"},{"ambitious assassin"},{"pugilist"}]}
        with patch("vault_slots.index",return_value=slots):
            card=vault_roll_html({"copy":v,"reason":"Used in a recommended build.","lookalikes":2},"keep")
        self.assertEqual(card.count("<dt>"),4)
        self.assertIn("Used in a recommended build.",card)
        self.assertIn("Keep both for now.",card)
        self.assertNotIn("Carrion Munitions",card)

if __name__=="__main__":
    unittest.main()
