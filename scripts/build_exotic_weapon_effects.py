"""Generate official base trait and Catalyst evidence from local Bungie Manifest components."""
import argparse,json,pathlib
def build(items,plugs,sandbox,stats,version):
    def label(x):return x.get("displayProperties",{}).get("name","")
    out={}
    by_plug={}
    for h,x in items.items():
        n=label(x);c=x.get("plug",{}).get("plugCategoryIdentifier")
        if c and n and (x.get("investmentStats") or x.get("perks")):
            by_plug.setdefault((c,n),[]).append(int(h))
    for k,r in items.items():
        if r.get("itemType")!=3 or not r.get("equippable") or r.get("inventory",{}).get("tierType")!=6:continue
        n=label(r)
        if not n:continue
        sockets=r.get("sockets",{}); base={}; catalysts={}
        cat={i for y in sockets.get("socketCategories",[]) if y.get("socketCategoryHash")==2685412949 for i in y["socketIndexes"]}
        for i,s in enumerate(sockets.get("socketEntries",[])):
            initial=items.get(str(s.get("singleInitialItemHash")),{})
            if initial.get("itemTypeDisplayName") in ("Intrinsic","Trait") and i not in cat:
                title=label(initial); desc=initial.get("displayProperties",{}).get("description","")
                if title and desc:base[title]=desc
            if i not in cat:continue
            pool={s.get("singleInitialItemHash")}
            pool.update(x["plugItemHash"] for x in s.get("reusablePlugItems",[]))
            pool.update(x["plugItemHash"] for t in ("randomizedPlugSetHash","reusablePlugSetHash") for x in plugs.get(str(s.get(t)),{}).get("reusablePlugItems",[]))
            # Some older weapons expose an unfinished named Catalyst in the
            # visible socket; link its finished definition only by the same name
            # AND the same weapon-specific plug category.
            for h in list(pool):
                x=items.get(str(h),{}); c=x.get("plug",{}).get("plugCategoryIdentifier","")
                if c and c!="catalysts":pool.update(by_plug.get((c,label(x)),[]))
            for h in sorted(a for a in pool if a):
                x=items.get(str(h),{}); name=label(x)
                catid=x.get("plug",{}).get("plugCategoryIdentifier","").lower()
                if not name or name=="Upgrade Masterwork" or ("catalyst" not in name.lower() and catid!="catalysts"):continue
                effects={}
                for p in x.get("perks",[]):
                    y=sandbox.get(str(p["perkHash"]),{})
                    title=label(y);desc=y.get("displayProperties",{}).get("description","")
                    if title and desc and title.lower() not in ("kill tracker","masterwork","catalyst"):
                        effects[title]=desc
                bonus={label(stats.get(str(v["statTypeHash"]),{})):v["value"] for v in x.get("investmentStats",[]) if label(stats.get(str(v["statTypeHash"]),{})) and v["value"]}
                if effects or bonus:
                    catalysts[name]={"effects":effects,"stat_changes":bonus}
        if base or catalysts:
            out[k]={"name":n,"traits":base,"catalysts":catalysts}
    return {"manifest":version,"source":"https://www.bungie.net/Platform/Destiny2/Manifest/","weapons":out}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("items","plugsets","sandbox","stats","output"):p.add_argument(name,type=pathlib.Path)
    p.add_argument("--version",required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(build(*(json.loads(p.read_text()) for p in (a.items,a.plugsets,a.sandbox,a.stats)),a.version),ensure_ascii=False,separators=(",",":"))+"\n")
