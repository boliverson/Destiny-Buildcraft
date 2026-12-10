"""A consolidated, copy-specific vault checklist. Never operates on live inventory."""
from datetime import date
import vault_community as community
import vault_slots

GUIDE=("Only the four options selected in the export are shown. Clear lists candidates to review, "
       "not guaranteed safe removals. Match Power and all four selected slots in live DIM. "
       "If anything differs, or you use the roll or its other options, keep it. "
       "Leave everything not listed under Clear alone.")

def fingerprint(v):
    return tuple(v.get(k) if not isinstance(v.get(k),list) else tuple(v[k])
                 for k in ("hash","power","tier","masterwork","selected","fitted","stats","all_options"))

def make(vault,views=(),index=None,today=None,protection=None):
    # Keys are exact definitions where known. Same-name reprised editions stay separate.
    groups={}
    reviewed=vault.get("items",[])
    flags=community.review_flags(vault,views,index)
    fresh=bool(index and -2<=((today or date.today())-date.fromisoformat(index["date"])).days<=45)
    def grp(name,copy):
        k=(name,copy.get("hash") if copy else None)
        if k not in groups:groups[k]=dict(name=name,copy=copy,keep={},clear={},fallback=[])
        return groups[k]
    def push(group,bucket,copy,check=None,required=False,roles=False,reason=None):
        k=fingerprint(copy) if copy else ("unknown",)
        val=group[bucket].get(k)
        if val is None:
            lookalikes=(copy or {}).get("_lookalikes",0)
            if protection is not None and not lookalikes:
                lookalikes=protection.lookalikes(copy,group["name"])
            cited=protection is not None and protection.cited(copy,group["name"])
            grade=(check or {}).get("grade")
            if bucket=="clear":line="Lower-priority roll; compare with this weapon’s Keep rolls."
            elif cited:line="Protected for a recommended build or alternative."
            elif grade in ("S","A"):line=f"Buildcraft {grade}-grade selected trait pair."
            elif (check or {}).get("alternate"):line="Protected for a possible high-grade alternate."
            elif required:line="Keeper for the listed comparison."
            elif roles:line="Kept for a distinct build role."
            else:line=reason or "Preferred comparison copy."
            val=dict(copy=copy,check=check,required=False,roles=False,reason=line,lookalikes=lookalikes)
            group[bucket][k]=val
        val["required"]|=required
        val["roles"]|=roles
    for i,r in enumerate(reviewed):
        if r["kind"]!="weapon":continue
        v=views[i] if i<len(views) else None
        a,b=(v["candidate"],v["keep"]) if v else (None,None)
        gr=grp(r["name"],a); chose,keeper=flags.get(i,[None,None])
        gr["fallback"].append((b,keeper))
        # An exact visible fingerprint, a still-valid earlier audit, and a B
        # match without possible high alternates are prerequisites, not license
        # to dismantle if the player's live item or needs are different.
        build_block=protection is not None and protection.protect(a,r["name"])
        clear=bool(fresh and not build_block and chose and not chose["hold"] and a and r["kind"]=="weapon" and
                   not a.get("_snapshot_guarded",True) and
                   not v.get("selected_collision",True) and all(vault_slots.resolve(a)) and
                   b and all(vault_slots.resolve(b)))
        if clear:
            push(gr,"clear",a,chose)
            push(gr,"keep",b,keeper,required=True)
        elif a and ((a.get("_lookalikes",0)>1) or (protection is not None and protection.cited(a,r["name"]))
                    or (chose and (chose["grade"] in ("S","A") or chose.get("alternate")))):
            push(gr,"keep",a,chose,required=a.get("_lookalikes",0)>1)
        if keeper and (keeper["grade"] in ("S","A") or keeper.get("alternate")) and b:
            push(gr,"keep",b,keeper)
    for g in vault.get("compare_groups",[]):
        for roll in g.get("rolls",[]):
            copy=roll["copy"]; check=community.score(copy,index) if index else None
            roles=roll.get("roles",[])
            if not roles and not (check and check["grade"]=="S"):continue
            gr=grp(g["name"],copy)
            push(gr,"keep",copy,check,roles=bool(roles))
    for gr in groups.values():
        if not gr["keep"] and gr["fallback"]:
            copy,check=gr["fallback"][0]
            push(gr,"keep",copy,check)
        # Never give conflicting instructions for one visible copy.
        for overlap in gr["keep"].keys() & gr["clear"].keys():
            del gr["clear"][overlap]
        def strength(row):
            c=row["check"] or {}
            return max(community.GRADE.get(c.get("grade"),0),
                       community.GRADE[community.grade(c["alternate"])] if c.get("alternate") else 0)
        keeps=list(gr["keep"].values())
        keeps.sort(key=lambda r:(not r["required"] and strength(r)<3,not r["roles"],-strength(r)))
        seen=set()
        def visible(row):
            return vault_slots.visible_key(row["copy"]) or fingerprint(row["copy"] or {})
        unique=[]
        for row in keeps:
            key=visible(row)
            if key not in seen:
                unique.append(row)
                seen.add(key)
        keeps=unique
        n_needed=sum(r["required"] or strength(r)>=3 for r in keeps)
        gr["keep"]=keeps[:max(n_needed,3)]
        gr["clear"]=list(gr["clear"].values())
    return sorted((g for g in groups.values() if g["keep"] or g["clear"]),
                  key=lambda g:(not g["clear"],g["name"].casefold(),(g["copy"] or {}).get("hash") or 0))
