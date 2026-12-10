import pathlib, sys, unittest
SCRIPTS=pathlib.Path(__file__).resolve().parent.parent/"scripts"
sys.path.insert(0,str(SCRIPTS))
import subclass_advisor as s
import render_report as renderer
from unittest.mock import patch

class Subclasses(unittest.TestCase):
    def test_catalog_and_conditions(self):
        self.assertEqual(sum(len(t) for t in s.CATALOG["classes"].values()),18)
        for c,trees in s.CATALOG["classes"].items():
            for e,t in trees.items():
                for focus in s.FOCUSES:
                    r=s.advise(c,e,focus,frozenset({"adds","orb","melee_hit"}),"","mixed",None,())
                    self.assertIsNotNone(r)
                    self.assertEqual(r["fragment_slots"],sum(a["slots"] for a in r["aspects"]))
                    fs=s.names(r["fragments"])
                    self.assertEqual(len(fs),len(r["fragments"]))
                    self.assertLessEqual(len(fs),r["fragment_slots"])
                    self.assertTrue(fs<=s.names(t["fragments"]))
                    if r["alternate"]:
                        self.assertIn(r["alternate"]["replace"],fs)
                        self.assertIn(r["alternate"]["name"],s.names(t["fragments"])-fs)
    def test_purpose_is_a_pickup_not_creation(self):
        p=next(x for x in s.CATALOG["classes"]["Hunter"]["Prismatic"]["fragments"] if x["name"]=="Facet of Purpose")
        for e,(name,tag) in s.PURPOSE.items():
            self.assertEqual(s.fragment_score(p,"Prismatic",{"element":e},"survival",set())[0],0)
            v, row, out=s.fragment_score(p,"Prismatic",{"element":e},"survival",{"orb"})
            self.assertGreater(v,0)
            self.assertIn(name,row["effect"])
            self.assertEqual(out,{tag})
    def test_fragment_reuse_matches_uncached_advice(self):
        args = ("Hunter","Prismatic","survival",frozenset({"adds","orb","precision"}),"","mixed",None,())
        original = s.pick_fragments
        s.advise.cache_clear()
        optimized = s.advise(*args)
        s.advise.cache_clear()
        # Same behavior without reusing Fragment score results.
        def uncached(*values, **kwargs):
            return original(*values)
        with patch.object(s,"pick_fragments",uncached):
            self.assertEqual(s.advise(*args),optimized)
        s.advise.cache_clear()

    def test_no_adds_and_unlock_filter(self):
        r=s.advise("Hunter","Stasis","dps",frozenset({"no_adds","orb"}),"","ranged",None,("Whisper of Bonds","Whisper of Torment"))
        self.assertEqual(s.names(r["fragments"]),{"Whisper of Torment"})
        r=s.advise("Hunter","Prismatic","duels",frozenset({"precision"}),"","mixed",None,("Facet of Protection",))
        self.assertFalse(any(x["name"]=="Facet of Protection" and not x.get("stat_only") for x in r["fragments"]))
    def test_renderer_rejects_wrong_subclass_and_slot_count(self):
        fit={"class":"Hunter","super":"Golden Gun: Marksman","grenade":"Duskfield Grenade",
             "availability":"Check unlocks.", "why":"Orb pickup supports recovery.", "swap_note":"Check boss adds.",
             "aspects":["Stylish Executioner","Winter's Shroud"],"fragment_slots":4,
             "fragments":[{"name":"Facet of Purpose","effect":"Orb pickup grants Solar Restoration."}]}
        b={k:"Example" for k,_ in renderer.FIELDS}
        b.update(name="Example",mode="PvE",subclass="Prismatic",focus="Survivability",subclass_fit=fit)
        report={"title":"Example","summary":"Summary","start_here":"Start","builds":[b]}
        renderer.validate(report)
        fit["fragment_slots"]=5
        with self.assertRaises(ValueError):renderer.validate(report)
        fit["fragment_slots"]=4
        fit["fragments"][0]["name"]="Echo of Starvation"
        with self.assertRaises(ValueError):renderer.validate(report)

if __name__=="__main__": unittest.main()
