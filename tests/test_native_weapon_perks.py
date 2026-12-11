import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_v44_refresh import generate, normalize_bungie, fixture, WEAPON_ID
import weapon_perks


def plug(name, category="frames", *, label="Trait", cost=0, rebuild=False):
    return {"itemType": 19, "itemTypeDisplayName": label, "displayProperties": {"name": name},
            "plug": {"plugCategoryIdentifier": category, "insertionMaterialRequirementHash": cost,
                     "onActionRecreateSelf": rebuild}}


class NativeWeaponPerks(unittest.TestCase):
    def synthetic(self):
        snapshot, items = fixture()
        for raw in items.values():
            if raw.get("itemType") in (2, 3):
                raw.update(equippable=True, allowActions=True, nonTransferrable=False)
                raw["inventory"]["tierType"] = 5
        items["301"]["sockets"]={"socketEntries":[{},{},{},{"randomizedPlugSetHash":5},{"randomizedPlugSetHash":6}]}
        names={501:plug("Feeding Frenzy"),502:plug("Headseeker",label="Enhanced Trait"),
               503:plug("Destabilizing Rounds"),504:plug("Moving Target"),
               505:plug("Voltshot",cost=10),506:plug("Dragonfly",rebuild=True),507:plug("Opening Shot",category="origins")}
        items.update({str(k):v for k,v in names.items()})
        current=[{}, {}, {}, {"plugHash":501,"isEnabled":True,"isVisible":True},
                 {"plugHash":504,"isEnabled":True,"isVisible":True}]
        snapshot["components"]["instances"][WEAPON_ID]["gearTier"]=5
        snapshot["components"]["sockets"][WEAPON_ID]={"sockets":current}
        snapshot["components"]["reusablePlugs"][WEAPON_ID]={"plugs":{
            "3":[{"plugItemHash":h,"canInsert":h!=507,"enabled":True} for h in (502,503,505,506,507)],
            "4":[{"plugItemHash":504,"canInsert":True,"enabled":True}]}}
        return snapshot,items

    def test_fresh_tier_five_options_and_modes(self):
        capture,items = self.synthetic()
        inventory=normalize_bungie(capture,items)
        sockets=next(w for w in inventory.rows["weapon"] if w["Id"]==WEAPON_ID)["Native Weapon Sockets"]
        self.assertEqual(sockets["3"],[[501,"Feeding Frenzy",False],[502,"Headseeker",True],[503,"Destabilizing Rounds",False]])
        self.assertEqual(weapon_perks.native_recommend(sockets,{"headseeker":8},(),"duels")[0]["hash"],502)
        self.assertEqual(weapon_perks.native_recommend(sockets,{},("destabilizing rounds",),"orbs")[0]["hash"],503)
        exact=inventory.rows["weapon"][0]["Id"]
        self.assertEqual(exact,WEAPON_ID)
        with tempfile.TemporaryDirectory() as folder:
            capture_path=Path(folder)/"synthetic.json"
            capture_path.write_text(json.dumps(capture))
            self.assertTrue(inventory.provenance["handoff_eligible"])
            with patch("rank_report.load_capture",return_value=(inventory,items)) as load:
                memory={}
                explore=generate(capture_path,"Hunter","Void","both",include_art=False,preparation=memory)
                target=generate(capture_path,"auto","auto","pvp",weapon=inventory.rows["weapon"][0]["Name"],include_art=False)
                restored=generate(capture_path,"Hunter","Void","both",include_art=False,preparation=memory)
                self.assertEqual(load.call_count,2)
        self.assertIn("Weapon perk picks",explore["html"])
        self.assertIn("Headseeker (enhanced)",target["html"])
        self.assertNotIn(WEAPON_ID,explore["html"])
        self.assertEqual(explore["equipPreview"],restored["equipPreview"])
        self.assertTrue(any(any(s["hash"]==503 for s in group) for group in explore["equipPreview"]["weaponSettings"]))
        self.assertTrue(any(s["hash"]==502 for s in target["equipPreview"]["weaponSettings"][0]))
        self.assertTrue(all(s["slot"]=="Kinetic" and s["index"]==3 and s["old"]==501
                            for group in explore["equipPreview"]["weaponSettings"] for s in group))

    def test_unverified_or_missing_options_do_not_stage_a_change(self):
        capture,items=self.synthetic()
        snapshot=normalize_bungie(capture,items,local_manifest=True)
        self.assertTrue(all("Native Weapon Sockets" not in w for w in snapshot.rows["weapon"]))
        capture["components"]["reusablePlugs"][WEAPON_ID]["plugs"]["3"][0]["enabled"]=False
        sockets=next(w for w in normalize_bungie(capture,items).rows["weapon"] if w["Id"]==WEAPON_ID)["Native Weapon Sockets"]
        self.assertNotIn(502,[p[0] for p in sockets["3"]])

    def test_shared_trait_is_not_picked_twice(self):
        columns={"3":[[1,"Offhand Strike",False],[2,"Headseeker",False],[3,"Keep Away",False]],
                 "4":[[4,"Slickdraw",False],[2,"Headseeker",False],[5,"Opening Shot",False]]}
        chosen=weapon_perks.native_recommend(columns,{"headseeker":12,"keep away":9,"opening shot":7},(),"duels")
        self.assertEqual([r["hash"] for r in chosen],[3,2])
