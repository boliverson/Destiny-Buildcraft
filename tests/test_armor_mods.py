import pathlib, sys, unittest, copy
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import armor_mods as a

class ArmorMods(unittest.TestCase):
    def setUp(self):
        self.armor={"pieces":[{"slot":slot,"energy":11} for slot in a.DIM_SLOTS.values()]}
        self.weapons={"pieces":[{"element":"Kinetic","ammo":"primary"},{"element":"Void","ammo":"special"},{"element":"Solar","ammo":"heavy"}]}
        self.route={"grenade":"Vortex Grenade","aspects":[],"context":["adds","orb","grenade_kill"]}

    def test_orb_plan_uses_actual_slots_and_capacity(self):
        p=a.plan("orbs",self.armor,self.weapons,self.route,"mixed")
        self.assertIn("Better Already",p["Legs"]["mods"])
        self.assertIn("Kinetic Siphon",p["Helmet"]["mods"])
        self.assertIn("Firepower",p["Arms"]["mods"])
        self.assertEqual(a.budget(p["Arms"]),11)
        self.assertIn("Powerful Attraction",p["Class item"]["mods"])
        self.armor["pieces"][3]["energy"]=2
        p=a.plan("orbs",self.armor,self.weapons,self.route,"mixed","current")
        self.assertEqual(p["Legs"]["stat_mod"],"Minor Health Mod")
        self.assertEqual(a.budget(p["Legs"]),2)

    def test_pvp_and_no_adds_do_not_reuse_orb_loop(self):
        p=a.plan("duels",self.armor,self.weapons,self.route,"mixed")
        self.assertIn("Kinetic Targeting",p["Helmet"]["mods"])
        self.assertIn("Unflinching Kinetic Aim",p["Chest"]["mods"])
        self.assertNotIn("Better Already",p["Legs"]["mods"])
        self.route["context"]=[]
        p=a.plan("dps",self.armor,self.weapons,self.route,"ranged")
        self.assertNotIn("Solar Weapon Surge",p["Legs"]["mods"])
        self.assertNotIn("Reaper",p["Class item"]["mods"])
        self.route["context"]=["orb"]
        p=a.plan("dps",self.armor,self.weapons,self.route,"ranged")
        self.assertIn("Solar Weapon Surge",p["Legs"]["mods"])
        self.assertIn("Time Dilation",p["Class item"]["mods"])

    def test_rejects_slot_or_budget_errors(self):
        p=a.plan("orbs",self.armor,self.weapons,self.route,"mixed")
        q=copy.deepcopy(p)
        q["Arms"]["mods"]=["Better Already"]
        with self.assertRaises(ValueError):a.validate(q)
        p["Arms"]["capacity"]=10
        with self.assertRaises(ValueError):a.validate(p)

if __name__=="__main__":unittest.main()
