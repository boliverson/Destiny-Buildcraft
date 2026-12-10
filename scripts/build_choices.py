"""Group reviewed full builds without merging gear or socket plans."""
from dim_handoff import SLOT_ALIASES, WEAPONS, intended_gear

RADIO_SLOTS={"KineticSlot":"Kinetic","Energy":"Energy","Power":"Heavy"}


def slot_copies(build):
    by={}
    for label in build.get("weapon_copies",[]):
        parts=label.split(" · ")
        if len(parts)<3:continue
        slot=next((k for k in WEAPONS if parts[2].casefold() in {a.casefold() for a in SLOT_ALIASES[k]}),None)
        if slot:
            if slot in by:raise ValueError("Only one exact weapon copy per slot is allowed in a weapon picker.")
            by[slot]=label
    if build.get("weapon_matrix_planned"):
        named=intended_gear(build,{})
        for label in build.get("weapon_copies",[]):
            if "assumed access" not in label.casefold():continue
            name=label.split(" · ",1)[0].strip()
            hits=[slot for slot in WEAPONS if named.get(slot)==(name,"collections") and slot not in by]
            if len(hits)==1:by[hits[0]]=label
    return by


def weapon_slot(builds,indexes):
    return builds[indexes[0]].get("weapon_pick_slot") if len(indexes)>1 else None

def scenario(build):
    return tuple(build.get(k) for k in ("mode", "subclass", "focus"))


def families(builds):
    """Return card indexes, primary first. Untagged legacy variants stay standalone."""
    roots = {scenario(b): i for i, b in enumerate(builds) if not b.get("variant")}
    matrices = {b["weapon_matrix_id"]: i for i,b in enumerate(builds) if b.get("weapon_matrix_default")}
    groups = {}
    for i, b in enumerate(builds):
        root = matrices.get(b["weapon_matrix_id"],i) if b.get("weapon_matrix_id") else roots.get(scenario(b), i) if b.get("choice_label") else i
        groups.setdefault(root, []).append(i)
    return {root: [root, *(i for i in indexes if i != root)] for root, indexes in groups.items()}


def tuple_for(b):
    lookup=slot_copies(b)
    if set(lookup)!=set(WEAPONS):raise ValueError("A matrix must name all three exact weapon copies.")
    return tuple(lookup[s].split(" · ",1)[0] for s in WEAPONS)

def validate_matrix(builds,root,indexes):
    main=builds[root]
    if not main.get("weapon_matrix_default") or len(indexes)>9 or len(indexes)<2:
        raise ValueError("A weapon matrix requires a default and up to eight checked alternatives.")
    values=set()
    seen_names=set()
    for i in indexes:
        b=builds[i]
        nm=b["name"][:80].casefold()
        if nm in seen_names:raise ValueError("Matrix setups must have distinct DIM names.")
        seen_names.add(nm)
        if (scenario(b)!=scenario(main) or b["setup"]!=main["setup"] or b.get("pvp_map")!=main.get("pvp_map")
                or b.get("subclass_fit")!=main.get("subclass_fit") or sorted(b.get("armor_copies",[]))!=sorted(main.get("armor_copies",[]))
                ):
            raise ValueError("Matrix choices may only change weapons and supporting weapon-dependent details.")
        missing=[x for x in b.get("weapon_copies",[]) if "assumed access" in x.casefold()]
        if ((len(missing)!=1 or i==root) if b.get("weapon_matrix_planned") else bool(missing)):
            raise ValueError("Only an explicit Collections alternative may have one unconfirmed weapon.")
        key=tuple_for(b)
        if key in values:raise ValueError("Repeated weapon tuple in matrix.")
        values.add(key)
    reached={tuple_for(main)}
    while True:
        across={v for v in values if any(sum(a!=b for a,b in zip(v,w))==1 for w in reached)}
        if across<=reached:break
        reached|=across
    if not values<=reached:raise ValueError("A weapon choice could not be reached from the default.")

def validate(builds):
    ids=[b["weapon_matrix_id"] for b in builds if b.get("weapon_matrix_default")]
    if len(ids)!=len(set(ids)):raise ValueError("Each weapon matrix needs exactly one default.")
    grouped = families(builds)
    for root, indexes in grouped.items():
        main = builds[root]
        if main.get("weapon_matrix_id"):
            validate_matrix(builds,root,indexes)
            continue
        labels = {main.get("choice_label", "Recommended setup").casefold()}
        if main.get("choice_label") and len(indexes) == 1:
            raise ValueError("A selectable variant needs a primary and at least two setups per choice group.")
        for i in indexes[1:]:
            b = builds[i]
            label = b["choice_label"].casefold()
            if label in labels:
                raise ValueError("Choice labels must be distinct within a build.")
            labels.add(label)
            if b["name"][:80].casefold() == main["name"][:80].casefold():
                raise ValueError("Give each selectable choice a distinct DIM name.")
            if not main.get("subclass_fit") or b.get("subclass_fit", {}).get("class") != main["subclass_fit"]["class"]:
                raise ValueError("A choice needs a full setup for the same class as its primary.")
        if len(indexes) > 5:
            raise ValueError("Use the primary and at most four selectable variants per build.")
        names = [builds[i]["name"][:80].casefold() for i in indexes]
        if len(set(names)) != len(names):
            raise ValueError("Choice names must remain distinct in DIM.")
        slot=weapon_slot(builds,indexes)
        if any("weapon_pick_slot" in builds[i] for i in indexes):
            if slot not in RADIO_SLOTS or any(builds[i].get("weapon_pick_slot")!=slot for i in indexes):
                raise ValueError("A weapon picker must use the same named slot across its options.")
            base=slot_copies(main)
            seen=set()
            for i in indexes:
                b=builds[i]; copies=slot_copies(b)
                if set(copies)!=set(WEAPONS) or "[assumed access]" in b["weapons"].casefold() or any(
                    copies[k]!=base.get(k) for k in WEAPONS if k!=slot
                ) or b["setup"]!=main["setup"] or b["subclass_fit"]!=main["subclass_fit"] or sorted(b.get("armor_copies",[]))!=sorted(main.get("armor_copies",[])):
                    raise ValueError("Weapon picks may only swap one slot; keep the verified class, armor and subclass setup fixed.")
                name=copies[slot].split(" · ",1)[0]
                if name in seen:
                    raise ValueError("Offer distinct guns in the weapon picker.")
                seen.add(name)
