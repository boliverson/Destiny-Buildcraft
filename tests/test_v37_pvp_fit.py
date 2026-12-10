import sys
from pathlib import Path
from unittest import TestCase
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import pvp_fit as p
import render_report as rr


def gun(kind, ammo="primary", name=None):
    return {"type":kind, "ammo":ammo, "name":name or kind,
            "duel_stats":{"Handling":50}}


def score(pair,focus,distance):
    return p.pair_adjustment(pair,focus,distance)+sum(p.weapon_adjustment(w,focus,distance) for w in pair)


class ScenarioRank(TestCase):
    def test_close_and_open_can_reverse_pair_order(self):
        a=[gun("Sidearm"),gun("Shotgun","special")]
        b=[gun("Scout Rifle"),gun("Sniper Rifle","special")]
        self.assertGreater(score(a,"duels","close"),score(b,"duels","close"))
        self.assertLess(score(a,"duels","ranged"),score(b,"duels","ranged"))

    def test_primary_plan_and_situational_special(self):
        double=[gun("Sidearm"),gun("Hand Cannon")]
        shotgun=[gun("Sidearm"),gun("Shotgun","special")]
        two_specials=[gun("Shotgun","special"),gun("Fusion Rifle","special")]
        self.assertGreater(score(double,"mobility","mixed"),score(shotgun,"mobility","mixed"))
        self.assertGreater(score(shotgun,"control","close"),score(two_specials,"control","close"))
        self.assertGreater(score(shotgun,"control","close"),score(double,"control","close"))

    def test_rolls_do_not_hide_default_ranges(self):
        self.assertEqual(p.distance_for("control"),"close")
        self.assertEqual(p.distance_for("duels"),"mixed")
        self.assertEqual(p.distance_for("dps"),"ranged")
        self.assertEqual(p.distance_for("control","ranged"),"ranged")
        self.assertIn("Open lanes",rr.SITUATIONS)

    def test_fit_reason_names_real_runner_and_limits(self):
        first=[gun("Sidearm",name="Sample Sidearm"),gun("Hand Cannon",name="Sample Cannon")]
        second=[gun("Pulse Rifle",name="Sample Pulse"),gun("Fusion Rifle","special")]
        self.assertIn("Sample Pulse",p.reason("mobility","mixed",first,second))
        self.assertIn("Primary ammo",p.reason("mobility","mixed",first,second))
