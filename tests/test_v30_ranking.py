import pathlib, sys, unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import shortlist as sl
import weapon_portfolio as wp
from test_v10_playtester import fixture, cli
from test_v12_portfolio import v, g

def ranked(armor, weapons, *args):
    return cli(armor, weapons, '--owned-exotics-only', *args)['groups'][0]['recommendations']

def names(c):
    return [p["name"] for p in c["weapons"]["pieces"]]

class ScenarioRanking(unittest.TestCase):
    def test_performance_and_diversity_are_separate_under_pressure(self):
        lead=v("A","B","C",50)
        heavy_swap=v("A","B","D",49)
        fresh=v("E","F","G",46)
        large_loss=v("H","I","J",30)
        groups=[g([heavy_swap,lead,fresh,large_loss]),g([lead,large_loss])]
        self.assertIs(wp.performance(groups[0]["candidates"]),lead)
        self.assertEqual(wp.alternatives(groups),{0:fresh})
        a,w=fixture()
        lumina=dict(w[0],Name="Lumina",Id="691753000090003",Hash="3512014804",Rarity="Exotic",Type="Hand Cannon")
        balanced=ranked(a,[*w[:3],lumina],"--weapon-variety","balanced")
        best=ranked(a,[*w[:3],lumina],"--weapon-variety","best-fit")
        self.assertEqual(balanced["performance"],best["performance"])
        self.assertEqual(balanced["ready"],balanced["performance"])
        self.assertNotEqual(names(balanced["variety"])[:2],names(balanced["performance"])[:2])
        self.assertNotIn("variety",best)

    def test_close_sword_is_not_a_ranged_boss_default(self):
        a,w=fixture()
        blade=dict(w[2],Name="Fixture Sword",Id="691753000090001",Hash="991",Type="Sword",
                   **{"Perks 0":"Bait and Switch*","Perks 1":"Surrounded*"})
        weapons=[*w[:3],blade]
        self.assertEqual(names(ranked(a,weapons,"--distance","close")["performance"])[-1],"Fixture Sword")
        self.assertEqual(names(ranked(a,weapons,"--distance","ranged")["performance"])[-1],"Fixture Rocket")

    def test_scarce_bricks_change_ammo_dependent_armor_fit(self):
        a,w=fixture()
        armor=[dict(r,Hash=str(9967+i),Tier="5") for i,r in enumerate(a[:5])]
        for n,set_name in enumerate(("Twofold Crown","Smoke Jumper")):
            item_hash=next(h for h,name in sl.SET_IDS.items() if name==set_name)
            for i,r in enumerate(armor[:2]):
                armor.append(dict(r,Name=f"{set_name} {i}",Id=str(691753000099900+n*10+i),Hash=item_hash))
        scarce=ranked(armor,w[:3],"--focus","survival","--ammo","scarce")
        abundant=ranked(armor,w[:3],"--focus","survival","--ammo","plentiful")
        self.assertEqual(scarce["performance"]["armor"]["recognized_sets"],{"Smoke Jumper":2})
        self.assertEqual(abundant["performance"]["armor"]["recognized_sets"],{"Twofold Crown":2})

    def test_only_add_heavy_team_phase_credits_lumina(self):
        a,w=fixture()
        lumina=dict(w[0],Name="Lumina",Id="691753000090003",Hash="3512014804",Rarity="Exotic",Type="Hand Cannon")
        weapons=[*w[:3],lumina]
        no_adds=ranked(a,weapons,"--encounter","fireteam","--encounter","no_adds")
        adds=ranked(a,weapons,"--encounter","fireteam","--encounter","add_heavy")
        self.assertEqual(names(no_adds["performance"])[0],"Fixture Rifle")
        self.assertEqual(names(adds["performance"])[0],"Lumina")

    def test_allied_rocket_support_changes_team_not_solo_lead(self):
        a,w=fixture()
        rocket=dict(w[2],Name="Gjallarhorn",Id="691753000090002",Hash="1363886209",Rarity="Exotic")
        weapons=[*w[:3],rocket]
        solo=ranked(a,weapons,"--encounter","solo","--encounter","team_rockets")
        team=ranked(a,weapons,"--encounter","fireteam","--encounter","team_rockets")
        self.assertEqual(names(solo["performance"])[-1],"Fixture Rocket")
        self.assertEqual(names(team["performance"])[-1],"Gjallarhorn")

    def test_short_burst_and_sustained_windows_report_different_modeled_metrics(self):
        a,w=fixture()
        rocket=dict(w[2],Archetype="Aggressive Frame",ROF="25",Mag="1")
        config=("--require-weapon","Fixture Rocket","--heavy-ammo","5")
        burst=ranked(a,[*w[:2],rocket],*config,"--boss-phase","4")
        sustained=ranked(a,[*w[:2],rocket],*config,"--boss-phase","20")
        short=burst["performance"]["weapons"]["pieces"][-1]["performance"]
        long=sustained["performance"]["weapons"]["pieces"][-1]["performance"]
        self.assertEqual((short["phase_s"],long["phase_s"]),(4,20))
        self.assertEqual((short["shots"],long["shots"]),(2,5))
        self.assertEqual(short["ammo_cap"],long["ammo_cap"])
        self.assertGreater(long["total_damage"],short["total_damage"])
        self.assertLess(long["dps"],short["dps"])
        self.assertEqual(short["metric"],"modeled boss-window DPS")
        self.assertIn("no swaps, buffs",short["assumptions"])

    def test_no_crits_changes_unpinned_precision_route(self):
        a,w=fixture()
        sniper=dict(w[1],Name="Still Hunt",Id="691753000090004",Rarity="Exotic")
        weapons=[*w[:3],sniper]
        accessible=ranked(a,weapons,"--distance","ranged","--encounter","no_adds")
        denied=ranked(a,weapons,"--distance","ranged","--encounter","no_adds","--encounter","no_crits")
        self.assertEqual(names(accessible["performance"])[1],"Still Hunt")
        self.assertEqual(names(denied["performance"])[1],"Fixture Special")

    def test_private_vault_usage_collects_every_varied_option_exactly(self):
        _,w=fixture()
        first=dict(w[0],Id="691753000010101",Power="550")
        other=dict(w[0],Id="692753000010101",Power="540")  # same suffix, different full fingerprint
        option={"pieces":[sl.item(first,"weapon",first["Category"])]}
        report={"groups":[{"mode":"PvE","subclass":"Solar","focus":"dps","subclass_routes":[],"varied_options":[option]}]}
        usage=sl.automatic_vault_usage(report,{"weapon":[first,other]})
        self.assertEqual(dict(usage),{first["Id"]:["PvE Solar dps weapon alternative"]})
        self.assertNotIn(first["Id"],str(option))
