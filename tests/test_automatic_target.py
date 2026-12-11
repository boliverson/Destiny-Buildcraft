import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_v44_refresh import fixture, WEAPON_ID
from rank_report import generate, owned_gear_catalog
from gear_pins import PinUnavailable
import balanced_fit


class AutomaticTarget(unittest.TestCase):
    def setUp(self):
        capture,items=fixture()
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/"capture.json"
        self.defs=Path(folder.name)/"items.json"
        hunter=capture["characters"][0]
        warlock={"classType":2,"inventory":[],"equipment":[]}
        capture["characters"].append(warlock)
        capture["preferredClass"]="Warlock"
        for i,raw in enumerate(hunter["equipment"]):
            name=str(raw["itemHash"])
            other=str(int(name)+100)
            items[other]=copy.deepcopy(items[name]);items[other]["classType"]=2
            items[other]["displayProperties"]["name"]=f"Test Warlock Piece {i}"
            new_id=str(1999999999000000000+i)
            warlock["equipment"].append(dict(raw,itemHash=int(other),itemInstanceId=new_id))
            for comp in capture["components"].values():
                if raw["itemInstanceId"] in comp:comp[new_id]=copy.deepcopy(comp[raw["itemInstanceId"]])
        items["301"]["itemTypeDisplayName"]="Sidearm"
        capture["components"]["instances"][WEAPON_ID]["damageType"]=2
        for d in items.values():
            if d.get("itemType") in (2,3):
                d.update(equippable=True,allowActions=True,nonTransferrable=False)
                d["inventory"]["tierType"]=5
        items["401"]["displayProperties"]["name"]="Renewal Grasps"
        items["401"]["inventory"].update(tierTypeName="Exotic",tierType=6)
        self.path.write_text(json.dumps(capture))
        self.defs.write_text(json.dumps(items))

    def go(self,**pins):
        return generate(self.path,"auto","auto","pve",fixture_items=self.defs,include_art=False,**pins)

    def test_automatic_weapon_uses_recent_class_and_compares_subclasses(self):
        with patch.object(balanced_fit,"scored_candidates",wraps=balanced_fit.scored_candidates) as score:
            r=self.go(weapon="Fixture 301")
        self.assertEqual(r["resolvedClass"],"Warlock")
        self.assertEqual(r["builds"],1)
        self.assertEqual({x.args[1] for x in score.call_args_list},{"Solar","Arc","Void","Stasis","Strand","Prismatic"})
        self.assertEqual(r["subclasses"],[r["resolvedSubclass"]])

    def test_armor_can_choose_different_class_and_requires_compatible_subclass(self):
        r=self.go(weapon="Fixture 301",armor="Renewal Grasps",armor_class="Hunter")
        self.assertEqual(r["resolvedClass"],"Hunter")
        self.assertIn(r["resolvedSubclass"],("Prismatic","Stasis"))
        self.assertIn("Renewal Grasps",r["html"])
        self.assertEqual(r["builds"],1)
        with self.assertRaises(PinUnavailable):
            self.go(weapon="Fixture 301",armor="Renewal Grasps",armor_class="Titan")

    def test_arc_sidearm_has_type_and_element(self):
        item=next(g for g in owned_gear_catalog(self.path,self.defs)["items"] if g["name"]=="Fixture 301")
        self.assertEqual(item["types"],["Sidearm"])
        self.assertEqual(item["elements"],["Arc"])
