"""Recommend one available plug per weapon socket; stage only unambiguous swaps."""
import itertools,json,re
from functools import lru_cache
from pathlib import Path
from vault_slots import label_names

INDEX=Path(__file__).resolve().parents[1]/"references"/"weapon-perk-sockets.json"
MODE={"Survivability":"survival","Boss damage":"dps","Orb generation":"orbs",
      "Duels":"duels","Zone control":"control","Mobility":"mobility"}
# Trigger-sensitive evidence can reduce the generic perk heuristic, not promise damage.
ADDS={"heal clip","unrelenting","demoralize","headstone","firefly","incandescent",
      "voltshot","destabilizing rounds","jolting feedback","rolling storm",
      "envious assassin","kill clip","recombination"}
TEAM={"firing line"}
RANGE={"hammer-forged rifling","smallbore","full bore","accurized rounds","ricochet rounds",
       "high-velocity rounds","rangefinder","opening shot","keep away"}
HANDLING={"fluted barrel","quick launch","snapshot sights","quickdraw","flared magwell"}

@lru_cache(maxsize=1)
def index():
    data=json.loads(INDEX.read_text())
    return {h:tuple(data["columns"][i] for i in sockets) for h,sockets in data["items"].items()}

def key(name):
    return name.strip().casefold()

def normalize(name):
    return key(name).removeprefix("enhanced ")

def exported(row):
    return [(v.strip().rstrip("*").strip(),v.strip().endswith("*"))
            for k,v in row.items() if k and k.startswith("Perks ") and v and v.strip()]

def option_columns(weapon_hash,perks):
    cols=index().get(str(weapon_hash))
    if cols is None:return None
    options=[{} for _ in cols]
    chosen=[set() for _ in cols]
    for name,active in perks:
        k=key(name)
        bins=[i for i,col in enumerate(cols) if k in col]
        if len(bins)>1:return None  # DIM's flat CSV cannot establish which socket owns the name.
        if not bins:continue
        i=bins[0]
        if (k in options[i]) and (options[i][k]!=name):return None
        options[i][k]=name
        if active:chosen[i].add(k)
    if any(len(s)!=1 for s in chosen):return None
    return cols,options,tuple(next(iter(s)) for s in chosen)

def recommend(weapon_hash,perks,kind,targets,elements=(),focus="",distance="",context=(),live=None,push_only=False):
    observed=option_columns(weapon_hash,perks)
    if observed is None:return None
    cols,options,selected=observed
    context=set(context)
    def score(seq):
        values=[]
        for i,k in enumerate(seq):
            name=normalize(k)
            # Preserve barrel/mag on ties. A few coarse range/handling signals only in relevant scenarios.
            if i<2:
                value=(1.2 if distance=="ranged" and focus in ("dps","duels","control") and name in RANGE
                       else 1.2 if focus=="mobility" and name in HANDLING else 0)
            else:
                value=targets.get(name,0)+(4 if name in elements else 0)
                if "no_adds" in context and name in ADDS and not (name=="recombination" and "prepped" in context):value*=.2
                if "solo" in context and name in TEAM:value=0
                if "ranged" in context and name=="surrounded":value*=.2
            values.append(value)
        # For the two active traits, reward both but discount the weaker signal.
        high,low=sorted(values[2:],reverse=True)
        return (high+low*.4+sum(values[:2]),sum(a==b for a,b in zip(seq,selected)))
    def push_hash(i,a,b):
        original=cols[i][a]; desired_hashes=cols[i][b]
        if live is None:
            return desired_hashes[0] if len(original)==len(desired_hashes)==1 and min(original[0],desired_hashes[0])>0 else None
        active,available=live.get(i+1,(None,set()))
        matches=available.intersection(h for h in desired_hashes if h>0)
        return (active if a==b else next(iter(matches)) if len(matches)==1 else None) if active in original and active>0 else None
    candidates=[tuple(p) for p in options]
    if push_only:
        # CSV names can rank the active combination, but only a matching live
        # socket snapshot establishes that a different plug is enabled here.
        candidates=[tuple(b for b in col if a==b or (live is not None and push_hash(i,a,b) is not None))
                    for i,(a,col) in enumerate(zip(selected,candidates))]
    best=max(itertools.product(*candidates),key=score)
    labels=label_names({"type":kind})
    result=[]
    overrides={}
    manual=False
    for i,(a,b) in enumerate(zip(selected,best)):
        current=options[i][a]; desired=options[i][b]; status="keep"
        change=push_hash(i,a,b)
        if change is not None:
            overrides[str(i+1)]=change
            status="included" if a==b else "staged"
        elif a!=b:
            status="manual";manual=True
        result.append({"socket":labels[i],"current":current,"recommended":desired,"status":status})
    return {"rows":result,"overrides":overrides,"manual":manual}

def for_build(build,row,live=None,push_only=False):
    from shortlist import PERKS,PVP_PERKS,ELEMENT_PERKS
    focus=MODE.get(build.get("focus"),"")
    tags=set(build.get("situations",[]))
    distance="ranged" if "Ranged boss" in tags else "close" if "Close range" in tags else ""
    ctx={"no_adds"} if "No adds" in tags else set()
    if distance:ctx.add(distance)
    if "Solo" in tags and "Fireteam" not in tags:ctx.add("solo")
    pvp=build.get("mode")=="PvP"
    return recommend(row.get("Hash"),exported(row),row.get("Type"),PVP_PERKS if pvp else PERKS.get(focus,{}),
                     () if pvp else ELEMENT_PERKS.get(build.get("subclass"),()),focus,distance,ctx,live,push_only)

def valid_overrides(weapon_hash,slots):
    columns=index().get(str(weapon_hash))
    return bool(columns and isinstance(slots,dict) and 0<len(slots)<=4 and
                all(isinstance(k,str) and re.fullmatch(r"[1-4]",k) and type(v) is int and v>0 and
                    any(v in hs for hs in columns[int(k)-1].values()) for k,v in slots.items()))

def dim_line(row):
    return f'{row["socket"]}: {row["current"]} → {row["recommended"]}'

def read_profile_sockets(path):
    """Optional, matching Bungie GetProfile export: Inventory, Sockets, ReusablePlugs."""
    with path.open("rb") as src: raw=src.read(24_000_001)
    if len(raw)>24_000_000:raise ValueError("Weapon socket snapshot exceeds 24 MB.")
    d=json.loads(raw)
    d=d.get("Response",d)
    comps=d.get("itemComponents",{})
    def profile(name):return d.get(name,{}).get("data",{})
    rows=list(profile("profileInventory").get("items",[]))
    for name in ("characterInventories","characterEquipment"):
        for owner in profile(name).values():rows.extend(owner.get("items",[]))
    items={}
    duplicates=set()
    for row in rows:
        i=row.get("itemInstanceId")
        h=row.get("itemHash")
        if isinstance(i,str) and i and type(h) is int:
            if i in items:duplicates.add(i)
            items[i]=h
    result={}
    sockets=comps.get("sockets",{}).get("data",{})
    plugs=comps.get("reusablePlugs",{}).get("data",{})
    if not items or not sockets or not plugs:raise ValueError("Socket snapshot needs inventory, ItemSockets and ItemReusablePlugs.")
    for i,h in items.items():
        if i in duplicates or str(h) not in index():continue
        active=sockets.get(i,{}).get("sockets",[])
        options=plugs.get(i,{}).get("plugs",{})
        if len(active)<5:continue
        result[i]=(str(h),{j:(active[j].get("plugHash"),{
            p["plugItemHash"] for p in options.get(str(j),[]) if type(p.get("plugItemHash")) is int
            and p.get("canInsert") is True and p.get("enabled") is not False}) for j in range(1,5)})
    return result
