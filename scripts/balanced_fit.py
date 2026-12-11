"""Re-score the same legal setup across all objectives for one game mode."""
import pve_pairing
import functools
import build_evidence
import exotic_pool
import subclass_advisor

CANDIDATES_PER_GOAL = 5
MIN_SPREAD = 12.0

def score_keys(scores):
    """Equal goal weight; the weakest area gets extra weight, not a hard veto."""
    if not scores:
        return [], []
    columns=list(zip(*scores))
    ceilings=[max(c) for c in columns]
    spreads=[max(MIN_SPREAD,max(c)-min(c)) for c in columns]
    def key(row):
        diffs=[(v-top)/span for v,top,span in zip(row,ceilings,spreads)]
        return .65*sum(diffs)/len(diffs)+.35*min(diffs),min(diffs)
    return [key(row) for row in scores],spreads

def choose(scores):
    keys,_=score_keys(scores)
    return max(range(len(keys)),key=keys.__getitem__) if keys else None

def pinned_element_comparison(scored, groups, keys, spreads, goals, winner, required_weapon):
    """Describe the evaluated comparison without re-ranking or exposing raw scores."""
    group_index,chosen=scored[winner][0]
    picked=lambda candidate:next((p for p in candidate["weapons"]["pieces"]
                                   if exotic_pool.key(p["name"])==required_weapon),None)
    gun=picked(chosen)
    element=gun.get("element") if gun else None
    subclass=groups[group_index]["subclass"]
    if element not in ("Arc","Solar","Void","Stasis","Strand") or element==subclass or subclass=="Prismatic":
        return {}
    matching=[j for j,((i,c),_) in enumerate(scored) if groups[i]["subclass"]==element
              and (p:=picked(c)) and p.get("element")==element]
    out={"weapon":gun["name"],"element":element}
    if matching:
        best_match=max(matching,key=keys.__getitem__)
        differences=[(a-b)/scale for a,b,scale in zip(scored[winner][1],scored[best_match][1],spreads)]
        out["comparison"]="ahead" if keys[winner]>keys[best_match] else "tied"
        if differences and out["comparison"]=="ahead":
            edge=max(range(len(differences)),key=differences.__getitem__)
            if differences[edge]>.015:out["edge"]=goals[edge]
    else:
        out["comparison"]="none"
    return out

def scored_candidates(cls,sub,groups,inputs,args):
    # Imported here because this is a ranking strategy, not another inventory reader.
    import shortlist as sl
    pool={}
    for n,g in enumerate(groups):
        for c in g["candidates"][:CANDIDATES_PER_GOAL]:
            r=c["route"]
            a=tuple(p["identify"] for p in c["armor"]["pieces"])
            w=tuple(p["identify"] for p in c["weapons"]["pieces"])
            # Different fixed abilities/fragments are separate real builds.
            route=(r["super"]["name"],r["grenade"],tuple(p["name"] for p in r["aspects"]),
                   tuple(p["name"] for p in r["fragments"]))
            pool.setdefault((a,w,route),(n,c))
    if not pool:
        return []
    goals=tuple(inputs)
    weapon_scores={}
    for f,(a,w,distance) in inputs.items():
        score_trio=sl.weapon_candidates(w,sub,f,args.min_power,distance,set(),args.duel_hp,
                                        args.boss_phase,args.heavy_ammo,variety=False,
                                        encounter=args.encounter,scorer=True,target_ttk=getattr(args,"target_pvp",False),
                                        prefer_masterwork=getattr(args,"prefer_armor_shape",False))
        weapon_scores[f]=({p["identify"]:p for p in w},score_trio)

    @functools.lru_cache(maxsize=64)
    def armor_score(f,ids):
        armors={p["identify"]:p for p in inputs[f][0]}
        pool,_=sl.armor_candidates([armors[i] for i in ids],cls,sub,f,args.beam,args.min_power,
                                   args.ammo,args.require_exotic,args.encounter,target_stats=getattr(args,"target_pvp",False),prefer_shape=getattr(args,"prefer_armor_shape",False))
        return pool[0]["score"] if pool else None

    alternatives, vectors=[],[]
    for (a_ids,w_ids,fixed),(n,c) in pool.items():
        values=[]
        for f in goals:
            distance=inputs[f][2]
            enc=set(args.encounter)
            if not {"solo","fireteam"} & enc:
                enc.add("fireteam" if f=="dps" else "solo")
            if f=="dps" and "add_heavy" not in enc:
                enc.add("no_adds")
            a=armor_score(f,a_ids)
            if a is None:
                break
            raw,score_trio=weapon_scores[f]
            weapons=[raw[i] for i in w_ids]
            tags,ex=subclass_advisor.gear_data(c["armor"],c["weapons"],f,enc,distance)
            names=tuple(p["name"] for p in weapons if p["name"].casefold()==build_evidence.KEY_WEAPON.casefold())
            r=subclass_advisor.advise(cls,sub,f,tags,ex,distance,args.super_element,
                                      tuple(args.unlocked_fragment),args.require_super,names,args.require_grenade,fixed)
            if not r:
                break
            values.append(.62*a+score_trio(weapons)+.78*r["subclass_score"]
                          +pve_pairing.pickup_fit(c["armor"],weapons,f,enc,args.ammo))
        if len(values)==len(goals):
            vectors.append(values)
            alternatives.append((n,c))
    return list(zip(alternatives,vectors))


def best_all_rounder(cls,groups,inputs,args,*,comparison=None):
    # Compare absolute estimates for the same goals across compatible subclasses,
    # not each subclass's scores relative to itself.
    scored=[]
    for sub,focus_inputs in inputs.items():
        members=[(i,g) for i,g in enumerate(groups) if g["subclass"]==sub]
        for (n,c),vector in scored_candidates(cls,sub,[g for _,g in members],focus_inputs,args):
            scored.append(((members[n][0],c),vector))
    if not scored:
        return None
    keys,spreads=score_keys([scores for _,scores in scored])
    winner=max(range(len(keys)),key=keys.__getitem__)
    if comparison is not None and args.require_weapon:
        goals=tuple(next(iter(inputs.values())))
        comparison.update(pinned_element_comparison(scored,groups,keys,spreads,goals,winner,args.require_weapon))
    return scored[winner][0]


def best_for_goal(groups,*,comparison=None,required_weapon=""):
    """Compare a single goal across subclasses without per-subclass normalization."""
    scored=[((i,c),[.62*c["armor"]["score"]+c["weapons"]["score"]+.78*c["route"]["subclass_score"]])
            for i,g in enumerate(groups) for c in g["candidates"]]
    if not scored:
        return None
    keys=[tuple(v) for _,v in scored]
    winner=max(range(len(keys)),key=keys.__getitem__)
    if comparison is not None and required_weapon:
        comparison.update(pinned_element_comparison(scored,groups,keys,[MIN_SPREAD],
                         [groups[scored[winner][0][0]]["focus"]],winner,required_weapon))
    return scored[winner][0]
