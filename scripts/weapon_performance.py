"""Scoped PvE damage and PvP duel benchmarks from matched, sourced frame data."""
import json, math, pathlib

DATA=json.loads((pathlib.Path(__file__).resolve().parents[1]/"references/performance-index.json").read_text())
PVP={tuple(r[:2]):r[2:] for r in DATA["pvp"]}
PVE={tuple(r[:2]):r[2:] for r in DATA["pve"]}

def pvp(w, health=230):
    if w.get("exotic") or w.get("ammo")!="primary":return None
    key=w.get("type"),w.get("archetype")
    if key not in PVP:return None
    rpm,body,crit=PVP[key]
    # Require explicit cadence agreement. Certain named exceptions override their frame.
    if w.get("rpm")!=rpm:return None
    n=math.ceil(health/crit)
    precision=math.ceil((health-n*body)/(crit-body)-1e-10)
    body_n=math.ceil(health/body)
    return {"metric":"modeled baseline TTK","optimal_s":round((n-1)*60/rpm,3),
            "body_s":round((body_n-1)*60/rpm,3),"crits_at_optimal":max(0,precision),
            "bodies_at_optimal":n-max(0,precision),"target_hp":health,
            "assumptions":"Full damage range, first shot landed at t=0, no buffs, overshields, regeneration or misses. Frame model, not the equipped roll.",
            "patch":DATA["pvp_patch"],"source":DATA["pvp_source"]}

def pve(w, phase=10, ammo_cap=None):
    if w.get("exotic") or w.get("ammo")!="heavy":return None
    key=w.get("type"),w.get("archetype")
    if key not in PVE or not w.get("rpm") or not w.get("mag"):return None
    rpm,mag=w["rpm"],w["mag"]
    if not 1<=mag<=40 or not 10<=rpm<=500:return None
    # A template magazine isn't evidence for overflow past the known stocked amount.
    hit,reload=PVE[key]; t=0.0; shots=0
    while t<phase and (ammo_cap is None or shots<ammo_cap):
        shots+=1
        # Shot-to-shot time across mags is max(fire interval, modeled reload).
        t+=max(60/rpm,reload) if shots%mag==0 else 60/rpm
    return {"metric":"modeled boss-window DPS","dps":round(hit*shots/phase,1),
            "total_damage":hit*shots,"phase_s":phase,"shots":shots,"mag":mag,"assumed_reload_s":reload,
            "ammo_cap":ammo_cap,"assumptions":"Same Aegis boss test scale. All hits, first shot at t=0, example reload, no swaps, buffs, damage perks, or reserves assumption beyond stated cap.",
            "patch":DATA["pve_patch"],"source":DATA["pve_source"]}
