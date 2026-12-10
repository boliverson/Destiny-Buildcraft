import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from test_vault_copy_review import row
import vault_manual as vm

class GuidedRolls(unittest.TestCase):
    def test_role_leads_use_equipped_traits_not_flattened_alternates(self):
        a=row(1,"Headstone","Pugilist",("Bait and Switch",),rng=42)
        b=row(2,"Precision Instrument","Frenzy",rng=43)
        c=row(3,"Lone Wolf","Opening Shot",rng=44)
        group=vm.group([a,b,c])
        self.assertEqual(len(group["rolls"]),3)
        for lead in group["rolls"]:
            active=set(lead["copy"]["selected"])
            self.assertTrue(all(set(role["cues"]) <= active for role in lead["roles"]))
            self.assertNotIn("Bait and Switch",active)
        self.assertEqual(group["rolls"][0]["other_options"],["Bait and Switch"])

    def test_edition_isolation_and_withholding_exact_lookalikes(self):
        a=row(1,"Headstone","Pugilist",rng=42)
        b=row(2,"Lone Wolf","Opening Shot",rng=43)
        another=row(3,"Lone Wolf","Opening Shot",rng=60)
        another["Hash"]="12345"
        target=[{"name":a["Name"],"copies":3,"unmarked":3}]
        vm.attach(target,[a,b,another],[a,b,another])
        self.assertEqual(target[0]["edition_count"],2)
        self.assertEqual({x["copy"]["hash"] for x in target[0]["rolls"]},{1234})
        identical=dict(a,Id='"99999999999999"')
        self.assertIsNone(vm.group([a,b],[a,b,identical]))
