"""Balance role fit and report-wide variety. No generated items or DPS claims."""
import collections

def candidate_names(w):
    return tuple(x["name"].casefold() for x in w["pieces"])

def foreground(w):
    return candidate_names(w)[:2]

FIT_MARGIN=19.0

def performance(candidates):
    """Highest estimated fit in this legal candidate pool, not measured DPS."""
    return max(candidates,key=lambda c:c["route"]["combined_score"],default=None)

def alternatives(groups, fit_loss=FIT_MARGIN):
    """Choose different playstyles without changing the performance baseline."""
    eligible=[]
    for group in groups:
        best=performance(group["candidates"])
        peers=[] if best is None else [
            c for c in group["candidates"]
            if c["route"]["combined_score"]>=best["route"]["combined_score"]-fit_loss
            and foreground(c["weapons"])!=foreground(best["weapons"])
        ]
        eligible.append({**group,"candidates":peers})
    return choice(eligible,fit_loss)

def choice(groups, fit_loss=19.0):
    """Choose near-peer candidates, favoring new play patterns before cosmetic Heavy changes.

    Each group provides real joint armor/weapon routes, already legal in isolation.
    A forced build (e.g. named Exotic or one sole option) keeps its best valid match.
    The fit margin uses the script's heuristic points, not percentage DPS.
    """
    pairs=collections.Counter()
    trio=collections.Counter()
    slots=collections.Counter()
    types=collections.Counter()
    result={}
    # Small pools go first; preserve earlier play opportunities for narrow roles.
    for i,g in sorted(enumerate(groups),key=lambda row:len(row[1]["candidates"]) or 999):
        allc=g["candidates"]
        if not allc:continue
        best=max(x["route"]["combined_score"] for x in allc)
        shortlist=[x for x in allc if x["route"]["combined_score"]>=best-fit_loss]
        def order(x):
            w=x["weapons"]; n=candidate_names(w); p=n[:2]
            t=tuple(k["type"] for k in w["pieces"])
            mode=g["mode"]
            # Put the emphasis on the first two slots so rotating only Heavy never fakes variety.
            penalty=(10*pairs[mode,p]+18*trio[mode,n]+
                     sum((3.6 if j<2 else 4.2)*slots[mode,j,name] for j,name in enumerate(n))+
                     1.1*types[mode,t[:2]])
            return x["route"]["combined_score"]-penalty,x["route"]["combined_score"]
        winner=max(shortlist,key=order)
        w=winner["weapons"]; n=candidate_names(w); mode=g["mode"]
        pairs[mode,n[:2]]+=1;trio[mode,n]+=1
        for j,name in enumerate(n):slots[mode,j,name]+=1
        types[mode,tuple(k["type"] for k in w["pieces"][:2])]+=1
        result[i]=winner
    return result
