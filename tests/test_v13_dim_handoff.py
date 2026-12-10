import copy,json,pathlib,sys,tempfile,unittest
from urllib.parse import parse_qs,urlparse
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff as dim, render_report as rr
from gear_copy import reader_label

def mock():
    data={"armor":[],"weapon":[]}; labels={}
    for kind,slots in (("armor",dim.ARMOR),("weapon",dim.WEAPONS)):
        labels[kind+"_copies"]=[]
        for i,slot in enumerate(slots):
            key=(200 if kind=="armor" else 100)+i
            r={"Name":f"Fixture {slot}","Id":f'"69175300001000{key}"',"Rarity":"Legendary","Hash":str(key),
                "Owner":"Vault","Power":"550","Tier":"5","Archetype":"Fixture Frame","Energy Capacity":"11"}
            if kind=="armor":
                r.update(Equippable="Hunter",Type="Hunter Cloak" if slot=="Class Item" else slot)
            else:r.update(Category=slot,Type="Pulse Rifle",Element="Void")
            data[kind].append(r)
            labels[kind+"_copies"].append(reader_label(r,kind,slot))
    fit={"class":"Hunter","super":"Shadowshot: Deadfall","grenade":"Suppressor Grenade","aspects":["Stylish Executioner","On the Prowl"],"fragments":[{"name":"Echo of Harvest"}]}
    b={"name":"Fixture Void","subclass":"Void","setup":"Shadowshot: Deadfall; Gambler's Dodge; Snare Bomb; Suppressor Grenade.","subclass_fit":fit,**labels}
    return b,data

class DimHandoff(unittest.TestCase):
    def test_exact_copy_import_no_action(self):
        b,d=mock()
        v=dim.prep(b,*dim.make_index(d))
        dim.validate_import(v)
        p=v["payload"]; u=urlparse(dim.url(p))
        self.assertEqual((u.netloc,u.path),("app.destinyitemmanager.com","/loadouts"))
        self.assertEqual(json.loads(parse_qs(u.query)["loadout"][0]),p)
        self.assertFalse(p["clearSpace"])
        self.assertEqual(p["unequipped"],[])
        self.assertEqual(len(p["equipped"]),9)
        self.assertTrue(all(isinstance(x["id"],str) and len(x["id"])>=16 for x in p["equipped"][:8]))
        self.assertEqual(p["equipped"][-1]["hash"],2453351420)
        self.assertGreaterEqual(len(p["equipped"][-1]["socketOverrides"]),7)
    def test_partial_preview_omits_missing_or_duplicate_copy(self):
        b,d=mock()
        d["weapon"].append(dict(d["weapon"][0],Id='"69175300001000999"'))
        v=dim.prep(b,*dim.make_index(d))
        dim.validate_import(v)
        self.assertEqual(dim.gear_count(v["payload"]),7)
        self.assertIn("uniquely",v["missing"][0])
        self.assertNotIn(dim.instance(d["weapon"][0]),{x.get("id") for x in v["payload"]["equipped"]})
        b,d=mock()
        b["weapon_copies"][1]="Still Hunt · Assumed access, not in DIM"
        v=dim.prep(b,*dim.make_index(d))
        dim.validate_import(v)
        self.assertEqual(dim.gear_count(v["payload"]),7)
        self.assertIn("Still Hunt: not in the DIM export. Check Collections.",v["missing"][0])
        self.assertFalse(dim.tracker_ready(v["payload"]))
    def test_armor_mods_only_if_known_current_budget(self):
        b,d=mock()
        b["armor_mods"]={"Legs":{"mods":["Better Already"],"stat_mod":"Health Mod"}}
        p=dim.prep(b,*dim.make_index(d))["payload"]
        self.assertEqual(p["parameters"]["mods"],[rr.armor_mods.MODS[n]["hash"] for n in ("Better Already","Health Mod")])
        d["armor"][3]["Energy Capacity"]="3"
        b["armor_copies"][3]=reader_label(d["armor"][3],"armor","Leg Armor")
        v=dim.prep(b,*dim.make_index(d))
        self.assertNotIn("parameters",v["payload"])
        self.assertTrue(any("Legs" in n for n in v["missing"]))
    def test_bad_subclass_no_guessed_plug(self):
        b,d=mock()
        b["subclass_fit"]["grenade"]="Healing Grenade"
        v=dim.prep(b,*dim.make_index(d))
        self.assertEqual(len(v["payload"]["equipped"]),8)
        self.assertTrue(any("manually" in line for line in v["missing"]))
        bad=copy.deepcopy(v)
        bad["payload"]["equipped"][0]["id"]=3
        with self.assertRaises(ValueError):dim.validate_import(bad)
