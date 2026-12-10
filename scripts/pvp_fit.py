"""Scenario fit for Destiny Crucible. Ordinal roles, not measured range or TTK."""

DEFAULT = {"duels": "mixed", "control": "close", "mobility": "mixed"}
LABEL = {"close": "Tight map", "mixed": "Mixed lanes", "ranged": "Open lanes"}
LANES = {
    "Shotgun": (1,.14,.0), "Sidearm": (.95,.48,.04), "Submachine Gun": (.96,.57,.08),
    "Fusion Rifle": (.77,.76,.19), "Glaive": (.77,.5,.12), "Hand Cannon": (.61,.97,.42),
    "Auto Rifle": (.66,.92,.48), "Pulse Rifle": (.34,.92,.83), "Scout Rifle": (.13,.59,.99),
    "Combat Bow": (.17,.74,.91), "Sniper Rifle": (.09,.39,1), "Trace Rifle": (.57,.84,.58),
    "Grenade Launcher": (.53,.70,.29), "Linear Fusion Rifle": (.12,.52,.87),
}
LANE_WEIGHTS = {"close": (.72,.25,.03), "mixed": (.26,.60,.14), "ranged": (.08,.27,.65)}
PLAYSTYLE = {
    "duels":{"Hand Cannon":5,"Pulse Rifle":3,"Scout Rifle":2,"Combat Bow":2,"Sniper Rifle":2},
    "control":{"Grenade Launcher":4,"Auto Rifle":3,"Submachine Gun":2,"Shotgun":2,"Pulse Rifle":1},
    "mobility":{"Sidearm":7,"Submachine Gun":7,"Hand Cannon":3,"Shotgun":2},
}
HEAVY = {
    "duels":{"Rocket Launcher":3,"Grenade Launcher":2,"Machine Gun":1},
    "control":{"Grenade Launcher":5,"Rocket Launcher":3,"Machine Gun":1},
    "mobility":{"Rocket Launcher":3,"Sword":2,"Grenade Launcher":2,"Machine Gun":1},
}

def distance_for(focus, override=None):
    return override or DEFAULT.get(focus, "ranged")

def lanes(w):
    values=LANES.get(w["type"],(.35,.55,.3))
    if w["type"]=="Sidearm" and "rocket" in (w.get("archetype") or "").lower():
        return (.50,.70,.31)
    return values

def lane_fit(w,distance):
    return sum(x*y for x,y in zip(lanes(w),LANE_WEIGHTS[distance]))

def weapon_adjustment(w,focus,distance):
    """Weight useful rolls without directly comparing visible Range across types."""
    handling=(w.get("duel_stats",{}).get("Handling") or 0)/100
    if w["ammo"]=="heavy":
        return HEAVY[focus].get(w["type"],0)+handling*(1 if focus=="mobility" else .4)
    weight=24 if w["ammo"]=="primary" else 16
    # Cover and easy weapon swaps are distinct from holding a lane.
    return weight*lane_fit(w,distance)+PLAYSTYLE[focus].get(w["type"],0)+handling*(7 if focus=="mobility" else 2)

def pair_adjustment(pair,focus,distance):
    a,b=pair
    prim=[w for w in pair if w["ammo"]=="primary"]
    if not prim:return -38
    # Without a credible repeatable primary, the Special weapon isn't a
    # complete plan. Keep Primary ammo useful at the scenario's priority range.
    lead=max(prim,key=lambda w:lane_fit(w,distance))
    fit=lane_fit(lead,distance)
    secondary=b if lead is a else a
    weight=LANE_WEIGHTS[distance]
    coverage=sum(max(0,y-x)*m for x,y,m in zip(lanes(lead),lanes(secondary),weight))
    bonus=fit*11+coverage*9
    if len(prim)==2:
        # Distinguish ammo-light play from redundant primaries.
        bonus+=5 if focus=="mobility" else 1.5
        overlap=sum(min(l,r)*m for l,r,m in zip(lanes(a),lanes(b),weight))
        bonus-=overlap*(5 if focus=="mobility" else 12)
        bonus-=2 if a["type"]==b["type"] else 0
    else:
        bonus+=4 if focus=="control" and distance=="close" else 2 if focus=="duels" else -3
    return bonus

def reason(focus,distance,winner,backup):
    prim=[w for w in winner[:2] if w["ammo"]=="primary"]
    if not prim:return "Only consider this if Special is reliably available."
    lead=max(prim,key=lambda w:lane_fit(w,distance))
    other=next(w for w in winner[:2] if w is not lead)
    first={
        "duels":f"Start duels with {lead['name']} at its useful range.",
        "control":f"Hold the approach with {lead['name']}; keep {other['name']} for the second angle.",
        "mobility":f"Use {lead['name']} between pieces of cover, then disengage and re-peek.",
    }[focus]
    first+=(" Both front slots use Primary ammo." if len(prim)==2 else f" Keep {lead['name']} ready when Special is empty.")
    if backup:
        names=" / ".join(w["name"] for w in backup[:2])
        a=lane_fit(lead,distance);bp=[w for w in backup[:2] if w["ammo"]=="primary"]
        b=max((lane_fit(w,distance) for w in bp),default=0)
        if a>b+.09:
            first+=f" Versus {names}: the default has better repeatable primary coverage for this range."
        elif len(prim)>len(bp):
            first+=f" Versus {names}: both slots stay usable without Special."
        elif a<b-.09:
            first+=f" Versus {names}: the runner-up primary covers this range better; the default won on overall fit."
        else:
            first+=f" Compare with {names}; the fit scores are estimates, not match results."
    return first
