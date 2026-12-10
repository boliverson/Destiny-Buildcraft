"""Standard-cost armor socket plans. No artifact discounts or unlocks are assumed."""
import json, pathlib
INDEX = json.loads((pathlib.Path(__file__).resolve().parents[1] / "references" / "armor-mod-index.json").read_text())
MODS = INDEX["mods"]
SLOTS = ("Helmet", "Arms", "Chest", "Legs", "Class item")
DIM_SLOTS = dict(zip(SLOTS, ("Helmet", "Gauntlets", "Chest Armor", "Leg Armor", "Class Item")))
PVP = {"duels", "control", "mobility"}
ELEMENTS = ("Kinetic","Arc","Solar","Void","Strand","Stasis")

def budget(row):
    return sum(MODS[n]["cost"] for n in row["mods"]+([row["stat_mod"]] if row.get("stat_mod") else []))

def validate(plan):
    if not isinstance(plan,dict) or plan.keys()!=set(SLOTS):
        raise ValueError("Armor mod plan must include Helmet, Arms, Chest, Legs and Class item.")
    for slot,row in plan.items():
        if not isinstance(row,dict): raise ValueError("Expected a mod plan row.")
        cap, picks, stat = row.get("capacity"), row.get("mods"), row.get("stat_mod")
        if cap is not None and (type(cap) is not int or not 1<=cap<=20):
            raise ValueError(f"Invalid {slot} mod energy capacity.")
        if not isinstance(picks,list) or len(picks)>3:
            raise ValueError(f"Use up to three standard slot-specific mods on {slot}.")
        if any(not isinstance(n,str) or MODS.get(n,{}).get("slot")!=slot for n in picks):
            raise ValueError(f"Unknown mod or wrong armor slot for {slot}.")
        if stat is not None and (not isinstance(stat,str) or MODS.get(stat,{}).get("slot")!="General"):
            raise ValueError(f"Invalid general stat mod on {slot}.")
        if budget(row) > (cap if cap is not None else 10):
            raise ValueError(f"{slot} mods exceed the energy budget.")
        if not isinstance(row.get("note",""),str) or len(row.get("note",""))>500:
            raise ValueError(f"Invalid {slot} mod note.")
        current=row.get("current_capacity")
        if current is not None and (type(current) is not int or not 1<=current<=20):
            raise ValueError(f"Invalid {slot} current energy.")
        fallback=row.get("current_fit")
        if fallback is not None and (current is None or any(n not in picks for n in fallback["mods"]) or fallback.get("stat_mod") not in (None,stat) or budget(fallback)>current):
            raise ValueError(f"Immediate plan for {slot} exceeds current budget or uses an unexpected mod.")
        if picks.count("Reaper")>1:
            raise ValueError("Choose at most one Reaper; copies are not assumed to add a benefit.")

def plan(focus, armor, weapons, route, distance, energy_policy="target"):
    b = {x["slot"]:x for x in armor["pieces"]}
    w = weapons["pieces"]
    main = next((x for x in w[:2] if x["ammo"]=="primary"),w[0])
    mid = next((x for x in w[:2] if x["ammo"]=="special"),None)
    element=main["element"] if main["element"] in ELEMENTS else None
    heavy=w[-1]["element"] if w[-1]["element"] in ELEMENTS else None
    special=mid["element"] if mid and mid["element"] in ELEMENTS else None
    tags=set(route["context"])
    pvp = focus in PVP
    boss = focus=="dps"
    orb = "orb" in tags
    name=route["grenade"]
    A={x["name"] for x in route["aspects"]}
    out={}
    def add(s,n):
        if n and n in MODS and MODS[n]["cost"]+budget(out[s])<=(out[s]["capacity"] or 0):
            out[s]["mods"].append(n)
    for s in SLOTS:
        cap=b[DIM_SLOTS[s]].get("energy")
        current=cap if type(cap) is int and 1<=cap<=20 else None
        out[s]={"capacity":(max(11,current or 0) if energy_policy=="target" else current),
                "current_capacity":current,"energy_policy":energy_policy,"mods":[],"stat_mod":None}
    if pvp:
        if element:
            add("Helmet",f"{element} Targeting")
            add("Arms",f"{element} Dexterity")
            add("Arms",f"{element} Loader")
            add("Chest",f"Unflinching {element} Aim")
        # A Holster is not universal (e.g. on single-shot weapons); do not add one blindly.
        add("Class item","Bomber")
        out["Legs"]["note"]="No orb-dependent mod assumed. Prioritize the general stat socket; add a Holster only for a compatible weapon."
    else:
        if boss:
            add("Helmet","Heavy Ammo Finder")
            add("Helmet",f"{element} Siphon" if "adds" in tags and element else None)
        elif element and "adds" in tags:
            add("Helmet",f"{element} Siphon")
        if not boss and mid: add("Helmet","Special Ammo Finder")
        if "grenade_kill" in tags and name not in ("Healing Grenade","Duskfield Grenade") and focus=="orbs":
            add("Arms","Firepower")
        if "melee_kill" in tags and focus=="orbs" and A & {"Lethal Current","Knockout","Consecration"}:
            add("Arms","Heavy Handed")
        if name!="Healing Grenade":
            add("Arms","Bolstering Detonation")
        add("Arms",f"{element} Loader" if element else None)
        add("Chest","Concussive Dampener")
        if boss: add("Chest",f"{heavy} Ammo Generation" if heavy else None)
        elif special: add("Chest",f"{special} Ammo Generation")
        out["Chest"]["note"]="Concussive Dampener is for combatant splash damage. Swap it for the named resistance that matches actual incoming damage if splash is not the threat."
        if boss and heavy and orb:
            add("Legs",f"{heavy} Weapon Surge")
            add("Class item","Time Dilation")
            out["Legs"]["note"]="The Surge needs Armor Charge. Plan how to collect an orb before or during the phase; avoid charge spenders if that charge is needed for damage."
        elif not boss and (orb or "adds" in tags and element):
            add("Legs","Better Already")
            if focus=="survival": add("Legs","Recuperation")
            out["Legs"]["note"]="Better Already starts regeneration on orb pickup; incoming damage can interrupt it. Recuperation supplies immediate healing instead (or alongside it, if room)."
        elif boss:
            out["Legs"]["note"]="No orb source assumed for this phase. Use a matching Surge only if you can pre-charge or make an orb."
        if boss and heavy: add("Legs",f"{heavy} Scavenger")
        if not boss and "adds" in tags:
            add("Class item","Reaper")
            add("Class item","Powerful Attraction")
            out["Class item"]["note"]="Use your class ability, then get a weapon kill for Reaper. Powerful Attraction pulls existing nearby orbs; it doesn't create one."
        add("Class item","Bomber")
    stat_order = (("Weapons","Class","Health","Weapons","Class") if pvp else
                  ("Super","Grenade","Health","Weapons","Super") if boss else
                  ("Health","Grenade","Health","Health","Class"))
    for s,stat in zip(SLOTS,stat_order):
        left=(out[s]["capacity"] or 0)-budget(out[s])
        if left>=3:out[s]["stat_mod"]=f"{stat} Mod"
        elif left>=1:out[s]["stat_mod"]=f"Minor {stat} Mod"
    # Record an actually usable subset when target and current capacity differ.
    for s in SLOTS:
        row=out[s]
        current=row["current_capacity"]
        if energy_policy=="current" and current is None:
            row["note"]=" ".join([row.get("note",""),"Current energy is unknown. Verify capacity in game before choosing mods."]).strip()
        if energy_policy!="target" or current==row["capacity"]:continue
        notes=[]
        if current is None:notes.append("Current energy not exported. Verify this piece can reach the target before spending materials.")
        elif current<row["capacity"]:
            if b[DIM_SLOTS[s]].get("tier") in (1,2,3):
                notes.append(f"{current} energy now. For 11 use an eligible Tier 4/5 copy; masterworking this fixed-cap roll does not add a socket budget.")
            else:
                notes.append(f"{current} energy now. Check the cap in game; use an 11-energy copy if this roll is capped lower.")
            if budget(row)>current:
                fallback={"mods":[],"stat_mod":None}
                for n in row["mods"]:
                    if budget(fallback)+MODS[n]["cost"]<=current:fallback["mods"].append(n)
                stat=row.get("stat_mod")
                if stat and budget(fallback)+MODS[stat]["cost"]<=current:fallback["stat_mod"]=stat
                row["current_fit"]=fallback
                notes.append("Fits now: "+", ".join(fallback["mods"]+([fallback["stat_mod"]] if fallback["stat_mod"] else []) or ["leave slots empty"])+".")
        row["note"]=" ".join([row.get("note",""),*notes]).strip()[:500]
    validate(out)
    return out
