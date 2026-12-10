#!/usr/bin/env python3
"""Compile public item/socket/plug facts, not a list of perks owned by players."""
import argparse,json
from pathlib import Path

def build(inventory,plugsets):
    items={}; columns=[]; shared={}
    for h,item in inventory.items():
        if item.get("itemType")!=3:continue
        sockets=item.get("sockets",{})
        indices={i for c in sockets.get("socketCategories",[]) if c["socketCategoryHash"]==4241085061
                 for i in c["socketIndexes"]}
        entries=sockets.get("socketEntries",[])
        if len(entries)<5 or not {1,2,3,4}<=indices:continue
        pools=[]
        for socket in entries[1:5]:
            plugs={socket.get("singleInitialItemHash")}
            plugs.update(p["plugItemHash"] for p in socket.get("reusablePlugItems",[]))
            for key in ("randomizedPlugSetHash","reusablePlugSetHash"):
                plugs.update(p["plugItemHash"] for p in plugsets.get(str(socket.get(key)),{}).get("reusablePlugItems",[]))
            by={}
            for plug in sorted(p for p in plugs if p):
                row=inventory.get(str(plug),{})
                name=row.get("displayProperties",{}).get("name","").strip().casefold()
                mod=row.get("plug")
                if not name or not mod or name.startswith(("empty ","random ")):continue
                free=not mod.get("insertionMaterialRequirementHash") and bool(
                    socket.get("reusablePlugItems") or socket.get("reusablePlugSetHash") or socket.get("randomizedPlugSetHash"))
                by.setdefault(name,[]).append(plug if free else -plug)
                if row.get("itemTypeDisplayName","").startswith("Enhanced") and not name.startswith("enhanced "):
                    by.setdefault("enhanced "+name,[]).append(plug if free else -plug)
            if not by:break
            packed=json.dumps(by,sort_keys=True,separators=(",",":"))
            if packed not in shared:
                shared[packed]=len(columns)
                columns.append(by)
            pools.append(shared[packed])
        if len(pools)==4:items[h]=pools
    return {"items":items,"columns":columns}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inventory","plugs","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--version",required=True);a=p.parse_args()
    result=build(json.loads(a.inventory.read_text()),json.loads(a.plugs.read_text()))
    result["manifest_version"]=a.version
    a.out.write_text(json.dumps(result,separators=(",",":")))
    print(len(result["items"]),"weapon editions indexed")
if __name__=="__main__":main()
