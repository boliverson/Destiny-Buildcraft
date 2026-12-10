"""Offline DIM loadout staging for personal reports; no account calls or writes."""
import collections,json,pathlib,re
from urllib.parse import urlencode
import armor_mods, artifact_handoff, weapon_perks
from gear_copy import reader_label
from subclass_advisor import CATALOG
ROOT=pathlib.Path(__file__).resolve().parents[1]/"references"
SOCKETS=json.loads((ROOT/"dim-subclass-sockets.json").read_text())["classes"]
CLASS={"Titan":0,"Hunter":1,"Warlock":2}
DEST="https://app.destinyitemmanager.com/loadouts"
ARMOR=("Helmet","Gauntlets","Chest Armor","Leg Armor","Class Item")
WEAPONS=("KineticSlot","Energy","Power")
SLOT_LABELS=dict(zip((*ARMOR,*WEAPONS),(
    "Helmet","Gauntlets","Chest armor","Leg armor","Class item",
    "Kinetic weapon","Energy weapon","Heavy weapon",
)))
SLOT_ALIASES={
    "Helmet":("Helmet",), "Gauntlets":("Arms","Gauntlets"),
    "Chest Armor":("Chest","Chest armor"), "Leg Armor":("Legs","Leg armor"),
    "Class Item":("Class item",), "KineticSlot":("Kinetic","Kinetic slot","Kinetic weapon"),
    "Energy":("Energy","Energy slot","Energy weapon"),
    "Power":("Heavy","Power","Heavy slot","Power slot","Heavy weapon","Power weapon"),
}
WEAPON_PERK_ACTION="Match the recommended weapon perks to this card in DIM."
ID=re.compile(r"[1-9][0-9]{0,19}\Z")
PARTS=("supers","class_abilities","melees","grenades","aspects","fragments")
def numeric(v):
    try:return int(v)
    except (ValueError,TypeError):return None
def instance(row):
    s=(row.get("Id") or "").strip().strip("'").strip('"').strip()
    return s if ID.fullmatch(s) and int(s)<=2**64-1 else None
def armor_slot(row):
    t=row.get("Type")
    return "Class Item" if t in ("Hunter Cloak","Warlock Bond","Titan Mark") else t

def get_subclass(build,cls):
    fit=build.get("subclass_fit",{})
    element=build["subclass"]
    tree=CATALOG["classes"].get(cls,{}).get(element,{})
    socket=SOCKETS.get(cls,{}).get(element)
    if not tree or not socket:return None
    setup=build.get("setup","")
    demands={"supers":[fit.get("super")],"grenades":[fit.get("grenade")],
             "aspects":fit.get("aspects",[]),"fragments":[x.get("name") for x in fit.get("fragments",[])]}
    # Accept explicit structured fields first, then exact semicolon-delimited
    # class ability/melee names from the human build recipe. Never infer names.
    tokens={x.strip() for x in setup.split(";")}
    for kind,key in (("class_abilities","class_ability"),("melees","melee")):
        declared=fit.get(key)
        matched=[x["name"] for x in tree[kind] if x["name"] in tokens]
        demands[kind]=[declared] if declared else matched if len(matched)==1 else []
    if not all(demands[k] for k in ("supers","grenades","class_abilities","melees")) or len(demands["aspects"])!=2:
        return None
    used={}
    for kind in PARTS:
        pool={x["name"]:x["hash"] for x in tree.get(kind,[])}
        for name in demands[kind]:
            h=pool.get(name)
            if h is None:return None
            slot=next((i for i,a in socket["sockets"].items() if i not in used and h in a),None)
            if slot is None:return None
            used[slot]=h
    return {"hash":socket["hash"],"socketOverrides":used}

def make_index(data):
    by=collections.defaultdict(list)
    ids=collections.Counter()
    for k in ("armor","weapon"):
        for row in data.get(k,[]):
            if instance(row):ids[instance(row)]+=1
            slot=armor_slot(row) if k=="armor" else row.get("Category")
            if slot not in (ARMOR if k=="armor" else WEAPONS):continue
            by[k,reader_label(row,k,slot)].append((row,slot))
    return by,ids
def intended_gear(build,by):
    """Use an explicit slot header or slot-tagged copy, never the list position."""
    found={}
    for kind,slots in (("armor",ARMOR),("weapon",WEAPONS)):
        aliases={a.casefold():slot for slot in slots for a in SLOT_ALIASES[slot]}
        names=collections.defaultdict(set)
        labels=build.get(kind+"_copies",[])
        flagged={}
        for label in labels:
            parts=label.split(" · ")
            name=parts[0].strip()
            folded=label.casefold()
            if "assumed access" in folded:
                flagged[name.casefold()]="spirit_pair" if "specific spirit pair" in folded else "collections"
            if len(parts)>=3 and parts[2].strip().casefold() in aliases:
                names[aliases[parts[2].strip().casefold()]].add(name)
            for row,slot in by.get((kind,label),[]):
                if slot in slots and row.get("Name"):
                    names[slot].add(row["Name"])
        # Each header bounds a slot; semicolons inside the element/perk
        # annotation do not delimit a slot. Preserve qualifiers like (Adept).
        header=re.compile(r"(?:^|;\s*|\n\s*)("+
                          "|".join(re.escape(a) for a in sorted(aliases,key=len,reverse=True))+
                          r")\s*:\s*",re.I)
        card=build.get("armor" if kind=="armor" else "weapons","")
        hits=list(header.finditer(card))
        for i,hit in enumerate(hits):
            val=card[hit.end():(hits[i+1].start() if i+1<len(hits) else len(card))].strip()
            val=re.split(r"\s+\((?:kinetic|stasis|strand|solar|void|arc|prismatic)(?:;|\))",val,1,flags=re.I)[0]
            val=re.sub(r"\s*\[assumed access\]\.?(?:\s*)$","",val,flags=re.I).strip()
            slot=aliases[hit[1].casefold()]
            # Accept a bare named recommendation; uncertainty or prose is not
            # evidence for an item name.
            if not val or len(val)>100 or ";" in val or ":" in val or "\n" in val or val.casefold().startswith(("no ","n/a")) or re.search(
                r"\b(?:choose|any|optional|unknown|not listed|no exact copy)\b",val,re.I
            ):continue
            known={n.casefold():n for n in names[slot]}
            if val.casefold() not in known and val.endswith(".") and not re.search(r"(?:\b[A-Z]\.){2,}$",val):
                val=val[:-1].strip()
            names[slot].add(known.get(val.casefold(),val))
        for slot,options in names.items():
            unique={n.casefold():n for n in options if n}
            if len(unique)==1:
                key,name=next(iter(unique.items()))
                found[slot]=(name[:100],flagged.get(key,"unmatched"))
    return found

def readiness(staged,subclass,armor_mods,artifact,intended=None):
    """Describe the preview that was actually built, not the desired loadout."""
    intended=intended or {}
    gear=[]; actions=[]
    for slot,label in SLOT_LABELS.items():
        if slot in staged:
            gear.append({"slot":label,"name":staged[slot],"status":"staged"})
            continue
        name,reason=intended.get(slot,("","unlisted"))
        gear.append({"slot":label,"name":name,"status":"missing","reason":reason})
        if reason=="collections":
            action=f"Add {name} ({label}). Check Collections eligibility; ownership is unverified."
        elif reason=="spirit_pair":
            action=f"Add {name} ({label}). Check the exact Spirit pair."
        elif name:
            action=f"Add {name} ({label}). Exact copy not verified."
        else:
            action=f"Add the {label}."
        actions.append(action)
    actions.append(WEAPON_PERK_ACTION)
    if subclass=="manual":actions.append("Set the subclass choices manually.")
    if armor_mods=="manual":actions.append("Add the recommended armor mods manually.")
    elif armor_mods=="partial":actions.append("Review the armor mods; some were not sent.")
    if artifact=="manual":actions.append("Set the recommended Artifact perks manually.")
    return {"gear":gear,"actions":actions,"subclass":subclass,"armor_mods":armor_mods,
            "artifact":artifact,"weapon_perks":"manual"}

def failure(message,b=None,by=None):
    b=b or {}
    artifact=b.get("artifact") if b.get("mode")=="PvE" else None
    plan=b.get("armor_mods",{})
    check=readiness({}, "manual",
                    "manual" if any(x.get("mods") or x.get("stat_mod") for x in plan.values()) else "not_requested",
                    "manual" if artifact and artifact.get("status") in ("conditional","recommended") else "not_requested",
                    intended_gear(b,by or {}))
    return {"payload":None,"notices":[message],"readiness":check}
def gear_count(payload):
    return sum("id" in item for item in payload["equipped"]) if payload else 0

def has_artifact(payload):
    return bool(payload and any("id" not in x and artifact_handoff.valid(x)
                                for x in payload["equipped"]))

def tracker_ready(payload):
    # Tracked rounds must identify all eight loans and the equipped subclass.
    return gear_count(payload)==8 and len(payload["equipped"])>=9 and any(
        "id" not in x and not artifact_handoff.valid(x) for x in payload["equipped"])

def prep(b,by,ids,live_sockets=None,push_only=False):
    cls=b.get("subclass_fit",{}).get("class")
    if cls not in CLASS:return failure("Class was not independently identified; choose the gear manually.",b,by)
    picked=[]; armor={}; missing=[]; staged_by_slot={}; weapon_plans=[]
    declared=intended_gear({"weapons":b.get("weapons",""),"armor":b.get("armor","")},{}) if b.get("choice_label") else None
    for kind,ordered in (("armor",ARMOR),("weapon",WEAPONS)):
        slots=collections.defaultdict(list)
        labels=b.get(kind+"_copies",[])
        for label in labels:
            name=label.split(" · ",1)[0].strip()
            if "assumed access" in label.casefold():
                if "specific spirit pair" in label.casefold():
                    missing.append(f"{name}: not in the DIM export. Verify that you own the required Spirit pair; add your exact roll manually.")
                else:
                    missing.append(f"{name}: not in the DIM export. Check Collections. If unlocked and reclaimable, pull it in game, refresh DIM, and add it to the missing slot. Otherwise use a listed owned alternative or obtain it first.")
                continue
            match=by.get((kind,label),[])
            if len(match)!=1:
                missing.append(label+": copy not uniquely matched in this export. Pick the exact roll in DIM.")
                continue
            r,slot=match[0]
            if slot not in ordered or (kind=="armor" and r.get("Equippable")!=cls):
                missing.append(f"{name}: incompatible slot or class; verify the intended item.")
                continue
            if declared is not None and declared.get(slot,("",))[0].casefold()!=str(r.get("Name","")).casefold():
                raise ValueError(f'{b["name"]}: the named {SLOT_LABELS[slot]} and exact copy disagree. Review the choice before rendering.')
            key=instance(r); h=numeric(r.get("Hash"))
            if not key or ids[key]!=1 or not h or not 0<h<=2**32-1:
                missing.append(f"{name}: its exact DIM reference could not be verified. Pick the intended copy in DIM.")
                continue
            slots[slot].append((r,{"id":key,"hash":h}))
        candidates=[]
        for slot in ordered:
            copies=slots[slot]
            if len(copies)>1:
                names=", ".join(r.get("Name") or slot for r,_ in copies)
                missing.append(f"{slot}: more than one copy was listed ({names}). Choose the intended one in DIM.")
            elif copies:
                r,item=copies[0]
                candidates.append((slot,r,item))
        exotic_conflict=sum(r.get("Rarity")=="Exotic" for _,r,_ in candidates)>1
        for slot,r,item in candidates:
            if exotic_conflict and r.get("Rarity")=="Exotic":
                missing.append(f'{r.get("Name") or slot}: multiple Exotics were listed for {kind}; choose one manually.')
                continue
            if kind=="armor":armor[slot]=r
            else:
                live=None
                if live_sockets is not None:
                    matched=live_sockets.get(item["id"])
                    live=matched[1] if matched and matched[0]==str(item["hash"]) else {}
                rec=weapon_perks.for_build(b,r,live,push_only)
                if rec:
                    if rec["overrides"]:item["socketOverrides"]=rec["overrides"]
                    weapon_plans.append({"name":str(r.get("Name"))[:160],"slot":SLOT_LABELS[slot],"rows":rec["rows"]})
            picked.append(item)
            staged_by_slot[slot]=str(r.get("Name") or "")[:160]
        if len(labels)<len(ordered):
            unfilled=[SLOT_LABELS[slot] for slot in ordered if slot not in staged_by_slot]
            if unfilled:
                missing.append(", ".join(unfilled)+": no exact copy was staged. Choose the listed gear manually.")
    staged=len(picked)
    info=[f"Staged {staged}/8 exact gear copies. Review the preview in live DIM before equipping."]
    if staged<8:
        info.append("Partial preview: unlisted gear slots are left out. Add the missing copies in DIM before saving or applying the full build.")
    sub=get_subclass(b,cls)
    if sub:
        picked.append(sub); info.append("Subclass setup included. Verify unlocks and any unfilled Fragment or jump slot.")
    else:missing.append("Subclass: set the abilities, Aspects and Fragments listed on the card manually; the socket mapping was not fully verified.")
    mods=[]; omitted=[]
    mod_plan=b.get("armor_mods",{})
    mods_requested=any(x.get("mods") or x.get("stat_mod") for x in mod_plan.values())
    if mods_requested and len(armor)<len(ARMOR):
        missing.append("Armor mods: add the missing armor first, then set the mods listed on the card. DIM can redistribute mods across armor, so no mod plan is sent for incomplete armor.")
    elif len(armor)==len(ARMOR):
        for slot,dimslot in armor_mods.DIM_SLOTS.items():
            row=mod_plan.get(slot)
            if not row or not (row.get("mods") or row.get("stat_mod")):continue
            cap=numeric(armor[dimslot].get("Energy Capacity"))
            selected=row if cap is not None and armor_mods.budget(row)<=cap else row.get("current_fit")
            if not selected or cap is None or armor_mods.budget(selected)>cap:
                omitted.append(slot);continue
            if selected is not row:omitted.append(slot)
            for name in selected["mods"]+([selected["stat_mod"]] if selected.get("stat_mod") else []):
                h=armor_mods.MODS[name].get("hash")
                if type(h)==int and 0<h<=2**32-1:mods.append(h)
                elif slot not in omitted:omitted.append(slot)
    if mods:info.append("Armor mod targets included where they fit exported energy. DIM may redistribute them; verify placement and unlocks.")
    if omitted:missing.append("Armor mods: compare DIM to the card on "+", ".join(omitted)+"; some target mods were not included at current energy.")
    plan=b.get("artifact") if b.get("mode")=="PvE" else None
    artifact_requested=bool(plan and plan.get("status") in ("conditional","recommended"))
    artifact=None
    if artifact_requested:
        artifact=artifact_handoff.stage(plan) if sub else None
        if artifact:
            picked.append(artifact)
            info.append(f'Artifact and all seven perks staged: {plan["name"]}. Confirm you own it, the perks are available, and the selections match after Equip. Unlisted perks are not explicitly reset.')
        else:
            missing.append("Artifact not staged: the complete perk/socket plan or subclass was not verified. Set the Artifact and listed perks from the card in game.")
    info.append("Nothing moves or equips until you confirm in DIM. Check DIM for failed perk changes.")
    payload={"id":"buildcraft-preview","name":b["name"][:80],"classType":CLASS[cls],
             "equipped":picked,"unequipped":[],"clearSpace":False} if picked else None
    if mods:payload["parameters"]={"mods":mods}
    mod_state=("partial" if omitted else "included") if mods else ("manual" if mods_requested else "not_requested")
    check=readiness(staged_by_slot,"included" if sub else "manual",mod_state,
                    "included" if artifact else "manual" if artifact_requested else "not_requested",
                    intended_gear(b,by))
    if weapon_plans:
        sent=sum(row["status"] in ("included","staged") for w in weapon_plans for row in w["rows"])
        needed=sum(row["status"]=="manual" for w in weapon_plans for row in w["rows"])
        incomplete=len(weapon_plans)<len(WEAPONS) or any(row["status"]=="keep" for w in weapon_plans for row in w["rows"])
        check["weapon_perks"]="included" if sent==12 else "partial" if sent else "manual"
        check["actions"].remove(WEAPON_PERK_ACTION)
        if needed:check["actions"].append("Set the weapon perk changes marked Manual on the card.")
        elif incomplete:check["actions"].append("Check weapon perks not included in the DIM preview against the card.")
    return {"payload":payload,"notices":info,"readiness":check,
            **({"weapon_plans":weapon_plans} if weapon_plans else {}),**({"missing":missing} if missing else {})}

def enrich(report,data,live_sockets=None,push_only=False):
    by,ids=make_index(data)
    report["dim_private"]=True
    for b in report["builds"]:
        v=prep(b,by,ids,live_sockets,push_only)
        if push_only:
            plans=v.get("weapon_plans",[])
            if any(r["status"]=="manual" for w in plans for r in w["rows"]):
                raise ValueError("A quick-equip preview cannot require a weapon-perk change outside DIM.")
            check=v["readiness"]
            check["actions"]=[a for a in check["actions"] if a not in (
                WEAPON_PERK_ACTION,"Check weapon perks not included in the DIM preview against the card.")]
            check["weapon_perks"]="staged" if any(r["status"]=="staged" for w in plans for r in w["rows"]) else "current"
            v["notices"]=[s.replace(" Check DIM for failed perk changes.","") for s in v["notices"]]
        b["dim_import"]=v
    return report

def url(payload):
    return DEST+"?"+urlencode({"loadout":json.dumps(payload,separators=(",",":"),ensure_ascii=True)})

def validate_import(value):
    if not isinstance(value,dict) or not {"payload","notices"}<=set(value) or set(value)-{"payload","notices","missing","readiness","weapon_plans"}:
        raise ValueError("Invalid DIM preview.")
    notes=value["notices"]
    if not isinstance(notes,list) or not notes or len(notes)>8 or any(not isinstance(s,str) or len(s)>400 for s in notes):
        raise ValueError("Invalid DIM preview notes.")
    missing=value.get("missing",[])
    if not isinstance(missing,list) or len(missing)>16 or any(not isinstance(s,str) or not s.strip() or len(s)>1400 for s in missing):
        raise ValueError("Invalid DIM setup checklist.")
    if "readiness" in value:
        check=value["readiness"]
        if (not isinstance(check,dict) or set(check)!={"gear","actions","subclass","armor_mods","artifact","weapon_perks"}
            or check["subclass"] not in ("included","manual")
            or check["armor_mods"] not in ("included","partial","manual","not_requested")
            or check["artifact"] not in ("included","manual","not_requested")
            or check["weapon_perks"] not in ("manual","partial","included","staged","current")):
            raise ValueError("Invalid DIM readiness summary.")
        gear=check["gear"]
        if (not isinstance(gear,list) or len(gear)!=len(SLOT_LABELS)
            or any(not isinstance(r,dict) or not {"slot","name","status"}<=set(r)
                   or set(r)-{"slot","name","status","reason"} or r["slot"]!=label
                   or not isinstance(r["name"],str) or len(r["name"])>160
                   or r["status"] not in ("staged","missing")
                   or ("reason" in r and (r["status"]!="missing" or
                                         r["reason"] not in ("unlisted","unmatched","collections","spirit_pair")))
                   for label,r in zip(SLOT_LABELS.values(),gear))):
            raise ValueError("Invalid DIM gear readiness.")
        actions=check["actions"]
        if (not isinstance(actions,list) or not 0<=len(actions)<=12
            or any(not isinstance(s,str) or not s.strip() or len(s)>180 for s in actions)):
            raise ValueError("Invalid DIM outstanding actions.")
    plans=value.get("weapon_plans",[])
    if (not isinstance(plans,list) or len(plans)>3 or any(not isinstance(w,dict)
        or set(w)!={"name","slot","rows"} or not isinstance(w["name"],str) or not 1<=len(w["name"])<=160
        or w["slot"] not in [SLOT_LABELS[k] for k in WEAPONS]
        or not isinstance(w["rows"],list) or len(w["rows"])!=4 or any(
            not isinstance(r,dict) or set(r)!={"socket","current","recommended","status"} or
            r["status"] not in ("keep","manual","staged","included") or
            any(not isinstance(r[k],str) or not 1<=len(r[k])<=120 for k in ("socket","current","recommended"))
            for r in w["rows"]) for w in plans) or len({w["slot"] for w in plans})!=len(plans)):
        raise ValueError("Invalid weapon perk plans.")
    p=value["payload"]
    if p is None:return
    if not isinstance(p,dict) or set(p)-{"id","name","classType","equipped","unequipped","clearSpace","parameters"}:
        raise ValueError("Invalid DIM preview structure.")
    if p.get("id")!="buildcraft-preview" or not isinstance(p.get("name"),str) or len(p["name"])>80 or type(p.get("classType"))!=int or p["classType"] not in CLASS.values() or p.get("unequipped")!=[] or p.get("clearSpace") is not False:
        raise ValueError("Invalid DIM name, class or transfer options.")
    u32=lambda n:type(n) is int and 0<n<=2**32-1
    equipped=p.get("equipped")
    if not isinstance(equipped,list) or not 1<=len(equipped)<=10 or any(not isinstance(x,dict) for x in equipped):raise ValueError("Invalid DIM equipment list.")
    count=gear_count(p)
    if count>8 or len(equipped)-count>2:raise ValueError("Invalid gear or socket item count.")
    ids=set()
    for item in equipped[:count]:
        i=item.get("id") if isinstance(item,dict) else None
        if not isinstance(i,str) or not ID.fullmatch(i) or int(i)>2**64-1 or i in ids or not {"id","hash"}<=set(item) or set(item)-{"id","hash","socketOverrides"} or not u32(item["hash"]):raise ValueError("Invalid DIM copy reference.")
        ids.add(i)
        if "socketOverrides" in item and not weapon_perks.valid_overrides(item["hash"],item["socketOverrides"]):
            raise ValueError("Unverified weapon perk override.")
    if len(equipped)>count:
        x=equipped[count]
        if not isinstance(x,dict) or set(x)!={"hash","socketOverrides"} or not u32(x["hash"]):raise ValueError("Invalid DIM subclass.")
        cls=next(k for k,n in CLASS.items() if n==p["classType"])
        table=next((a for a in SOCKETS[cls].values() if a["hash"]==x["hash"]),None)
        if not table or not isinstance(x["socketOverrides"],dict) or any(not u32(h) or h not in table["sockets"].get(i,[]) for i,h in x["socketOverrides"].items()):raise ValueError("Unverified subclass socket.")
    if len(equipped)==count+2 and not artifact_handoff.valid(equipped[count+1]):raise ValueError("Unverified Artifact sockets.")
    if "parameters" in p:
        q=p["parameters"]
        if count<5 or not isinstance(q,dict) or set(q)!={"mods"} or not isinstance(q["mods"],list) or len(q["mods"])>20 or not all(u32(x) and x in {v["hash"] for v in armor_mods.MODS.values() if "hash" in v} for x in q["mods"]):raise ValueError("Invalid DIM mod list.")
