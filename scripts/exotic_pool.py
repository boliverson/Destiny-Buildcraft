"""Public definitions expand candidates without pretending they are exported rolls."""
import json,pathlib,re
CATALOG=json.loads((pathlib.Path(__file__).resolve().parents[1]/"references"/"exotic-catalog.json").read_text())
STATS=("Weapons","Health","Class","Grenade","Super","Melee")
def key(name):
    n=" ".join(name.casefold().replace("’","'").split())
    return {"1k":"one thousand voices","1k voices":"one thousand voices","1kv":"one thousand voices"}.get(n,n)
def merge(armor,weapons,cls,exclusions=(),assume=True,avoid_types=()):
    omit={key(x) for x in exclusions if key(x)}
    armor=[x for x in armor if not x["exotic"] or key(x["name"]) not in omit]
    weapons=[x for x in weapons if not x["exotic"] or key(x["name"]) not in omit]
    a=list(armor);w=list(weapons)
    existing_a={key(i["name"]) for i in a if i["exotic"]}
    existing_w={key(i["name"]) for i in w if i["exotic"]}
    blocked={x.casefold() for x in avoid_types}
    recognized={key(x["name"]) for x in CATALOG["items"]}|existing_a|existing_w
    if assume:
        for row in CATALOG["items"]:
            n=key(row["name"]); c=row.get("cls")
            if n in omit or (c and (c!=cls or n in existing_a)) or (not c and (n in existing_w or row["type"].casefold() in blocked)):continue
            label=row["name"]+" · Assumed access, not in DIM · Verify unlocked and pull from Collections if eligible"
            if row["name"] in {"Solipsism","Relativism","Stoicism"}:
                label=row["name"]+" · Assumed access, not in DIM · Specific Spirit pair not assumed or scored; verify an actual roll"
            entry=dict(name=row["name"],slot=row["slot"],type=row["type"],tier=None,power=None,exotic=True,
                       equipped=False,copy_suffix=None,location="Not in DIM; verify access",
                       availability="assumed",identify=label,masterwork_type=None,masterwork_tier=None,
                       exotics_manifest_intrinsics=row["intrinsics"])
            if c:
                entry.update(set_candidate=None,base=dict.fromkeys(STATS),shown=dict.fromkeys(STATS),
                             energy=None,archetype=None,slot_cues=[],perk_cues=[])
                a.append(entry)
            else:
                # No assumed RPM, magazine, Catalyst, selectable rolls or PvP stats.
                entry.update(rpm=None,mag=None,ammo=row["ammo"],element=row.get("element"),archetype=None,
                             perks=[],duel_stats=dict.fromkeys(("Range","Stability","Handling","AA")))
                w.append(entry)
    status={"policy":"assume_access" if assume else "export_only","catalog_version":CATALOG["version"],
            "catalog_source":CATALOG["source"],"excluded":list(exclusions),"unrecognized_exclusions":sorted(omit-recognized),
            "exported_armor":sum(x["exotic"] for x in armor),"exported_weapons":sum(x["exotic"] for x in weapons),
            "additional_armor":len(a)-len(armor),"additional_weapons":len(w)-len(weapons),
            "rule":"Exotic identity can be assumed, but not a particular roll, upgrade, Catalyst, or account unlock. No fake instance IDs or stats."}
    return a,w,status

def confirmed_only(items):
    return [x for x in items if x.get("availability")!="assumed"]
