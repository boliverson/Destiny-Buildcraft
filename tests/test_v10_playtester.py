import csv, io, json, pathlib, subprocess, sys, tempfile, unittest
SCRIPT=pathlib.Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPT))
import armor_mods as mods, build_evidence as ev, shortlist as sl, subclass_advisor as sa, vault_compare as vc, render_report as rr
from gear_copy import location, reader_label
from test_vault_copy_review import row

def fixture():
    sl.bundled_sets()
    set_hash=next(h for h,n in sl.SET_IDS.items() if n=="Crystocrene")
    armor=[]
    for i,(name,slot) in enumerate([("Fixture Hood","Helmet"),("Fixture Gloves","Gauntlets"),("Fixture Robe","Chest Armor"),("Fixture Boots","Leg Armor"),("Fixture Bond","Class Item"),(ev.DAWN,"Helmet"),(ev.PHOENIX,"Chest Armor"),(ev.ASSEMBLER,"Leg Armor")]):
        armor.append({"Name":name,"Power":"550","Tier":"5" if i>0 else "3","Archetype":"Paragon","Energy Capacity":"11" if i>0 else "10",
        "Equippable":"Warlock","Owner":"Warlock(550)" if i!=3 else "Vault","Id":str(690000000000000+i),"Type":slot,"Hash":set_hash if i in (1,2) else str(700+i),
        "Rarity":"Exotic" if i>=5 else "Legendary",**{f"{s} (Base)":str(20 if s in ("Health","Super","Weapons") else 0) for s in sl.STATS}})
    weapon=[]
    for i,(name,slot,kind,ammo,element) in enumerate([("Fixture Rifle","KineticSlot","Auto Rifle","Primary","Kinetic"),("Fixture Special","Energy","Sniper Rifle","Special","Solar"),("Fixture Rocket","Power","Rocket Launcher","Heavy","Solar"),(ev.KEY_WEAPON,"Power","Fusion Rifle","Heavy","Solar")]):
        weapon.append(dict(Name=name,Power="550",Tier="5",Id=str(690000000001000+i),Owner="Vault",Rarity="Exotic" if i==3 else "Legendary",Category=slot,Type=kind,Ammo=ammo,Element=element,Archetype="Fixture Frame",Mag="4"))
    return armor,weapon

def cli(armor,weapons,*args):
    with tempfile.TemporaryDirectory() as temp:
        paths=[]
        for key,rows in (("armor",armor),("weapon",weapons)):
            path=pathlib.Path(temp)/f"destiny-{key}.csv"
            with path.open('w') as f:
                out=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
                out.writeheader();out.writerows(rows)
            paths.append(path)
        process=subprocess.run([sys.executable,str(SCRIPT/'shortlist.py'),*map(str,paths),'--class','Warlock','--subclass','Solar','--focus','dps',*args],capture_output=True,text=True,check=True)
        return json.loads(process.stdout)

class PlaytesterFeedback(unittest.TestCase):
    def test_feed_the_void_discounts_same_kill_not_unrelated_context(self):
        tree=sa.CATALOG["classes"]["Warlock"]["Prismatic"]
        a=next(a for a in tree["aspects"] if a["name"]=="Feed the Void")
        f=next(f for f in tree["fragments"] if f["name"]=="Facet of Mending")
        ctx={"ability_kill","grenade_kill"}
        self.assertGreater(sa.fragment_score(f,"Prismatic",{}, "survival",ctx)[0],0)
        sa.aspect_score([a],"survival",ctx)
        self.assertEqual(sa.fragment_score(f,"Prismatic",{}, "survival",ctx)[0],0)
    def test_pinned_well_and_voices_uses_owned_dawn_and_active_set(self):
        a,w=fixture()
        unconstrained=cli(a,w)
        self.assertEqual(unconstrained["community_comparisons"][0]["must_use_super"],ev.WELL)
        self.assertEqual(len({x["author"] for x in ev.CREATOR_GUIDES}),3)
        self.assertEqual(unconstrained["community_comparisons"][0]["candidate"]["route"]["super"]["name"],ev.WELL)
        report=cli(a,w,'--require-super',ev.WELL,'--require-weapon','1k voices','--encounter','fireteam')
        g=report["groups"][0]
        self.assertTrue(g["subclass_routes"])
        route=g["subclass_routes"][0]
        self.assertEqual(route["super"]["name"],ev.WELL)
        armor=g["armor"][route["armor_index"]] if route["armor_index"]<len(g["armor"]) else g["route_armor"][str(route["armor_index"])]
        self.assertIn(ev.DAWN,{x["name"] for x in armor["pieces"]})
        self.assertEqual(g["weapons"][0]["pieces"][-1]["name"],ev.KEY_WEAPON)
        self.assertTrue(any(x["set"]=="Crystocrene" and x["equipped"]>=x["pieces"]==2 for x in armor["armor_sets"]["active"]))
        missing=cli(a,w[:-1],'--owned-exotics-only','--require-super',ev.WELL,'--require-weapon',ev.KEY_WEAPON)["groups"][0]
        self.assertFalse(missing["subclass_routes"])
        self.assertIn("not in",missing["missing_weapons"][0])
    def test_well_support_exotic_is_scenario_specific(self):
        check=lambda x,ctx,w=(),focus="survival":ev.exotic_fit("Warlock","Solar",focus,ev.WELL,x,w,set(ctx))
        self.assertGreater(check(ev.ASSEMBLER,["fireteam"]),check(ev.ASSEMBLER,["solo"]))
        support=sa.advise("Warlock","Solar","survival",("fireteam","adds"),ev.ASSEMBLER,"mixed",None,(),ev.WELL)
        self.assertIn("Healing Rift",support["class_ability_requirement"])
        self.assertGreater(check(ev.PHOENIX,["adds"]),check(ev.PHOENIX,["no_adds"]))
        self.assertGreater(check(ev.DAWN,["no_adds"],[ev.KEY_WEAPON],"dps"),check(ev.PHOENIX,["no_adds"],[ev.KEY_WEAPON],"dps"))
    def test_visible_fingerprints_no_ids_and_ambiguity(self):
        a,_=fixture()
        label=reader_label(a[0],"armor","Helmet")
        for val in ("Warlock inventory","Tier 3","Current energy 10","Health 20","Paragon"):
            self.assertIn(val,label)
        self.assertNotIn(a[0]["Id"],label)
        self.assertEqual(location({"Owner":"unknown account name"}),"Location not exported")
        x=row(12,"Lone Wolf","Target Lock")
        y=row(13,"Lone Wolf","Target Lock")
        self.assertEqual(vc.compare({"weapon":[x,y]})["count"],0)
    def test_target_and_immediate_mod_energy_are_distinct(self):
        armor={"pieces":[dict(slot=k,energy=2,tier=3) for k in mods.DIM_SLOTS.values()]}
        guns={"pieces":[{"element":"Kinetic","ammo":"primary"},{"element":"Void","ammo":"special"},{"element":"Solar","ammo":"heavy"}]}
        plan=mods.plan("orbs",armor,guns,{"context":["adds","orb","grenade_kill"],"grenade":"Vortex Grenade","aspects":[]},"mixed")
        self.assertEqual(plan["Arms"]["capacity"],11)
        self.assertEqual(plan["Arms"]["current_capacity"],2)
        self.assertEqual(mods.budget(plan["Arms"]),11)
        self.assertLessEqual(mods.budget(plan["Arms"]["current_fit"]),2)
        self.assertIn("eligible Tier 4/5",plan["Arms"]["note"])
        self.assertIn("11 energy target; 2 now",list(rr.socket_text(plan))[1][2])
