"""Bounded multi-slot loadouts; never assemble an unchecked DIM payload in the viewer."""
import itertools
import pvp_synergy
import artifact_advisor, armor_mods, subclass_advisor

SLOTS=("KineticSlot","Energy","Power")
ANCHORS={"orb","precision","slow","dark_debuff","solar_kill","arc_special","sever","scorch","crystal"}

def picks(seed, banks, grades, score, valid, margin=25):
    """Two choices per slot when supported; rank complete trios; keep a connected grid."""
    best=score(seed)
    floor=best-margin
    palettes=[[w] for w in seed]
    def legal(row):
        return sum(w["exotic"] for w in row)<=1 and score(row)>=floor and valid(row)
    if not legal(seed):return []
    for j,slot in enumerate(SLOTS):
        alternatives=[]
        for w in banks[slot]:
            if w["name"]==seed[j]["name"] or w.get("availability")!="exported":continue
            row=(*seed[:j],w,*seed[j+1:])
            if legal(row):alternatives.append((score(row),w))
        if alternatives:
            ranked=sorted(alternatives,key=lambda x:x[0],reverse=True)
            lead=ranked[0][0]
            palettes[j].append(next((w for s,w in ranked if s>=lead-5 and w["type"]!=seed[j]["type"]),ranked[0][1]))
    rows={i:row for i in itertools.product(*(range(len(p)) for p in palettes))
          if legal(row:=tuple(palettes[j][k] for j,k in enumerate(i)))}
    reached={(0,0,0)}
    while True:
        new={i for i in rows if any(sum(a!=b for a,b in zip(i,j))==1 for j in reached)}-reached
        if not new:break
        reached.update(new)
    return [(score(rows[i]),rows[i]) for i in sorted(reached)]

def replace_missing(seed, banks, requested, score, valid):
    """Swap one unconfirmed weapon for a real copy in its original slot."""
    missing=[i for i,p in enumerate(seed) if p is None]
    if len(missing)!=1:return None
    i=missing[0]; options=[]
    for w in banks[SLOTS[i]]:
        if w.get("availability")!="exported":continue
        row=(*seed[:i],w,*seed[i+1:])
        if sum(p["exotic"] for p in row)>1 or not valid(row):continue
        same_role=(w["type"]==requested["type"], w["ammo"]==requested["ammo"])
        options.append((same_role,score(row),row))
    return max(options,key=lambda p:(p[0],p[1]))[2] if options else None


def routes(eligible_weapons,base,cls,sub,focus,distance,encounter,phase=15,
           duel_hp=230,ammo=None,avoid_type=(),preferred=(),perk_snapshots=None,
           artifacts=(),mod_energy="target",min_power=0,required_weapon=""):
    import shortlist as sl
    a=base["armor"]; r=base["route"]; w=base["weapons"]
    original=[p["identify"] for p in w["pieces"]]
    by={}
    ambiguous=set()
    for x in eligible_weapons:
        k=x["identify"]
        if k in by:ambiguous.add(k)
        by[k]=x
    eligible_weapons=[x for x in eligible_weapons if x["identify"] not in ambiguous]
    raw_by={x["identify"]:x for x in eligible_weapons}
    missed=[p for p in w["pieces"] if p.get("availability")!="exported"]
    if len(missed)>1 or any(p["identify"] not in raw_by for p in w["pieces"] if p.get("availability")=="exported"):return []
    if missed and required_weapon:return []
    if len(set(original))!=3:return []
    fx=next((p["name"] for p in a["pieces"] if p["exotic"]),"")
    context, _=subclass_advisor.gear_data(a,w,focus,encounter,distance)
    def validate(row):
        if focus in pvp_synergy.FOCUSES and r.get("pvp_synergy") and not any(pvp_synergy.matches(fx,p) for p in row):return False
        if required_weapon and not any(sl.exotic_pool.key(p["name"])==required_weapon for p in row):return False
        if "Lucky Pants"==fx and not any(p["type"]=="Hand Cannon" for p in row[:2]):return False
        if "Gyrfalcon's Hauberk"==fx and any(p["element"]=="Void" for p in w["pieces"][:2]) and not any(p["element"]=="Void" for p in row[:2]):return False
        if focus in sl.PVP and sum(p["ammo"]=="special" for p in row[:2])>1 and sum(p["ammo"]=="special" for p in w["pieces"][:2])<=1:return False
        if focus=="dps" and distance=="ranged" and row[-1]["type"]=="Sword" and w["pieces"][-1]["type"]!="Sword":return False
        current={"pieces":[{**p,"perk_cues":[t for t in p["perks"] if t["selected"]]} for p in row]}
        new_context,_=subclass_advisor.gear_data(a,current,focus,encounter,distance)
        return context & ANCHORS <= new_context
    same,missing=sl.weapon_candidates(eligible_weapons,sub,focus,min_power,distance,
        {x.casefold() for x in preferred},duel_hp,phase,ammo,"",True,encounter,perk_snapshots,
        matrix=([raw_by.get(key) for key in original],validate,missed[0] if missed else None))
    result=[]
    for i,o in enumerate(same):
        if not i and not missed:
            result.append(base);continue
        rr={**r}
        if focus in pvp_synergy.FOCUSES and r.get("pvp_synergy"):
            _, rr["pvp_synergy"]=pvp_synergy.fit(a,o,focus)
        rr["armor_mods"]=armor_mods.plan(focus,a,o,rr,distance,mod_energy)
        new_tags,_=subclass_advisor.gear_data(a,o,focus,encounter,distance)
        rr["context"]=sorted((set(r["context"])-set(context))|set(new_tags))
        if focus not in sl.PVP:
            ctx=set(encounter)|set(rr["context"])
            if ctx & {"radiant","restoration","amplified","frost","woven","overshield","devour"}:ctx.add("elemental_buff")
            rr["artifact_options"]=artifact_advisor.rank(sub,focus,o["pieces"],a["recognized_sets"],artifacts,ctx,rr["super"]["element"],strict_context=True)
        result.append({"route":rr,"armor":a,"weapons":o})
    if missed and result:result.append(base) # a distinct, explicitly partial Collections choice
    return result if len(result)>1 else []
