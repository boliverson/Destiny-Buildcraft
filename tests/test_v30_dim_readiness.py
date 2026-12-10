import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff as dim
from gear_copy import reader_label
from test_v13_dim_handoff import mock
import test_v18_artifact_handoff as fixture


class DimReadiness(unittest.TestCase):
    def prep(self,b,data):
        result=dim.prep(b,*dim.make_index(data))
        dim.validate_import(result)
        return result,result["readiness"]

    def test_omitted_label_names_exact_slot_even_when_lists_are_reordered(self):
        b,data=mock()
        # The surviving labels are not positional: each is matched to its export row.
        b["weapon_copies"]=list(reversed(b["weapon_copies"][:2]))
        result,check=self.prep(b,data)
        self.assertEqual(dim.gear_count(result["payload"]),7)
        self.assertEqual([r["slot"] for r in check["gear"] if r["status"]=="missing"],["Heavy weapon"])
        self.assertEqual(check["actions"][0],"Add the Heavy weapon.")
        self.assertIn("Heavy weapon",result["missing"][0])
        self.assertEqual(check["subclass"],"included")

    def test_complete_gear_still_has_manual_weapon_perks(self):
        b,data=mock()
        result,check=self.prep(b,data)
        self.assertEqual(check["actions"],[dim.WEAPON_PERK_ACTION])
        self.assertEqual(check["weapon_perks"],"manual")
        self.assertEqual(check["armor_mods"],"not_requested")
        self.assertEqual(check["artifact"],"not_requested")
        self.assertTrue(all(r["name"] and r["status"]=="staged" for r in check["gear"]))
        # No weapon sockets are written by this change.
        self.assertTrue(all(set(x)=={"id","hash"} for x in result["payload"]["equipped"][:8]))

    def test_incomplete_armor_keeps_verified_artifact_separate_from_mods(self):
        b,data=fixture.ArtifactHandoff().setup()
        del b["armor_copies"][2]
        b["armor_mods"]={"Legs":{"mods":["Better Already"],"stat_mod":"Health Mod"}}
        result,check=self.prep(b,data)
        self.assertEqual(check["artifact"],"included")
        self.assertEqual(check["armor_mods"],"manual")
        self.assertEqual(check["subclass"],"included")
        self.assertIn("Add the Chest armor.",check["actions"])
        self.assertIn("Add the recommended armor mods manually.",check["actions"])
        self.assertTrue(dim.has_artifact(result["payload"]))
        self.assertNotIn("parameters",result["payload"])

    def test_mod_fallback_is_partial_not_full_status(self):
        b,data=mock()
        b["armor_mods"]={"Legs":{"mods":["Better Already"],"stat_mod":"Health Mod",
                                 "current_fit":{"mods":["Better Already"],"stat_mod":None}}}
        data["armor"][3]["Energy Capacity"]="1"
        b["armor_copies"][3]=reader_label(data["armor"][3],"armor","Leg Armor")
        result,check=self.prep(b,data)
        self.assertEqual(check["armor_mods"],"partial")
        self.assertIn("some were not sent"," ".join(check["actions"]))
        self.assertEqual(len(result["payload"]["parameters"]["mods"]),1)

    def test_unknown_class_does_not_claim_staged_pieces(self):
        b,data=mock()
        b["subclass_fit"]["class"]="Unknown"
        result,check=self.prep(b,data)
        self.assertIsNone(result["payload"])
        self.assertEqual(check["subclass"],"manual")
        self.assertTrue(all(r["status"]=="missing" for r in check["gear"]))

    def test_named_assumed_slot_checks_eligibility_without_claiming_ownership(self):
        b,data=mock()
        b["weapon_copies"][1]="Still Hunt · Assumed access, not in DIM · Verify unlocked"
        b["weapons"]="Kinetic: Fixture KineticSlot (Void; sample); Energy: Still Hunt (Solar; check roll) [assumed access]; Heavy: Fixture Power."
        result,check=self.prep(b,data)
        self.assertEqual(dim.gear_count(result["payload"]),7)
        self.assertIn({"slot":"Energy weapon","name":"Still Hunt","status":"missing","reason":"collections"},check["gear"])
        self.assertIn("Add Still Hunt (Energy weapon). Check Collections eligibility; ownership is unverified.",check["actions"])

    def test_unmatched_label_is_not_a_collections_claim(self):
        b,data=mock()
        # Same copy label, but the source export no longer contains that copy.
        del data["weapon"][2]
        result,check=self.prep(b,data)
        self.assertEqual(dim.gear_count(result["payload"]),7)
        self.assertIn({"slot":"Heavy weapon","name":"Fixture Power","status":"missing","reason":"unmatched"},check["gear"])
        self.assertEqual(check["actions"][0],"Add Fixture Power (Heavy weapon). Exact copy not verified.")

    def test_explicit_card_can_name_a_completely_omitted_copy(self):
        b,data=mock()
        del b["weapon_copies"][2]
        b["weapons"]="Heavy: Other Launcher (Solar; Demolitionist + Adrenaline Junkie)."
        result,check=self.prep(b,data)
        self.assertEqual(dim.gear_count(result["payload"]),7)
        self.assertIn("Add Other Launcher (Heavy weapon). Exact copy not verified.",check["actions"])
