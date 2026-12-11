"""Rank verified subclass plug combinations with conservative, trigger-aware heuristics."""
import functools, itertools, json, pathlib
import build_evidence, pve_pairing, pvp_synergy

ROOT = pathlib.Path(__file__).resolve().parents[1] / "references"
CATALOG = json.loads((ROOT / "subclass-index.json").read_text(encoding="utf-8"))
FOCUSES = ("survival", "dps", "orbs", "duels", "control", "mobility")
PURPOSE = {"Solar": ("Restoration", "restoration"), "Arc": ("Bolt Charge", "bolt_charge"),
           "Void": ("Void Overshield", "overshield"), "Stasis": ("Frost Armor", "frost"),
           "Strand": ("Woven Mail", "woven")}

def load_rules(filename, fragments=False):
    result = {}
    for line in (ROOT / filename).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        name, *parts = line.split("|")
        scope = parts.pop(0) if fragments else "b"
        needs, gives, weights, text = parts
        result[name] = (scope, tuple(frozenset(p.split("/")) for p in needs.split(",") if p),
                        frozenset(gives.split()), tuple(map(int, weights.split(","))), text)
    return result

FRAGMENTS = load_rules("fragment-rules.txt", True)
ASPECTS = load_rules("aspect-rules.txt")
PVP = FOCUSES[3:]
GRENADE_TAGS = {
    "Healing Grenade": {"restoration", "ally_buff"}, "Fusion Grenade": {"scorch", "solar_grenade", "light_ability"},
    "Solar Grenade": {"scorch", "solar_grenade", "light_ability"}, "Swarm Grenade": {"scorch", "solar_grenade", "light_ability"},
    "Incendiary Grenade": {"scorch", "solar_grenade", "light_ability"},
    "Storm Grenade": {"arc_grenade", "light_ability"}, "Pulse Grenade": {"arc_grenade", "light_ability"},
    "Arcbolt Grenade": {"arc_grenade", "light_ability"}, "Vortex Grenade": {"void_grenade", "lingering_void", "light_ability"},
    "Magnetic Grenade": {"void_grenade", "light_ability"}, "Suppressor Grenade": {"void_grenade", "suppress", "light_ability"},
    "Duskfield Grenade": {"slow", "freeze", "dark_debuff", "stasis_grenade"},
    "Coldsnap Grenade": {"freeze", "dark_debuff", "stasis_grenade"}, "Glacier Grenade": {"crystal", "stasis_grenade"},
    "Shatter Grenade": {"stasis_grenade"},
    "Shackle Grenade": {"suspend", "dark_debuff"}, "Threadling Grenade": {"threadlings"},
    "Grapple": set(),
}
GRENADE_PRIORITY = {
    "Solar": ("Healing Grenade", "Fusion Grenade", "Solar Grenade"),
    "Arc": ("Pulse Grenade", "Arcbolt Grenade", "Storm Grenade"),
    "Void": ("Vortex Grenade", "Suppressor Grenade", "Magnetic Grenade"),
    "Stasis": ("Duskfield Grenade", "Coldsnap Grenade", "Glacier Grenade", "Shatter Grenade"),
    "Strand": ("Shackle Grenade", "Threadling Grenade", "Grapple"),
    "Prismatic": ("Healing Grenade", "Duskfield Grenade", "Vortex Grenade", "Magnetic Grenade",
                  "Shackle Grenade", "Pulse Grenade", "Arcbolt Grenade", "Threadling Grenade", "Swarm Grenade",
                  "Storm Grenade", "Glacier Grenade", "Coldsnap Grenade"),
}
SUPER_DPS = {"Golden Gun: Marksman": 5, "Blade Barrage": 4, "Twilight Arsenal": 5,
             "Nova Bomb: Cataclysm": 5, "Gathering Storm": 5, "Needlestorm": 4, "Silence and Squall": 3,
             "Thundercrash": 3, "Chaos Reach": 3}
SUPER_CLOSE = {"Thundercrash", "Fists of Havoc", "Bladefury", "Silkstrike", "Glacial Quake", "Arc Staff"}
STAT_WEIGHTS = {
    "survival": {"Health": .12, "Class": .065}, "dps": {"Weapons": .12, "Super": .1, "Grenade": .035},
    "orbs": {"Super": .09, "Grenade": .055, "Melee": .045},
    "duels": {"Weapons": .13, "Health": .10, "Class": .07}, "control": {"Grenade": .11, "Class": .10, "Health": .06},
    "mobility": {"Class": .15, "Health": .05},
}
ORB_ARMOR = {"Crystocrene"}
PRECISION_TYPES = {"Pulse Rifle", "Scout Rifle", "Sniper Rifle", "Hand Cannon", "Combat Bow", "Linear Fusion Rifle"}

def names(items): return {v["name"] for v in items}
def ready(needs, context): return all(g & context for g in needs)

def gear_data(armor, weapons, focus, encounter, distance):
    context = set(encounter)
    pvp = focus in PVP
    if not pvp:
        if "no_adds" not in context:
            context.update(("adds", "ability_kill", "melee_kill", "surrounded"))
            if armor["recognized_sets"].keys() & ORB_ARMOR or focus == "orbs":
                context.add("orb")  # orb focus assumes matching Siphon/Reaper; surfaced in output.
        if "team_weaken" in context:
            context.add("weaken")
    if distance != "ranged" or focus != "dps":
        context.add("melee_hit")
    if focus in ("duels", "control", "mobility"):
        context.add("sprint")
    ex = next((p["name"] for p in armor["pieces"] if p["exotic"]), "")
    for w in weapons["pieces"]:
        selected = {p["name"].casefold().removeprefix("enhanced ") for p in w["perk_cues"] if p["selected"]}
        if "attrition orbs" in selected and not pvp:
            context.add("orb")
        if w["type"] in PRECISION_TYPES and w["ammo"] != "heavy":
            context.add("precision")
        if pvp:
            continue
        if w["element"] == "Solar" and w["ammo"] != "heavy" and "adds" in context:
            context.add("solar_kill")
        if w["element"] == "Arc" and w["ammo"] != "primary":
            context.add("arc_special")
        if "chill clip" in selected and w["ammo"] != "primary":
            context.update(("slow", "dark_debuff"))
        if "slice" in selected:
            context.update(("sever", "dark_debuff"))
        if w["name"].casefold() == build_evidence.KEY_WEAPON.casefold():
            context.add("scorch")  # Impact/explosion trigger; no kill required.
        if ("incandescent" in selected or w["name"]=="Sunshot") and "adds" in context:
            context.add("scorch")
        if "headstone" in selected and "adds" in context:
            context.add("crystal")
    if pvp:
        return frozenset(context & {"sprint", "precision"}), ex
    return frozenset(context), ex

def aspect_score(aspects, focus, context):
    marks = {}
    for _ in aspects:
        for a in aspects:
            rule = ASPECTS.get(a["name"])
            if not rule or a["name"] in marks:
                continue
            _, req, out, weights, desc = rule
            if ready(req, context):
                context.update(out)
                marks[a["name"]] = (weights[FOCUSES.index(focus)], desc)
    return sum(v[0] for v in marks.values()), [
        {**a, "fit": marks.get(a["name"], (0, "Effect not scored for this situation; verify in game."))[1]}
        for a in aspects
    ]

def fragment_score(frag, sub, super_, focus, context):
    weights = STAT_WEIGHTS[focus]
    stat_bias = sum(weights.get(k, 0) * n for k, n in frag["stats"].items())
    name = frag["name"]
    def stat_only():
        detail = ", ".join(f"{v:+d} {k}" for k,v in frag["stats"].items())
        if focus in PVP and stat_bias>0 and detail:
            return round(stat_bias,2), {**frag, "effect": f"{detail}. Ranked on listed stats only; the perk effect is not assumed in this playlist.", "contribution": round(stat_bias,2), "stat_only": True}, set()
        return 0, None, set()
    if name == "Facet of Mending" and "enhanced_devour" in context and "ability_kill" in context and "grenade_kill" in context:
        # Same grenade final blow already starts or refreshes the healing loop.
        # A curated niche case (e.g. team healing) requires separate evidence.
        return 0, None, set()
    if name not in FRAGMENTS:
        return stat_only()
    scope, needs, out, weights, desc = FRAGMENTS[name]
    if (focus in PVP and scope != "b") or not ready(needs, context):
        return stat_only()
    score = weights[FOCUSES.index(focus)]
    if name == "Facet of Purpose":
        benefit, signal = PURPOSE[super_["element"]]
        desc = f"Orb pickup grants {benefit} with a {super_['element']} Super; it does not create an orb."
        out = {signal}
        if signal == "bolt_charge": score *= .25
    if name == "Facet of Dominance":
        if "void_grenade" not in context and "arc_grenade" in context: score *= .55 if focus == "dps" else .85
        out = {"weaken"} if "void_grenade" in context else {"jolt"}
    if name in ("Echo of Undermining", "Facet of Dominance") and "team_weaken" in context and focus == "dps":
        score *= .26
    if name == "Facet of Generosity" and "solo" in context:
        return 0, None, set()
    if out & context & {"devour", "radiant", "woven", "weaken", "overshield"}:
        score *= .44  # overlapping sources can add uptime, not another copy of the buff.
    val = round(score+stat_bias, 2)
    return (val, {**frag, "effect": desc, "contribution": val}, out) if val > 0 else (0, None, set())

def pick_fragments(pool, aspects, sub, super_, focus, seeded, *, score_cache=None):
    context = set(seeded)
    slots = sum(a["slots"] for a in aspects)
    available = [f for f in pool if f["name"] in FRAGMENTS or focus in PVP]
    used, weak_swap, contributions = [], None, 0
    for _ in range(slots):
        # The fragment catalog and focus are fixed for this advice calculation.
        # Only the current trigger set and Super element affect these scores.
        trigger_context = frozenset(context)
        def grade(f):
            if score_cache is None:
                return fragment_score(f, sub, super_, focus, trigger_context)
            key = (f["name"], super_["element"] if f["name"] == "Facet of Purpose" else None, trigger_context)
            if key not in score_cache:
                score_cache[key] = fragment_score(f, sub, super_, focus, trigger_context)
            return score_cache[key]
        offered = sorted((grade(f) for f in available),
                         key=lambda v: (v[0], v[1]["name"] if v[1] else ""), reverse=True)
        if not offered or not offered[0][1]:
            break
        score, pick, out = offered[0]
        # The compared same-budget swap replaces only the final pick, so no later pick depends on it.
        weak_swap = {"replace": pick["name"], **offered[1][1]} if len(offered) > 1 and offered[1][1] else None
        used.append(dict(pick) if score_cache is not None else pick)
        context.update(out)
        contributions += score
        available = [f for f in available if f["name"] != pick["name"]]
    return contributions, used, weak_swap, context

@functools.lru_cache(maxsize=1024)
def advise(cls, sub, focus, tags, exotic, distance, super_element, confirmed, required_super="", weapon_names=(), required_grenade="", fixed=None):
    tree = CATALOG["classes"][cls][sub]
    pvp = focus in PVP
    cx = set(tags)
    supers = [s for s in tree["supers"] if (not super_element or s["element"] == super_element) and (not required_super or s["name"].casefold()==required_super.casefold())]
    allowed = {s.casefold() for s in confirmed}
    pool = [f for f in tree["fragments"] if not allowed or f["name"].casefold() in allowed]
    grenades = {x["name"] for x in tree["grenades"]}
    chosen = [n for n in GRENADE_PRIORITY[sub] if n in grenades]
    grenades = chosen or sorted(grenades)
    # Preserve exotic-locked ability requirements instead of silently optimizing them away.
    if exotic == "Cyrtarachne's Facade":
        grapples=[n for n in CATALOG["classes"][cls][sub]["grenades"] if n["name"]=="Grapple"]
        grenades=[n["name"] for n in grapples]
    if exotic == "Renewal Grasps": grenades = [g for g in grenades if g == "Duskfield Grenade"]
    if exotic == "Osmiomancy Gloves": grenades = [g for g in grenades if g == "Coldsnap Grenade"]
    if required_grenade: grenades = [g for g in grenades if g.casefold()==required_grenade.casefold()]
    if exotic == "Celestial Nighthawk": supers = [s for s in supers if s["name"] == "Golden Gun: Marksman"]
    if exotic == "Cuirass of the Falling Star": supers = [s for s in supers if s["name"] == "Thundercrash"]
    if exotic == "Phoenix Protocol": supers = [s for s in supers if s["name"] == build_evidence.WELL]
    if exotic == "Wormhusk Crown": cx.add("dodge_recovery")
    if fixed:
        fixed_super, fixed_grenade, fixed_aspects, fixed_fragments = fixed
        supers = [s for s in supers if s["name"]==fixed_super]
        grenades = [g for g in grenades if g==fixed_grenade]
    options = []
    scores, fragment_sets = {}, {}
    for pair, super_, grenade in itertools.product(itertools.combinations(tree["aspects"], 2), supers, grenades):
        if fixed and tuple(a["name"] for a in pair)!=fixed_aspects:
            continue
        if exotic == "Omnioculus" and not pvp and "Trapper's Ambush" in names(tree["aspects"]) and "Trapper's Ambush" not in names(pair):
            continue
        context = set(cx)
        if exotic == "Mask of Fealty" and not pvp and "adds" in cx and "Withering Blade" in names(tree["melees"]):
            context.add("crystal")  # Conditional on the melee setup and its required trigger.
        traits = GRENADE_TAGS.get(grenade, set())
        context.update(traits if not pvp else traits & {"slow"})
        if "no_adds" in context:
            context.difference_update({"freeze", "suspend", "suppress", "slow", "dark_debuff"})
        if grenade not in ("Healing Grenade","Grapple"):
            context.add("grenade_hit")
            if "adds" in context:
                context.add("grenade_kill")
                if "solar_grenade" in traits: context.add("solar_kill")
        if grenade == "Healing Grenade":
            context.discard("grenade_kill")
        if exotic == "Renewal Grasps" and not pvp: context.add("frost")
        if exotic == "Cyrtarachne's Facade" and not pvp and grenade=="Grapple":context.add("woven")
        a_score, aspects = aspect_score(pair, focus, context)
        slots = sum(a["slots"] for a in pair)
        fragment_key = (slots, super_["element"], frozenset(context))
        if fixed:
            f_score, picks, swap, active = 0, [], None, set(context)
            known={f["name"]:f for f in pool}
            if len(fixed_fragments)>slots or any(f not in known for f in fixed_fragments):
                continue
            for name in fixed_fragments:
                points, pick, signals = fragment_score(known[name],sub,super_,focus,active)
                f_score += points
                active.update(signals)
                if pick:
                    picks.append(pick)
        else:
            if fragment_key not in fragment_sets:
                fragment_sets[fragment_key] = pick_fragments(pool, pair, sub, super_, focus, context, score_cache=scores)
            f_score, picks, swap, active = fragment_sets[fragment_key]
        # Suppress add-dependent choices for an add-free boss and close supers at ranged bosses.
        s_score = SUPER_DPS.get(super_["name"], 0) - (6 if distance == "ranged" and super_["name"] in SUPER_CLOSE else 0) if focus == "dps" else 0
        if exotic in ("Celestial Nighthawk", "Cuirass of the Falling Star") and focus == "dps": s_score += 7
        if "restoration" in traits and focus == "survival": a_score += (3 if exotic == "Wormhusk Crown" else 5)
        if super_["name"] == build_evidence.WELL and not pvp and "fireteam" in context:
            s_score += {"dps":5,"survival":7,"orbs":2}[focus]
        s_score += build_evidence.exotic_fit(cls, sub, focus, super_["name"], exotic, weapon_names, context)
        score = round(a_score+f_score+s_score, 2)
        extras={}
        if exotic==build_evidence.ASSEMBLER:
            extras["class_ability_requirement"]="Use Healing Rift for team sustain; Phoenix Dive does not satisfy the Rift trigger."
        options.append((score, f_score, {**extras,
            "super": super_, "grenade": grenade, "aspects": aspects, "fragment_slots": slots,
            "fragments": picks, "alternate": swap, "fragment_score": round(f_score,2), "subclass_score": score,
            "fragment_availability": "limited to player-confirmed Fragment list" if allowed else "conditional: check Fragment unlocks",
            "other_ability_unlocks": "conditional: DIM does not confirm Aspects, Supers or ability unlocks",
            "context": sorted(active), "unscored_fragment_count": sum(f["name"] not in FRAGMENTS for f in pool),
        }))
    if not options:
        return None
    return max(options,key=lambda x:(x[0],x[1]))[2]

def rank(cls, sub, focus, armor_pool, weapon_pool, encounter, distance, super_element, confirmed, top, required_super="", candidate_filter=None, required_grenade="", *, pvp_interactions=False, ammo="normal"):
    candidates = []
    if not armor_pool or not weapon_pool:
        return candidates
    a_base, w_base = armor_pool[0]["score"], weapon_pool[0]["score"]
    encounter = set(encounter)
    if not {"solo","fireteam"} & encounter:
        encounter.add("fireteam" if focus == "dps" else "solo")
    if focus == "dps" and "add_heavy" not in encounter:
        encounter.add("no_adds")
    # Only the Solar Warlock Well interaction uses the exotic weapon name,
    # and there only the presence of One Thousand Voices can affect scoring.
    names = [tuple(sorted(p["name"] for p in w["pieces"] if p.get("exotic")
                          and p["name"].casefold() == build_evidence.KEY_WEAPON.casefold()))
             if (cls, sub) == ("Warlock", "Solar") and focus not in PVP else ()
             for w in weapon_pool]
    unlocks = tuple(confirmed)
    for ai, a in enumerate(armor_pool):
        for wi, w in enumerate(weapon_pool):
            tags, ex = gear_data(a,w,focus,encounter,distance)
            if w.get("interaction_only") and ex not in w["interaction_only"]:continue
            recipe = advise(cls,sub,focus,tags,ex,distance,super_element,unlocks,required_super,names[wi],required_grenade)
            if recipe and (candidate_filter is None or candidate_filter(a,w,recipe)):
                base = round((a["score"]-a_base)*.62+(w["score"]-w_base),2)
                if focus in pve_pairing.PVE:
                    base += pve_pairing.pickup_fit(a,w["pieces"],focus,encounter,ammo)
                if pvp_interactions:
                    points, note = pvp_synergy.fit(a, w, focus)
                    if note:
                        recipe = {**recipe, "pvp_synergy": note}
                        base = round(base + points, 2)
                candidates.append({"armor_index":ai,"weapon_index":wi,"gear_score_relative":base,
                                   "combined_score":round(base+.78*recipe["subclass_score"],2),**recipe})
    candidates.sort(key=lambda x:x["combined_score"],reverse=True)
    # Keep different weapon routes available instead of returning ten minor armor swaps.
    winners, used = [], set()
    for row in candidates:
        if row["weapon_index"] in used: continue
        used.add(row["weapon_index"])
        winners.append(row)
        if len(winners)>=top:break
    return winners
