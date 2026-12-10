from pathlib import Path
import tempfile, json, sys, unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff, weapon_perks
from gear_copy import reader_label

class SocketPlan(unittest.TestCase):
    def setUp(self):
        self.hash=1234567
        self.row={"Name":"Fixture","Id":"1234567890123456789","Hash":str(self.hash),
                  "Category":"Energy","Type":"Pulse Rifle","Rarity":"Legendary","Power":"550",
                  "Perks 0":"Basic Sight*","Perks 1":"Basic Mag*","Perks 2":"Heal Clip*",
                  "Perks 3":"Headseeker","Perks 4":"Keep Away","Perks 5":"Rangefinder*"}
        self.plug=[{"basic sight":[1],"other sight":[2]},{"basic mag":[3]},
                   {"heal clip":[4],"headseeker":[5,55],"keep away":[6]},
                   {"rangefinder":[7]}]
        self.p=patch("weapon_perks.index",return_value={str(self.hash):self.plug});self.p.start();self.addCleanup(self.p.stop)
        self.b={"name":"Fixture build","mode":"PvP","focus":"Duels","subclass":"Solar","setup":"",
                "subclass_fit":{"class":"Hunter"},"weapon_copies":[reader_label(self.row,"weapon","Energy")]}
    def plan(self,live=None):
        return weapon_perks.for_build(self.b,self.row,live)

    def test_picks_only_one_trait_and_does_not_guess_enhanced_or_unowned(self):
        p=self.plan()
        self.assertEqual(p["rows"][2]["recommended"],"Headseeker")
        self.assertEqual(p["rows"][2]["status"],"manual")
        self.assertNotIn("3",p["overrides"])
        self.assertNotIn(2,p["overrides"].values())

    def test_enhanced_id_with_explicit_observed_socket_can_be_sent(self):
        live={self.row["Id"]:(str(self.hash),{3:(4,{55})})}
        d={"builds":[self.b]}
        dim_handoff.enrich(d,{"weapon":[self.row]},live)
        v=self.b["dim_import"]
        dim_handoff.validate_import(v)
        self.assertEqual(v["payload"]["equipped"][0]["socketOverrides"],{"3":55})
        self.assertEqual(v["weapon_plans"][0]["rows"][2]["status"],"staged")
        self.assertEqual(v["readiness"]["weapon_perks"],"partial")
        v["payload"]["equipped"][0]["socketOverrides"]={"4":55}
        with self.assertRaises(ValueError):dim_handoff.validate_import(v)

    def test_mismatch_blocked_instead_of_falling_back_to_other_profile(self):
        d={"builds":[self.b]}
        dim_handoff.enrich(d,{"weapon":[self.row]},{self.row["Id"]:("wrong",{3:(4,{55})})})
        self.assertNotIn("socketOverrides",self.b["dim_import"]["payload"]["equipped"][0])

    def test_normal_enhanced_multiple_insertable_or_changed_current_keep_manual(self):
        for live in ({3:(4,{5,55})},{3:(6,{55})},{3:(4,set())}):
            self.assertEqual(self.plan(live)["rows"][2]["status"],"manual")

    def test_already_selected_verified_setting_is_sent_for_switching_back(self):
        p=self.plan()
        self.assertEqual(p["rows"][3]["status"],"included")
        self.assertEqual(p["overrides"]["4"],7)

    def test_profile_extracts_only_insertable_perks_and_ties_to_inventory_id(self):
        i=self.row["Id"]
        d={"profileInventory":{"data":{"items":[{"itemInstanceId":i,"itemHash":self.hash}]}},
           "itemComponents":{"sockets":{"data":{i:{"sockets":[{},{},{},{"plugHash":4},{}]}}},
                             "reusablePlugs":{"data":{i:{"plugs":{"3":[
               {"plugItemHash":55,"canInsert":True,"enabled":True},
               {"plugItemHash":5,"canInsert":True,"enabled":False},
               {"plugItemHash":6,"canInsert":False}]}}}}}}
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"snapshot.json";f.write_text(json.dumps({"Response":d}))
            got=weapon_perks.read_profile_sockets(f)
        self.assertEqual(got[i][1][3],(4,{55}))

if __name__=="__main__": unittest.main()
