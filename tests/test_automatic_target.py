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
import io
from service import app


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
            other=str(int(name)+1000)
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
        self.assertIn("Why Stasis with an Arc weapon?",r["html"])
        self.assertIn("No complete Arc setup made the shortlist",r["html"])
        self.assertIn("Dodging Slows nearby enemies",r["html"])
        self.assertIn("Fixture 301 stays Arc; it won’t count as Stasis weapon damage.",r["html"])
        self.assertEqual(r["builds"],1)
        with self.assertRaises(PinUnavailable):
            self.go(weapon="Fixture 301",armor="Renewal Grasps",armor_class="Titan")

    def test_arc_sidearm_has_type_and_element(self):
        item=next(g for g in owned_gear_catalog(self.path,self.defs)["items"] if g["name"]=="Fixture 301")
        self.assertEqual(item["types"],["Sidearm"])
        self.assertEqual(item["elements"],["Arc"])


    def test_modes_and_focused_goals_return_one_owned_build(self):
        for mode,goal,badge in (("pve","survival","Survivability"),("pve","dps","Boss damage"),
                                 ("pve","orbs","Orb generation"),("pvp","all","All-rounder"),
                                 ("pvp","duels","Duels"),("pvp","control","Zone control"),("pvp","mobility","Mobility")):
            with self.subTest(mode=mode,goal=goal):
                r=generate(self.path,"auto","auto",mode,target_focus=goal,weapon="Fixture 301",
                           fixture_items=self.defs,include_art=False)
                self.assertEqual((r["mode"],r["targetFocus"],r["builds"]),(mode,goal,1))
                self.assertIn(badge,r["html"])
                self.assertEqual(len(r["equipPreview"]["recipes"][0]),8)
                self.assertIn(WEAPON_ID,[p["id"] for p in r["equipPreview"]["recipes"][0]])
                self.assertNotIn(WEAPON_ID,r["html"])
                if mode=="pvp":
                    self.assertIn("Bungie shown totals",r["html"])
                    self.assertIn("unmodded totals are not verified",r["html"])
                    self.assertIn("No matched weapon frame benchmark",r["html"])
        with self.assertRaises(ValueError):
            self.go(weapon="Fixture 301",target_focus="duels")

    def test_matched_frame_gets_labeled_pvp_estimate_without_inventing_a_roll(self):
        capture=json.loads(self.path.read_text())
        items=json.loads(self.defs.read_text())
        items["301"]["itemTypeDisplayName"]="Auto Rifle"
        items["500"]["displayProperties"]["name"]="Adaptive Frame"
        capture["components"]["stats"][WEAPON_ID]["stats"]["4284893193"]["value"]=600
        self.path.write_text(json.dumps(capture));self.defs.write_text(json.dumps(items))
        r=generate(self.path,"auto","auto","pvp",target_focus="duels",weapon="Fixture 301",
                   fixture_items=self.defs,include_art=False)
        self.assertIn("0.800s optimal",r["html"])
        self.assertIn("230 health + shields",r["html"])
        self.assertIn("Frame model, not the equipped roll.",r["html"])

    def test_focus_wire_validation(self):
        seen=[]
        def runner(*args,**kw):
            seen.append((args,kw))
            return {"builds":1}
        service=app("a"*32,runner)
        def call(mode,goal,weapon="Fixture 301",class_="auto"):
            statuses=[]
            env={"PATH_INFO":"/v44/rank","REQUEST_METHOD":"POST","CONTENT_LENGTH":"2","CONTENT_TYPE":"application/json",
                 "wsgi.input":io.BytesIO(b"{}"),"HTTP_AUTHORIZATION":"Bearer "+"a"*32,
                 "HTTP_X_BUILDCRAFT_CLASS":class_, "HTTP_X_BUILDCRAFT_SUBCLASS":"auto" if class_=="auto" else "Void",
                 "HTTP_X_BUILDCRAFT_MODE":mode,"HTTP_X_BUILDCRAFT_PIN_WEAPON":weapon.replace(" ","%20"),
                 "HTTP_X_BUILDCRAFT_TARGET_FOCUS":goal}
            b"".join(service(env,lambda status,_:statuses.append(status)))
            return statuses[0]
        self.assertEqual(call("pve","duels"),"400 Bad Request")
        self.assertEqual(call("pvp","duels",weapon=""),"400 Bad Request")
        self.assertEqual(call("pvp","duels",class_="Warlock"),"400 Bad Request")
        self.assertFalse(seen)
        self.assertEqual(call("pvp","duels"),"200 OK")
        self.assertEqual(seen[0][0][1:],("auto","auto","pvp"))
        self.assertEqual(seen[0][1]["target_focus"],"duels")


    def test_off_element_comparison_happens_in_same_pool(self):
        for mode in ("pve","pvp"):
            with self.subTest(mode=mode):
                r=generate(self.path,"auto","auto",mode,weapon="Fixture 301",fixture_items=self.defs,include_art=False)
                self.assertEqual(r["builds"],1)
                self.assertNotIn(r["resolvedSubclass"],("Arc","Prismatic"))
                self.assertIn("ranked higher overall than the best Arc setup evaluated",r["html"])
                self.assertIn("Its biggest estimated edge was",r["html"])
                self.assertIn("Fixture 301 stays Arc",r["html"])
                self.assertNotIn(WEAPON_ID,r["html"])

    def test_no_mismatch_explanation_for_explore_or_matching_subclass(self):
        r=generate(self.path,"Warlock","Void","pve",fixture_items=self.defs,include_art=False)
        self.assertNotIn('<p class="target-element-reason">',r["html"])
        chosen={"weapons":{"pieces":[{"name":"Fixture 301","element":"Arc"}]}}
        for subclass in ("Arc","Prismatic"):
            hint=balanced_fit.pinned_element_comparison(
                [((0,chosen),[4])],[{"subclass":subclass}],[(1,0)],[12],
                ["duels"],0,"fixture 301")
            self.assertEqual(hint,{})

    def test_tied_matching_subclass_is_not_claimed_as_outperformed(self):
        chosen={"weapons":{"pieces":[{"name":"Fixture 301","element":"Arc"}]}}
        groups=[{"subclass":"Stasis"},{"subclass":"Arc"}]
        hint=balanced_fit.pinned_element_comparison(
            [((0,chosen),[4]),((1,chosen),[4])],groups,[(1,0),(1,0)],[12],
            ["duels"],0,"fixture 301")
        self.assertEqual(hint["comparison"],"tied")
        self.assertNotIn("edge",hint)
