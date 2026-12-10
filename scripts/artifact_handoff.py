"""Encode only a uniquely verified Artifact 2.0 plan for DIM's item sockets."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"references"
INDEX=json.loads((ROOT/"dim-artifact-sockets.json").read_text())["artifacts"]
BY_HASH={a["hash"]:a for a in INDEX.values()}

def valid(item):
    if not isinstance(item,dict) or set(item)!={"hash","socketOverrides"} or type(item["hash"]) is not int:return False
    board=BY_HASH.get(item["hash"]); plugs=item["socketOverrides"]
    if not board or not isinstance(plugs,dict) or not 1<=len(plugs)<=7:return False
    by_hash={p["hash"]:p for p in board["perks"].values()}
    visited=set()
    for slot,h in plugs.items():
        if type(h) is not int or h in visited or h not in by_hash or slot not in by_hash[h]["slots"]:return False
        visited.add(h)
    return True

def stage(plan):
    if not isinstance(plan,dict) or plan.get("status") not in ("conditional","recommended"):return None
    board=INDEX.get(plan.get("name"))
    picks=plan.get("picks",[])
    if not board or not isinstance(picks,list) or len(picks)!=7:return None
    demands=[]
    for row in picks:
        if not isinstance(row,dict) or not isinstance(row.get("name"),str):return None
        p=board["perks"].get(row["name"])
        if not p or type(row.get("tier")) is not int or row["tier"]!=p["tier"]:return None
        demands.append(p)
    if len({p["hash"] for p in demands})!=len(demands):return None
    def assign(i,used):
        if i==len(demands):return used
        p=demands[i]
        for slot in sorted(p["slots"],key=int):
            if slot not in used:
                out=assign(i+1,{**used,slot:p["hash"]})
                if out is not None:return out
        return None
    slots=assign(0,{}) if not (sum(p["tier"]>=2 for p in demands)>5 or sum(p["tier"]==3 for p in demands)>2) else None
    return {"hash":board["hash"],"socketOverrides":slots} if slots is not None and set(slots)=={str(i) for i in range(7)} else None
