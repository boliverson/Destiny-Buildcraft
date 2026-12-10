import pathlib, sys, unittest, copy
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import weapon_performance as p
import vault_review as v
def weapon(i):
    return {"Id":f'"69175300{i:09d}"',"Hash":"216","Name":"Test weapon","Rarity":"Legendary","Type":"Auto Rifle",
            "Archetype":"Adaptive Frame","Owner":"Vault","Locked":"false","Equipped":"false","Crafted":"false","Holofoil":"false",
            "Kill Tracker":"0","Masterwork Tier":"5","Power":"540","Perks 1":"Trait A*","Perks 2":"Trait B*"}

class VaultBenchmarks(unittest.TestCase):
    def test_ttk_scope_and_mode(self):
        x=dict(type="Auto Rifle",archetype="High-Impact Frame",ammo="primary",rpm=400)
        self.assertEqual(p.pvp(x,230)["optimal_s"],.75)
        self.assertEqual(p.pvp(x,240)["optimal_s"],.9)
        self.assertIsNone(p.pvp(dict(x,rpm=360)))
        self.assertIsNone(p.pvp(dict(x,exotic=True)))
        self.assertIsNone(p.pve(x))
    def test_damage_uses_real_phase_and_ammo(self):
        x=dict(type="Grenade Launcher",archetype="Adaptive Frame",ammo="heavy",rpm=120,mag=6)
        self.assertEqual(p.pve(x,10,3)["shots"],3)
        self.assertAlmostEqual(p.pve(x,10,3)["dps"],754.8)
        self.assertGreater(p.pve(x,10)["dps"],p.pve(x,10,3)["dps"])
        self.assertIsNone(p.pve(dict(x,type="Auto Rifle")))
    def test_keep_exact_and_review_only(self):
        a,b,c=weapon(1),weapon(2),weapon(3)
        b["Power"]="550";c["Perks 2"]="Different*"
        result=v.review({"weapon":[a,b,c]})
        self.assertEqual(result["count"],1)
        self.assertIn("000001",result["items"][0]["candidate"])
        self.assertIn("000002",result["items"][0]["keep"])
        self.assertEqual(v.review({"weapon":[a,b]},["Test weapon"])["count"],0)
        for key,value in (("Locked","true"),("Loadouts","Primary build"),("Crafted","crafted"),("Tag","favorite"),("Rarity","Exotic"),("Owner","Hunter")):
            z=dict(a);z[key]=value
            self.assertEqual(v.review({"weapon":[z,b]})["count"],0)
    def test_armor_tradeoff(self):
        def piece(i):
            d=weapon(i);d.update(Equippable="Hunter",Archetype="Bulwark",**{"Energy Capacity":"11"})
            for k in v.STATS:d[k+" (Base)"]="10"
            return d
        a,b=piece(1),piece(2)
        a["Health (Base)"]="30";b["Class (Base)"]="20"
        self.assertEqual(v.review({"armor":[a,b]})["count"],0)
        b["Health (Base)"]="30"
        self.assertEqual(v.review({"armor":[a,b]})["count"],1)
if __name__=="__main__":unittest.main()
