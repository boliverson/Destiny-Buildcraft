import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import exotic_weapon_fit as ex
import shortlist as sl
from test_v10_playtester import fixture,cli

def craft(name,h,*selected,assumed=False,alternates=()):
    v={"name":name,"exotic":True,"availability":"assumed" if assumed else "exported",
       "perks":[{"name":p,"selected":b} for seq,b in ((selected,True),(alternates,False)) for p in seq]}
    return ex.annotate(v,h)

class ExoticRoles(unittest.TestCase):
    def test_equipped_catalyst_changes_sustained_points_not_unknown(self):
        on=craft("Thunderlord",3325463374,"Thunderlord Catalyst")
        off=craft("Thunderlord",3325463374,"Empty Catalyst Socket",alternates=("Thunderlord Catalyst",))
        unverified=craft("Thunderlord",3325463374,"Thunderlord Catalyst",assumed=True)
        a,b,c=[ex.fit(w,"dps","Arc","ranged",16,("no_adds",)) for w in (on,off,unverified)]
        self.assertEqual(a["base_points"],b["base_points"])
        self.assertGreater(a["catalyst_points"],0)
        self.assertEqual(b["catalyst_points"],0)
        self.assertEqual(c["catalyst_points"],0)
        self.assertIn("Return Stroke",on["exotic_effects"]["catalyst"]["active"]["effects"])
        self.assertIn("Thunderlord Catalyst",off["exotic_effects"]["catalyst"]["conditional"])
    def test_sunshot_not_an_automatic_add_free_dps_win(self):
        w=craft("Sunshot",2907129557,"Sunshot Catalyst")
        self.assertGreater(ex.fit(w,"survival","Solar","mixed",10,("add_heavy",))["base_points"],0)
        self.assertEqual(ex.fit(w,"dps","Solar","ranged",10,("no_adds",))["base_points"],0)
        self.assertEqual(ex.fit(w,"duels","Solar","ranged",10,())["catalyst_points"],0)
        self.assertIn("Loose Change",w["exotic_effects"]["catalyst"]["active"]["effects"])
    def test_support_not_lumped_into_personal_dps(self):
        w=craft("Gjallarhorn",1363886209,"Gjallarhorn Catalyst")
        f=lambda e:ex.fit(w,"dps","Solar","ranged",10,e)
        self.assertEqual(f(("fireteam",))["base_points"],0)
        self.assertGreater(f(("fireteam","team_rockets"))["base_points"],0)
        self.assertEqual(f(("solo","team_rockets"))["base_points"],0)
    def test_empty_1k_uses_intrinsic_without_catalyst(self):
        w=craft("One Thousand Voices",2069224589,"Empty Catalyst Socket")
        f=ex.fit(w,"dps","Solar","ranged",15,("no_adds",))
        self.assertGreater(f["base_points"],0)
        self.assertEqual(f["catalyst_points"],0)
        self.assertNotIn("Fall from Grace",w["exotic_effects"]["catalyst"]["active"])
    def test_both_candidate_lanes_and_legendary_can_win(self):
        a,w=fixture()
        legend=w[2]
        legend.update({"Perks 0":"Bait and Switch*","Perks 1":"Envious Arsenal*"})
        # Exotic in the pool, not mechanically suited to an add-free phase.
        w.append(dict(w[3],Name="Sunshot",Id="691753000001031",Hash="2907129557",Category="Energy",Type="Hand Cannon",Ammo="Primary",**{"Perks 0":"Sunshot Catalyst*"}))
        r=cli(a,w,'--owned-exotics-only','--exclude-exotic','1k')
        comp=r["groups"][0]["pve_weapon_comparison"]
        self.assertEqual(comp["exotic"]["exotic"]["name"],"Sunshot")
        self.assertTrue(comp["legendary"])
        self.assertGreater(comp["legendary"]["fit_score"],comp["exotic"]["fit_score"])
