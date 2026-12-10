"""Explain conservative exact-copy and distinct-roll vault review from a DIM snapshot."""
import collections, json, pathlib
from gear_copy import location
import vault_review as base

_TYPES=json.loads((pathlib.Path(__file__).resolve().parents[1]/"references/vault-perk-types.json").read_text())["types"]
TYPES={k:{n.casefold() for n in v} for k,v in _TYPES.items()}
TRAIT=TYPES["Trait"]
ROLES=("PvE abilities/orbs", "PvE damage", "PvP neutral")
WEIGHTS=[{
    "attrition orbs":10,"demolitionist":8,"pugilist":7,"well rounded":1,"headstone":9,"rimestealer":7,"crystalline corpsebloom":8,
    "incandescent":9,"voltshot":9,"jolting feedback":9,"destabilizing rounds":9,"repulsor brace":7,"hatchling":8,"tear":6,
    "heal clip":10,"unrelenting":6,"kinetic tremors":8,"firefly":7,"dragonfly":6,"frenzy":4,"enlightened action":3,
    "impromptu ammunition":4,"bewildering burst":6,"collective pugilism":4,"soul drinker":6,"strategist":6,
    "grave robber":3,"subsistence":4,"overflow":4,"rewind rounds":4,"one for all":4,"explosive payload":5
},{
    "bait and switch":10,"envious arsenal":10,"explosive light":8,"elemental honing":9,"surrounded":7,"precision instrument":6,
    "envious assassin":6,"auto-loading holster":7,"reconstruction":7,"cascade point":5,"target lock":6,"frenzy":5,
    "one for all":5,"vorpal weapon":5,"fourth time's the charm":7,"triple tap":6,"rewind rounds":6,"overflow":5,
    "rampage":4,"kill clip":4,"master of arms":4,"ambitious assassin":4,"redirection":4,"discord":3,"adagio":4,
    "desperate measures":5,"explosive payload":5,"kinetic tremors":6,"multikill clip":4,"recombination":8
},{
    "keep away":9,"lone wolf":9,"opening shot":9,"tap the trigger":8,"eye of the storm":8,"zen moment":9,"slideshot":8,
    "slideways":7,"perpetual motion":7,"dynamic sway reduction":7,"moving target":7,"snapshot sights":8,"rangefinder":5,
    "stopping power":5,"target lock":5,"all-star":4,"iron reach":5,"killing wind":4,"precision instrument":6,
    "threat detector":7,"explosive payload":7,"adagio":5,"kill clip":5,"headseeker":9,"quickdraw":7,
    "frightful aim":4,"hip-fire grip":5,"under pressure":8,"high-impact reserves":5,"closing time":7,
    "offhand strike":3,"gutshot straight":2,"air trigger":2,"slickdraw":4
}]
# Don't collapse utility roles into a score. Any unique capability here blocks a
# distinct-roll removal candidate unless the keeper actually also has that option.
DISTINCT=set('attrition orbs|kinetic tremors|headstone|chill clip|heal clip|incandescent|voltshot|jolting feedback|destabilizing rounds|repulsor brace|hatchling|rimestealer|crystalline corpsebloom|tear|demolitionist|pugilist|bait and switch|envious arsenal|explosive light|auto-loading holster|reconstruction|elemental honing|recombination|disorienting grenades|slice|adaptive munitions|firefly|dragonfly|bewildering burst|headseeker|closing time|magnificent howl|shoot to loot|beacon rounds|disruption break|aggregate charge|lead from light|gear shift|supercharged magazine|tracking module|planar stride|field prep|whirlwind blade|chilling clip|demoralize|no distractions|box breathing|trench barrel|onslaught|focused fury|lead from gold'.split('|'))
MISC={'kill tracker','crucible tracker','upgrade weapon','upgrade armor','transmat effect','masterwork','enhanced intrinsic'}
ARMOR_KEYS=("Hash","Equippable","Type","Archetype","Tuning Stat","Tertiary Stat","Seasonal Mod","Tier","Holofoil")
WEAPON_KEYS=("Hash","Category","Archetype","Type","Element","Ammo","Holofoil")

def normalized(x):return x.strip().rstrip("*").strip().casefold().removeprefix("enhanced ")
def suffix(row):return base.ref(row)[-6:]
def names(row):return [v.rstrip("*").strip() for _,v in base.perks(row)]
def traits(row,selected=False):
    result=set()
    for _,v in base.perks(row):
        key=normalized(v)
        if (not selected or v.endswith('*')) and (key in TRAIT or key in DISTINCT or any(key in x for x in WEIGHTS)):
            result.add(key)
    return result

def human(z):return ', '.join(x.title() for x in sorted(z)) or 'none exported'
def actual(z,*rows):
    spelling={normalized(v):v for row in rows for v in names(row)}
    return ', '.join(spelling.get(x,x.title()) for x in sorted(z))
def skills(ts):return tuple(sum(sorted((w.get(t,0) for t in ts),reverse=True)[:2]) for w in WEIGHTS)
def price(row):return tuple(base.n(row.get(k)) for k in ("Power","Masterwork Tier","Tier"))
def known(x):return all(y is not None for y in x)

def detailed_label(row,kind,sets=None):
    p,m,t=price(row)
    prefix=f'Power {p if p is not None else "?"} · Tier {t or "legacy/ungraded"} · {location(row)}'
    if kind=="armor":
        bits=' / '.join(f'{k} {row.get(k+" (Base)") or "?"}' for k in base.STATS)
        raw=[v for v in names(row) if normalized(v) not in MISC]
        sl=row.get('Type') or '?'; role=row.get('Archetype') or '?'
        perk=sets(row) if sets else None
        return f'{prefix} · {row.get("Equippable")} {sl} · {role} · tune {row.get("Tuning Stat") or "not listed"} · MW tier {m if m is not None else "?"} · {row.get("Energy Capacity") or "?"} energy. Base: {bits}. Shown: {", ".join(f"{k} {row[k]}" for k in base.STATS if row.get(k) not in ("",None)) or "not exported"}. Socket perks/mods: '+(', '.join(raw) if raw else 'none exported')+(f'. Set perk eligibility: {perk}' if perk else '.')
    selected=[v.rstrip('*').strip() for _,v in base.perks(row) if v.endswith('*') and normalized(v) in traits(row)]
    alt=[v.rstrip('*').strip() for _,v in base.perks(row) if not v.endswith('*') and normalized(v) in traits(row)]
    components=[v.rstrip('*').strip() for _,v in base.perks(row) if v.endswith('*') and normalized(v) not in traits(row) and any(normalized(v) in TYPES.get(t,()) for t in ('Barrel','Magazine','Scope','Sight','Battery','Stock','Grip','Haft','Arrow'))]
    origin=[v.rstrip('*').strip() for _,v in base.perks(row) if v.endswith('*') and normalized(v) in TYPES['Origin Trait']]
    stats_keys=['Range','Stability','Handling','Reload','Mag']
    tp=(row.get("Type") or "").casefold()
    if tp=="sword":stats_keys=['Impact','Swing Speed','Guard Resistance','Guard Endurance','Mag']
    if "fusion" in tp:stats_keys+=['Charge Time']
    if "launcher" in tp or row.get('Archetype')=="Micro-Missile Frame":stats_keys+=['Blast Radius','Velocity']
    if "bow" in tp:stats_keys+=['Draw Time']
    stats=' / '.join(k+' '+row[k] for k in stats_keys if row.get(k) not in (None,"","0"))
    return (f'{prefix} · {row.get("Element")} {row.get("Type")} · {row.get("Archetype")}. MW: {row.get("Masterwork Type") or "not exported"} tier {m if m is not None else "?"}. '
            f'Selected traits: {", ".join(selected) or "not verified"}. Other traits: {", ".join(alt) or "none exported"}. '
            f'Fitted: {", ".join(dict.fromkeys(components+origin)) or "not exported"}. Stats: {stats or "not exported"}.')

def role_compare(a,b):
    pa,pb=price(a),price(b)
    if not known(pa) or not known(pb) or pa[1]>pb[1] or pa[2]>pb[2] or pa[0]>pb[0]:return None
    if pa[1]>=6 and (a.get("Masterwork Type") or "")!=(b.get("Masterwork Type") or ""):return None
    x,y=traits(a),traits(b)
    sx,sy=traits(a,True),traits(b,True)
    if min(len(x),len(y),len(sx),len(sy))<2 or ((x-y)&DISTINCT):return None
    if pa[1]>=10 and x!=y:return None
    same=x==y
    av,bv=skills(x),skills(y)
    if any(m<n for m,n in zip(bv,av)):return None
    # A loss in one dimension is visible in the report; don't trade away a uniquely strong duel stat.
    sa={k:base.n(a.get(k)) for k in ("Range","Stability","Handling","Reload")}
    sb={k:base.n(b.get(k)) for k in sa}
    if not known(sa.values()) or not known(sb.values()):return None
    delta={k:sb[k]-sa[k] for k in sa}
    if max(-delta[k] for k in ('Range','Stability','Handling'))>8 or delta['Reload']<-12 or sum(delta.values())<-4:return None
    gains=[(value-current,ROLES[i]) for i,(value,current) in enumerate(zip(bv,av))]
    shift,role=max(gains)
    if not same and shift<3:return None
    if same and shift==0 and sum(max(0,m) for m in delta.values())<8 and pb[1]<=pa[1] and pb[2]<=pa[2]:return None
    reason=('Same known trait options and equal or higher investment.' if same else
            f'Stronger {role} trait options without losing a scored role or a protected utility perk.')
    if shift>0:
        i=ROLES.index(role)
        offered=sorted(y-x,key=lambda z:WEIGHTS[i].get(z,0),reverse=True)
        offered=[z for z in offered if WEIGHTS[i].get(z,0)>0][:2]
        if offered:reason+=' New options: '+actual(offered,b)+'.'
    lost=x-y
    if lost:reason+=' You give up '+actual(lost,a)+'.'
    mags=(base.n(a.get('Mag')),base.n(b.get('Mag')))
    if known(mags) and mags[0]!=mags[1]:delta["Mag"]=mags[1]-mags[0]
    stats=[f'{k} {v:+d}' for k,v in delta.items() if v!=0]
    if stats:reason+=' Keeper as socketed: '+', '.join(stats)+'.'
    if pa[1]!=pb[1] or a.get('Masterwork Type')!=b.get('Masterwork Type'):
        reason+=f' MW {a.get("Masterwork Type") or "unspecified"} {pa[1]} → {b.get("Masterwork Type") or "unspecified"} {pb[1]}.'
    return (int(same)*3+shift+sum(delta.values())/25+(pb[1]-pa[1])/2,reason)

def armor_improvement(a,b):
    av,bv=base.armor_compare(a),base.armor_compare(b)
    if not known(av) or not known(bv) or any(x>y for x,y in zip(av,bv)):return None
    delta=[f'{stat} +{y-x}' for stat,x,y in zip(base.STATS,av[3:],bv[3:]) if y>x]
    if not delta and av==bv and base.perks(a)!=base.perks(b):return None
    if base.perks(a)!=base.perks(b):
        # Only disregard the basic upgrade plug, not a capability or mod.
        if {x for x in names(a) if normalized(x) not in MISC}!={x for x in names(b) if normalized(x) not in MISC}:return None
    reason='Same class, armor slot, set edition, tier, archetype and tuning; keeper loses none of the six base stats, Power, energy, or masterwork.'
    if delta:reason+=' Gains '+', '.join(delta)+'.'
    if bv[2]>av[2]:reason+=f' MW tier {av[2]} → {bv[2]}.'
    return (7+sum(y-x for x,y in zip(av[3:],bv[3:]))/8+(bv[2]-av[2])/3,reason)

def compare(data, build_index=None, keep_names=(), limit=30, sets=None):
    index=build_index or {}
    def mentions(r):
        # Full IDs are the preferred contract. Retain legacy six-digit input
        # as conservative protection, never as a unique copy identifier.
        return list(dict.fromkeys([*index.get(base.ref(r),()),*index.get(suffix(r),())]))
    names_to_keep={n.casefold() for n in keep_names}
    counts=collections.Counter(base.ref(r) for c in ("weapon","armor") for r in data.get(c,[]) if base.ref(r))
    groups=collections.defaultdict(list)
    for c,keys in (("weapon",WEAPON_KEYS),("armor",ARMOR_KEYS)):
        for r in data.get(c,[]):
            if base.ref(r) and r.get("Rarity")=="Legendary" and r.get("Hash") and counts[base.ref(r)]==1:
                groups[c,tuple(r.get(k) for k in keys)].append(r)
    labels={(kind,id(r)):detailed_label(r,kind,sets) for kind in ("weapon","armor") for r in data.get(kind,[]) if r.get("Rarity")=="Legendary"}
    label_counts=collections.Counter(labels.values())
    pool=[]
    for (c,_), rr in groups.items():
        if len(rr)<2:continue
        for a in rr:
            aid=base.ref(a)
            if mentions(a) or a["Name"].casefold() in names_to_keep or base.protected(a,c):continue
            if c=="armor" and not all(a.get(k) for k in ("Equippable","Type","Archetype","Tuning Stat")):continue
            for b in rr:
                bid=base.ref(b)
                if aid==bid:continue
                if c=="armor":
                    result=armor_improvement(a,b)
                    if result and base.armor_compare(a)==base.armor_compare(b):
                        if aid<bid and not (mentions(b) or base.protected(b,c)):continue
                else:
                    result=role_compare(a,b)
                    # Preserve v7's exact duplicate tier even if generic traits are not classified.
                    if not result and base.identity(a,c)==base.identity(b,c):
                        aa,bb=price(a),price(b)
                        if known(aa) and known(bb) and all(x<=y for x,y in zip(aa,bb)) and (aa!=bb or aid>bid or mentions(b) or base.protected(b,c)):
                            result=(10,'Same selectable perks, edition, masterwork type and exported weapon stats; keeper has equal or higher investment.')
                if not result:continue
                score,reason=result
                pool.append((score+int(bool(mentions(b)))*.18,c,a,b,reason))
    selected=[];removed=set();retained=set()
    # Check every eligible pair before applying a presentation limit. A per-name
    # cap can hide multiple independently reviewable copies of a common weapon.
    pool.sort(key=lambda t:(-t[0], t[1],t[2]['Name'],base.ref(t[2]),base.ref(t[3])))
    def take(row):
        _, c,a,b,reason=row
        aid,bid=base.ref(a),base.ref(b)
        if aid in removed|retained or bid in removed:return False
        a_label=labels[c,id(a)]
        b_label=labels[c,id(b)]
        # If multiple exported rows look exactly alike, no safe player-facing "this copy" recommendation.
        if a_label==b_label or label_counts[a_label]!=1:
            return False
        b_uses=mentions(b)
        usage=("Keeper appears in "+', '.join(b_uses[:2])+ (f' (+{len(b_uses)-2} more).' if len(b_uses)>2 else '.') if b_uses else 'Keeper is retained as the stronger comparable copy, not necessarily a featured build pick.')
        selected.append({"name":a["Name"],"kind":c,"candidate":a_label,"keep":b_label,
                         "reason":reason+" "+usage,"build_status":"Not in the checked main loadouts or weapon alternatives.",
                         "confidence":"Exact or no-stat-loss" if c=="armor" or base.identity(a,c)==base.identity(b,c) else "Roll comparison · inspect first"})
        removed.add(aid);retained.add(bid)
        return True
    for c in ("weapon","armor"):
        placed=0
        for row in pool:
            if row[1]==c and take(row):
                placed+=1
                if placed>=min(3,limit//2):break
    for row in pool:take(row)
    selected.sort(key=lambda q:(q["confidence"]!="Exact or no-stat-loss",q["kind"],q["name"]))
    weapons=data.get("weapon",[])
    vault=[r for r in weapons if r.get("Owner")=="Vault"]
    build_guard=[r for r in vault if mentions(r)]
    other_guard=[r for r in vault if not mentions(r) and
                 (base.protected(r,"weapon") or r.get("Name","").casefold() in names_to_keep)]
    audit_pool=[r for r in vault if not mentions(r) and
                not base.protected(r,"weapon") and r.get("Name","").casefold() not in names_to_keep]
    total_by_name=collections.Counter(r.get("Name") for r in vault)
    comparison_pool=[r for r in audit_pool if base.ref(r) not in removed|retained]
    remaining=collections.Counter(r.get("Name") for r in comparison_pool)
    groups_to_compare=[{"name":name,"copies":total_by_name[name],"unmarked":num}
                       for name,num in sorted(remaining.items(),key=lambda p:(-p[1],p[0] or ""))
                       if name and num>=3][:8]
    from vault_manual import attach
    attach(groups_to_compare,comparison_pool,vault)
    result=selected[:limit]
    coverage=dict(exported_weapons=len(weapons),vault_weapons=len(vault),build_protected=len(build_guard),
                  other_protected=len(other_guard),audited_weapons=len(audit_pool),
                  paired_weapons=len({base.ref(row[2]) for row in pool if row[1]=="weapon"}),
                  qualified_weapons=sum(x["kind"]=="weapon" for x in selected),
                  shown_weapons=sum(x["kind"]=="weapon" for x in result))
    return {"count":len(result),"items":result,"coverage":coverage,"compare_groups":groups_to_compare,"scope":
            "Review only. Verify the visible roll and current lock/loadouts/favorites before dismantling. Unsupported, unique utility, invested and recommended copies are protected; compare tradeoffs before removing a distinct roll.",
            "build_protected_count":len(index)}
