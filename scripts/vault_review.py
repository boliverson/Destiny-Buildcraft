"""Read-only duplicate/armor-dominance audit. Never operates on a Bungie account."""
import collections
STATS=("Weapons","Health","Class","Grenade","Super","Melee")
WEAPON_STATS=("Recoil","AA","Impact","Range","Zoom","Blast Radius","Velocity","Persistence","Stability","ROF","Reload","Mag",
              "Handling","Charge Time","Draw Time","Accuracy","Charge Rate","Guard Resistance","Guard Endurance","Swing Speed",
              "Shield Duration","Airborne Effectiveness","Ammo Generation","Heat Generated","Cooling Efficiency")
KEEP_FIELDS=("Tag","Loadouts","Notes")
def n(value):
    try:return int(value)
    except (ValueError,TypeError):return None
def ref(r):
    v=(r.get("Id") or "").strip().strip('"')
    return v if v.isdigit() and len(v)>=7 else ""

def perks(row):
    return tuple((k,v) for k,v in row.items() if k and k.startswith('Perks ') and v)
def polar(r,k,val="false"):
    return (r.get(k) or "").strip().lower()==val

def protected(r,kind):
    if not ref(r) or not r.get("Hash") or r.get("Rarity")!="Legendary" or r.get("Owner")!="Vault":return True
    if not all(polar(r,k) for k in ("Equipped","Locked","Holofoil")):return True
    if any((r.get(k) or "").strip() for k in KEEP_FIELDS):return True
    if kind=="weapon" and (not polar(r,"Crafted") or n(r.get("Crafted Level")) not in (None,0) or (r.get("Kill Tracker") or "").strip() not in ("","0")):
        return True
    if any(v.lower().startswith(("enhanced ","spirit of ","deepsight")) for k,v in perks(r)):return True
    return False

def identity(r,kind):
    if not r.get("Hash") or not ref(r) or not perks(r):return None
    shared=("Hash","Rarity","Type","Tier","Archetype","Holofoil")
    specific=("Equippable","Tuning Stat","Tertiary Stat","Seasonal Mod") if kind=="armor" else ("Element","Ammo","Masterwork Type")+WEAPON_STATS
    return tuple(r.get(k) for k in shared+specific)+(perks(r),)

def armor_compare(r):
    return tuple(n(r.get(k)) for k in ("Power","Energy Capacity","Masterwork Tier")+tuple(k+" (Base)" for k in STATS))

def label(r,kind,display_id=True):
    bits=["Power "+str(r["Power"])]
    if r.get("Tier"):bits.append("Tier "+r["Tier"])
    if kind=="armor":
        bits+= [r["Equippable"], str(r["Archetype"])] + [f"{k} {r.get(k+' (Base)')}" for k in STATS]
    else:
        bits+= [str(r["Archetype"])] + [v.rstrip("*").strip() for _,v in perks(r) if v.endswith("*")][1:6]
    if display_id:bits.append("DIM ID ending "+ref(r)[-6:])
    return " · ".join(bits)

def review(data, keep_names=(), limit=30):
    keep={v.casefold() for v in keep_names}
    groups=collections.defaultdict(list)
    for kind in ("weapon","armor"):
        for r in data.get(kind,[]):
            key=identity(r,kind)
            if key is not None:groups[kind,key].append(r)
    out=[]; seen=set(); retained=set()
    for (kind,_), pool in groups.items():
        if len(pool)<2:continue
        # Retain protected copies as comparisons, then prefer higher investment and power.
        def score(r):
            if kind=="armor":quality=armor_compare(r)
            else:quality=tuple(n(r.get(k)) for k in ("Power","Masterwork Tier"))
            return (protected(r,kind) or r["Name"].casefold() in keep, sum(i or 0 for i in quality))
        ordered=sorted(pool,key=score,reverse=True)
        for i,r in enumerate(ordered):
            name=r["Name"]
            # No guesses when investment info is missing.
            if name.casefold() in keep or protected(r,kind) or ref(r) in seen|retained:continue
            if kind=="armor":
                if not r.get("Archetype") or not r.get("Equippable"):continue
                x=armor_compare(r)
            else:x=tuple(n(r.get(k)) for k in ("Power","Masterwork Tier"))
            if None in x:continue
            for k in ordered[:i]:
                if ref(k) in seen or ref(k)==ref(r):continue
                y=armor_compare(k) if kind=="armor" else tuple(n(k.get(q)) for q in ("Power","Masterwork Tier"))
                if None in y or any(a<b for a,b in zip(y,x)):continue
                seen.add(ref(r));retained.add(ref(k))
                why=("Same weapon edition, slots/perks and exported weapon stats; keeper has at least as much power and masterwork."
                     if kind=="weapon" else
                     "Same item, class, archetype, and socket cues; keeper matches or beats all six base stats, power, energy and masterwork.")
                out.append({"name":name,"kind":kind,"candidate":label(r,kind),"keep":label(k,kind),
                            "reason":why,"candidate_ref":ref(r),"keep_ref":ref(k)})
                break
    # A suffix is a cue, not an exact management command. Withhold when it is ambiguous.
    counts=collections.Counter(ref(r)[-6:] for kind in ("weapon","armor") for r in data.get(kind,[]) if ref(r))
    cleaned=[]
    for r in out:
        if counts[r["candidate_ref"][-6:]]!=1 or counts[r["keep_ref"][-6:]]!=1:continue
        cleaned.append({k:v for k,v in r.items() if not k.endswith("_ref")})
    # Separate a broader sorting queue from removal recommendations. Same-name rolls may have different roles.
    weapon_names=collections.defaultdict(list)
    for r in data.get("weapon",[]):
        if r.get("Owner")=="Vault" and r.get("Rarity")=="Legendary" and r.get("Name"):
            weapon_names[r["Name"]].append(r)
    compare=[]
    for name,rows in sorted(weapon_names.items(),key=lambda a:(-len(a[1]),a[0])):
        if len(rows)<6 or name.casefold() in keep:continue
        unmarked=sum(not protected(r,"weapon") for r in rows)
        if unmarked<3:continue
        compare.append({"name":name,"copies":len(rows),"unmarked":unmarked})
        if len(compare)==8:break
    return {"count":len(cleaned),"items":cleaned[:limit],"limit":limit,"compare_groups":compare,
            "scope":"Vault only. Recommendations are review candidates, not deletion instructions. Verify exact copy and current lock, loadouts and favorites first."}
