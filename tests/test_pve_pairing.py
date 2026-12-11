from pathlib import Path
import sys
from unittest import TestCase
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pve_pairing


def gun(kind, ammo="primary", name="Fixture", frame=None):
    return {"name": name, "type": kind, "ammo": ammo, "archetype": frame}


class PvEPairing(TestCase):
    def test_same_role_loses_close_call_but_stays_legal(self):
        auto = gun("Auto Rifle")
        pulse = gun("Pulse Rifle")
        double = pve_pairing.adjustment(pve_pairing.role(auto), pve_pairing.role(auto))
        mixed = pve_pairing.adjustment(pve_pairing.role(auto), pve_pairing.role(pulse))
        self.assertGreater(95 + mixed, 100 + double)
        self.assertGreater(100 + double, 75 + mixed)
        self.assertIn("share a weapon type and ammo role", pve_pairing.explanation({}, [auto, auto], "survival", ()))

    def test_primary_sidearm_and_rocket_sidearm_are_complementary(self):
        primary = gun("Sidearm", name="Primary fixture")
        rocket = gun("Sidearm", "special", "Rocket fixture", "Rocket-Assisted Frame")
        self.assertGreater(pve_pairing.adjustment(pve_pairing.role(primary), pve_pairing.role(rocket)), 0)
        self.assertGreater(pve_pairing.adjustment(pve_pairing.role(rocket), pve_pairing.role(primary)), 0)
        self.assertLess(pve_pairing.adjustment(pve_pairing.role(primary), pve_pairing.role(primary)), 0)
        note = pve_pairing.explanation({}, [rocket, primary], "survival", ())
        renamed = {**rocket, "archetype": "Micro-Missile Frame"}
        self.assertEqual(pve_pairing.role(rocket), pve_pairing.role(renamed))
        self.assertEqual(note, pve_pairing.explanation({}, [primary, renamed], "survival", ()))
        second_special = gun("Sidearm", "special", "Other Special")
        self.assertNotIn("repeatable Primary", pve_pairing.explanation({}, [renamed, second_special], "survival", ()))
        self.assertIn("Primary fixture is the repeatable Primary", note)
        self.assertIn("Rocket fixture is a rocket sidearm for burst damage when Special ammo is available", note)

    def test_ammo_healing_is_conditional_and_not_a_pvp_bonus(self):
        armor = {"recognized_sets": {"Twofold Crown": 2}}
        mixed = [gun("Auto Rifle"), gun("Fusion Rifle", "special")]
        self.assertGreater(pve_pairing.pickup_fit(armor, mixed, "survival", ()), 0)
        self.assertIn("can heal on ammo pickup", pve_pairing.explanation(armor, mixed, "survival", ()))
        self.assertEqual(pve_pairing.pickup_fit(armor, mixed, "survival", ("no_adds",)), 0)
        self.assertEqual(pve_pairing.pickup_fit(armor, mixed, "survival", (), "scarce"), 0)
        self.assertEqual(pve_pairing.pickup_fit(armor, mixed, "duels", ()), 0)
        self.assertEqual(pve_pairing.pickup_fit({}, mixed, "survival", ()), 0)
        self.assertEqual(pve_pairing.pickup_fit(armor, [gun("Auto Rifle"), gun("Scout Rifle")], "survival", ()), 0)
