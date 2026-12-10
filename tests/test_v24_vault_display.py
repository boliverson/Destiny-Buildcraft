"""The artwork is keyed by item definition; roll cues come only from the exact copy."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import vault_display as vd
import vault_compare as vc

def roll(**overrides):
    row={"Name":"Example Weapon","Type":"Auto Rifle","Hash":"54024","Power":"550",
         "Owner":"Vault","Archetype":"Aggressive Frame","Masterwork Type":"Range",
         "Masterwork Tier":"2","Tier":"5","Range":"70","Element":"Strand",
         "Perks 0":"Aggressive Frame*","Perks 1":"Arrowhead Brake*",
         "Perks 2":"Slice*","Perks 3":"Tear*","Perks 4":"Frenzy"}
    return dict(row,**overrides)

class VaultDisplay(unittest.TestCase):
    def test_only_starred_traits_without_the_intrinsic_and_collisions(self):
        a=roll()
        b=roll(**{"Perks 1":"Smallbore*", "Masterwork Type":"Handling"})
        entry={"name":a["Name"],"kind":"weapon","candidate":vc.detailed_label(a,"weapon"),
               "keep":vc.detailed_label(b,"weapon")}
        report={"vault_review":{"items":[entry]}}
        [v]=vd.section_views(report,{"weapon":[a,b]})
        self.assertEqual(v["candidate"]["power"],550)
        self.assertEqual(vd.weapon_class(v["candidate"]),"Strand · Auto Rifle · Aggressive Frame")
        self.assertEqual(v["candidate"]["selected"],["Slice","Tear"])
        self.assertEqual(v["candidate"]["fitted"],["Arrowhead Brake"])
        self.assertEqual(v["keep"]["fitted"],["Smallbore"])
        self.assertTrue(v["collision"])
        self.assertEqual(v["extra_cues"],["Arrowhead Brake"])
        self.assertEqual(vd.section_views(report,{"weapon":[a,b,a.copy()]}),[None])

    def test_does_not_guess_from_same_name_or_unstarred_perks(self):
        a=roll(**{"Perks 2":"Slice","Perks 3":"Tear"})
        b=roll(Power="540")
        report={"vault_review":{"items":[{"name":a["Name"],"kind":"weapon",
                "candidate":vc.detailed_label(a,"weapon"),"keep":vc.detailed_label(b,"weapon")}]}}
        self.assertEqual(vd.weapon_view(a)["selected"],[])
        self.assertEqual(vd.section_views(report,{"weapon":[a]}),[None])

    def test_thumbnail_uses_exact_numeric_hash(self):
        from PIL import Image
        with TemporaryDirectory() as d:
            Image.new("RGB",(32,32),"navy").save(Path(d)/"54024.jpg")
            self.assertTrue(vd.icon_bytes(d,54024).startswith(b"\xff\xd8"))
            self.assertIsNone(vd.icon_bytes(d,54025))
            self.assertIsNone(vd.icon_bytes(d,"../54024"))
