"""Derive fallback-ranking signals from the official Artifact perk tooltips."""
import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"references"
WEAPONS={"Auto Rifle":r"auto rifles?","Scout Rifle":r"scout rifles?","Pulse Rifle":r"pulse rifles?",
 "Sniper Rifle":r"sniper rifles?","Hand Cannon":r"hand cannons?","Sidearm":r"sidearms?","Combat Bow":r"bows?",
 "Shotgun":r"shotguns?","Glaive":r"glaives?","Submachine Gun":r"submachine guns?","Trace Rifle":r"trace rifles?",
 "Machine Gun":r"machine guns?","Rocket Launcher":r"rocket launchers?","Fusion Rifle":r"(?<!linear )fusion rifles?",
 "Linear Fusion Rifle":r"linear fusion rifles?","Grenade Launcher":r"grenade launchers?","Sword":r"swords?"}
SIGNALS={"healing":r"heal|cure|regeneration|health","protection":r"damage resistance|overshield|woven mail|frost armor",
 "orb generation":r"spawn[s]? an orb|creat(e|es|ing) an orb|generate[s]? an orb|orb of power progress",
 "ammo":r"ammo|from reserves","weapon damage":r"weapon damage|increased damage|bonus damage|deal[s]? more damage",
 "weapon handling":r"reload|handling|stability","ability energy":r"ability energy|ability regeneration|grenade energy|melee energy|class ability energy",
 "crowd control":r"sever|suppress|suspend|blind|slow|freeze|scorch|jolt|weaken","precision":r"precision hits?|precision final blows?|precision damage","finishers":r"finishers?",
 "shield break":r"shield breaks?|breaking .{0,30}shield","orb pickup":r"(pick|collect).{0,60}orb|orb of power pickup",
 "final blows":r"defeat|final blow|kill","bosses":r"boss","Armor Charge":r"armor charge"}
def index(inv,sandbox,boards):
 out={}
 for board,info in boards["artifacts"].items():
  picked={}
  for n,p in info["perks"].items():
   row=inv[str(p["hash"])]
   text=" ".join(sandbox[str(k["perkHash"])]["displayProperties"]["description"] for k in row["perks"]).casefold()
   if not text.strip():raise ValueError(f"Missing tooltip: {board} / {n}")
   hits=lambda table:[k for k,f in table.items() if re.search(f,text)]
   picked[n]={"signals":hits(SIGNALS),"weapons":hits(WEAPONS),
    "elements":[k for k in ("Arc","Solar","Void","Stasis","Strand","Kinetic") if re.search(r"\b"+k.casefold()+r"\b",text)]}
  out[board]=picked
 return {"manifest":boards["manifest"],"artifacts":out}
if __name__=="__main__":
 a=argparse.ArgumentParser(description=__doc__);a.add_argument("inventory",type=Path);a.add_argument("sandbox_perks",type=Path)
 args=a.parse_args();load=lambda p:json.loads(p.read_text(encoding="utf-8"))
 d=index(load(args.inventory),load(args.sandbox_perks),load(ROOT/"dim-artifact-sockets.json"))
 (ROOT/"artifact-context.json").write_text(json.dumps(d,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
