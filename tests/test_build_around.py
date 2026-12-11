import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import quote

from test_v44_refresh import fixture
from rank_report import generate
from gear_pins import PinUnavailable
from service import app
from balanced_fit import choose


class BuildAround(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile, self.manifest = [Path(folder.name)/f for f in ("profile.json", "items.json")]
        capture, items = fixture()
        for raw in items.values():
            if raw.get("itemType") in (2, 3):
                raw.update(equippable=True, allowActions=True, nonTransferrable=False)
                raw["inventory"]["tierType"] = 5
        items["301"]["displayProperties"]["name"] = "Tester’s Pulse"
        items["400"]["displayProperties"]["name"] = "Anchor Mask"
        # Better-stat armor in the same slot must not displace the named piece.
        other = "1900000000000094001"
        items["4400"] = copy.deepcopy(items["400"])
        items["4400"]["displayProperties"]["name"] = "Stronger Mask"
        target = capture["characters"][0]["equipment"][0]
        capture["characters"][0]["inventory"].append(dict(target,itemHash=4400,itemInstanceId=other))
        iid = target["itemInstanceId"]
        for component in capture["components"].values():
            if iid in component:
                component[other] = copy.deepcopy(component[iid])
        capture["components"]["instances"][other]["gearTier"] = 5
        self.profile.write_text(json.dumps(capture))
        self.manifest.write_text(json.dumps(items))

    def run_build(self, **kwargs):
        mode=kwargs.pop("mode","pve")
        return generate(self.profile,"Hunter","Void",mode,fixture_items=self.manifest,include_art=False,**kwargs)

    def test_balance_can_beat_specialists(self):
        self.assertEqual(choose([(100,40,40),(40,100,40),(40,40,100),(78,78,78)]),3)
        self.assertEqual(choose([(30,45,30),(30,45,30)]),0)

    def test_one_full_build_keeps_both_pins(self):
        result=self.run_build(weapon="TESTER'S PULSE",armor=" Anchor Mask ")
        self.assertEqual(result["builds"],1)
        self.assertEqual(result["pins"],{"weapon":"TESTER'S PULSE","armor":"Anchor Mask"})
        self.assertIs(result["balancedFit"],True)
        page=result["html"]
        for label in ("Build Around Gear","Best all-rounder","boss damage, survivability and orb generation","Anchor Mask","Tester’s Pulse","Subclass","Fragments"):
            self.assertIn(label,page)
        self.assertNotIn("Stronger Mask",page)
        self.assertEqual(len(result["equipPreview"]["recipes"]),1)
        self.assertEqual(len(result["equipPreview"]["recipes"][0]),8)

    def test_one_pin_in_either_mode(self):
        self.assertEqual(self.run_build(weapon="Tester’s Pulse",mode="pvp")["builds"],1)
        self.assertEqual(self.run_build(armor="Anchor Mask")["builds"],1)

    def test_no_substitutions_for_unknown_pin(self):
        with self.assertRaisesRegex(PinUnavailable,"No matching weapon"):
            self.run_build(weapon="Not Owned")
        with self.assertRaisesRegex(PinUnavailable,"No matching armor"):
            self.run_build(armor="Not Owned")

    def test_authenticated_service_routes_pins_and_error(self):
        secret="x"*32
        seen=[]
        def runner(*args,**kwargs):
            seen.append(kwargs)
            return {"pinError":"PIN_ARMOR_UNKNOWN"}
        serve=app(secret,runner)
        env={"PATH_INFO":"/v44/rank","REQUEST_METHOD":"POST","HTTP_AUTHORIZATION":"Bearer "+secret,
             "CONTENT_TYPE":"application/json","CONTENT_LENGTH":"2","wsgi.input":io.BytesIO(b"{}"),
             "HTTP_X_BUILDCRAFT_CLASS":"Hunter","HTTP_X_BUILDCRAFT_SUBCLASS":"Void",
             "HTTP_X_BUILDCRAFT_MODE":"pve",
             "HTTP_X_BUILDCRAFT_PIN_ARMOR":quote("Tester’s Mask")}
        status=[]
        result=json.loads(b"".join(serve(env,lambda s,h:status.append(s))))
        self.assertTrue(status[-1].startswith("422"))
        self.assertEqual(result["code"],"PIN_ARMOR_UNKNOWN")
        self.assertEqual(seen,[{"armor":"Tester’s Mask","weapon":""}])
        serve(dict(env,HTTP_X_BUILDCRAFT_MODE="both"),lambda s,h:status.append(s))
        self.assertTrue(status[-1].startswith("400"))
        self.assertEqual(len(seen),1)
