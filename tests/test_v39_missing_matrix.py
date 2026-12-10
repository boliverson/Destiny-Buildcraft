from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from weapon_matrix import replace_missing
import build_choices as bc

def weapon(name,typ,exotic=False,ammo="special"):
    return {"name":name,"type":typ,"exotic":exotic,"ammo":ammo,"availability":"exported"}

class MissingPiece(unittest.TestCase):
    def test_prefer_a_confirmed_matching_role_and_no_double_exotic(self):
        k=weapon("Kinetic Exotic","Auto Rifle",True,"primary")
        h=weapon("Heavy","Rocket Launcher",False,"heavy")
        replacement=weapon("Own Sniper","Sniper Rifle")
        banks={"Energy":[weapon("Different Role","Fusion Rifle"),weapon("Other Exotic","Sniper Rifle",True),replacement]}
        row=replace_missing([k,None,h],banks,weapon("Missing","Sniper Rifle",True),lambda items:100 if items[1]["type"]!="Sniper Rifle" else 5,lambda _:True)
        self.assertEqual(row,(k,replacement,h))

    def test_planned_option_requires_explicit_marker(self):
        base={"weapon_matrix_id":"m","weapon_matrix_default":True,"name":"Own sniper","setup":"same setup",
              "mode":"PvE","subclass":"Solar","focus":"Boss damage",
              "weapon_copies":["K · Vault · Kinetic slot","Own sniper · Vault · Energy slot","H · Vault · Heavy"],
              "weapons":"Kinetic: K; Energy: Own sniper; Heavy: H"}
        planned=base|{"weapon_matrix_default":False,"weapon_matrix_planned":True,"name":"Planned",
                      "weapon_copies":["K · Vault · Kinetic slot","Still Hunt · Assumed access, not in DIM · Verify Collections","H · Vault · Heavy"],
                      "weapons":"Kinetic: K; Energy: Still Hunt [assumed access]; Heavy: H"}
        bc.validate([base,planned])
        with self.assertRaises(ValueError):bc.validate([base,planned|{"weapon_matrix_planned":False}])
        with self.assertRaises(ValueError):bc.validate([base,planned|{"weapons":"Kinetic: K; Energy: Other missing gun [assumed access]; Heavy: H"}])
