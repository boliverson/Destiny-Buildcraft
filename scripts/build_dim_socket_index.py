"""Create a public subclass hash/socket index from official Bungie Manifest components."""
import argparse,json,pathlib
NAMES={
 "Hunter":{"Stasis":"Revenant","Void":"Nightstalker","Solar":"Gunslinger","Arc":"Arcstrider","Strand":"Threadrunner","Prismatic":"Prismatic Hunter"},
 "Titan":{"Stasis":"Behemoth","Void":"Sentinel","Solar":"Sunbreaker","Arc":"Striker","Strand":"Berserker","Prismatic":"Prismatic Titan"},
 "Warlock":{"Stasis":"Shadebinder","Void":"Voidwalker","Solar":"Dawnblade","Arc":"Stormcaller","Strand":"Broodweaver","Prismatic":"Prismatic Warlock"},
}
def build(items,plugs,version):
    defs={r.get("displayProperties",{}).get("name"):(int(k),r) for k,r in items.items() if r.get("itemType")==16 and r.get("equippable")}
    result={}
    for cls,subclasses in NAMES.items():
        result[cls]={}
        for element,name in subclasses.items():
            h,r=defs[name]
            sockets={}
            for i,s in enumerate(r["sockets"]["socketEntries"]):
                ids={p["plugItemHash"] for k in ("reusablePlugSetHash","randomizedPlugSetHash") for p in plugs.get(str(s.get(k)),{}).get("reusablePlugItems",[])}
                if s.get("singleInitialItemHash"):ids.add(s["singleInitialItemHash"])
                ids.update(p["plugItemHash"] for p in s.get("reusablePlugItems",[]))
                sockets[str(i)]=sorted(v for v in ids if v)
            result[cls][element]={"hash":h,"sockets":sockets}
    return {"manifest":version,"source":"https://www.bungie.net/Platform/Destiny2/Manifest/","classes":result}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("items","plugsets","output"):p.add_argument(k,type=pathlib.Path)
    p.add_argument("--version",required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(build(json.loads(a.items.read_text()),json.loads(a.plugsets.read_text()),a.version),separators=(",",":"))+"\n")
