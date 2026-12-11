import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"refresh"),str(ROOT/"scripts")]
from inventory import ARMOR_STATS, normalize_bungie
from rank_report import generate
from shortlist import ARMOR_SLOTS, MASTERWORK_PREFERENCE, STATS, armor_candidates, armor_shape_bonus, item, weapon_candidates
from test_v43_bungie_inventory import fixture


def piece(slot,label,shown,*,base_health=0,masterworked=False):
    return {"name":label,"identify":label,"slot":slot,"exotic":False,"set_candidate":None,
            "availability":"exported","perk_cues":[],"power":300,"tier":3,
            "base":{stat:base_health if stat=="Health" else 0 for stat in STATS},
            "shown":{stat:shown.get(stat,0) for stat in STATS},"masterworked":masterworked}


def rank(pieces, *, enabled=True, beam=72):
    return armor_candidates(pieces,"Hunter","Void","survival",beam,0,"normal",prefer_shape=enabled)[0][0]


class ArmorShapePreference(unittest.TestCase):
    def test_bonus_requires_more_than_100_and_stops_at_three(self):
        self.assertLess(armor_shape_bonus((101,101,100,None)),armor_shape_bonus((101,101,101,None)))
        self.assertEqual(armor_shape_bonus((101,103,150,170,175)),17)
        self.assertEqual(armor_shape_bonus((None,None,0,None,None)),0)
        self.assertLess(armor_shape_bonus((101,101,None)),armor_shape_bonus((101,101,101)))

    def test_complementary_rolls_can_win_without_demanding_a_threshold(self):
        core=[piece(slot,slot,{"Health":26,"Class":26,"Grenade":18}) for slot in ARMOR_SLOTS[:-1]]
        favored=piece("Class Item","Complementary",{"Grenade":29})
        flat=piece("Class Item","Mostly Health",{"Health":55})
        shapes=core+[flat,favored]
        self.assertEqual(rank(shapes,enabled=False)["pieces"][-1]["name"],"Mostly Health")
        result=rank(shapes,beam=1)
        self.assertEqual(result["pieces"][-1]["name"],"Complementary")
        self.assertCountEqual(result["armor_preference"]["over_100"],["Health","Class","Grenade"])
        self.assertEqual(rank(core+[flat])["pieces"][-1]["name"],"Mostly Health")
        missing=copy.deepcopy(shapes)
        missing[-1]["shown"]["Grenade"]=None
        self.assertNotIn("Grenade",rank(missing)["armor_preference"]["over_100"])

    def test_masterwork_breaks_close_calls_without_adding_stat_points(self):
        core=[piece(slot,slot,{}) for slot in ARMOR_SLOTS[:-1]]
        plain=piece("Class Item","Plain",{})
        mastered=piece("Class Item","Masterworked",{},masterworked=True)
        combined=rank(core+[plain,mastered])
        self.assertEqual(combined["armor_preference"]["masterworked"],1)
        self.assertEqual(combined["pieces"][-1]["name"],"Masterworked")
        self.assertAlmostEqual(combined["score"]-rank(core+[plain])["score"],MASTERWORK_PREFERENCE)
        self.assertEqual(combined["base_totals"],rank(core+[plain])["base_totals"])
        better=piece("Class Item","Better roll",{},base_health=40)
        self.assertEqual(rank(core+[mastered,better])["pieces"][-1]["name"],"Better roll")

    def test_hosted_target_reads_exact_armor_state_and_shown_totals(self):
        capture, items = fixture()
        armor=[row for group in [capture["vault"],*[c[k] for c in capture["characters"] for k in ("inventory","equipment")]]
               for row in group if items[str(row["itemHash"])].get("itemType")==2]
        for i,row in enumerate(armor):
            row["state"]=5 if i==0 else 1 if i==1 else 0
            capture["components"]["stats"][row["itemInstanceId"]]={"stats":{
                h:{"value":21 if stat in ("Health","Class","Grenade") else 0} for h,stat in ARMOR_STATS.items()}}
        pinned_weapon=next(row for c in capture["characters"] for row in c["inventory"] if row["itemHash"]==302)
        pinned_weapon["state"]=4
        normalized=normalize_bungie(capture,items)
        self.assertEqual(sum(row.get("Masterworked")=="true" for row in normalized.rows["armor"]),1)
        with tempfile.TemporaryDirectory() as folder:
            snap=Path(folder)/"capture.json"; defs=Path(folder)/"manifest.json"
            snap.write_text(json.dumps(capture));defs.write_text(json.dumps(items))
            pin=items["302"]["displayProperties"]["name"]
            result=generate(snap,"auto","auto","pve",weapon=pin,fixture_items=defs,include_art=False)
        self.assertEqual(result["pins"]["weapon"],pin)
        self.assertEqual(result["builds"],1)
        self.assertIn("3 armor stats over 100:",result["html"])
        self.assertIn("1 of 5 armor pieces marked Masterworked by Bungie.",result["html"])
        self.assertIn("1 of 3 weapons marked Masterworked by Bungie.",result["html"])

    def test_weapon_masterwork_uses_verified_flag_and_affects_both_modes(self):
        capture,items=fixture()
        inv=normalize_bungie(capture,items)
        owned=[item(row,"weapon",row["Category"]) for row in inv.rows["weapon"]]
        upgraded={**owned[0],"masterworked":True}
        fake={**owned[0],"masterworked":False,"masterwork_tier":10}
        for focus in ("survival","duels"):
            score=weapon_candidates([*owned,upgraded,fake],"Void",focus,0,"mixed",set(),
                                     scorer=True,prefer_masterwork=True)
            self.assertAlmostEqual(score([upgraded,*owned[1:]])-score(owned),MASTERWORK_PREFERENCE)
            self.assertAlmostEqual(score([fake,*owned[1:]]),score(owned))
            unchanged=weapon_candidates([*owned,upgraded],"Void",focus,0,"mixed",set(),
                                         scorer=True,prefer_masterwork=False)
            self.assertAlmostEqual(unchanged([upgraded,*owned[1:]]),unchanged(owned))

