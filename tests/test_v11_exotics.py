import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import exotic_pool as ep, build_evidence as ev
import damage_review as dr
from test_v10_playtester import fixture,cli

class ExoticPolicy(unittest.TestCase):
    def test_catalog_covers_all_three_classes_no_random_perks(self):
        self.assertEqual(sum(x.get("cls") is None for x in ep.CATALOG["items"]),141)
        for cls,item in (("Warlock","Solipsism"),("Hunter","Relativism"),("Titan","Stoicism")):
            a,w,p=ep.merge([],[],cls)
            self.assertEqual(len(a),47)
            self.assertEqual(len(w),141)
            self.assertTrue(all(x.get("power") is None and x.get("copy_suffix") is None for x in a+w))
            c=next(x for x in a if x["name"]==item)
            self.assertEqual(c["perk_cues"],[])
            self.assertEqual(c["exotics_manifest_intrinsics"],[])
            self.assertTrue(all(v is None for v in c["base"].values()))
    def test_considers_missing_not_proven_and_can_exclude(self):
        a,w=fixture()
        alt=cli(a,w[:-1])
        seed=alt["community_comparisons"][0]["candidate"]
        heavy=seed["weapons"]["pieces"][2]
        self.assertEqual(heavy["name"],ev.KEY_WEAPON)
        self.assertEqual(heavy["availability"],"assumed")
        self.assertIn("not in DIM",heavy["identify"])
        self.assertIsNone(heavy["performance"])
        self.assertIn("Fixture Rocket",[x["heavy"] for x in alt["groups"][0]["damage_comparison"]["contenders"]])
        for args in (("--exclude-exotic","1K Voices","--exclude-exotic","Dawn Chorus"),
                     ("--owned-exotics-only",)):
            r=cli(a,w[:-1],*args)
            self.assertFalse(r["community_comparisons"])
            self.assertFalse(any(ev.KEY_WEAPON in x["exotics"] for x in r["observed_rotation_evidence"]["rows"]))
        r=cli(a,w,'--exclude-exotic','1k','--exclude-exotic','Dawn Chorus')
        self.assertFalse(r["community_comparisons"]) # even when it is exported
        g=r["groups"][0]
        self.assertTrue(all(x["name"]!=ev.KEY_WEAPON for b in g["weapons"] for x in b["pieces"]))
        self.assertTrue(all(x["name"]!=ev.DAWN for b in g["armor"] for x in b["pieces"]))
    def test_keeps_observed_test_conditional_not_normalized(self):
        a,w,p=ep.merge([],[],"Warlock")
        seen=dr.observed("Warlock",w)
        self.assertIn("NOT normalized",seen["scope"])
        one=next(x for x in seen["rows"] if ev.KEY_WEAPON in x["exotics"])
        self.assertIsNone(one["dps20"])
        self.assertEqual(one["availability"][ev.KEY_WEAPON],"assumed")
        self.assertTrue(any("Truth" in x["exotics"] for x in seen["rows"]))
