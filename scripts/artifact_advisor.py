"""Offline Artifact 2.0 candidates: curated mechanics, verified catalog and tier caps."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'references'
INDEX=json.loads((ROOT/'artifact-index.json').read_text(encoding='utf-8'))
CONTEXT=json.loads((ROOT/'artifact-context.json').read_text(encoding='utf-8'))["artifacts"]
# summary, focus weights [survival,dps,orbs], and contexts that must be present.
# Unknown/restricted gameplay states are not counted as owned or guaranteed.
REVIEW={
 "Precision Equity":("Precision kills progress an Orb of Power with an added weapon benefit on pickup.",(9,4,21),("precision",)),
 "Rapid Remedy":("Rapid machine-gun kills can heal you.",(16,0,7),("Machine Gun",)),
 "Sustained Fire":("Sustained auto-rifle fire against enemies or healing allies can grant damage resistance.",(18,0,7),("Auto Rifle",)),
 "Radiant Orbs":("Orb pickup makes Solar and Prismatic builds Radiant.",(5,13,18),("solar_or_prism","orb")),
 "Energy Diffusion Substrate":("Adds a small amount of damage resistance against combatants.",(13,1,7),()),
 "Curative Orbs":("First shield break on a target can create an orb. Orb or elemental pickups and destroying Tangles can heal.",(20,1,25),("orb",)),
 "Weakened Clear":("Qualifying grenade-launcher damage weakens the enemy and reloads stowed weapons.",(5,20,6),("Grenade Launcher",)),
 "Kinetic Synthesis":("Kinetic damage and kills can generate a special brick for Kinetic ammo and ammo progress. Do not assume it triggers every armor pickup perk.",(9,7,9),("Kinetic",)),
 "Armorsmith":("Breaking a combatant shield grants short-lived resistance and melee damage.",(11,1,4),("shields",)),
 "Counter Energy":("Champion stuns help recharge your least-charged ability.",(9,1,8),("champions",)),
 "Elemental Siphon":("Rapid Kinetic or Super-matched weapon kills create a matching elemental pickup, not an Orb of Power.",(8,0,7),("kinetic_or_super",)),
 "Creeping Chill":("Stasis kills against slowed or frozen foes can spread control and grant allies Frost Armor.",(12,0,8),("stasis",)),
 "Targeting Autoloader":("Auto-rifle setups can earn a reload and temporary damage through combatant defeats.",(7,4,8),("Auto Rifle",)),
 "Shieldcrush":("Defensive elemental buffs can boost melee; Amplified or Radiant can boost grenade damage and recharge.",(8,4,7),("elemental_buff",)),
 "Frost Renewal":("Critical damage while Frost Armor is active can refresh it and freeze nearby enemies.",(16,0,6),("frost",)),
 "Wind Chill":("Rapid Stasis weapon hits can grant Frost Armor, with shard potential on chilled targets.",(15,2,7),("Stasis",)),
 "Hail The Storm":("Strengthens shatter gameplay and creates slowing fragments from shattered crystals.",(6,2,7),("stasis",)),
 "Fever and Chill":("Rapid Solar crits grant Radiant; rapid Stasis crits grant Frost Armor.",(14,7,6),("solar_or_stasis_weapon",)),
 "Horde Shuttle":("Weapon damage to unraveled targets can create Threadlings that Sever.",(9,3,6),("unravel",)),
 "Tangled Web":("Creating a Tangle from a Strand-debuffed target can Suspend nearby foes.",(12,0,8),("strand",)),
 "Threaded Blast":("Strand destruction of Tangles can make their explosions larger and stronger.",(4,1,6),("strand","Strand")),
 "Strand Soldier":("Woven Mail can activate Unraveling Rounds on Strand weapons in eligible subclasses.",(7,1,7),("woven","Strand")),
 "Unraveling Orbs":("Orb or Tangle pickup can give Strand guns Unraveling Rounds.",(5,0,13),("Strand","orb")),
 "Shatter Orbs":("Matching a combatant shield with damage can make an orb the first time you break that shield.",(6,2,17),("shields",)),
 "Volatile Flow":("Orb pickup can give Void weapons Volatile Rounds.",(8,2,9),("Void","orb")),
 "Protective Breach":("Picking up a Void Breach can give or refresh an Overshield.",(13,0,6),("breach",)),
 "Void Hegemony":("Kills on Weakened targets can grant a Void Overshield on Void or Prismatic.",(12,0,8),("void_or_prism","weaken")),
 "Heart of the Flame":("A Solar Super can make nearby allies Radiant and gains damage based on nearby allies.",(3,19,2),("solar_super","fireteam")),
 "Argent Ordnance":("Firing a rocket spends Armor Charge for a damage and reload boost; check buff overlap.",(0,23,0),("Rocket Launcher","orb")),
 "Particle Reconstruction":("Sustained fusion/linear-fusion damage helps reload from reserves and increases damage against that target.",(1,22,0),("fusion",)),
 "Heavy Ordnance Regeneration":("Sustained rocket or machine-gun damage helps resistance and ability recovery.",(11,9,4),("rocket_or_mg",)),
 "Gold from Lead":("Special ammo pickups can sometimes grant Heavy ammo.",(7,12,3),("special",)),
 "Dielectric":("Arc-debuffed kills build Bolt Charge; rapid qualifying kills can make orbs and heal.",(13,2,20),("arc",)),
 "Blinding Jolts":("Defeating Jolted combatants can Blind nearby targets.",(10,0,7),("arc",)),
 "Fierce Proxemics":("Finisher defeats return grenade and melee energy.",(5,0,6),("finishers",)),
 "Bricks from Beyond":("Void-weapon kills on powerful enemies can help the fireteam generate Heavy ammo.",(7,10,4),("Void","powerful")),
 "Trace Evidence":("Hits or kills on enemies under Arc debuffs can yield Ionic Traces; collecting a trace grants Armor Charge.",(7,2,9),("arc",)),
 "Solo Operative":("In a one-player fireteam, precision kills build a weapon damage benefit while you stay alive.",(3,10,7),("solo","precision")),
}
SLOT_COUNT=7
MAX_UPPER=5
MAX_TOP=2
UTILITY={
 "survival":{"healing":7,"protection":7,"ability energy":4,"crowd control":3,"ammo":2},
 "dps":{"weapon damage":7,"ammo":6,"weapon handling":5,"bosses":4},
 "orbs":{"orb generation":10,"ability energy":4,"healing":3,"ammo":2,"protection":2},
}
SUPPORT={
 "Expanding Abyss":("Void damage hits harder against weakened targets.",("Void","weaken")),
 "Press The Advantage":("Shield breaks improve weapon stability, handling and reload speed.",("shields",)),
 "Solar Fulmination":("Boosts Ignition damage and radius; Scorch alone is not enough.",("ignition",)),
 "Prismatic Transfer":("Casting your Super boosts weapon damage for teammates on a different Super element.",("fireteam",)),
 "Power from Pain":("Rapid kills on weakened enemies grant Devour.",("weaken","adds")),
 "Elemental Orbs: Arc":("Arc weapon kills can create a throwable Arc pickup, not an Orb of Power.",("Arc","adds")),
 "Kinetic Rupture":("Kinetic weapon damage against a powerful target can spawn a rupture.",("Kinetic","powerful")),
 "Void Infestation":("Kills on weakened targets release a seeker that weakens others.",("weaken","adds")),
 "Torch":("Radiant boosts weapon damage against enemies under a Strand or Stasis debuff.",("radiant","dark_debuff")),
 "Kindling Trigger":("While Radiant, Solar weapons Scorch unscorched enemies.",("radiant","Solar")),
 "Perpetual Destruction":("Rapid non-Exotic rocket kills refund ammo and improve reload speed.",("legendary_rocket","adds")),
 "Volatile Marksman":("Rapid Void precision hits or kills grant Volatile Rounds; detonations return class ability energy.",("Void","precision")),
 "Maligned Harvest":("Repeated Volatile applications can prime a Void weapon weakening burst; Weaken supplies an overshield.",("volatile","Void")),
 "Vile Weave":("Tangle hits Sever; picking up Tangles helps their cooldown.",("tangle",)),
 "Total Carnage":("Finishing a powerful enemy restores health and grants brief damage resistance.",("finishers","powerful")),
 "Served Cold":("Stasis Shards return class energy; Void Breaches return melee energy.",("shard_or_breach",)),
}
def situational(p,board,focus,context,weapons,elements,review):
    """Use tooltip signals only to order tie-break/fill picks, never to score DPS or activation."""
    info=CONTEXT[board][p["name"]]
    signals=set(info["signals"])
    precise=SUPPORT.get(p["name"])
    required=set(review[2]) if review else set(precise[1]) if precise else set()
    missing=required-context
    score=sum(v for k,v in UTILITY[focus].items() if k in signals)
    if info["weapons"]:score+=8 if weapons.intersection(info["weapons"]) else -17
    if info["elements"]:score+=4 if elements.intersection(info["elements"]) else -7
    for sig,flag in (("finishers","finishers"),("shield break","shields"),("orb pickup","orb"),("precision","precision"),("Armor Charge","orb")):
        if sig in signals:score+=1 if flag in context else -4
    if "final blows" in signals and "no_adds" in context:score-=8
    if "bosses" in signals and focus!="dps":score-=3
    if missing:score-=15+4*len(missing)
    elif precise and required:score+=10
    if review:
        effect=review[0]
        if missing:effect+=" Only useful if its trigger becomes available."
        else:effect+=" Secondary pick for this build."
    elif precise:
        effect=precise[0]+(" Situational; trigger not established for this encounter." if missing else " Secondary pick; verify the trigger in play.")
    else:
        benefits=[k for k in UTILITY[focus] if k in signals][:2]
        if not benefits:benefits=[k for k in ("healing","protection","ability energy","ammo","weapon handling","crowd control") if k in signals][:2]
        effect=("Situational "+ " and ".join(benefits)+". " if benefits else "")+"Check the in-game trigger; no benefit assumed in this build's baseline."
        if info["weapons"] and not weapons.intersection(info["weapons"]):
            effect="Weapon swap option ("+", ".join(info["weapons"])+"). "+effect
    return score,effect

def full_preset(candidates):
    """Select seven distinct picks under the nested tier quotas.
    Candidates are (baseline points, situational rank, row) in descending preference.
    """
    picks=[]; seen=set();upper=top=total=0; filler_score=0
    for score,flex,p in sorted(candidates,key=lambda x:(-x[0],-x[1],x[2]["tier"],x[2]["name"])):
        t=p["tier"]
        if len(picks)==SLOT_COUNT:break
        if (t>=2 and upper==MAX_UPPER) or (t==3 and top==MAX_TOP) or p["name"] in seen:continue
        seen.add(p["name"]);picks.append(p)
        upper+=t>=2;top+=t==3;total+=score
        if not score:filler_score+=flex
    if len(picks)!=SLOT_COUNT:raise ValueError("Cannot fill seven distinct legal Artifact slots from this board.")
    return sorted(picks,key=lambda x:(x["tier"],x["name"])),total,filler_score

def rank(subclass,focus,pieces,sets=(),owned=(),context=(),super_element=None,strict_context=False):
    """Return options conditional on availability, never a claim of unlocked perks."""
    mode_context=set(context)
    if "no_adds" not in mode_context and (focus!="dps" or "add_heavy" in mode_context):
        mode_context.add("adds")
    if focus=="dps" and "add_heavy" not in mode_context:
        mode_context.add("no_adds")
    if any(w.get("type")=="Rocket Launcher" and w.get("exotic") is False for w in pieces):
        mode_context.add("legendary_rocket")
    if mode_context & {"stasis_shard","shard","breach"}:mode_context.add("shard_or_breach")
    if subclass!="Prismatic":mode_context.add(subclass.lower())
    mode_context.update(("void_or_prism","solar_or_prism") if subclass=="Prismatic" else (("solar_or_prism",) if subclass=="Solar" else ("void_or_prism",) if subclass=="Void" else ()))
    if not strict_context:
        if subclass=="Stasis":mode_context.add("frost")
        if subclass=="Strand":mode_context.add("woven")
        if subclass=="Void":mode_context.add("weaken")
        if subclass in ("Solar","Arc","Void","Stasis","Strand"):mode_context.add("elemental_buff")
        mode_context.add("orb")  # Builds can use a matching Siphon; confirm a specific source in the write-up.
    if (super_element or subclass)=="Solar":mode_context.add("solar_super")
    weapons={w.get("type") for w in pieces}
    elements={w.get("element") for w in pieces}
    mode_context.update(x for x in weapons|elements if x)
    if weapons & {"Scout Rifle","Pulse Rifle","Sniper Rifle","Hand Cannon","Auto Rifle","Submachine Gun","Sidearm","Combat Bow","Linear Fusion Rifle","Trace Rifle","Machine Gun"}: mode_context.add("precision")
    if weapons & {"Fusion Rifle","Linear Fusion Rifle"}:mode_context.add("fusion")
    if weapons & {"Rocket Launcher","Machine Gun"}:mode_context.add("rocket_or_mg")
    if any(w.get("ammo")=="special" for w in pieces):mode_context.add("special")
    if "Kinetic" in elements or (super_element or subclass) in elements:mode_context.add("kinetic_or_super")
    if elements & {"Solar","Stasis"}:mode_context.add("solar_or_stasis_weapon")
    weight_index={"survival":0,"dps":1,"orbs":2}[focus]
    rankings=[]
    for a in INDEX["artifacts"]:
        if owned and a["name"] not in owned:continue
        candidates=[]
        for p in a["perks"]:
            r=REVIEW.get(p["name"])
            core=0
            if r and set(r[2]).issubset(mode_context):
                core=r[1][weight_index]
                if p["name"]=="Kinetic Synthesis" and "Twofold Crown" in sets:core+=2
                if p["name"]=="Radiant Orbs" and "Crystocrene" in sets:core+=3
                if p["name"]=="Weakened Clear" and "team_weaken" in mode_context:core=max(1,core-12)
                if core<4:core=0
            flex=0
            if core:effect=r[0]
            else:flex,effect=situational(p,a["name"],focus,mode_context,weapons,
                                         elements|{super_element or subclass},r)
            row={"name":p["name"],"tier":p["tier"],"effect":effect,"requires":list(r[2]) if r else list(SUPPORT.get(p["name"],("",()))[1]),
                 "fit":"core" if core else "situational"}
            candidates.append((core,flex,row))
        picks,total_score,flex_score=full_preset(candidates)
        rankings.append({"name":a["name"],"score":total_score,"picks":picks,"situational_rank":flex_score,
            "availability":"artifact name confirmed by user; perk unlocks not confirmed" if owned else "unverified; use only if available in game",
            "legal_caps":{"total":SLOT_COUNT,"tier_2_or_3":MAX_UPPER,"tier_3":MAX_TOP},"source":INDEX["source"]})
    return sorted(rankings,key=lambda a:(-a["score"],-a["situational_rank"]))[:3]
