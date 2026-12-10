#!/usr/bin/env python3
"""Build a public (not player-specific) map of names permitted in each weapon socket."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
from vault_slots import norm

PERK_CATEGORY=4241085061
WEAPON=3

def build(inventory,plugs):
    @lru_cache(maxsize=None)
    def plugset(key):
        return frozenset(p["plugItemHash"] for p in plugs.get(str(key),{}).get("reusablePlugItems",[]))
    @lru_cache(maxsize=None)
    def perk_name(h):
        return norm(inventory.get(str(h),{}).get("displayProperties",{}).get("name",""))
    columns=[]; indexes={}; items={}
    for h,d in inventory.items():
        if d.get("itemType")!=WEAPON:continue
        socket=d.get("sockets",{})
        perks={i for group in socket.get("socketCategories",[]) if group.get("socketCategoryHash")==PERK_CATEGORY
               for i in group.get("socketIndexes",[])}
        entries=socket.get("socketEntries",[])
        if len(entries)<5 or not {1,2,3,4}<=perks:continue
        row=[]
        for s in entries[1:5]:
            hashes={s.get("singleInitialItemHash")}
            hashes.update(plugset(s.get("randomizedPlugSetHash")))
            hashes.update(plugset(s.get("reusablePlugSetHash")))
            hashes.update(p["plugItemHash"] for p in s.get("reusablePlugItems",[]))
            named=tuple(sorted(p for p in {perk_name(h) for h in hashes} if p and not p.startswith(("empty ","random "))))
            if not named:break
            if named not in indexes:
                indexes[named]=len(columns)
                columns.append(named)
            row.append(indexes[named])
        if len(row)==4:items[h]=row
    return {"columns":columns,"items":items}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("inventory","plugs","out"):
        p.add_argument("--"+flag,type=Path,required=True)
    p.add_argument("--version",required=True)
    a=p.parse_args()
    compiled=build(json.loads(a.inventory.read_text()),json.loads(a.plugs.read_text()))
    compiled["manifest_version"]=a.version
    a.out.write_text(json.dumps(compiled,ensure_ascii=False,separators=(",",":")))
    print(f'{len(compiled["items"])} public weapon editions, {len(compiled["columns"])} distinct perk pools.')
if __name__=="__main__":
    main()
