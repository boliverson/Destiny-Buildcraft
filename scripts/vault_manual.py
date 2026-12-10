"""Guided roll comparisons: surface tradeoffs without producing dismantle picks."""
import collections

import vault_compare as vc
import vault_display as view

ROLES=("PvE utility","PvE damage setup","PvP consistency")
METHOD=("Start with the role you actually play. Match Power, selected traits and the listed copy cues, "
        "then test the shortlisted rolls in that activity. Selected traits are from the export; other "
        "options are not assumed to roll together. This is a perk-fit comparison, not measured DPS, "
        "and unlisted copies are not removal picks.")

def names(row):
    found=vc.traits(row)
    f=(row.get("Archetype") or "").strip().casefold()
    return {vc.normalized(val):val for val in vc.names(row)
            if vc.normalized(val) in found and vc.normalized(val)!=f}

def group(rows, identify_against=None):
    """Pick up to three distinct roll examples from one weapon definition."""
    if len(rows)<2:return None
    peers=collections.defaultdict(list)
    records=[]
    signatures=set()
    for r in identify_against if identify_against is not None else rows:
        cues=view.weapon_view(r)
        peers[view.key(cues)].append(cues)
        records.append((r,cues))
    by_object={id(r):v for r,v in records}
    exact=collections.Counter(vc.detailed_label(r,"weapon") for r,_ in records)
    order=[]
    for r in sorted(rows,key=lambda r:((vc.price(r)[0] or 0),(vc.price(r)[1] or 0)),reverse=True):
        if exact[vc.detailed_label(r,"weapon")]!=1:continue
        cues=by_object[id(r)]
        trait_names=names(r)
        sig=(tuple(sorted(trait_names)),tuple(sorted(vc.normalized(t) for t in cues["selected"])),
             tuple(sorted(t.casefold() for t in cues["fitted"])), r.get("Masterwork Type"))
        if sig in signatures:continue
        signatures.add(sig)
        order.append((r,cues,trait_names))
    if len(order)<2:return None
    winners=collections.defaultdict(list)
    scored={}
    role_fits=collections.defaultdict(list)
    for i,weights in enumerate(vc.WEIGHTS):
        if i==2 and rows[0].get("Type")=="Sword":continue
        def contributions(cues):
            pairs=[(weights.get(vc.normalized(t),0),t) for t in cues["selected"]]
            return sorted((p for p in pairs if p[0]>0),reverse=True)[:2]
        ranked=[]
        for j,(r,cues,_) in enumerate(order):
            parts=contributions(cues)
            if not parts:continue
            performance_stat=(vc.base.n(r.get("Range")) or 0) if i==2 else 0
            ranked.append(((sum(p[0] for p in parts),performance_stat,-j),j,[p[1] for p in parts]))
        if ranked:
            _,j,labels=max(ranked)
            winners[j].append({"role":ROLES[i],"cues":labels})
            for rank,n,names_for_role in ranked:
                scored[n]=max(scored.get(n,0),rank[0])
                role_fits[n].append((rank[0],-i,{"role":ROLES[i],"cues":names_for_role}))
    picks=list(winners)[:3]
    # If one roll wins several roles, also show the most different useful option,
    # not another nearly identical copy just because it has similar marks.
    def variety(i):
        _,c,n=order[i]
        closest=min((len(set(n)^set(order[j][2]))+
                     len(set(c["selected"])^set(order[j][1]["selected"])) for j in picks),default=0)
        return (closest,scored.get(i,0),-i)
    while len(picks)<min(3,len(order)):
        picks.append(max((i for i in range(len(order)) if i not in picks),key=variety))
    leads=[]
    for n in picks:
        r,c,option_names=order[n]
        other=set().union(*(set(order[j][2]) for j in picks if j!=n))
        matched=peers[view.key(c)]
        selected_names={vc.normalized(t) for t in c["selected"]}
        alternate=max(role_fits[n],default=None,key=lambda x:x[:2]) if not winners[n] else None
        leads.append({"copy":c,"roles":winners[n],"alternate":alternate[2] if alternate else None,
                      "other_options":[v for k,v in option_names.items() if k not in selected_names],
                      "only_here":[v for k,v in option_names.items() if k not in other],
                      "lookalikes":len(matched)>1,"extra_cues":view.distinguishing_cues(c,matched)})
    return {"edition_count":len(rows),"distinct_count":len(order),"rolls":leads}

def attach(groups,eligible,all_vault):
    """Compare only like editions; don't mix different item-definition hashes."""
    for item in groups:
        name=item["name"]
        editions=collections.defaultdict(list)
        peers=[]
        for r in eligible:
            if r.get("Name")==name and r.get("Hash"):editions[r["Hash"]].append(r)
        for r in all_vault:
            if r.get("Name")==name:peers.append(r)
        for h,rows in sorted(editions.items(),key=lambda p:(-len(p[1]),p[0])):
            check=group(rows,peers)
            if check:
                item.update(check)
                break
