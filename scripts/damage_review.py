"""Comparison data for a decision; never equates scoped benchmarks and full rotations."""
import json,pathlib
from exotic_pool import key
OBS=json.loads((pathlib.Path(__file__).resolve().parents[1]/"references"/"rotation-evidence.json").read_text())
def observed(cls,weapons):
    available={key(x["name"]): x.get("availability","exported") for x in weapons}
    rows=[]
    for r in OBS["rows"]:
        if r["class"]!=cls or any(key(n) not in available for n in r["exotics"]+r["legendaries"]):continue
        rows.append({**r, "availability":{n:available[key(n)] for n in r["exotics"]+r["legendaries"]}})
    return {**OBS,"rows":rows}

def shortlist(weapon_pool,ranked,fallback,distance,phase,ammo_cap):
    rows=[];seen=set()
    def add(w,role):
        p=w["pieces"][-1]
        k=key(p["name"]),p.get("archetype"),p.get("mag"),p.get("copy_suffix")
        if k in seen:return
        seen.add(k)
        limit=("Melee range; incompatible with a ranged boss." if p["type"]=="Sword" and distance=="ranged" else
               "Verify short-range contact and encounter geometry." if p["type"] in ("Sword","Shotgun") else
               "Check impact range, ammo and proc uptime for this encounter.")
        rows.append({"heavy":p["name"],"role":role,"availability":p.get("availability","exported"),
                     "type":p["type"],"range_note":limit,"benchmark":p.get("performance"),
                     "setup_check":"Verify damage perks, Catalyst, support buffs and ammo. No unmeasured DPS is treated as zero."})
    for r in ranked[:3]:add(weapon_pool[r["weapon_index"]],"Jointly ranked subclass route")
    for w in weapon_pool:
        if len(rows)>=7:break
        add(w,w.get("feel","Alternative"))
    if fallback:add(fallback["weapons"],"Export-ready fallback")
    return {"phase_s":phase,"range":distance,"heavy_ammo_cap":ammo_cap,"contenders":rows,
            "decision_rule":"Compare only equal-scope DPS windows; then weigh ammo, range, perks/activation, consistency, and team support. An unbenchmarked route is not ranked last, and no test establishes a universal winner."}
