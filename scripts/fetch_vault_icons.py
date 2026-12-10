#!/usr/bin/env python3
"""Explicit, read-only download of public Bungie thumbnail assets. No account data is sent."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

from shortlist import input_data
from dim_handoff import make_index
from item_art import gear_art
from vault_display import section_views

ORIGIN="https://www.bungie.net"

def fetch(path,limit):
    request=Request(ORIGIN+path,headers={"User-Agent":"Destiny Buildcraft (public manifest art)"})
    with urlopen(request,timeout=25) as r:
        if not r.url.startswith(ORIGIN+"/"):raise ValueError("Unexpected Bungie redirect.")
        content=r.read(limit+1)
    if len(content)>limit:raise ValueError("Public asset exceeded its limit")
    return content

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("report",type=Path)
    a.add_argument("--dim-source",type=Path,required=True,action="append")
    a.add_argument("--out-dir",type=Path,required=True)
    a.add_argument("--inventory-defs",type=Path,help="Optional already-downloaded English inventory definitions JSON.")
    args=a.parse_args()
    report=json.loads(args.report.read_text())
    snapshot=input_data(args.dim_source)
    by,_=make_index(snapshot)
    views=section_views(report,snapshot)
    need={str(v["candidate"]["hash"]):row["name"] for v,row in zip(views,(report.get("vault_review") or {}).get("items",[]))
          if v and v["candidate"]["hash"]}
    for group in (report.get("vault_review") or {}).get("compare_groups",[]):
        for roll in group.get("rolls",[]):
            h=roll["copy"]["hash"]
            if type(h) is int and 0<h<2**32:
                need[str(h)]=group["name"]
    for build in report.get("builds", []):
        for h,name in gear_art(build,by).values():
            need[str(h)]=name
    if not need:
        print("No unambiguous equipment thumbnails were requested.")
        return
    if args.inventory_defs:
        d=json.loads(args.inventory_defs.read_text())
    else:
        manifest=json.loads(fetch("/Platform/Destiny2/Manifest/",1_000_000))
        path=manifest["Response"]["jsonWorldComponentContentPaths"]["en"]["DestinyInventoryItemDefinition"]
        if not re.fullmatch(r"/common/destiny2_content/json/en/DestinyInventoryItemDefinition-[\w-]+\.json",path):
            raise ValueError("Unexpected inventory definition path.")
        d=json.loads(fetch(path,256_000_000))
    args.out_dir.mkdir(parents=True,exist_ok=True)
    def save(pair):
        h,name=pair
        props=d.get(h,{}).get("displayProperties",{})
        image=props.get("icon","")
        if props.get("name")!=name or not re.fullmatch(r"/common/destiny2_content/icons/[a-zA-Z0-9_/.-]+\.(?:jpg|png)",image) or ".." in image:
            return False
        try:
            ext=image.rsplit(".",1)[1]
            if (args.out_dir/f"{h}.{ext}").is_file():return True
            content=fetch(image,500_000)
            if not content.startswith(b"\xff\xd8" if ext=="jpg" else b"\x89PNG\r\n\x1a\n"):return False
            (args.out_dir/f"{h}.{ext}").write_bytes(content)
            return True
        except (OSError,ValueError) as e:
            print(f"{name}: thumbnail unavailable ({type(e).__name__})")
            return False
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        done=sum(pool.map(save,need.items()))
    print(f"Official Bungie thumbnails: {done}/{len(need)}")

if __name__=="__main__":
    main()
