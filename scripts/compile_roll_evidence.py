#!/usr/bin/env python3
"""Match sourced light.gg rows and DIM wishlist recommendations to Bungie trait sockets."""
import argparse
import collections
import json
from pathlib import Path
import re

WISH="https://github.com/48klocs/dim-wish-list-sources/blob/master/voltron.txt"
def norm(value):return value.strip().rstrip("*").strip().casefold().removeprefix("enhanced ")

def compile_index(light,wish,defs,plugs,date):
    def perk_name(h):
        return defs.get(str(h),{}).get("displayProperties",{}).get("name","")
    def slot_sets(item):
        sockets=item.get("sockets",{}).get("socketEntries",[])
        if len(sockets)<5:return []
        def from_socket(s):
            ids={s.get("singleInitialItemHash")}
            for field in ("randomizedPlugSetHash","reusablePlugSetHash"):
                ids.update(p["plugItemHash"] for p in plugs.get(str(s.get(field)),{}).get("reusablePlugItems",[]))
            return {norm(perk_name(h)) for h in ids if perk_name(h)}
        return [from_socket(s) for s in sockets[3:5]]
    index={}
    for h,details in light.items():
        if h not in defs:continue
        columns=slot_sets(defs[h])
        if not columns or not all(columns):continue
        # Retain the published rank (do not renumber after verifying columns).
        pairs={}
        for rank,row in enumerate(details.get("pairs",[])[:8],1):
            a,b=row["perks"]
            if norm(a) in columns[0] and norm(b) in columns[1]:
                pairs[norm(a),norm(b)]={"perks":[a,b],"rank":rank,"share":float(row["percent"])}
        index[h]={"light_url":details["url"],"age":details.get("crawl",""),"columns":columns,"pairs":pairs}
    note=""
    for line in wish.splitlines():
        if line.startswith("//notes:"):
            note=line.split("|tags:")[-1] if "|tags:" in line else line[:190].split("):",1)[0]
        elif line.startswith(("title:","// taken from ")):
            note=""
        elif m:=re.fullmatch(r"dimwishlist:item=(\d+)&perks=([\d,]+)(?:&.*)?",line.strip()):
            entry=index.get(m[1])
            if not entry or any(x in note.lower() for x in ("trash","avoid","do not keep")):continue
            names={norm(perk_name(h)):perk_name(h) for h in m[2].split(",") if perk_name(h)}
            a,b=(set(names)&col for col in entry["columns"])
            if len(a)!=1 or len(b)!=1:continue
            k=(next(iter(a)),next(iter(b)))
            if k[0]==k[1]:continue
            info=entry["pairs"].setdefault(k,{"perks":[names[x] for x in k]})
            info["curated"]=True
            if re.search(r"(?i)(?:\bPv[EP]-God\b|\bGod-Pv[EP]\b|\bGod Roll\b)",note):
                info["god"]=True
            modes=re.findall(r"\bPv[EP]\b",note)
            if modes:info["modes"]=sorted(set(info.get("modes",[])+modes))
    for row in index.values():
        row.pop("columns")
        row["pairs"]=list(row["pairs"].values())
    return {"date":date,"wishlist_url":WISH,"editions":index}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("light","wishlist","inventory","plugs","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--date",required=True)
    a=p.parse_args()
    read=lambda f:json.loads(f.read_text())
    d=compile_index(read(a.light),a.wishlist.read_text(),read(a.inventory),read(a.plugs),a.date)
    a.out.write_text(json.dumps(d,ensure_ascii=False,separators=(",",":")))
    print(f'Compiled {len(d["editions"])} editions and {sum(len(x["pairs"]) for x in d["editions"].values())} verified published pair records.')
if __name__=="__main__":main()
