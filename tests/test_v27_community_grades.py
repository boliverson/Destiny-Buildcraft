import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import vault_community as v
from compile_roll_evidence import compile_index

def item(h,name):
    return {str(h):{"displayProperties":{"name":name}}}

class CommunityGrades(unittest.TestCase):
    def test_edition_exact_popularity_does_not_turn_absence_into_a_bad_grade(self):
        e={"editions":{"111":{"light_url":"https://www.light.gg/db/items/111/test/","pairs":[
            {"perks":["Left","Right"],"rank":1,"share":18},
            {"perks":["Lower","Other"],"rank":6,"share":3},
            {"perks":["Other Left","Right"],"curated":True,"god":True}]}}}
        def score(h,*names,options=()):
            return v.score(dict(hash=h,selected=names,all_options=options),e)
        self.assertEqual(score(111,"Enhanced Left","Right")["grade"],"A")
        self.assertTrue(score(111,"Left","Right")["hold"])
        self.assertEqual(score(112,"Left","Right")["grade"],"Unrated")
        self.assertTrue(score(112,"Left","Right")["hold"])
        self.assertFalse(score(111,"Lower","Other")["hold"])
        alt=score(111,"Lower","Other",options=("Other Left","Right"))
        self.assertEqual(alt["grade"],"B")
        self.assertEqual(v.grade(alt["alternate"]),"S")
        self.assertTrue(alt["hold"])
        self.assertEqual(score(111,"Other Left","Right")["grade"],"S")
        self.assertEqual(score(111,"Left","Other Left","Right")["grade"],"Unrated")

    def test_compiler_requires_exact_edition_and_opposite_trait_slots(self):
        itemdefs={**item(10,"First"),**item(11,"Second"),**item(12,"Left Alt")}
        itemdefs["111"]={"sockets":{"socketEntries":[{},{},{},
                             {"singleInitialItemHash":10,"randomizedPlugSetHash":200},
                             {"singleInitialItemHash":11}]}}
        plugs={"200":{"reusablePlugItems":[{"plugItemHash":12}]}}
        page={"111":{"url":"https://www.light.gg/db/items/111/test/","pairs":[
             {"perks":["First","Left Alt"],"percent":6},
             {"perks":["First","Second"],"percent":4}]}}
        wishlist=("//notes:Curator (PvE / PvE-God):\n"
                  "dimwishlist:item=222&perks=10,11\n"
                  "dimwishlist:item=111&perks=12,11\n")
        result=compile_index(page,wishlist,itemdefs,plugs,"2026-12-10")["editions"]["111"]["pairs"]
        self.assertEqual(result[0]["rank"],2)
        self.assertFalse(result[0].get("curated",False))
        self.assertTrue(result[1]["god"])
