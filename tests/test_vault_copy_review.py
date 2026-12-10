import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import vault_compare as v
def row(i,left,right,other=(),mw=1,mtype="Handling",rng=45):
    r={"Id":f'"69175300000{i:06d}"',"Name":"Fixture SMG","Rarity":"Legendary","Hash":"1234","Owner":"Vault","Category":"Energy","Archetype":"Adaptive Frame","Type":"Submachine Gun","Element":"Stasis","Ammo":"Primary","Holofoil":"false","Locked":"false","Equipped":"false","Crafted":"false","Kill Tracker":"0","Power":"550","Tier":"5","Masterwork Tier":str(mw),"Masterwork Type":mtype,"Range":str(rng),"Stability":"55","Handling":"54","Reload":"60","Mag":"33","Perks 0":"Adaptive Frame*","Perks 1":left+"*","Perks 2":right+"*"}
    r.update({f"Perks {j}":p for j,p in enumerate(other,3)})
    return r
class RollReview(unittest.TestCase):
    def test_uses_exact_copy_and_reports_keeper(self):
        a=row(12,"Rangefinder","Target Lock")
        k=row(13,"Lone Wolf","Target Lock",("Rangefinder",),10,"Range",59)
        p=row(14,"Rangefinder","Target Lock")
        p["Hash"]="other-edition"
        p["Owner"]="Warlock(550)"
        index={"000013":["PvP Arc duels alternate"],"000014":["PvE Arc orb route"]}
        out=v.compare({"weapon":[a,k,p]},index)
        self.assertEqual(out["count"],1)
        r=out["items"][0]
        self.assertNotIn("000012",r["candidate"]);self.assertNotIn("000013",r["keep"])
        self.assertIn("Vault",r["candidate"])
        self.assertIn("PvP Arc duels alternate",r["reason"])
        self.assertIn("Range tier 10",r["keep"])
        self.assertIn("Rangefinder",r["candidate"])
    def test_coverage_and_no_same_name_cap(self):
        copies=[row(i,"Rangefinder","Target Lock",rng=i+20) for i in range(12,18)]
        k=row(20,"Lone Wolf","Target Lock",("Rangefinder",),10,"Range",59)
        locked=row(21,"Rangefinder","Target Lock",rng=42)
        locked["Locked"]="true"
        outside=row(22,"Rangefinder","Target Lock",rng=43)
        outside["Owner"]="Hunter(550)"
        data={"weapon":[*copies,k,locked,outside]}
        index={"000020":["Build keeper"]}
        out=v.compare(data,index,limit=4)
        c=out["coverage"]
        self.assertEqual((c["exported_weapons"],c["vault_weapons"]),(9,8))
        self.assertEqual((c["build_protected"],c["other_protected"],c["audited_weapons"]),(1,1,6))
        self.assertEqual((c["qualified_weapons"],c["shown_weapons"]),(6,4))
        self.assertEqual(out["count"],4)
        self.assertTrue(all("Build keeper" in x["reason"] for x in out["items"]))

    def test_unique_utility_not_sacrificed(self):
        a=row(12,"Attrition Orbs","Target Lock")
        k=row(13,"Lone Wolf","Target Lock",("Rangefinder",),10,"Range",59)
        self.assertEqual(v.compare({"weapon":[a,k]})["count"],0)
    def test_tuning_profile_protected(self):
        def armor(i,tune,health):
            r=row(i,"","")
            r.update({"Equippable":"Hunter","Type":"Helmet","Archetype":"Bulwark","Tuning Stat":tune,
                      "Energy Capacity":"11","Perks 0":"Upgrade Armor*","Perks 1":"","Perks 2":""})
            r.update({s+" (Base)":str(health if s=="Health" else 0) for s in v.base.STATS})
            return r
        a,b=armor(21,"health",25),armor(22,"class",30)
        self.assertEqual(v.compare({"armor":[a,b]})["count"],0)
        b["Tuning Stat"]="health"
        result=v.compare({"armor":[a,b]})
        self.assertEqual(result["count"],1)
        self.assertIn("Health +5",result["items"][0]["reason"])
if __name__=="__main__":unittest.main()
