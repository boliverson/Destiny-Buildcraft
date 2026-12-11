#!/usr/bin/env python3
"""Read-only Bungie and DIM inventory planner. Outputs heuristic candidates as JSON; requires only Python 3.9+."""
import argparse, collections, itertools, json, pathlib, re, sys, zipfile
from copy import deepcopy
import pve_pairing, pvp_fit, pvp_synergy, weapon_matrix
import build_evidence, exotic_pool, damage_review, weapon_portfolio, exotic_weapon_fit, weapon_perks
from inventory import input_data, load_inventory
from gear_copy import location, reader_label
import artifact_advisor, subclass_advisor, armor_mods, weapon_performance, vault_review, vault_compare

SUBS=("Solar","Arc","Void","Stasis","Strand","Prismatic")
FOCUSES=("survival","dps","orbs")
PVP=("duels","control","mobility")
CLASSES=("Hunter","Titan","Warlock")
STATS=("Weapons","Health","Class","Grenade","Super","Melee")
ARMOR_SLOTS=("Helmet","Gauntlets","Chest Armor","Leg Armor","Class Item")
WEAPON_SLOTS=("KineticSlot","Energy","Power")
SET_RULES=json.loads((pathlib.Path(__file__).resolve().parent.parent / "references" / "armor-perks.json").read_text(encoding="utf-8"))
INDEX_ROOT=pathlib.Path(__file__).resolve().parent.parent / "references"
SET_INDEX=json.loads((INDEX_ROOT/"armor-manifest-index.json").read_text(encoding="utf-8"))
SET_IDS={}
SET_SOURCE="Bungie manifest mirror "+SET_INDEX["snapshot"]
ALIASES={"Atheon's Memory":"Vault of Glass","Smoke Jumper Set":"Smoke Jumper"}
def bundled_sets():
    for row in SET_INDEX["sets"]:
        name=ALIASES.get(row["name"],row["name"])
        SET_IDS.update({str(h):name for h in row["items"]})
        known=SET_RULES.setdefault(name,[])
        for p in row["perks"]:
            previous=next((q for q in known if q["pieces"]==p["pieces"]),None)
            if previous:
                previous["name"]=p["name"] or previous["name"]
                previous["perk_hash"]=p["hash"]
            else:
                known.append({"pieces":p["pieces"],"name":p["name"],"perk_hash":p["hash"],"trigger":"Read the current tooltip for the exact condition","effect":"Indexed, not assigned an automatic score","signals":p["signals"],"role":"unreviewed","source":SET_INDEX["source"]})
bundled_sets()
ARMOR_EFFECTS={
 "burning souls":"Dodge-based emergency recovery",
 "vanishing shadow":"Invisibility and recovery utility",
 "the gift of certainty":"Arc Aspect and Jolt synergy; verify trigger and mode",
}

SETS={
 "Crystocrene":({"survival":10,"orbs":29,"dps":4},{"survival":19,"orbs":5,"dps":1}),
 "Exodus Down":({"survival":25,"orbs":13,"dps":5},{"survival":25,"orbs":8,"dps":4}),
 "Vault of Glass":({"survival":10,"orbs":2,"dps":2},{}),
 "Smoke Jumper":({"survival":25,"orbs":10,"dps":2},{}),
 "Twofold Crown":({"survival":28,"orbs":10,"dps":2},{}),
 "Pantheos Resplendent":({"survival":19,"orbs":10,"dps":8},{}),
 "Ferropotent":({"survival":16,"orbs":3,"dps":1},{"survival":3,"dps":4}),
 "Bushido":({"survival":15,"orbs":5},{}),
 "Dreambane":({"survival":8,"orbs":4},{"survival":16}),
 "Apostate's Blade":({"survival":14},{}),
 "Nezarec's Nightmare":({"orbs":21,"survival":7},{}),
 "Iron Panoply Set":({"survival":14},{}),
}
EXOTICS={
 "Hunter":{
  "Solar":{"survival":["Wormhusk Crown","Assassin's Cowl"],"dps":["Celestial Nighthawk","Star-Eater Scales","Lucky Pants"]},
  "Arc":{"survival":["Gifted Conviction","Assassin's Cowl","Liar's Handshake"],"dps":["Star-Eater Scales","Lucky Pants"]},
  "Void":{"survival":["Gyrfalcon's Hauberk","Omnioculus","Graviton Forfeit","Wormhusk Crown"],"dps":["Orpheus Rig","Star-Eater Scales","Lucky Pants"]},
  "Stasis":{"survival":["Renewal Grasps","Mask of Fealty","Mask of Bakris","Wormhusk Crown"],"dps":["Star-Eater Scales","Mask of Bakris","Lucky Pants"]},
  "Strand":{"survival":["Cyrtarachne's Facade","The Sixth Coyote"],"dps":["Star-Eater Scales","Lucky Pants"]},
  "Prismatic":{"survival":["Relativism","Gifted Conviction","Wormhusk Crown"],"dps":["Celestial Nighthawk","Relativism","Star-Eater Scales","Lucky Pants"]}},
 "Titan":{
  "Solar":{"survival":["Loreley Splendor Helm","Precious Scars","Synthoceps"],"dps":["Pyrogale Gauntlets","Synthoceps"]},
  "Arc":{"survival":["Heart of Inmost Light","Precious Scars","An Insurmountable Skullfort"],"dps":["Cuirass of the Falling Star","Hazardous Propulsion"]},
  "Void":{"survival":["Helm of Saint-14","Precious Scars","Ursa Furiosa"],"dps":["Hazardous Propulsion","Doom Fang Pauldron"]},
  "Stasis":{"survival":["Hoarfrost-Z","Precious Scars","Icefall Mantle"],"dps":["Synthoceps","Hazardous Propulsion"]},
  "Strand":{"survival":["Abeyant Leap","Synthoceps","Wormgod Caress"],"dps":["Synthoceps","Wormgod Caress","Hazardous Propulsion"]},
  "Prismatic":{"survival":["Stoicism","Precious Scars","Synthoceps"],"dps":["Cuirass of the Falling Star","Stoicism","Synthoceps","Hazardous Propulsion"]}},
 "Warlock":{
  "Solar":{"survival":["Speaker's Sight","Boots of the Assembler","Karnstein Armlets","The Stag"],"dps":["Dawn Chorus","Starfire Protocol","Lunafaction Boots"]},
  "Arc":{"survival":["Getaway Artist","Vesper of Radius","Fallen Sunstar"],"dps":["Geomag Stabilizers","Crown of Tempests"]},
  "Void":{"survival":["Contraverse Hold","Briarbinds","Nezarec's Sin"],"dps":["Nezarec's Sin","Contraverse Hold"]},
  "Stasis":{"survival":["Osmiomancy Gloves","Rime-Coat Raiment","The Stag"],"dps":["Rime-Coat Raiment","Mantle of Battle Harmony"]},
  "Strand":{"survival":["Deimosuffusion","Swarmers","Karnstein Armlets"],"dps":["Swarmers","Mantle of Battle Harmony"]},
  "Prismatic":{"survival":["Getaway Artist","Rime-Coat Raiment","Solipsism"],"dps":["Solipsism","Mantle of Battle Harmony","Geomag Stabilizers"]}},
}
# Known gating only. An unrestricted row is not proof of compatibility.
ALLOWED={
 "Celestial Nighthawk":("Solar","Prismatic"),"Orpheus Rig":("Void",),
 "Gyrfalcon's Hauberk":("Void","Prismatic"),"Omnioculus":("Void","Prismatic"),
 "Mask of Bakris":("Arc","Stasis","Prismatic"),"Mask of Fealty":("Stasis","Prismatic"),
 "Renewal Grasps":("Stasis","Prismatic"),"Cyrtarachne's Facade":("Strand",),
 "Relativism":("Prismatic",),"Stoicism":("Prismatic",),"Solipsism":("Prismatic",),
 "Pyrogale Gauntlets":("Solar",),"Loreley Splendor Helm":("Solar",),
 "Cuirass of the Falling Star":("Arc","Prismatic"),"Helm of Saint-14":("Void",),
 "Abeyant Leap":("Strand","Prismatic"),"Hoarfrost-Z":("Stasis",),
 "Dawn Chorus":("Solar",),"Starfire Protocol":("Solar","Prismatic"),
 "Osmiomancy Gloves":("Stasis","Prismatic"),"Swarmers":("Strand","Prismatic"),
 "Deimosuffusion":("Strand",),"Geomag Stabilizers":("Arc",),
}
PERKS={
 "survival":{"heal clip":19,"unrelenting":14,"repulsor brace":12,"slice":10,"attrition orbs":14,"shoot to loot":5,"demoralize":6,"restoration ritual":3,"headstone":4,"chill clip":8,"overload":2},
 "orbs":{"attrition orbs":29,"shoot to loot":8,"heal clip":10,"unrelenting":6,"kinetic tremors":5,"firefly":5,"incandescent":5,"voltshot":5,"destabilizing rounds":5,"chill clip":4},
 "dps":{"bait and switch":21,"envious arsenal":20,"reconstruction":15,"auto-loading holster":15,"precision instrument":13,"explosive light":14,"cascade point":10,"fourth time's the charm":9,"clown cartridge":11,"vorpal weapon":8,"firing line":11,"focused fury":10,"recombination":10,"surrounded":12,"overflow":8,"envious assassin":10,"rewind rounds":11,"controlled burst":13,"kinetic tremors":5}
}
ELEMENT_PERKS={"Solar":("incandescent","heal clip"),"Arc":("voltshot","rolling storm","jolting feedback"),"Void":("destabilizing rounds","repulsor brace","demoralize"),"Stasis":("chill clip","rimestealer","headstone"),"Strand":("hatchling","slice","tear"),"Prismatic":("attrition orbs","kinetic tremors")}
ELEMENTS={"Solar","Arc","Void","Stasis","Strand"}

PVP_PERKS={"zen moment":14,"eye of the storm":14,"opening shot":13,"headseeker":13,"keep away":12,"moving target":11,"lone wolf":11,"slideshot":11,"quickdraw":10,"snapshot sights":11,"dynamic sway reduction":9,"perpetual motion":9,"precision instrument":8,"explosive payload":8,"kill clip":5,"desperado":4,"under pressure":10,"closing time":10,"withering gaze":3,"tap the trigger":9,"elemental capacitor":6}
PVP_EXOTICS={
 "Hunter":{"duels":["Knucklehead Radar","Wormhusk Crown","St0mp-EE5","The Dragon's Shadow"],"control":["The Sixth Coyote","Knucklehead Radar","Wormhusk Crown"],"mobility":["St0mp-EE5","The Dragon's Shadow","Speedloader Slacks","Wormhusk Crown"]},
 "Titan":{"duels":["One-Eyed Mask","Dunemarchers","Peacekeepers"],"control":["Citan's Ramparts","One-Eyed Mask","Dunemarchers"],"mobility":["Dunemarchers","Lion Rampant","One-Eyed Mask"]},
 "Warlock":{"duels":["Ophidian Aspect","Transversive Steps","The Stag"],"control":["The Stag","Ophidian Aspect","Transversive Steps"],"mobility":["Transversive Steps","Ophidian Aspect","The Stag"]},
}
PVP_ELEMENT={
 "Arc":{"Hunter":["Mask of Bakris"],"Titan":["Dunemarchers"],"Warlock":["Getaway Artist"]},
 "Solar":{"Hunter":["Young Ahamkara's Spine"],"Titan":["Loreley Splendor Helm"],"Warlock":["Wings of Sacred Dawn"]},
 "Void":{"Hunter":["Graviton Forfeit","Omnioculus"],"Titan":["Helm of Saint-14"],"Warlock":["Astrocyte Verse"]},
 "Stasis":{"Hunter":["Mask of Bakris","Renewal Grasps"],"Titan":["Icefall Mantle"],"Warlock":["Osmiomancy Gloves"]},
 "Strand":{"Hunter":["The Sixth Coyote"],"Titan":["Abeyant Leap"],"Warlock":[]},
 "Prismatic":{"Hunter":["Relativism"],"Titan":["Stoicism"],"Warlock":["Solipsism"]},
}

def manifest_sets(set_file,perk_file):
    """Join a caller-supplied Bungie manifest export by exact item and perk hashes."""
    global SET_SOURCE
    if not set_file:return
    fresh={}
    def definitions(path,key):
        with path.open("rb") as f: raw=f.read(MAX+1)
        if len(raw)>MAX:raise ValueError("Manifest component exceeds 48 MiB.")
        d=json.loads(raw)
        if key in d:d=d[key]
        if not isinstance(d,dict):raise ValueError(f"Expected a {key} dictionary.")
        return d
    sets=definitions(set_file,"DestinyEquipableItemSetDefinition")
    perks=definitions(perk_file,"DestinySandboxPerkDefinition") if perk_file else {}
    for k,b in sets.items():
        if not isinstance(b,dict) or not isinstance(b.get("setItems"),list):continue
        name=b.get("displayProperties",{}).get("name") or "Set #"+str(k)
        name=ALIASES.get(name,name)
        if b.get("redacted"):continue
        for h in b["setItems"]:
            h=str(h)
            if h.isdigit():fresh[h]=name
        if name not in SET_RULES or any(x["role"]=="unreviewed" for x in SET_RULES[name]):
            reviewed=[x for x in SET_RULES.get(name,[]) if x["role"]!="unreviewed"]
            rows=list(reviewed)
            for q in b.get("setPerks",[]):
                if not isinstance(q,dict):continue
                qty=q.get("requiredSetCount")
                if qty not in (2,4) or any(x["pieces"]==qty for x in reviewed):continue
                h=str(q.get("sandboxPerkHash",""))
                display=perks.get(h,{}).get("displayProperties",{})
                text=display.get("description")
                rows.append({"pieces":qty,"name":display.get("name") or "Perk #"+h,"trigger":"Check the manifest description or in-game tooltip","effect":text or "No readable description supplied; not ranked.","role":"unreviewed","source":"https://bungie-net.github.io/index.html"})
            SET_RULES[name]=rows
    if not fresh:raise ValueError("The supplied set manifest has no usable item-hash memberships.")
    SET_IDS.clear();SET_IDS.update(fresh);SET_SOURCE="caller-provided Bungie definitions"

def number(x):
    try:return int(x)
    except (TypeError,ValueError):return None

def armor_slot(x):
    t=x.get("Type","")
    if t in ARMOR_SLOTS:return t
    return "Class Item" if t in ("Hunter Cloak","Titan Mark","Warlock Bond") else None

def set_name(r):
    if r.get("Rarity")!="Legendary" or (number(r.get("Tier")) or 0)<1:return None
    if r.get("Hash"):return SET_IDS.get(r["Hash"])
    n=r["Name"].lower()
    if n.startswith(("prime zealot","kabr's ","hezen lords")) or n in ("light of the great prism","shattered vault cloak","fragment of the prime"):return "Vault of Glass"
    return next((k for k in SETS if k!="Vault of Glass" and n.startswith(k.lower()+" ")),None)

def perk_entries(r):
    return [(v.strip().rstrip("*").strip(),v.strip().endswith("*")) for k,v in r.items() if k and k.startswith("Perks ") and v and v.strip()]

def item(r,kind,slot):
    di={"name":r["Name"],"slot":slot,"type":r.get("Type"),"tier":number(r.get("Tier")),"power":number(r.get("Power")),"exotic":r["Rarity"]=="Exotic","equipped":r.get("Equipped","").lower()=="true"}
    di.update(availability="exported", location=location(r), masterwork_type=r.get("Masterwork Type") or None, masterwork_tier=number(r.get("Masterwork Tier")), identify=reader_label(r,kind,slot))
    di['masterworked']=r.get('Masterworked')=='true'
    pe=perk_entries(r)
    di["copy_suffix"]=vault_compare.suffix(r) or None
    if kind=="armor":
        di.update(set_candidate=set_name(r),base={s:number(r.get(s+" (Base)")) for s in STATS},shown={s:number(r.get(s)) for s in STATS},energy=number(r.get("Energy Capacity")),archetype=r.get("Archetype") or None,slot_cues=[{"name":p,"selected":a} for p,a in pe],perk_cues=[p for p,a in pe if a and (p.lower().startswith("spirit of ") or p.lower() in ARMOR_EFFECTS or (r["Rarity"]=="Exotic" and pe and p==pe[0][0]))])
    else:
        di.update(definition_hash=r.get("Hash"), native_weapon_sockets=r.get("Native Weapon Sockets") or {},rpm=number(r.get("ROF")),mag=number(r.get("Mag")),ammo=(r.get("Ammo") or "").lower(),element=r.get("Element"),perks=[{"name":p,"selected":a} for p,a in pe],duel_stats={k:number(r.get(k)) for k in ("Range","Stability","Handling","AA")},archetype=r.get("Archetype") or None)
    return exotic_weapon_fit.annotate(di,r.get("Hash")) if kind=="weapon" and di["exotic"] else di

def wweights(focus,sub):
    if focus in PVP:
        return dict(zip(STATS,{"duels":(.33,.48,.23,.08,.07,.06),"control":(.22,.36,.32,.28,.13,.08),"mobility":(.22,.34,.51,.10,.09,.17)}[focus]))
    w=dict(zip(STATS,{"survival":(.07,.42,.22,.18,.08,.11),"dps":(.40,.09,.07,.16,.32,.06),"orbs":(.15,.32,.20,.31,.09,.23)}[focus]))
    if sub=="Arc" and focus!="dps":w["Melee"]+=.12
    if sub in ("Solar","Stasis") and focus=="survival":w["Grenade"]+=.08
    if sub in ("Void","Prismatic") and focus=="survival":w["Class"]+=.07
    if sub=="Strand":w["Grenade"]+=.07
    return w

def power_bias(x,min_power):
    if not min_power:return 0
    return -.16*max(0,min_power-(x["power"] or 0))

def set_pattern(counts):
    if any(n>=4 for n in counts.values()):return "4-piece"
    count=sum(n>=2 for n in counts.values())
    return "2 + 2" if count>=2 else "2-piece + off-set" if count else "No active set"

def shown_armor_vector(piece):
    shown=piece.get("shown",{})
    return tuple(value if type(value:=shown.get(stat)) is int and 0<=value<=200 else None for stat in STATS)


def merge_armor_totals(left,right):
    # A missing contribution is unknown, not zero.
    return tuple(None if a is None or b is None else a+b for a,b in zip(left,right))


def armor_shape_bonus(totals):
    """Reward a third high stat most, without an eligibility rule or uncapped bonus."""
    top=sorted((v for v in totals if v is not None),reverse=True)[:3]
    reached=sum(v>100 for v in top)
    # Small near-miss credit keeps promising partial combinations in the search.
    return 4*min(reached,2)+6*(reached==3)+sum(min(v,101) for v in top)/101


MASTERWORK_PREFERENCE = .75


def armor_candidates(items,cls,sub,focus,beam,min_power,ammo,required_exotic="",encounter=(),*,target_stats=False,prefer_shape=False,reserve_exotics=()):
    if required_exotic:
        pinned=[x for x in items if x["exotic"] and exotic_pool.key(x["name"])==exotic_pool.key(required_exotic) and sub in ALLOWED.get(x["name"],SUBS)]
        if not pinned:return [],["Required Exotic armor not in the eligible inventory pool: "+required_exotic]
        pin_slot=pinned[0]["slot"]
        items=[x for x in items if x in pinned or not x["exotic"] and x["slot"]!=pin_slot]
    by={s:[] for s in ARMOR_SLOTS}; weights=wweights(focus,sub)
    vectors={id(i):shown_armor_vector(i) for i in items} if prefer_shape else {}
    track_shape=any(any(v is not None for v in vector) for vector in vectors.values())
    prefs=(PVP_EXOTICS[cls][focus]+PVP_ELEMENT[sub][cls]) if focus in PVP else EXOTICS[cls][sub]["survival" if focus=="orbs" else focus]
    # For heuristic scores only, benchmark missing Exotic stat vectors against a
    # typical owned piece in the same slot. Never write these estimates into base stats.
    def stat_points(i):
        # Bungie supplies shown stats, not verified intrinsic stats. Give them
        # reduced weight rather than treating already socketed mods as base.
        return sum((i["base"][s] if i["base"][s] is not None else
                    .65*(i.get("shown",{}).get(s) or 0) if target_stats else 0)*w for s,w in weights.items())
    bands={slot:sorted(stat_points(x)+2.4*(x["tier"] or 0) for x in items if x["slot"]==slot and x.get("availability")!="assumed") for slot in ARMOR_SLOTS}
    def rank(i):
        count=stat_points(i)+2.4*(i["tier"] or 0)
        if i.get("availability")=="assumed" and bands[i["slot"]]:
            v=bands[i["slot"]]
            count=v[len(v)//2]  # neutral stand-in for score, not an invented roll
        ex=(28-3*prefs.index(i["name"])) if i["name"] in prefs else (1 if i["exotic"] else 0)
        if focus=="dps" and i["name"]=="Lucky Pants" and not required_exotic:ex-=24
        if i["name"] in ("Relativism","Stoicism","Solipsism"): ex=5 if not i["perk_cues"] else min(14,ex)
        masterwork=MASTERWORK_PREFERENCE if prefer_shape and i.get("masterworked") is True else 0
        return count+ex+power_bias(i,min_power)+masterwork
    for slot in ARMOR_SLOTS:
        pool=sorted((i for i in items if i["slot"]==slot and sub in ALLOWED.get(i["name"],SUBS)), key=rank,reverse=True)
        if not pool:return [],[slot]
        unique={}
        for i in pool:
            g=i["set_candidate"] or (i["name"] if i["exotic"] else "_other")
            entries=unique.setdefault(g,[])
            if len(entries)<3:entries.append(i)
        by[slot]=[i for v in unique.values() for i in v]
        if track_shape:
            # Keep a bounded representative for each stat so complementary
            # rolls aren't all discarded by the per-piece shortcut.
            for k in range(len(STATS)):
                anchor=max(pool,key=lambda i:vectors[id(i)][k] or 0)
                if (vectors[id(anchor)][k] or 0)>0 and all(anchor is not i for i in by[slot]):
                    by[slot].append(anchor)
    def set_bonus(c):
        if focus in PVP:return 0  # Do not assume PvE set perks carry into Crucible.
        value=0
        useful_pairs=0; useful_four=False
        for k,n in c.items():
            two,four=SETS.get(k,({},{}))
            mult={"scarce":.28,"normal":1.0,"plentiful":1.22}[ammo] if k in ("Twofold Crown","Pantheos Resplendent") else 1
            t=two.get(focus,0) if n>=2 else 0
            f=four.get(focus,0) if n>=4 else 0
            if "no_adds" in encounter or (focus=="dps" and "add_heavy" not in encounter):
                if k=="Crystocrene":t=0
                if k=="Ferropotent":f=0
                if "prepped" not in encounter:
                    if k in ("Exodus Down","Twofold Crown","Pantheos Resplendent","Smoke Jumper","Vault of Glass"):t=0
                    if k=="Exodus Down":f=0
            if k=="Vault of Glass" and n>=4 and focus=="orbs":f+=20
            value+=mult*(t+f)
            useful_pairs+=mult*t>=2
            useful_four|=mult*f>=2
        # Favor coverage only where the second threshold has a plausible job.
        # This modest fit preference must not turn a weak or inert set into a win.
        if useful_pairs>=2 or useful_four:value+=8
        # The collector + a genuine pickup effect is different from a flat Health bonus.
        if ("no_adds" not in encounter and (focus!="dps" or "add_heavy" in encounter)) or "prepped" in encounter:
            if c["Exodus Down"]>=2 and c["Twofold Crown"]>=2:value+=({"scarce":2,"normal":15,"plentiful":23}[ammo]) if focus=="survival" else 3
            if c["Exodus Down"]>=2 and c["Pantheos Resplendent"]>=2:value+=({"scarce":0,"normal":5,"plentiful":8}[ammo]) if focus=="survival" else 2
        return value
    # Each piece's score is invariant across partial loadouts in this search.
    base_score = {id(piece): rank(piece) for pool in by.values() for piece in pool}
    partial=[(0,(),collections.Counter(),False,(0,)*len(STATS),0)]
    for slot in ARMOR_SLOTS:
        nxt=[]
        for score,build,c,ex,totals,_ in partial:
            for i in by[slot]:
                if i["exotic"] and ex:continue
                n=c.copy()
                if i["set_candidate"]:n[i["set_candidate"]]+=1
                updated=merge_armor_totals(totals,vectors[id(i)]) if track_shape else totals
                preference=armor_shape_bonus(updated) if track_shape else 0
                nxt.append((score+base_score[id(i)],build+(i,),n,ex or i["exotic"],updated,preference))
        nxt.sort(key=lambda x:x[0]+x[5]+set_bonus(x[2])+sum(3 for n in x[2].values() if n==1 and focus not in PVP),reverse=True)
        if slot==ARMOR_SLOTS[-1] and len(nxt)>beam:
            best_shape={}
            for entry in nxt:best_shape.setdefault(set_pattern(entry[2]),entry)
            partial=nxt[:max(1,beam-len(best_shape))]
            seen_pieces={id(x[1]) for x in partial}
            partial.extend(x for x in best_shape.values() if id(x[1]) not in seen_pieces)
        else:partial=nxt[:beam]
        if reserve_exotics:
            # One best reachable armor path per known interaction can survive
            # the generic beam. The complete set still competes on its score.
            present={i["name"] for entry in partial for i in entry[1] if i["exotic"]}
            for name in reserve_exotics:
                if name not in present:
                    path=next((entry for entry in nxt if any(i["name"]==name for i in entry[1])),None)
                    if path is not None:partial.append(path)
    def score(x):
        value,build,c,_,_,preference=x
        total=sum(i["base"]["Health"] or 0 for i in build)
        if focus not in ("dps",*PVP):value-=max(total-100,0)*.36
        return value+preference+set_bonus(c)
    out=[]
    for x in sorted(partial,key=score,reverse=True):
        _,b,c,_,shown,_=x
        key=(next((i["name"] for i in b if i["exotic"]),None),tuple(sorted((k,min(n,4)) for k,n in c.items() if n>=2)))
        if any(k==key for k,_ in out):continue
        evidence={"armor_preference":{
            "over_100":[name for name,n in zip(STATS,shown) if track_shape and n is not None and n>100],
            "has_stats":track_shape and any(n is not None for n in shown),
            "masterworked":sum(p.get("masterworked") is True for p in b),
        }} if prefer_shape else {}
        out.append((key,{**evidence,"score":round(score(x),2),"pieces":b,"set_pattern":set_pattern(c),"recognized_sets":{k:n for k,n in c.items() if n>=2},"set_effects":[{"set":k,**p,"evaluation":"verify playlist" if focus in PVP else ("verify tooltip; unscored" if p["role"]=="unreviewed" else "conditional, not included in base stats")} for k,count in c.items() for p in SET_RULES.get(k,[]) if count>=p["pieces"]], "base_totals":{s:sum(i["base"][s] for i in b) if all(i["base"][s] is not None for i in b) else None for s in STATS}}))
    # Keep both endgame set layouts in the joint armor/weapon comparison,
    # rather than letting minor variants of the winning layout crowd them out.
    preferred=out[:8]
    for pattern in ("2 + 2","4-piece","2-piece + off-set"):
        if not any(r["set_pattern"]==pattern for _,r in preferred):
            if alt:=next((candidate for candidate in out if candidate[1]["set_pattern"]==pattern),None):
                preferred.append(alt)
    for name in reserve_exotics:
        if not any(k[0]==name for k,_ in preferred):
            if candidate:=next((row for row in out if row[0][0]==name),None):preferred.append(candidate)
    out=preferred
    for _,row in out:
        active=[dict(p,equipped=row["recognized_sets"][p["set"]]) for p in row["set_effects"]]
        note=("PvP: set effects were not credited unless playlist behavior is verified." if focus in PVP else
              "The set bonuses shown apply only when their triggers are met.")
        if row["set_pattern"]=="2-piece + off-set":note="Only one set threshold is active. The off-set pieces add no set bonus. "+note
        if not active:note="No verified set threshold on this loadout. "+note
        row["armor_sets"]={"active":active,"note":(
            note),"pattern":row["set_pattern"]}
    return [b for k,b in out],([] if out else ["No legal five-piece combination found"])

def weapon_candidates(items,sub,focus,min_power,distance,preferred,duel_hp=230,phase=10,heavy_ammo=None,required_weapon="",variety=True,encounter=(),perk_snapshots=None,*,matrix=None,scorer=False,target_ttk=False,prefer_masterwork=False,synergy_pool=None):
    if required_weapon:
        pinned=[x for x in items if exotic_pool.key(x["name"])==exotic_pool.key(required_weapon)]
        if not pinned:return [],["Required weapon not in the eligible inventory pool: "+required_weapon]
        pin_slot=pinned[0]["slot"]
        items=[x for x in items if x["slot"]!=pin_slot or exotic_pool.key(x["name"])==exotic_pool.key(required_weapon)]
    evidence={}
    if focus in PVP or focus=="dps":
        for w in items:
            check=weapon_performance.pvp(w,duel_hp) if focus in PVP else weapon_performance.pve(w,phase,heavy_ammo)
            if check:evidence[id(w)]=check
    ceiling=max((b.get("dps",0) for b in evidence.values()),default=0)
    def evidence_bonus(w):
        b=evidence.get(id(w))
        if not b:return 0
        if focus in PVP:
            # Bounded evidence signal, never the fastest optimal TTK alone.
            return max(0,min(3,(1.05-b["optimal_s"])*9)) + max(0,min(1.5,(1.6-b["body_s"])*2))
        return 7*b["dps"]/ceiling if ceiling else 0
    targets=({k:v for k,v in PVP_PERKS.items() if k not in ("kill clip","desperado")} if focus in PVP else PERKS[focus])
    elements=() if focus in PVP else ELEMENT_PERKS[sub]
    profiles={}; plans={}; native={}
    for w in items:
        h=w.get("definition_hash")
        if not h:continue
        if verified:=w.get("native_weapon_sockets"):
            choices=weapon_perks.native_recommend(verified,targets,elements,focus,distance,encounter)
            changes=[p for p in choices if p["old"]!=p["hash"]]
            if changes:
                native[id(w)]=changes
            replaced={p["current"].casefold() for p in changes}
            profiles[id(w)]=[p for p in w["perks"] if p["selected"] and p["name"].casefold() not in replaced]+[
                {"name":p["recommended"],"selected":True} for p in changes]
            continue
        if w.get("exotic"):
            profiles[id(w)]=[p for p in w["perks"] if p["selected"]]
            continue
        exported=[(p["name"],p["selected"]) for p in w["perks"]]
        tags=tuple(encounter)+(distance,)
        plan=weapon_perks.recommend(h,exported,w["type"],targets,elements,focus,distance,tags,
                                  (perk_snapshots or {}).get(w.get("identify")),push_only=True)
        if plan:
            profiles[id(w)]=[{"name":p["recommended"],"selected":True} for p in plan["rows"]]
            plans[id(w)]=plan["rows"]
        else:profiles[id(w)]=[p for p in w["perks"] if p["selected"]]
    def active(w):return profiles.get(id(w),w["perks"])
    def packed(w):
        keep={k:v for k,v in w.items() if k not in ("perks","native_weapon_sockets")}
        if id(w) in native:keep["native_weapon_changes"]=native[id(w)]
        plan=plans.get(id(w))
        if plan:keep["recommended_perks"]=[{"socket":r["socket"],"current":r["current"],"recommended":r["recommended"]} for r in plan]
        return keep
    def grade(w):
        ammo=w["ammo"]; power=power_bias(w,min_power)+(9 if (w["type"] or "").casefold() in preferred else 0)
        cues={p["name"].lower().removeprefix("enhanced "):p for p in active(w)}
        # Score the legal recommended preset (or selected export when slot evidence is incomplete).
        ranked=sorted((targets[p]*(.2 if "no_adds" in encounter and p in weapon_perks.ADDS and not (p=="recombination" and "prepped" in encounter)
                                  else 0 if "solo" in encounter and p in weapon_perks.TEAM
                                  else .2 if distance=="ranged" and p=="surrounded" else 1)
                       for p in cues if p in targets),reverse=True)
        val=(ranked[0]+sum(ranked[1:2])*.28) if ranked else 0
        if focus in PVP:
            ds={k:v or 0 for k,v in w["duel_stats"].items()}
            if ammo=="heavy":
                return val*.20+power+(w["tier"] or 0)*.15+pvp_fit.weapon_adjustment(w,focus,distance)
            stats=(ds["Range"]*.05+ds["Stability"]*.06+ds["Handling"]*.06+ds["AA"]*.035)
            return val*.62+stats+evidence_bonus(w)*(2.6 if target_ttk else .45)+power+(w["tier"] or 0)*.25+pvp_fit.weapon_adjustment(w,focus,distance)
        synergy=5 if any(p in cues for p in elements) else 0
        if sub in ELEMENTS and w["element"]==sub:
            synergy+=3
            # Matching primary/special matter most for repeatable subclass triggers.
            if focus in ("survival","orbs") and ammo!="heavy":
                synergy+=4
                if any(cues[p]["selected"] for p in elements if p in cues):synergy+=4
        if focus=="dps":
            val*=1 if ammo=="heavy" else .65 if ammo=="special" else .35
            if ammo=="heavy":val+=10 if w["type"] in ("Rocket Launcher","Linear Fusion Rifle","Grenade Launcher") else 2
        if focus in ("orbs","survival"):
            if ammo=="primary":val+=11
            if ammo=="heavy":val*=.46  # Don't make the default orb/healing loop depend on Heavy ammo.
        if distance=="ranged":
            if w["type"]=="Sword":val-=20
            if w["type"] in ("Shotgun","Submachine Gun","Sidearm") and "rocket" not in (w["archetype"] or "").lower():val-=7
        elif distance=="close" and w["type"]=="Sword":val+=8
        perk_fit=exotic_weapon_fit.fit(w,focus,sub,distance,phase,encounter)
        return val+synergy+(w["tier"] or 0)*.9+power+perk_fit["base_points"]+perk_fit["catalyst_points"]
    grades={id(w):grade(w)+(MASTERWORK_PREFERENCE if prefer_masterwork and w.get("masterworked") is True else 0)
            for w in items}
    # A repeatable subclass-matching weapon is a loadout feature, not a tax
    # on every unmatched slot. Do not confuse Kinetic slot with damage type.
    # Prismatic has no single matching element; PvP has its own fit model.
    elemental_loop={}
    if focus not in PVP and sub in ELEMENTS:
        for w in items:
            if w["element"]!=sub or w["ammo"] not in ("primary","special"):
                continue
            matching_perk=any(p["selected"] and p["name"].casefold().removeprefix("enhanced ") in elements
                              for p in active(w))
            if focus in ("orbs","survival") and "no_adds" not in encounter:
                points=18 if w["ammo"]=="primary" else 11
                if matching_perk:points+=5
            else:
                # Boss damage is still driven by damage-window fit.
                points=6 if w["ammo"]=="primary" else 5
            elemental_loop[id(w)]=points
    roles={id(w):pve_pairing.role(w) for w in items} if focus not in PVP else {}
    pve_pairs={}
    def score_weapon(w):return grades[id(w)]
    def score_trio(build):
        special=sum(i["ammo"]=="special" for i in build)
        score=sum(grades[id(w)] for w in build)
        if focus in PVP:
            return score+pvp_fit.pair_adjustment(build[:2],focus,distance)
        score+=max(elemental_loop.get(id(build[0]),0),elemental_loop.get(id(build[1]),0))
        key=id(build[0]),id(build[1])
        if key not in pve_pairs:
            pve_pairs[key]=pve_pairing.adjustment(roles[key[0]],roles[key[1]])
        score+=pve_pairs[key]
        return score+(6 if special==1 else -30 if special==2 else -12 if focus=="dps" else -7)
    if scorer:return score_trio
    by={}
    for slot in WEAPON_SLOTS:
        rs=sorted((i for i in items if i["slot"]==slot),key=score_weapon,reverse=True)
        by[slot]=[]
        seen=collections.Counter()
        for i in rs:
            if seen[(i["name"],i["ammo"])]>=2:continue
            seen[(i["name"],i["ammo"])]+=1
            by[slot].append(i)
            if len(by[slot])>=18:break
        # Keep one good specimen from each differing frame/type group, so
        # fifteen copies of the same style cannot crowd out a useful alternative.
        # Keep a modeled candidate even if the existing heuristic would prune its frame.
        # Uncovered weapons retain their base score and still compete for the other seats.
        benchmarks=sorted((i for i in rs if id(i) in evidence),key=evidence_bonus,reverse=True)
        represented=set()
        for i in benchmarks:
            k=(i["type"],i["archetype"])
            if k in represented:continue
            represented.add(k)
            if i not in by[slot]:by[slot].append(i)
            if len(represented)>=5:break
        styles={(i["type"],i["ammo"]) for i in by[slot]}
        for i in rs:
            k=i["type"],i["ammo"]
            if k in styles:continue
            styles.add(k); by[slot].append(i)
            if len(by[slot])>=28:break
        # Preserve legal partners even when the larger assumed Exotic catalog
        # crowds a slot, especially when the required weapon uses the Exotic slot.
        for i in [w for w in rs if not w["exotic"]][:4]:
            if i not in by[slot]:by[slot].append(i)
        # The trio bonus is not in the per-slot grade: retain two matching
        # candidates so a large vault cannot prune its best elemental options.
        if slot!="Power" and elemental_loop:
            matched=sorted((w for w in rs if id(w) in elemental_loop),
                           key=lambda w:score_weapon(w)+elemental_loop[id(w)],reverse=True)
            elemental_names=set()
            for w in matched:
                if w["name"] in elemental_names:continue
                elemental_names.add(w["name"])
                if w not in by[slot]:by[slot].append(w)
                if len(elemental_names)>=2:break
        # Reserve a small comparison pool independently of the general cut.
        # Different copies of the same Exotic must not consume both places.
        names=set()
        for i in rs:
            if not i["exotic"]:continue
            name=exotic_pool.key(i["name"])
            if name in names:continue
            names.add(name)
            if i not in by[slot]:by[slot].append(i)
            if len(names)==2:break
    missing=[s for s in WEAPON_SLOTS if not by[s]]
    if missing:return [],missing
    out=[]
    if matrix:
        seed,validate_matrix,requested=matrix
        # Grade the confirmed inventory by slot, including options that miss
        # the ordinary default's short combined-route shortlist.
        by={slot:sorted((w for w in items if w["slot"]==slot and w["availability"]=="exported"),key=score_weapon,reverse=True) for slot in WEAPON_SLOTS}
    def option(score,b,label):
        return {"score":round(score,2),"feel":label,"pieces":[{**packed(i),
                **({"exotic_fit":exotic_weapon_fit.fit(i,focus,sub,distance,phase,encounter)} if i["exotic"] and focus not in PVP else {}),
                "performance":evidence.get(id(i)),
                "perk_cues":[p for p in active(i) if p["selected"] or p["name"].lower().removeprefix("enhanced ") in targets or p["name"].lower() in elements]} for i in b]}
    if synergy_pool:
        for name, additions in synergy_pool.items():
            palette={slot:[w for w in by[slot] if w.get("availability")=="exported"][:6] for slot in WEAPON_SLOTS}
            options=[]
            for index, slot in enumerate(WEAPON_SLOTS[:2]):
                eligible=sorted((w for w in items if w["slot"]==slot and pvp_synergy.matches(name,w)),
                                key=score_weapon,reverse=True)
                seen=set()
                for w in eligible:
                    if w["name"] in seen:continue
                    seen.add(w["name"])
                    banks=[palette[s] if j!=index else [w] for j,s in enumerate(WEAPON_SLOTS)]
                    legal=(row for row in itertools.product(*banks)
                           if sum(p["exotic"] for p in row)<=1 and any(p["ammo"]=="primary" for p in row[:2]))
                    best=max(((score_trio(row),row) for row in legal),key=lambda x:x[0],default=None)
                    if best:additions.append(option(*best,"PvP gear interaction"))
                    if len(seen)>=2:break
    if matrix:
        if requested:
            seed=weapon_matrix.replace_missing(seed,by,requested,score_trio,validate_matrix)
        if not seed or any(id(w) not in grades for w in seed):return [],["Unverified default in weapon matrix"]
        found=weapon_matrix.picks(seed,by,grades,score_trio,validate_matrix)
        return [option(sc,row,"Checked weapon combination") for sc,row in found],[]
    for build in itertools.product(*(by[s] for s in WEAPON_SLOTS)):
        if sum(i["exotic"] for i in build)>1:continue
        out.append((score_trio(build),build))
    out.sort(key=lambda x:x[0],reverse=True)
    result=[]; used=set(); styles=set()
    def signature(b):
        return tuple((i["type"],i["ammo"],i["archetype"] if id(i) in evidence else None) for i in (b if focus=="dps" else b[:2]))
    def add(pair,label,keep_style=False):
        s,b=pair
        k=tuple(i["name"] for i in b)
        style=signature(b)
        if k in used or (style in styles and not keep_style):return False
        used.add(k);styles.add(style)
        result.append({"score":round(s,2),"feel":label,"pieces":[{**packed(i),"performance":evidence.get(id(i)),"perk_cues":[p for p in active(i) if p["selected"] or p["name"].lower().removeprefix("enhanced ") in targets or p["name"].lower() in elements]} for i in b]})
        return True
    if not out:return [],["No legal weapon triple found"]
    add(out[0],"Baseline")
    def primary(b,types):
        return any(w["type"] in types and w["ammo"]=="primary" for w in b[:2])
    def motifs(b,desired):
        return any(p["name"].lower().removeprefix("enhanced ") in desired for w in b for p in active(w))
    def variants():
        if focus=="dps":
            yield "Boss-window benchmark option",lambda b:id(b[2]) in evidence
        elif focus in PVP:
            yield "Baseline TTK benchmark option",lambda b:any(id(x) in evidence for x in b[:2])
        if focus=="dps":
            yield "Swap-and-burst rocket",lambda b:b[2]["type"]=="Rocket Launcher"
            yield "Precision-heavy option",lambda b:b[2]["type"]=="Linear Fusion Rifle"
            yield "Sustained automatic heavy",lambda b:b[2]["type"]=="Machine Gun"
        if focus=="orbs":
            yield "Steady automatic orbmaker",lambda b:primary(b,("Auto Rifle","Submachine Gun")) and motifs([w for w in b[:2] if w["ammo"]=="primary"],{"attrition orbs"})
            yield "Ranged primary orbmaker",lambda b:primary(b,("Scout Rifle","Pulse Rifle")) and motifs([w for w in b[:2] if w["ammo"]=="primary"],{"attrition orbs"})
        yield "Steady automatic primary",lambda b:primary(b,("Auto Rifle","Submachine Gun"))
        yield "Ranged precision primary",lambda b:primary(b,("Scout Rifle","Pulse Rifle","Combat Bow"))
        yield "Close-range primary",lambda b:primary(b,("Sidearm","Submachine Gun"))
        yield "Ammo-independent double primary",lambda b:all(w["ammo"]=="primary" for w in b[:2])
        yield "Utility or sustain",lambda b:motifs(b[:2],{"heal clip","unrelenting","chill clip","slice","repulsor brace"})
    for label,predicate in variants():
        eligible=(p for p in out if predicate(p[1]))
        if "benchmark option" in label:
            # Compare model data only among modeled options; preserve the uncoupled gear-fit winner.
            eligible=sorted(eligible,key=lambda p:p[0]+max(evidence_bonus(w) for w in p[1]),reverse=True)
        for pair in eligible:
            if add(pair,label):break
        if len(result)>=8:break
    if focus in PVP:
        top=out[0][1]
        front_ids=tuple(id(x) for x in top[:2])
        for heavy_type in ("Grenade Launcher","Rocket Launcher","Machine Gun"):
            other=next((p for p in out if p[1][2]["type"]==heavy_type
                        and tuple(id(x) for x in p[1][:2])==front_ids
                        and p[1][2]["type"]!=top[2]["type"] and p[0]>=out[0][0]-8),None)
            if other:add(other,"Heavy alternative: "+heavy_type,keep_style=True)
    # Keep both rarity lanes in PvP too, without borrowing PvE perk or
    # Catalyst points. The joint build scorer still picks the winner.
    for want,name in ((True,"Best qualifying Exotic comparison"),(False,"Best all-Legendary comparison")):
        other=next((p for p in out if any(x["exotic"] for x in p[1])==want),None)
        if other:add(other,name,keep_style=True)
    # Consider spending the Exotic allowance in each slot that has a contender.
    for slot in WEAPON_SLOTS:
        other=next((p for p in out if any(x["exotic"] and x["slot"]==slot for x in p[1])),None)
        if other and other[0]>=out[0][0]-32:add(other,"Exotic slot comparison: "+slot,keep_style=True)
    if len(result)<8:
        for pair in out:
            add(pair,"Different weapon pairing")
            if len(result)>=8:break
    if variety:
        # Keep the first eight established role finds, then take credible distinct
        # trios via soft within-group reuse penalties. Every weapon in the DIM
        # pool was graded before pruning, and a different name can earn a seat
        # even if it is the same frame as an earlier candidate.
        uses=collections.Counter()
        kinds=collections.Counter()
        used_pairs=collections.Counter()
        name_keys=set()
        for v in result:
            pieces=v["pieces"]; n=tuple(p["name"] for p in pieces)
            name_keys.add(n);used_pairs[n[:2]]+=1
            for j,p in enumerate(pieces):
                uses[j,p["name"]]+=1;kinds[j,p["type"]]+=1
        baseline=out[0][0]
        eligible=[(score,b) for score,b in out if score>=baseline-24]
        # Fix a broad top band, but include the top trio for each name/slot.
        anchors={}
        for score,b in eligible:
            for j,p in enumerate(b):
                anchors.setdefault((j,p["name"]),(score,b))
        picks={tuple(id(p) for p in b):(score,b) for score,b in [*eligible[:750],*anchors.values()]}
        # Names and weapon types don't change as the diversity penalties
        # update. Reuse them without changing candidate order or tie breaks.
        features={key:(tuple(p["name"] for p in b),tuple(p["type"] for p in b)) for key,(score,b) in picks.items()}
        def merit(key):
            score,_=picks[key]
            n,k=features[key]
            reuse=sum((5*uses[0,n[0]]+1.5*kinds[0,k[0]],5*uses[1,n[1]]+1.5*kinds[1,k[1]],3*uses[2,n[2]]+1.5*kinds[2,k[2]]))
            return score-reuse-8*used_pairs[n[:2]]-2*uses[2,n[2]],score
        while len(result)<18 and picks:
            idx=max(picks,key=merit)
            score,b=picks.pop(idx);n,k=features.pop(idx)
            if n in name_keys:continue
            name_keys.add(n);used_pairs[n[:2]]+=1
            for j in range(3):
                uses[j,n[j]]+=1;kinds[j,k[j]]+=1
            label=f"{k[0]} + {k[1]} pairing"
            result.append({"score":round(score,2),"feel":label,
                "pieces":[{**packed(i),"performance":evidence.get(id(i)),
                           "perk_cues":[p for p in active(i) if p["selected"] or p["name"].lower().removeprefix("enhanced ") in targets or p["name"].lower() in elements]} for i in b]})
    if focus not in PVP:
        for opt in result:
            for w in opt["pieces"]:
                if w["exotic"]:w["exotic_fit"]=exotic_weapon_fit.fit(w,focus,sub,distance,phase,encounter)
    return result,[]

def automatic_vault_usage(report,data):
    """Protect every serialized route and option. Keep full IDs in memory only."""
    exact=collections.defaultdict(set)
    by_name=collections.defaultdict(set)
    for kind in ("armor","weapon"):
        for raw in data.get(kind,[]):
            ref=vault_review.ref(raw)
            if not ref:continue
            slot=armor_slot(raw) if kind=="armor" else raw.get("Category")
            exact[kind,reader_label(raw,kind,slot)].add(ref)
            by_name[kind,exotic_pool.key(raw["Name"])].add(ref)
    usage=collections.defaultdict(list)
    def protect(label,field,item):
        if item.get("availability")=="assumed":return
        kind="armor" if field=="armor" else "weapon"
        matches=exact.get((kind,item.get("identify"))) or by_name.get((kind,exotic_pool.key(item["name"])),())
        for ref in sorted(matches):
            if label not in usage[ref]:usage[ref].append(label)
    def bank(label,field,entry):
        if entry:
            for piece in entry["pieces"]:protect(label,field,piece)
    def pair(label,entry):
        if entry:
            for field in ("armor","weapons"):bank(label,field,entry[field])
    for g in report["groups"]:
        label=f'{g["mode"]} {g["subclass"]} {g["focus"]}'
        for j,r in enumerate(g["subclass_routes"]):
            for field,key in (("armor","armor_index"),("weapons","weapon_index")):
                i=r[key]
                visible=g[field]
                bank(label+(" ranked alternative" if j else ""),field,
                     visible[i] if i<len(visible) else g["route_"+field][i])
        for name,entry in g.get("recommendations",{}).items():
            pair(label+" "+name,entry)
        pair(label+" varied route",g.get("varied_main"))
        pair(label+" export-ready route",g.get("export_ready_fallback"))
        for entry in g.get("varied_options",[]):bank(label+" weapon alternative","weapons",entry)
        for entry in g.get("setup_options",[]):pair(label+" selectable setup",entry)
        for entry in g.get("weapon_matrix",{}).get("routes",[]):pair(label+" matrix setup",entry)
        for choices in g.get("weapon_option_routes",{}).values():
            for entry in choices:pair(label+" selectable weapon",entry)
    for seed in report.get("community_comparisons",[]):
        pair("PvE Solar Well + 1K variant",seed.get("candidate"))
    return usage

def rank(argv=None, *, inventory_override=None, required_armor='', balanced=False, target_pvp=False, prefer_armor_shape=False, pvp_cache=None):
    aa=argparse.ArgumentParser(description=__doc__)
    aa.add_argument("paths",nargs="+",type=pathlib.Path)
    aa.add_argument("--class",dest="cls",choices=CLASSES)
    aa.add_argument("--subclass",choices=("all",)+SUBS,default="all")
    aa.add_argument("--mode",choices=("pve","pvp","both"),default="pve")
    aa.add_argument("--focus",choices=("all",)+FOCUSES+PVP,default="all")
    aa.add_argument("--min-power",type=int,default=0,help="Optional soft preference for an activity power requirement.")
    aa.add_argument("--distance",choices=("ranged","mixed","close"),help="Override range. PvP defaults: close for control; mixed for duels and mobility. PvE defaults to ranged.")
    aa.add_argument("--ammo",choices=("scarce","normal","plentiful"),default="normal",help="PvE ammo-brick availability for conditional armor effects.")
    aa.add_argument("--manifest-sets",type=pathlib.Path,help="Optional Bungie DestinyEquipableItemSetDefinition JSON.")
    aa.add_argument("--manifest-perks",type=pathlib.Path,help="Optional matching DestinySandboxPerkDefinition JSON.")
    aa.add_argument("--prefer-type",action="append",default=[],help="Repeat to prefer a weapon type, e.g. 'Scout Rifle'.")
    aa.add_argument("--avoid-type",action="append",default=[],help="Repeat to exclude a weapon type, e.g. 'Sword'.")
    aa.add_argument("--artifact",action="append",default=[],choices=[a["name"] for a in artifact_advisor.INDEX["artifacts"]],help="Repeat to restrict the pool to artifacts the player confirms having.")
    aa.add_argument("--encounter",action="append",default=[],choices=["solo","fireteam","no_adds","add_heavy","champions","shields","powerful","finishers","team_weaken","frost","woven","unravel","weaken","breach","elemental_buff","arc","stasis","strand","team_rockets","prepped","no_crits"],help="Known encounter or loop attributes.")
    aa.add_argument("--super-element",choices=SUBS[:-1],help="Chosen Prismatic Super element; use with --subclass Prismatic.")
    aa.add_argument("--unlocked-fragment",action="append",default=[],help="Repeat to restrict suggestions to a complete list of player-confirmed Fragments.")
    aa.add_argument("--skip-subclass-ranking",action="store_true",help="Gear-only baseline for comparison.")
    aa.add_argument("--playlist",choices=("unknown","trials","competitive","casual"),default="unknown",help="PvP availability advice; PvE scores are never carried over to PvP.")
    aa.add_argument("--boss-phase",type=int,choices=range(3,61),default=10,metavar="3..60",help="Seconds for a modeled PvE boss window.")
    aa.add_argument("--heavy-ammo",type=int,choices=range(1,121),metavar="1..120",help="Optional confirmed starting ammo cap for comparable boss tests.")
    aa.add_argument("--duel-hp",type=int,choices=range(150,351),default=230,metavar="150..350",help="Assumed target health plus shields, not a claim about the playlist default.")
    aa.add_argument("--vault-review",action="store_true",help="Include a read-only review section at the end.")
    aa.add_argument("--vault-build-index",type=pathlib.Path,help="Optional extra protection map: full DIM instance ID (or legacy six-digit suffix) to build labels.")
    aa.add_argument("--keep-item",action="append",default=[],help="Repeat to exclude an item name from cleanup review.")
    aa.add_argument("--weapon-variety",choices=("balanced","best-fit"),default="balanced",help="With balanced, show near-peer alternate playstyles. Both values use the same best estimated performance.")
    aa.add_argument("--exclude-exotic",action="append",default=[],metavar="NAME",help="Repeat to exclude a weapon or armor Exotic, whether exported or assumed.")
    aa.add_argument("--owned-exotics-only",action="store_true",help="Use only inventory-confirmed Exotic copies.")
    aa.add_argument("--require-weapon",default="",help="Exact exported weapon name; must be present in every returned trio.")
    aa.add_argument("--require-super",default="",help="Exact Super name; use with one explicit --subclass.")
    aa.add_argument("--require-grenade",default="",help="Exact grenade name for comparing a specific legal setup; use one --subclass.")
    aa.add_argument("--weapon-matrix",action="store_true",help="Rank a bounded three-slot picker for each confirmed default/ready route.")
    aa.add_argument("--bungie-items",type=pathlib.Path,help="Offline English item Manifest JSON for a Buildcraft Bungie snapshot.")
    aa.add_argument("--require-exotic",default="",help="Exact exported Exotic armor name; must be in every returned armor set.")
    aa.add_argument("--mod-energy",choices=("target","current"),default="target",help="Full attainable mod energy target, or current sockets only.")
    aa.add_argument("--top",type=int,choices=range(1,9),default=2,metavar="1..8")
    aa.add_argument("--beam",type=int,choices=range(32,1601),default=240,metavar="32..1600")
    args=aa.parse_args(argv)
    args.target_pvp=target_pvp and args.mode=="pvp"
    args.prefer_armor_shape=prefer_armor_shape
    explicit_distance=args.distance
    args.distance=explicit_distance or ("mixed" if args.mode=="pvp" else "ranged")
    def range_for(focus):
        return pvp_fit.distance_for(focus,explicit_distance)
    domain=FOCUSES if args.mode=="pve" else PVP if args.mode=="pvp" else FOCUSES+PVP
    if args.super_element and args.subclass!="Prismatic":aa.error("--super-element is only for --subclass Prismatic.")
    if {"no_adds","add_heavy"} <= set(args.encounter):aa.error("Choose either no_adds or add_heavy.")
    if {"solo","fireteam"} <= set(args.encounter):aa.error("Choose either solo or fireteam.")
    if args.focus!="all" and args.focus not in domain:aa.error("Focus is not available in this mode.")
    try:
        manifest_sets(args.manifest_sets,args.manifest_perks)
        inventory=inventory_override if inventory_override is not None else load_inventory(args.paths,args.bungie_items)
        data=inventory.rows
    except (OSError,ValueError,zipfile.BadZipFile,UnicodeError,RuntimeError,TypeError,AttributeError) as exc:aa.error(str(exc))
    counts=collections.Counter(r.get("Equippable") for r in data.get("armor",[]) if r.get("Equippable") in CLASSES and armor_slot(r))
    cls=args.cls or (max(CLASSES,key=lambda c:counts[c]) if counts else None)
    if args.require_grenade:
        tree=subclass_advisor.CATALOG["classes"].get(cls,{}).get(args.subclass,{})
        if args.require_grenade.casefold() not in {g["name"].casefold() for g in tree.get("grenades",[])}:
            aa.error("--require-grenade needs an explicit subclass and a legal grenade for the selected class.")
        if args.skip_subclass_ranking:aa.error("--require-grenade needs subclass ranking enabled.")
    args.require_weapon=exotic_pool.key(args.require_weapon)
    if args.require_weapon and exotic_pool.key(args.require_weapon) in {exotic_pool.key(x) for x in args.exclude_exotic} or args.require_exotic and exotic_pool.key(args.require_exotic) in {exotic_pool.key(x) for x in args.exclude_exotic}:
        aa.error("An Exotic cannot be both required and excluded.")
    if args.require_super:
        tree=subclass_advisor.CATALOG["classes"].get(cls,{}).get(args.subclass,{})
        if args.skip_subclass_ranking or not any(x["name"].casefold()==args.require_super.casefold() and (not args.super_element or x["element"]==args.super_element) for x in tree.get("supers",[])):
            aa.error("Required Super must match an explicit class/subclass and any chosen element.")
    allowed_fragments={f["name"].casefold() for sub,tree in subclass_advisor.CATALOG["classes"].get(cls,{}).items() if args.subclass in ("all",sub) for f in tree["fragments"]}
    if any(f.casefold() not in allowed_fragments for f in args.unlocked_fragment):
        aa.error("An --unlocked-fragment value is not valid for the selected class/subclass catalog.")
    armor=[item(r,"armor",armor_slot(r)) for r in data.get("armor",[]) if r.get("Equippable")==cls and armor_slot(r)]
    weapons=[item(r,"weapon",r["Category"]) for r in data.get("weapon",[]) if r.get("Category") in WEAPON_SLOTS and (r.get("Ammo") or "").lower() in ("primary","special","heavy") and (r.get("Type") or "").casefold() not in {t.casefold() for t in args.avoid_type}]
    perk_snapshots=None  # Native socket evidence travels with the exact inventory row.
    armor,weapons,exotic_policy=exotic_pool.merge(armor,weapons,cls,args.exclude_exotic,not args.owned_exotics_only,args.avoid_type)
    for w in weapons:
        if w["exotic"] and "exotic_effects" not in w:exotic_weapon_fit.annotate(w)
    if required_armor:
        matches=[a for a in armor if a["availability"]=="exported" and exotic_pool.key(a["name"])==required_armor]
        if not matches or len({a["slot"] for a in matches})!=1:
            raise ValueError("Required armor not in eligible inventory or spans multiple slots.")
        slot=matches[0]["slot"]
        pinned_exotic=any(a["exotic"] for a in matches)
        armor=[a for a in armor if a in matches or (a["slot"]!=slot and not (pinned_exotic and a["exotic"]))]
    export_armor=exotic_pool.confirmed_only(armor)
    export_weapons=exotic_pool.confirmed_only(weapons)
    report={"inventory_counts":{k:len(data.get(k,[])) for k in ("armor","weapon","ghost")},"rankable_counts":{"armor_for_class":len(armor),"weapons":len(weapons)},"armor_by_class":dict(counts),"class":cls,"mode":args.mode,"ammo_availability_assumption":args.ammo,"distance":args.distance,"armor_perk_coverage":{"source":SET_SOURCE,"catalog_set_count":len(SET_RULES),"catalog_perk_count":sum(len(a) for a in SET_RULES.values()),"recognized_family_counts":dict(collections.Counter(i["set_candidate"] for i in armor if i["set_candidate"])),"unresolved_legendary_pieces":sum(not i["exotic"] and not i["set_candidate"] for i in armor),"owned_set_review":{k:SET_RULES[k] for k in sorted({i["set_candidate"] for i in armor if i["set_candidate"]})}},"equipped_armor":[i for i in armor if i["equipped"]],"equipped_weapon_candidates_all_classes":[{k:v for k,v in i.items() if k not in ("perks","native_weapon_sockets")} for i in weapons if i["equipped"]],"warnings":["Mode-specific heuristic ranks with scoped benchmark estimates; no claim of measured damage for the actual loadout.","Set candidates and selectable perk combinations need confirmation. DIM cannot prove subclass or mod unlocks.","Power is a soft preference only when --min-power is provided."],"groups":[]}
    if inventory.provenance:
        report["inventory_source"]=inventory.provenance
        report["warnings"][1]="Set candidates and subclass or mod unlocks need confirmation."
        report["warnings"].extend(inventory.provenance["notes"])
    report["exotic_access"]=exotic_policy
    if args.mode!="pvp" and args.focus in ("all","dps"):
        report["observed_rotation_evidence"]=damage_review.observed(cls, weapons)
    report["community_comparisons"]=build_evidence.seeds(armor,weapons,cls) if args.mode!="pvp" and args.subclass in ("all","Solar") and args.focus in ("all","dps") and not args.require_weapon and not args.require_super and not args.require_exotic and not required_armor and "solo" not in args.encounter and not args.skip_subclass_ranking else []
    report["artifact_catalog"]={"source":artifact_advisor.INDEX["source"],"source_data_date":artifact_advisor.INDEX["source_data_date"],"artifact_count":len(artifact_advisor.INDEX["artifacts"]),"perk_slots_indexed":sum(len(a["perks"]) for a in artifact_advisor.INDEX["artifacts"]),"curated_effect_count":len(artifact_advisor.REVIEW),"ownership_provided":bool(args.artifact)}
    report["subclass_catalog"]={k:subclass_advisor.CATALOG[k] for k in ("source","version","retrieved")}
    report["subclass_catalog"]["reviewed_fragment_count"]=len(subclass_advisor.FRAGMENTS)
    report["ranking_method"]={
        "performance":"Highest valid, scenario-specific fit in the evaluated pool. Not measured DPS; scores are not comparable across groups.",
        "variety":"A different front-slot pairing within 19 heuristic points of that group's baseline. It never replaces the performance recommendation.",
        "ready":"Export-confirmed gear; verify current ownership, mod capacity, and unlocks in game.",
        "experimental":"A community-seeded comparison requiring encounter-specific testing.",
    }
    portfolio_groups=[]
    balanced_inputs={}
    auto_target=balanced and args.subclass=="all"
    def eligible(focus, pinned_weapon=False):
        def check(armor,weapons,route):
            names={p["name"] for p in armor["pieces"]}; guns=weapons["pieces"]
            if "Lucky Pants" in names and not any(p["type"]=="Hand Cannon" for p in guns[:2]):return False
            if "Cyrtarachne's Facade" in names and route["grenade"]!="Grapple":return False
            if focus=="dps" and args.distance=="ranged" and not pinned_weapon and guns[-1]["type"]=="Sword":return False
            return True
        return check
    def envelope(r,a,w):
        return {"route":r,"armor":a[r["armor_index"]],"weapons":w[r["weapon_index"]]}
    def gear_ready(c):
        return all(p.get("availability")=="exported" for bank in ("armor","weapons") for p in c[bank]["pieces"])
    def prepare(c,sub,focus,encounter=None):
        r,a,w=c["route"],c["armor"],c["weapons"]
        r["armor_mods"]=armor_mods.plan(focus,a,w,r,range_for(focus),args.mod_energy)
        if focus not in PVP:
            conditions=set(args.encounter if encounter is None else encounter)|set(r["context"])
            if conditions & {"radiant","restoration","amplified","frost","woven","overshield","devour"}:
                conditions.add("elemental_buff")
            r["artifact_options"]=artifact_advisor.rank(
                sub,focus,w["pieces"],a["recognized_sets"],args.artifact,conditions,r["super"]["element"],strict_context=True)
        return c
    # The generic PvP pass does not depend on subclass. Copy the cached
    # candidates, since per-build preparation can attach route-specific data.
    pvp_cache = {} if pvp_cache is None else pvp_cache
    owned_rules=tuple(name for name in pvp_synergy.RULES
                      if any(a["name"]==name and a["exotic"] and a["availability"]=="exported" for a in armor)
                      and any(pvp_synergy.matches(name,w) for w in weapons))
    def general(pool, sub, focus, *, owned=False):
        rules=owned_rules if focus in PVP and not balanced and not args.skip_subclass_ranking else ()
        def compute():
            additions={name:[] for name in rules}
            wc,wm=weapon_candidates(pool,sub,focus,args.min_power,range_for(focus),{t.casefold() for t in args.prefer_type},
                args.duel_hp,args.boss_phase,args.heavy_ammo,args.require_weapon,True,args.encounter,perk_snapshots,
                target_ttk=args.target_pvp and not owned,prefer_masterwork=args.prefer_armor_shape,synergy_pool=additions)
            return wc,wm,additions
        if focus not in PVP:return compute()
        key=f"{focus}:{int(owned)}"
        if key not in pvp_cache:pvp_cache[key]=compute()
        return deepcopy(pvp_cache[key])

    def extend_choices(wc, additions, ac):
        names={p["name"] for row in ac for p in row["pieces"] if p["exotic"]}
        keys={tuple(p["identify"] for p in w["pieces"]):w for w in wc}
        for name in additions:
            if name not in names:continue
            for w in additions[name]:
                key=tuple(p["identify"] for p in w["pieces"])
                if key not in keys:
                    w={**w,"interaction_only":[name]}
                    keys[key]=w
                    wc.append(w)
                elif "interaction_only" in keys[key] and name not in keys[key]["interaction_only"]:
                    keys[key]["interaction_only"].append(name)
        return wc

    for sub,focus in itertools.product(SUBS if args.subclass=="all" else (args.subclass,),domain if args.focus=="all" else (args.focus,)):
        wc,wm,additions=general(weapons,sub,focus)
        reserves=tuple(name for name,rows in additions.items() if rows)
        ac,am=armor_candidates(armor,cls,sub,focus,args.beam,args.min_power,args.ammo,args.require_exotic,args.encounter,target_stats=args.target_pvp,prefer_shape=args.prefer_armor_shape,reserve_exotics=reserves) if cls else ([],list(ARMOR_SLOTS))
        wc=extend_choices(wc,additions,ac)
        if balanced:
            balanced_inputs.setdefault(sub,{})[focus] = (armor, weapons, range_for(focus))
        artifact_status="not evaluated"
        if focus in PVP:
            artifact_status="disabled" if args.playlist in ("trials","competitive") else "not scored; verify playlist rules and PvP effect separately"
        elif wc and not auto_target:
            artifact_status="conditional PvE recommendations; verify chosen perks in game"
            ctx=set(args.encounter)
            if not ctx.intersection({"solo","fireteam"}):
                ctx.add("fireteam" if focus=="dps" else "solo")
            for w in wc[:args.top]:
                w["artifact_options"]=artifact_advisor.rank(sub,focus,w["pieces"],ac[0]["recognized_sets"] if ac else (),args.artifact,ctx,args.super_element)
                # Show a sensitivity comparison; adding a legal artifact can change which weapon
                # pairing fits best. Unconfirmed artifact/perks never replace the baseline score.
                w["artifact_aware_score"]=round(w["score"]+(.28*w["artifact_options"][0]["score"] if w["artifact_options"] else 0),2)
        # Both display preferences evaluate the same scenario-fit candidate pool.
        valid=eligible(focus,bool(args.require_weapon))
        all_ranked=[] if not cls or args.skip_subclass_ranking else subclass_advisor.rank(
            cls,sub,focus,ac,wc,args.encounter,range_for(focus),args.super_element,args.unlocked_fragment,
            len(wc),args.require_super,candidate_filter=valid,required_grenade=args.require_grenade,pvp_interactions=bool(reserves), ammo=args.ammo)
        verified=[envelope(r,ac,wc) for r in all_ranked]
        portfolio_groups.append({"mode":"PvP" if focus in PVP else "PvE","subclass":sub,"focus":focus,"candidates":verified})
        if auto_target:
            group={"subclass":sub,"focus":focus,"mode":"PvP" if focus in PVP else "PvE"}
            if focus in PVP:group["pvp_fit"]={"distance":range_for(focus),"map_fit":pvp_fit.LABEL[range_for(focus)]}
            report["groups"].append(group)
            continue  # no alternate cards, benchmark display, or mod plans for losing routes
        ranked=[prepare(c,sub,focus)["route"] for c in verified[:args.top]]
        performance=weapon_portfolio.performance(verified)
        recommendations={"performance":performance} if performance else {}
        ready=None
        if performance:
            if gear_ready(performance):
                recommendations["ready"]=performance
            else:
                owned_w,_,owned_additions=general(export_weapons,sub,focus,owned=True)
                owned_a,_=armor_candidates(export_armor,cls,sub,focus,args.beam,args.min_power,args.ammo,args.require_exotic,args.encounter,prefer_shape=args.prefer_armor_shape,reserve_exotics=tuple(name for name,rows in owned_additions.items() if rows))
                owned_w=extend_choices(owned_w,owned_additions,owned_a)
                ready_routes=subclass_advisor.rank(cls,sub,focus,owned_a,owned_w,args.encounter,range_for(focus),args.super_element,args.unlocked_fragment,len(owned_w),args.require_super,candidate_filter=valid,required_grenade=args.require_grenade,pvp_interactions=any(owned_additions.values()), ammo=args.ammo)
                ready=weapon_portfolio.performance([c for r in ready_routes if gear_ready(c:=envelope(r,owned_a,owned_w))])
                if ready:recommendations["ready"]=prepare(ready,sub,focus)
        rarity_peer=None
        if performance:
            uses_exotic=lambda c:any(x["exotic"] for x in c["weapons"]["pieces"])
            rarity_peer=weapon_portfolio.performance(
                c for c in verified if uses_exotic(c)!=uses_exotic(performance) and gear_ready(c))
        exotic_comparison=None
        if focus not in PVP:
            paired=sorted(verified,key=lambda c:c["route"]["combined_score"],reverse=True)
            def lane(want_exotic,slot=None):
                c=next((c for c in paired if any(x["exotic"] for x in c["weapons"]["pieces"])==want_exotic
                        and (not slot or any(x["exotic"] and x["slot"]==slot for x in c["weapons"]["pieces"]))),None)
                if not c:return None
                w=c["weapons"]
                p=next((x for x in w["pieces"] if x["exotic"]),None)
                return {"weapon_trio":[{k:x[k] for k in ("name","slot","availability","identify","performance")} for x in w["pieces"]],
                        "fit_score":c["route"]["combined_score"],
                        "exotic":({"name":p["name"],"fit":p.get("exotic_fit",{}),
                                   "effects":p["exotic_effects"]} if p else None),
                        "practical":"Verify exact rolls, damage window and required triggers. Score is comparative fit, not DPS."}
            exotic_comparison={"exotic":lane(True),"legendary":lane(False),"exotic_by_slot":{s:lane(True,s) for s in WEAPON_SLOTS},
                "rule":"Neither rarity wins automatically. Show effect, activation, Catalyst state, ammo and range; do not substitute a speculative Catalyst into the baseline."}
        comparison=damage_review.shortlist(wc,ranked,ready,args.distance,args.boss_phase,args.heavy_ammo) if focus=="dps" else None
        report["groups"].append({"recommendations":recommendations,"pve_weapon_comparison":exotic_comparison,"weapon_rarity_peer":rarity_peer,"export_ready_fallback":ready,"damage_comparison":comparison,"required_super_unmet": bool(args.require_super and not ranked),"mode":"PvP" if focus in PVP else "PvE","subclass_routes":ranked,"route_armor":{r["armor_index"]:ac[r["armor_index"]] for r in ranked if r["armor_index"]>=args.top},"route_weapons":{r["weapon_index"]:wc[r["weapon_index"]] for r in ranked if r["weapon_index"]>=args.top},"subclass":sub,"focus":focus,"armor":ac[:args.top],"weapons":wc[:args.top],"missing_armor":am,"missing_weapons":wm,"artifact_status":artifact_status,"artifact_aware_order":[w["feel"] for w in sorted(wc[:args.top],key=lambda w:w.get("artifact_aware_score",w["score"]),reverse=True)] if focus not in PVP else []})
        if focus in PVP and performance:
            selected=performance["weapons"]["pieces"]
            runner=next((c["weapons"]["pieces"] for c in sorted(verified,key=lambda c:c["route"]["combined_score"],reverse=True)
                         if tuple(w["name"] for w in c["weapons"]["pieces"][:2])!=tuple(w["name"] for w in selected[:2])),None)
            report["groups"][-1]["pvp_fit"]={
                "distance":range_for(focus),"map_fit":pvp_fit.LABEL[range_for(focus)],
                "runner_up":[p["name"] for p in runner] if runner else [],
                "reason":pvp_fit.reason(focus,range_for(focus),selected,runner),
                "benchmark_use":"Modeled TTK is a bounded tie-break only. No performance measured in matches.",
            }
        layouts={}
        for a in ac:
            layouts.setdefault(a["set_pattern"],{
                "confirmed_pieces":all(p["availability"]=="exported" for p in a["pieces"]),
                "set_counts":a["recognized_sets"],"base_stats":a["base_totals"],"armor_fit":a["score"],
            })
        report["groups"][-1]["armor_layout_comparison"]={
            "evaluated_layouts":layouts,
            "chosen_layout":performance["armor"]["set_pattern"] if performance else None,
            "scope":"Armor fit estimates for layouts found in legal candidate search, not DPS or proof of playlist activation."}
    if balanced:
        from balanced_fit import best_all_rounder, best_for_goal
        comparison={} if auto_target and args.require_weapon else None
        winner=(best_all_rounder(cls,portfolio_groups,balanced_inputs,args,comparison=comparison)
                if args.focus=="all" else best_for_goal(portfolio_groups,comparison=comparison,required_weapon=args.require_weapon))
        if winner:
            if comparison:report["pinned_element_comparison"]=comparison
            i,c=winner
            group=report["groups"][i]
            report["all_rounder"]=(group,prepare(c,group["subclass"],group["focus"]))
    if auto_target:return report
    if args.weapon_variety=="balanced" and not args.require_weapon and not args.require_exotic and not required_armor:
        for i,c in weapon_portfolio.alternatives(portfolio_groups).items():
            g=report["groups"][i]
            g["recommendations"]["variety"]=prepare(c,g["subclass"],g["focus"])
            g["varied_main"]=c  # Legacy alias for the alternative, never the performance lead.
            best=g["recommendations"]["performance"]
            g["varied_options"]=[v["weapons"] for v in portfolio_groups[i]["candidates"]
                                 if weapon_portfolio.foreground(v["weapons"])!=weapon_portfolio.foreground(best["weapons"])
                                 and v["route"]["combined_score"]>=best["route"]["combined_score"]-weapon_portfolio.FIT_MARGIN][:8]
    # Give the report author coherent full routes, not a bag of guns to merge
    # into another route's armor, subclass, mods, or Artifact.
    for g, p in zip(report["groups"],portfolio_groups):
        if args.weapon_variety!="balanced" or not (best:=g["recommendations"].get("performance")):
            continue
        seen={weapon_portfolio.foreground(best["weapons"])}
        choices=[]
        for c in [g["recommendations"].get("variety"),*p["candidates"]]:
            if not c or c["route"]["combined_score"]<best["route"]["combined_score"]-weapon_portfolio.FIT_MARGIN:continue
            front=weapon_portfolio.foreground(c["weapons"])
            if front in seen or not gear_ready(c):continue
            choices.append(prepare(c,g["subclass"],g["focus"]))
            seen.add(front)
            if len(choices)==2:break
        if choices:g["setup_options"]=choices
        def fixed(c):
            r=c["route"]
            return (tuple(a["identify"] for a in c["armor"]["pieces"]),r["super"]["name"],r["grenade"],
                    tuple(x["name"] for x in r["aspects"]),tuple(x["name"] for x in r["fragments"]))
        core=fixed(best); guns=best["weapons"]["pieces"]; options=collections.defaultdict(list)
        distinct=set()
        for c in p["candidates"]:
            w=c["weapons"]["pieces"]
            changes=[i for i,(x,y) in enumerate(zip(guns,w)) if x["identify"]!=y["identify"]]
            if len(changes)!=1 or not gear_ready(c) or fixed(c)!=core:continue
            i=changes[0]; slot=w[i]["slot"]; key=(slot,w[i]["name"].casefold())
            if key in distinct or len(options[slot])>=2 or w[i]["name"]==guns[i]["name"]:continue
            if c["route"]["combined_score"]<best["route"]["combined_score"]-weapon_portfolio.FIT_MARGIN:continue
            options[slot].append(prepare(c,g["subclass"],g["focus"]));distinct.add(key)
        if options:g["weapon_option_routes"]=dict(options)
    if args.weapon_matrix:
        for g in report["groups"]:
            peer=g.get("weapon_rarity_peer")
            root=g["recommendations"].get("performance")
            if peer and root and root["route"]["combined_score"]-peer["route"]["combined_score"]<=weapon_portfolio.FIT_MARGIN:
                prepare(peer,g["subclass"],g["focus"])
            ready=g["recommendations"].get("ready")
            if root is None:continue
            base=root
            if base:
                found=weapon_matrix.routes(export_weapons,base,cls,g["subclass"],g["focus"],
                    range_for(g["focus"]),args.encounter,args.boss_phase,args.duel_hp,args.heavy_ammo,
                    preferred=args.prefer_type,perk_snapshots=perk_snapshots,artifacts=args.artifact,mod_energy=args.mod_energy,
                    min_power=args.min_power,required_weapon=args.require_weapon)
                if found:
                    replacement=tuple(i["identify"] for i in found[0]["weapons"]["pieces"])!=tuple(i["identify"] for i in base["weapons"]["pieces"])
                    g["weapon_matrix"]={"base":"performance","owned_replacement":replacement,"routes":found}
    # Materialize a distinct, inventory-complete community route instead of just
    # hoping that a global list happens to put the signature weapon in the top few.
    for seed in report["community_comparisons"]:
        wa, wm = weapon_candidates(weapons,"Solar","dps",args.min_power,args.distance,
                                    {t.casefold() for t in args.prefer_type},args.duel_hp,args.boss_phase,
                                    args.heavy_ammo,seed["must_use_weapon"],True,("fireteam",*args.encounter),perk_snapshots,prefer_masterwork=args.prefer_armor_shape)
        aa_rows, am = armor_candidates(armor,cls,"Solar","dps",args.beam,args.min_power,args.ammo,
                                       seed["consider_exotic"] or "",prefer_shape=args.prefer_armor_shape)
        context=(set(args.encounter)-{"solo"})|{"fireteam"}
        routes=subclass_advisor.rank(cls,"Solar","dps",aa_rows,wa,context,args.distance,None,args.unlocked_fragment,1,seed["must_use_super"],required_grenade=args.require_grenade)
        if routes:
            r=routes[0]
            a,w=aa_rows[r["armor_index"]],wa[r["weapon_index"]]
            r["armor_mods"]=armor_mods.plan("dps",a,w,r,args.distance,args.mod_energy)
            conditions=context|set(r["context"])
            if conditions & {"radiant","restoration","amplified","frost","woven","overshield","devour"}:
                conditions.add("elemental_buff")
            r["artifact_options"]=artifact_advisor.rank("Solar","dps",w["pieces"],a["recognized_sets"],
                                                        args.artifact,conditions,r["super"]["element"],strict_context=True)
            candidate={"route":r,"armor":a,"weapons":w}
            seed.update(candidate=candidate,recommendation_role="experimental")
            group=next((g for g in report["groups"] if g["mode"]=="PvE" and g["subclass"]=="Solar" and g["focus"]=="dps"),None)
            if group is not None:group["recommendations"].setdefault("experimental",candidate)
        else:
            seed["unmet"]=[*wm,*am] or ["No legal owned pairing in this snapshot."]
    # Also retain covered vault weapons that didn't win a slot in a top build.
    known={"PvE":[],"PvP":[]}
    for mode,calc in (("PvE",lambda w:weapon_performance.pve(w,args.boss_phase,args.heavy_ammo)),
                      ("PvP",lambda w:weapon_performance.pvp(w,args.duel_hp))):
        if args.mode!=mode.lower() and args.mode!="both":continue
        uniq=set()
        for w in sorted(weapons,key=lambda w:(w["name"],-(w["power"] or 0))):
            match=calc(w)
            if not match:continue
            label=(w["name"],w["archetype"],match.get("mag") if mode=="PvE" else None)
            if label in uniq:continue
            uniq.add(label)
            known[mode].append({k:w[k] for k in ("name","power","type","archetype","element")}|{"performance":match})
        known[mode].sort(key=lambda x:-x["performance"]["dps"] if mode=="PvE" else x["performance"]["optimal_s"])
    report["weapon_benchmarks"]=known
    if args.vault_review:
        keep=set(args.keep_item)
        usage=automatic_vault_usage(report,data)
        if args.vault_build_index:
            try:
                final=json.loads(args.vault_build_index.read_text(encoding="utf-8"))
                if not isinstance(final,dict) or any(not re.fullmatch(r"[0-9]{6,20}",k) or not isinstance(v,list) or not v or any(not isinstance(x,str) for x in v) for k,v in final.items()):
                    raise ValueError("Supply a JSON map from full instance ID (or legacy six-digit suffix) to nonempty build labels.")
                for k,v in final.items():usage.setdefault(k,[]).extend(v)
            except (OSError,ValueError,TypeError) as exc:aa.error(str(exc))
        usage={k:list(dict.fromkeys(v)) for k,v in usage.items()}
        def set_label(row):
            name=set_name(row)
            return (name+": "+", ".join(f'{p["pieces"]}pc {p["name"]}' for p in SET_RULES[name])) if name in SET_RULES else None
        report["vault_review"]=vault_compare.compare(data,usage,keep,sets=set_label)
        if inventory.provenance:
            report["vault_review"].update(count=0,items=[],compare_groups=[],scope=(
                "Bungie inventory review. Clear decisions are withheld because DIM protection metadata is unavailable."
            ))
    return report

def main(argv=None):
    print(json.dumps(rank(argv),indent=2,ensure_ascii=False))

if __name__=="__main__":main()
