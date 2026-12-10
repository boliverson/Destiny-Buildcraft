import copy,pathlib,sys,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import build_choices as choices, dim_handoff as dim, private_crucible as pc
import subclass_advisor as subclass, vault_build_guard
from gear_copy import reader_label
from test_v13_dim_handoff import mock

class Choices(unittest.TestCase):
    def fixture(self):
        b,data=mock()
        b.update(mode="PvE",focus="Survivability",
                 armor="; ".join(f'{dim.SLOT_LABELS[k]}: Fixture {k}' for k in dim.ARMOR),
                 weapons="; ".join(f'{dim.SLOT_LABELS[k]}: Fixture {k}' for k in dim.WEAPONS),
                 choice_label="Keep original",choice_summary="Default set.")
        other=copy.deepcopy(b)
        other.update(name="Different exact roll",variant="another",choice_label="Different exact roll")
        r=dict(data["weapon"][2],Id="69175300001000550",Power="531")
        data["weapon"].append(r)
        other["weapon_copies"][2]=reader_label(r,"weapon","Power")
        return b,other,data

    def test_alt_only_weapon_is_protected_and_passes_to_selected_payload(self):
        b,alt,data=self.fixture()
        d={"builds":[b,alt]}
        self.assertEqual(choices.families(d["builds"]),{0:[0,1]})
        choices.validate(d["builds"])
        dim.enrich(d,data)
        old,new=(x["dim_import"]["payload"] for x in d["builds"])
        self.assertEqual(old["equipped"][7]["id"],"69175300001000102")
        self.assertEqual(new["equipped"][7]["id"],"69175300001000550")
        self.assertEqual(old["equipped"][:7],new["equipped"][:7])
        guard=vault_build_guard.build_guard(d,data)
        self.assertTrue(guard.complete)
        self.assertIn(new["equipped"][7]["id"],guard.ids)

    def test_stale_copy_never_imports_previous_named_slot(self):
        _,alt,data=self.fixture()
        alt["weapons"]=alt["weapons"].replace("Fixture Power","Expected New Launcher")
        with self.assertRaisesRegex(ValueError,"exact copy disagree"):
            dim.prep(alt,*dim.make_index(data))

    def test_same_family_random_draw_returns_one_specific_payload(self):
        b,alt,data=self.fixture()
        unrelated=dict(b,mode="PvP",focus="Duels",name="Existing standalone")
        unrelated.pop("choice_label");unrelated.pop("choice_summary")
        d={"builds":[b,alt,unrelated]}
        dim.enrich(d,data)
        entries=pc.pool(d)
        with patch.object(pc.secrets,"choice",side_effect=lambda xs: xs[-1] if isinstance(xs[0],dict) else xs[0]) as rand:
            self.assertEqual(pc.pick(entries),entries[1])
            self.assertEqual([len(call.args[0]) for call in rand.call_args_list],[2,2])
        self.assertNotIn("family",entries[2])

    def test_category_and_dim_title_collisions_are_rejected(self):
        b,alt,_=self.fixture()
        with self.assertRaises(ValueError):choices.validate([b,dict(alt,mode="PvP")])
        with self.assertRaises(ValueError):choices.validate([b,dict(alt,name=b["name"])])

    def test_forced_shatter_has_no_free_freeze_and_does_not_override_renewals(self):
        args=("Hunter","Stasis","survival",frozenset({"adds","solo"}))
        plan=subclass.advise(*args,"Mask of Fealty","close",None,(),required_grenade="Shatter Grenade")
        self.assertEqual(plan["grenade"],"Shatter Grenade")
        self.assertNotIn("freeze",subclass.GRENADE_TAGS["Shatter Grenade"])
        self.assertIsNone(subclass.advise(*args,"Renewal Grasps","close",None,(),required_grenade="Shatter Grenade"))

if __name__=="__main__":unittest.main()
