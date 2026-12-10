"""Make visible, copy-specific fingerprints without relying on private instance IDs."""
import collections
import io
import itertools
from pathlib import Path
import re

import vault_compare
import vault_review
import vault_slots
from dim_handoff import instance

def trim(v, limit=140):
    return str(v or "").strip()[:limit]

def weapon_view(row):
    frame=trim(row.get("Archetype")).casefold()
    possible=vault_compare.traits(row,True)
    chosen=list(dict.fromkeys(v.strip()[:-1].strip() for _,v in vault_review.perks(row)
                              if v.strip().endswith("*")))
    chosen=[p for p in chosen if p and not re.match(r'^Tier \d+:',p,re.I)
            and vault_compare.normalized(p) not in vault_compare.MISC|{frame}]
    main=[p for p in chosen if vault_compare.normalized(p) in possible]
    other=[p for p in chosen if p not in main]
    stats_keys=("Range","Stability","Handling","Reload","Mag","Impact","Guard Resistance","Guard Endurance",
                "Charge Time","Draw Time","Blast Radius","Velocity")
    stat_names={"Reload":"Reload speed","Mag":"Magazine"}
    stats=[f"{stat_names.get(k,k)} {row[k]}" for k in stats_keys if row.get(k) not in (None,"","0")]
    mw=trim(row.get("Masterwork Type")); mwt=vault_review.n(row.get("Masterwork Tier"))
    mw=(mw+(f" (tier {mwt})" if mwt is not None else "")) if mw else ""
    return dict(power=vault_review.n(row.get("Power")), selected=[trim(x) for x in main],
                fitted=[trim(x) for x in other], masterwork=mw, stats=stats,
                tier=vault_review.n(row.get("Tier")), hash=vault_review.n(row.get("Hash")),
                all_selected=[trim(x) for x in chosen],
                all_options=list(dict.fromkeys(trim(v.strip().rstrip("*").strip()) for _,v in vault_review.perks(row))),
                type=trim(row.get("Type")), element=trim(row.get("Element")), frame=trim(row.get("Archetype")))

def weapon_class(view):
    return " · ".join(v for v in (view["element"],view["type"],view["frame"]) if v)

def key(view):
    return view["power"],tuple(sorted(p.casefold() for p in view["selected"]))

def cues(view):
    return [*view["fitted"],
            *([f'Masterwork: {view["masterwork"]}'] if view["masterwork"] else []),
            *([f'Tier {view["tier"]}'] if view["tier"] else []),*view["stats"]]

def distinguishing_cues(view,peers):
    others=[set(cues(peer)) for peer in peers if peer is not view]
    if not others:return []
    options=[c for c in cues(view) if any(c not in peer for peer in others)]
    for length in range(1,4):
        for combo in itertools.combinations(options,length):
            if not any(set(combo)<=peer for peer in others):
                return list(combo)
    return []

def section_views(report,data):
    """Resolve both sides of the exact same comparison by the full old in-game fingerprint."""
    lookup=collections.defaultdict(list); peers=collections.defaultdict(list); all_copies=collections.defaultdict(list)
    for row in data.get("weapon",[]):
        name=row.get("Name")
        view=weapon_view(row)
        # Local renderer-only metadata. weapon_view (used to construct portable
        # reports) deliberately does not include the instance ID.
        view["_instance_id"]=instance(row)
        view["_snapshot_guarded"]=vault_review.protected(row,"weapon")
        lookup[name,vault_compare.detailed_label(row,"weapon")].append(view)
        peers[name,key(view)].append(view)
        all_copies[name].append(view)
    out=[]
    for x in (report.get("vault_review") or {}).get("items",[]):
        info=None
        if x["kind"]=="weapon":
            a=lookup[x["name"],x["candidate"]]; b=lookup[x["name"],x["keep"]]
            if len(a)==1 and len(b)==1:
                matches=peers[x["name"],key(a[0])]
                for view in (a[0],b[0]):
                    view["_lookalikes"]=vault_slots.lookalike_count(view,all_copies[x["name"]])
                info={"candidate":a[0],"keep":b[0],"collision":len(matches)>1,
                      "extra_cues":distinguishing_cues(a[0],matches),
                      "selected_collision":vault_slots.ambiguous(a[0],all_copies[x["name"]])}
            elif a and b:
                # Identical full fingerprints still deserve an explicit Keep
                # group when their displayed choices are genuinely identical.
                ak,bk=(vault_slots.visible_key(v[0]) for v in (a,b))
                if (ak and bk and all(vault_slots.visible_key(v)==ak and v["hash"]==a[0]["hash"] for v in a)
                    and all(vault_slots.visible_key(v)==bk and v["hash"]==b[0]["hash"] for v in b)):
                    ar,br=(dict(v[0],_instance_id=(v[0]["_instance_id"] if len(v)==1 else None),
                                _lookalikes=vault_slots.lookalike_count(v[0],all_copies[x["name"]]))
                           for v in (a,b))
                    info={"candidate":ar,"keep":br,"collision":True,"extra_cues":[],
                          "selected_collision":True}
        out.append(info)
    return out

def icon_bytes(directory,item_hash,max_size=192):
    """Only local, exact-hash thumbnails; convert to a small format safe to embed."""
    if directory is None or type(item_hash) is not int or not 0<item_hash<2**32:
        return None
    try:
        from PIL import Image
    except ImportError:
        return None
    directory=Path(directory)
    for ext in ("jpg","png"):
        p=directory/f"{item_hash}.{ext}"
        try:
            if not p.is_file() or p.stat().st_size>500_000:continue
            with Image.open(p) as im:
                if im.format not in ("JPEG","PNG") or max(im.size)>1024:continue
                im.thumbnail((max_size,max_size))
                out=io.BytesIO()
                im.convert("RGB").save(out,format="JPEG",quality=88)
                return out.getvalue()
        except (OSError,ValueError,Image.DecompressionBombError):
            continue
    return None

def secondary(view):
    bits=[]
    if view["fitted"]:bits.append(("Other selected sockets",", ".join(view["fitted"])))
    if view["masterwork"]:bits.append(("Masterwork",view["masterwork"]))
    if view["tier"]:bits.append(("Tier",str(view["tier"])))
    if view["stats"]:bits.append(("Stats"," · ".join(view["stats"])))
    return bits

COLLISION="More than one copy has this Power and these selected traits. Match the other selected sockets, masterwork or stats before touching it."
