from datetime import date
from pathlib import Path
import sys
from unittest.mock import patch
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from test_vault_copy_review import row
from vault_build_guard import build_guard
from vault_compare import compare,detailed_label
from vault_decisions import make
from vault_display import section_views
from gear_copy import reader_label
from dim_handoff import instance

class FinalBuildGuard(unittest.TestCase):
    def setUp(self):
        sockets={"1234":[{"smallbore"},{"steady rounds"},{"rangefinder","lone wolf"},
                         {"target lock","opening shot"}]}
        source=patch("vault_slots.index",return_value=sockets)
        source.start();self.addCleanup(source.stop)
        self.a=row(21,"Rangefinder","Target Lock",("Smallbore*","Steady Rounds*"),rng=42)
        self.b=row(22,"Lone Wolf","Opening Shot",("Smallbore*","Steady Rounds*"),rng=58)
        self.another=dict(self.a,Id='"89175300000000021"',Range="43")
        self.main=dict(self.b,Id='"69175300000000911"',Name="Other Gun")
        self.snapshot={"weapon":[self.a,self.b,self.main]}
        self.audit={"scope":"Synthetic","items":[{"name":self.a["Name"],"kind":"weapon",
                       "candidate":detailed_label(self.a,"weapon"),"keep":detailed_label(self.b,"weapon"),
                       "reason":"Synthetic downgrade"}]}
        self.index={"date":"2026-12-10","editions":{"1234":{"pairs":[
            {"perks":["Rangefinder","Target Lock"],"rank":6,"share":3},
            {"perks":["Lone Wolf","Opening Shot"],"curated":True,"god":True}]}}}

    def build(self,option):
        return {"builds":[{"weapons":"Kinetic: Other Gun (Void; Lone Wolf + Opening Shot)",
                "weapon_copies":[reader_label(self.main,"weapon",self.main["Category"])],
                "weapon_options":[option]}],"vault_review":self.audit}

    def decisions(self,report,snapshot):
        guard=build_guard(report,snapshot)
        return guard,make(self.audit,section_views(report,snapshot),self.index,today=date(2026,12,10),
                          protection=guard)

    def test_exact_final_alternative_uses_full_id_not_shared_suffix(self):
        report=self.build({"weapons":"Energy: Fixture SMG (Strand; Rangefinder + Target Lock)",
                           "weapon_copies":[reader_label(self.a,"weapon",self.a["Category"])]})
        guard,decisions=self.decisions(report,self.snapshot)
        self.assertTrue(guard.complete)
        self.assertIn(instance(self.a),guard.ids)
        self.assertNotIn("fixture smg",guard.names)
        self.assertFalse(guard.protect({"_instance_id":instance(self.another)},"Fixture SMG"))
        self.assertFalse(decisions[0]["clear"])
        self.assertIn("Protected for a recommended build or alternative.",
                      {item["reason"] for item in decisions[0]["keep"]})

    def test_legacy_prose_protects_same_name_even_for_unlisted_copy(self):
        report=self.build({"weapons":"Energy: Fixture SMG (Strand; Rangefinder + Target Lock)"})
        guard,decisions=self.decisions(report,self.snapshot)
        self.assertTrue(guard.complete)
        self.assertIn("fixture smg",guard.names)
        self.assertTrue(guard.protect({"_instance_id":instance(self.another)},"Fixture SMG"))
        self.assertFalse(decisions[0]["clear"])

    def test_unresolved_alternative_disables_clear_for_the_report(self):
        for text in ("Heavy: unfamiliar option",
                     "Energy: Fixture SMG (Strand; Rangefinder + Target Lock) or an unnamed weapon"):
            with self.subTest(text=text):
                report=self.build({"weapons":text})
                guard,decisions=self.decisions(report,self.snapshot)
                self.assertFalse(guard.complete)
                self.assertFalse(decisions[0]["clear"])

    def test_identical_visible_slots_get_keep_both_notice_without_blocking_other_cards(self):
        report={"builds":[],"vault_review":self.audit}
        _,decisions=self.decisions(report,{"weapon":[self.a,self.b,self.another]})
        self.assertFalse(decisions[0]["clear"])
        lookalikes=[x for x in decisions[0]["keep"] if x["lookalikes"]==2]
        self.assertEqual(len(lookalikes),1)
        self.assertEqual(lookalikes[0]["copy"]["power"],550)
        self.assertNotIn("_instance_id",self.audit["items"][0])

    def test_incomplete_lookalike_does_not_count_as_different(self):
        # A missing star is not evidence of a different choice in that slot.
        unknown_mag=dict(self.another,**{"Perks 4":"Steady Rounds"})
        _,decisions=self.decisions({"builds":[],"vault_review":self.audit},
                                   {"weapon":[self.a,self.b,unknown_mag]})
        self.assertFalse(decisions[0]["clear"])

    def test_cli_audit_accepts_full_id_protection(self):
        opt=row(25,"Rangefinder","Target Lock",rng=41)
        better=row(26,"Lone Wolf","Target Lock",("Rangefinder",),10,"Range",59)
        self.assertTrue(compare({"weapon":[opt,better]})["count"])
        guard=compare({"weapon":[opt,better]},{instance(opt):["Final alternative"]})
        self.assertEqual(guard["count"],0)
