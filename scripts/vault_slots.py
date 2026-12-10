"""Read the four selected columns without inferring selections from alternate plugs."""
from functools import lru_cache
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/"references"
PUBLIC_INDEX=ROOT/"vault-weapon-sockets.json"

def norm(name):
    return name.strip().rstrip("*").strip().casefold().removeprefix("enhanced ")

@lru_cache(maxsize=1)
def index():
    if not PUBLIC_INDEX.exists():return {}
    data=json.loads(PUBLIC_INDEX.read_text())
    cols=[frozenset(col) for col in data["columns"]]
    return {h:[cols[i] for i in ix] for h,ix in data["items"].items()}

def resolve(copy,table=None):
    if not copy:return (None,)*4
    table=index() if table is None else table
    cols=table.get(str(copy.get("hash")))
    if not cols:return (None,)*4
    chosen={}
    # Only starred export values were put in all_selected. Never use all_options.
    for perk in copy.get("all_selected",[]):
        chosen.setdefault(norm(perk),set()).add(perk)
    row=[]
    for col in cols:
        match={n for k in chosen.keys()&col for n in chosen[k]}
        row.append(next(iter(match)) if len(match)==1 else None)
    repeats={norm(t) for t in row if t and sum(v is not None and norm(v)==norm(t) for v in row)>1}
    return tuple(None if t and norm(t) in repeats else t for t in row)

def label_names(copy):
    kind=(copy or {}).get("type","")
    if kind=="Sword":return ("Blade","Guard","Trait 1","Trait 2")
    if kind=="Combat Bow":return ("Bowstring","Arrow","Trait 1","Trait 2")
    if kind=="Glaive":return ("Haft","Mag","Trait 1","Trait 2")
    return ("Barrel","Mag","Trait 1","Trait 2")

def visible_key(copy):
    slots=resolve(copy)
    if not copy or copy.get("power") is None or not all(slots):return None
    return copy["power"],tuple(norm(p) for p in slots)

def lookalike_count(target,others):
    key=visible_key(target)
    return sum(visible_key(copy)==key for copy in others) if key else 0

def ambiguous(target,others):
    """A clear suggestion needs all four visible selections and one matching export copy."""
    slots=resolve(target)
    if not target or target.get("power") is None or not all(slots):return True
    goal=tuple(norm(p) for p in slots)
    seen=0
    for copy in others:
        power=copy.get("power")
        if power is not None and power!=target["power"]:continue
        other=resolve(copy)
        if tuple(norm(p) if p else None for p in other)==goal:
            if power is None:return True
            seen+=1
        elif not all(other) and all(p is None or norm(p)==expected for p,expected in zip(other,goal)):
            # Missing cells are not differences. If the slots that did
            # resolve still fit, the incomplete row could be a second copy.
            return True
    return seen!=1
