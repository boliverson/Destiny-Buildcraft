"""Role-aware Exotic comparison. Points are qualitative fit, not damage."""
import collections,json,pathlib
from exotic_pool import key
ROOT=pathlib.Path(__file__).resolve().parents[1]/"references"
INDEX=json.loads((ROOT/"exotic-weapon-effects.json").read_text())
ROWS=INDEX["weapons"]
NAMES=collections.defaultdict(list)
for row in ROWS.values():NAMES[key(row["name"])].append(row)
# Capability, PvE role points (survival/orbs/dps), prerequisites, Catalyst
# effect and separate Catalyst points. Current mechanics come from the bundled
# Manifest; points express role fit only. Stat-only plugs never inflate DPS.
RULES={
 "sunshot":("Solar explosive final blows and Scorch spread", (18,16,0),"adds","Loose Change",(2,2,0)),
 "graviton lance":("Void final blows chain explosions and seeking projectiles",(18,15,0),"adds","",(0,0,0)),
 "trinity ghoul":("Precision final blows prime lightning for nearby targets",(16,15,0),"adds","Forked Lightning",(6,5,0)),
 "thunderlord":("Sustained fire builds lightning and Bolt Charge; Heavy ammo and firing time matter",(9,7,15),"sustain","Return Stroke",(2,2,5)),
 "dragon's breath":("Sticky rockets apply Scorch while you swap weapons or let fuel recover",(8,4,17),"persistent","Pyromancer",(3,2,4)),
 "one thousand voices":("Delayed beam explosions Scorch; Ignitions and ammo depend on the setup",(6,4,15),"persistent","Fall from Grace",(3,2,0)),
 "witherhoard":("Blight maintains damage while you use another weapon",(11,6,18),"persistent","Silent Alarm",(3,2,6)),
 "outbreak perfected":("Rapid hits build nanites; usable primary sustain when Heavy runs out",(10,8,12),"sustain","Disease Vector",(3,3,4)),
 "still hunt":("Precharge with precision hits or orbs for a burst window",(4,4,22),"precision","Lucky Shot",(2,2,0)),
 "gjallarhorn":("Buffs allied Legendary rockets when teammates are nearby",(4,2,13),"rockets","More Wolves",(1,1,3)),
 "tractor cannon":("Close-range debuff support; not an independent ranged damage rotation",(5,2,13),"close_support","",(0,0,0)),
 "divinity":("Sustained beam supplies a crit cage and team weaken when not redundant",(3,2,10),"support","Jolting Feedback",(1,1,2)),
 "lumina":("Remnants enable ally healing and a shared weapon buff",(17,5,14),"ally_adds","",(0,0,0)),
 "parasite":("High burst when kill stacks are prepared; not repeatable by default in an add-free phase",(6,2,20),"prepped","",(0,0,0)),
 "leviathan's breath":("Aim for a full-draw impact with time to land shots",(6,4,14),"precision","",(0,0,0)),
 "the queenbreaker":("Ranged linear precision; scope, accuracy, and ammo decide fit",(3,2,16),"precision","",(0,0,0)),
 "whisper of the worm":("Needs reliable consecutive crits and setup time for its sustained lane",(0,0,14),"precision_sustained","",(0,0,0)),
 "izanagi's burden":("Prepared Honed Edge can complement a ranged swap rotation",(3,1,16),"precision","",(0,0,0)),
 "sleeper simulant":("Ranged precision damage with a charge-time and ammo tradeoff",(3,2,14),"precision","",(0,0,0)),
 "grand overture":("Prepared missile burst; do not assume a precharged volley",(4,3,17),"prepped","",(0,0,0)),
 "le monarque":("Perfect-draw poison offers repeatable Overload coverage, not a burst DPS claim",(12,7,0),"champion","",(0,0,0)),
}
FOCUS={"survival":0,"orbs":1,"dps":2}

def definition(name,h=None):
    if h is not None and str(h) in ROWS:return ROWS[str(h)]
    rows=NAMES.get(key(name),[])
    return max(rows,key=lambda x:(len(x["catalysts"]),len(x["traits"]))) if rows else {}

def annotate(w,hash_id=None):
    if not w["exotic"]:return w
    d=definition(w["name"],hash_id)
    available=d.get("catalysts",{})
    expected={key(n):n for n in available}
    chosen={key(x["name"]):x["name"] for x in w.get("perks",[]) if x.get("selected")}
    hits=[n for k,n in expected.items() if k in chosen]
    is_assumed=w.get("availability")=="assumed"
    empty=any(n.startswith("empty catalyst") for n in chosen)
    named=[n for k,n in chosen.items() if "catalyst" in k and not k.startswith("empty catalyst")]
    # A crafted Catalyst can appear as its perk name. Only map this alias if
    # it belongs to exactly one known Catalyst for this weapon edition.
    alias=False
    if not hits and not named:
        hits=[n for n,v in available.items() if any(key(perk) in chosen for perk in v["effects"])]
        alias=bool(hits)
    if is_assumed:status,name,confirmed="not verified (assumed access)",None,{ }
    elif len(hits)==1 and (not empty or alias):
        name=hits[0];status="equipped in DIM export";confirmed=available[name]
    elif empty and not hits and not named:status,name,confirmed="empty socket in DIM export",None,{}
    elif hits or named:status,name,confirmed="selected cue; activation not verified",(hits or named)[0],{}
    else:status,name,confirmed="not verified in DIM export",None,{}
    w["exotic_effects"]={"source":INDEX["source"],"traits":d.get("traits",{}),
                         "catalyst":{"status":status,"name":name,"active":confirmed,
                                     "conditional":{n:v for n,v in available.items() if n!=name or not confirmed}}}
    return w

def fit(w,focus,sub,distance,phase,encounter):
    if not w.get("exotic") or focus not in FOCUS:return {"base_points":0,"catalyst_points":0,"role":None,"limitation":""}
    rule=RULES.get(key(w["name"]))
    if not rule:return {"base_points":0,"catalyst_points":0,"role":None,"limitation":"Review the official effects; no curated fit rating."}
    role,points,gate,cat_effect,cat_points=rule
    flags=set(encounter)
    adds="no_adds" not in flags and (focus!="dps" or "add_heavy" in flags)
    team="solo" not in flags and "fireteam" in flags
    checks={"adds":(adds,"Needs enemies to defeat nearby; not an isolated boss bonus."),
           "ally_adds":(team and adds,"Needs teammates and Remnants acquired from kills."),
           "sustain":(phase>=8 or focus!="dps","Short exposure can cut the sustained payoff."),
           "persistent":(True,"Needs a target that stays hittable long enough for the effect."),
           "precision":("no_crits" not in flags,"Requires accessible precision hits or prior preparation as listed."),
           "precision_sustained":(phase>=10 and "no_crits" not in flags,"Needs sustained crit access."),
           "support":(team and "team_weaken" not in flags,"Compare allied damage and avoid redundant team weaken."),
           "close_support":(team and "team_weaken" not in flags and distance!="ranged","Needs a safe close position and a team that is not already covered."),
           "rockets":(team and "team_rockets" in flags,"Team damage value needs allies using Legendary rockets."),
           "prepped":("prepped" in flags,"Pre-charge or kill stacks are not assumed."),
           "champion":("champions" in flags or focus in ("survival","orbs"),"Check that this encounter can use the poison/stun utility.")}
    active,note=checks[gate]
    base=points[FOCUS[focus]] if active else 0
    cat=w.get("exotic_effects",{}).get("catalyst",{})
    equipped=cat.get("active",{})
    effects=equipped.get("effects",{})
    c=cat_points[FOCUS[focus]] if active and cat_effect and cat_effect in effects else 0
    if key(w["name"])=="graviton lance":
        if "Turnabout" in effects and "shields" in flags and focus=="survival":c+=4
        # Primary-ammo fallback value, not a replacement for Heavy DPS.
        if "Vorpal Weapon" in effects and focus=="dps":c+=2
    if equipped.get("stat_changes") and focus!="dps" and base and not c:c=1  # comfort only, never damage
    return {"base_points":base,"catalyst_points":c,"role":role,"limitation":note}
