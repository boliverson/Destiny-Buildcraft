import copy,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import build_choices,dim_handoff,render_report
from gear_copy import reader_label
import test_v32_weapon_perks
from test_v13_dim_handoff import mock

class QuickPerks(unittest.TestCase):
    setUp=test_v32_weapon_perks.SocketPlan.setUp
    def quick(self, live=None):
        dim_handoff.enrich({"builds":[self.b]},{"weapon":[self.row]},live,push_only=True)
        plan=self.b["dim_import"]
        dim_handoff.validate_import(plan)
        self.assertNotIn("Set the weapon perk changes",render_report.try_panel(self.b))
        self.assertFalse(any(row["status"]=="manual" for w in plan["weapon_plans"] for row in w["rows"]))
        return plan

    def test_csv_recommends_only_current(self):
        plan=self.quick()
        row=plan["weapon_plans"][0]["rows"][2]
        self.assertEqual((row["current"],row["recommended"]),("Heal Clip","Heal Clip"))
        self.assertEqual(plan["readiness"]["weapon_perks"],"current")
        self.assertEqual(plan["payload"]["equipped"][0]["socketOverrides"]["3"],4)

    def test_exact_insertable_is_sent_and_ambiguous_alternative_is_excluded(self):
        good=self.quick({self.row["Id"]:(str(self.hash),{3:(4,{55})})})
        self.assertEqual(good["payload"]["equipped"][0]["socketOverrides"],{"3":55})
        self.assertEqual(good["readiness"]["weapon_perks"],"staged")
        bad=self.quick({self.row["Id"]:(str(self.hash),{3:(4,{5,55})})})
        self.assertEqual(bad["payload"]["equipped"][0]["socketOverrides"],{"3":4})
        self.assertEqual(bad["readiness"]["weapon_perks"],"current")

class WeaponPicker(unittest.TestCase):
    def test_rejects_any_second_slot_or_subclass_change(self):
        b,data=mock()
        b.update(mode="PvP",focus="Zone control",choice_label="Original",choice_summary="Default.",weapon_pick_slot="Energy",weapons="Kinetic: Fixture KineticSlot; Energy: Fixture Energy; Heavy: Fixture Power")
        alt=copy.deepcopy(b)
        alt.update(name="Different energy gun",variant="energy",choice_label="Another gun")
        alt["weapon_copies"][1]=reader_label(dict(data["weapon"][1],Name="New energy"),"weapon","Energy")
        build_choices.validate([b,alt])
        two=copy.deepcopy(alt)
        two["weapon_copies"][2]=reader_label(dict(data["weapon"][2],Name="New heavy"),"weapon","Power")
        with self.assertRaisesRegex(ValueError,"only swap one slot"):build_choices.validate([b,two])
        with self.assertRaisesRegex(ValueError,"only swap one slot"):build_choices.validate([b,dict(alt,setup="Different grenade")])
