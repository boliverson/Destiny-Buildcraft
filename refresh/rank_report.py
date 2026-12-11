"""Turn a fresh Bungie capture into manual build cards without another ranking engine."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_choices
from diagnostics import RankProgress
from gear_pins import PinUnavailable, TARGET_FOCUSES, validate
import dim_handoff
import public_art
from preview_recipes import preview_recipes
from inventory import Inventory, load_inventory
import explore_memo
from manifest_subset import shared_public_subset
from manifest_cache import public_manifest
import pve_pairing, pvp_fit
import render_report as report
import shortlist
import vault_build_guard

CLASSES = ("Hunter", "Titan", "Warlock")
SUBS = ("Solar", "Arc", "Void", "Stasis", "Strand", "Prismatic")
MODES = ("pve", "pvp", "both")

WEAPON_SLOTS = {"KineticSlot": "Kinetic", "Energy": "Energy", "Power": "Heavy"}
ARMOR_SLOTS = {"Helmet": "Helmet", "Gauntlets": "Arms", "Chest Armor": "Chest", "Leg Armor": "Legs", "Class Item": "Class item"}
PRIORITIES = {"survival": "Health and Class", "dps": "Weapons and Super",
              "orbs": "Grenade and Class", "duels": "Weapons and Health",
              "control": "Grenade and Class", "mobility": "Class and Weapons"}


def element_note(guns, subclass, mode):
    if subclass not in shortlist.ELEMENTS:
        return "Prismatic has no single matching element. Weapons are picked for this setup’s role."
    if mode=="PvP":
        return "PvP favors range, handling and weapon pairing over a damage-type match."
    anchors=[w for w in guns if w["element"]==subclass and w["ammo"] in ("primary","special")]
    anchors.sort(key=lambda w:w["ammo"]!="primary")
    if anchors:
        anchor=anchors[0]
        cues=[p["name"] for p in anchor.get("perk_cues",[]) if p["selected"] and
              p["name"].casefold().removeprefix("enhanced ") in shortlist.ELEMENT_PERKS[subclass]]
        bonus=f" with {', '.join(cues[:2])}" if cues else ""
        note=f"{anchor['name']}{bonus} gives this build a {subclass} option for matching-element triggers."
    else:
        note=f"No {subclass} Primary or Special in this setup. It is not built around matching weapon final blows."
    off=next((w for w in guns if w["exotic"] and w["element"] and w["element"]!=subclass),None)
    if off:
        fit=off.get("exotic_fit",{})
        why="not a subclass match; no matching-element benefit assumed"
        if fit.get("base_points") and fit.get("role"):
            why=fit["role"].rstrip(".")
        note+=f" Off-element Exotic: {off['name']} ({off['element']}) · {why}."
    return note


GOAL_NAMES={"survival":"survivability","dps":"boss damage","orbs":"Orb generation",
            "duels":"duels","control":"zone control","mobility":"mobility"}

def target_element_explanation(comparison,subclass,candidate):
    element,weapon=comparison["element"],comparison["weapon"]
    state=comparison["comparison"]
    if state=="ahead":
        fit=f"This setup ranked higher overall than the best {element} setup evaluated with your pinned gear."
        if (edge:=comparison.get("edge")) in GOAL_NAMES:
            fit+=f" Its biggest estimated edge was {GOAL_NAMES[edge]}."
    elif state=="tied":
        fit=f"This setup tied the best evaluated {element} setup with your pinned gear. The ranker didn’t find a clear winner."
    else:
        fit=f"No complete {element} setup made the shortlist with your pinned gear."
    route=candidate["route"]
    # An actual selected aspect's documented effect, not a guessed interaction
    # with the pinned weapon or a claim that one stat caused the win.
    aspect=next((a for a in route["aspects"] if a.get("fit")),None)
    if aspect:
        effect=aspect["fit"].split(". ",1)[0].rstrip(".")
        if len(effect)<=130:fit+=f" {aspect['name']}: {effect}."
    article="an" if element=="Arc" else "a"
    return {"title":f"Why {subclass} with {article} {element} weapon?",
            "text":f"{fit} {weapon} stays {element}; it won’t count as {subclass} weapon damage."}


def recipe(group, candidate, player, variant=None, role="performance"):
    route, armor, weapons = (candidate[k] for k in ("route", "armor", "weapons"))
    guns, pieces = weapons["pieces"], armor["pieces"]
    if len(guns) != 3 or len(pieces) != 5:
        raise ValueError("Incomplete eight-slot recommendation.")
    mode, subclass, focus = (group[k] for k in ("mode", "subclass", "focus"))
    focus_label = report.FOCUSES[mode][(shortlist.PVP if mode == "PvP" else shortlist.FOCUSES).index(focus)]
    aspects = [a["name"] for a in route["aspects"]]
    name = f"{subclass} {focus_label.lower()} · {guns[-1 if focus == 'dps' else 0]['name']}"
    if variant:
        name = variant
    armor_text = "; ".join(f"{ARMOR_SLOTS[p['slot']]}: {p['name']}" for p in pieces)
    weapon_text = "; ".join(f"{WEAPON_SLOTS[p['slot']]}: {p['name']}" for p in guns)
    setup = f"{route['super']['name']}; {route['grenade']}. Aspects: {' + '.join(aspects)}."
    tree = report.CATALOG["classes"][player][subclass]
    requirement = route.get("class_ability_requirement", "")
    abilities = [x["name"] if isinstance(x,dict) else x for x in tree["class_abilities"]]
    melees = [x["name"] if isinstance(x,dict) else x for x in tree["melees"]]
    if requirement:
        setup += " " + requirement
    elif abilities:
        setup += " Suggested class ability: " + abilities[0] + "."
    if melees:
        named = next((x for x in melees if x in " ".join(a["fit"] for a in route["aspects"] if a.get("fit"))),melees[0])
        setup += " Suggested melee: " + named + "."
    tradeoff = "Estimated scenario fit, not measured DPS or match performance."
    missing = [p["name"] for p in [*guns, *pieces] if p["availability"] != "exported"]
    if missing:
        tradeoff += " Check Collections or ownership for " + ", ".join(missing) + "."
    b = dict(name=name[:110], mode=mode, subclass=subclass, focus=focus_label, setup=setup, armor=armor_text, weapons=weapon_text,
             armor_copies=[p["identify"] for p in pieces], weapon_copies=[p["identify"] for p in guns],
             recommendation_role=role, tradeoff=tradeoff,
             weapon_elements={dim_handoff.SLOT_LABELS[w["slot"]]:w["element"] for w in guns if w["element"]},
             element_fit_note=element_note(guns, subclass, mode),
             mods=f"Prioritize {PRIORITIES[focus]}. Unmodded base stats are not verified.",
             armor_sets=armor["armor_sets"], armor_mods=route["armor_mods"],
             subclass_fit={"class":player, "super":route["super"]["name"], "grenade":route["grenade"],
                           "aspects":aspects, "fragment_slots":route["fragment_slots"],
                           "fragments":[{"name":f["name"],"effect":f["effect"]} for f in route["fragments"]],
                           "why":(" ".join(a["fit"] for a in route["aspects"] if a.get("fit"))[:580]
                                  or "Use the listed Aspects for the stated goal."),
                           "swap_note":"Recheck triggers if you change a Fragment.",
                           "availability":"Check subclass, ability and Fragment unlocks in Destiny."})
    if changes:=[{"slot": WEAPON_SLOTS[w["slot"]], "name": w["name"], "picks": w["native_weapon_changes"]}
                 for w in guns if w.get("native_weapon_changes")]:
        b["native_weapon_changes"] = changes
    if mode == "PvE":
        pairing = pve_pairing.explanation(armor,guns,focus,route.get("context", ()))
        if pairing:
            b["element_fit_note"] += " " + pairing
    if priority:=armor.get("armor_preference"):
        notes=[]
        if priority["has_stats"]:
            high=priority["over_100"]
            if high:
                notes.append(f"{len(high)} armor {('stat' if len(high)==1 else 'stats')} over 100: {', '.join(high)}.")
            else:
                notes.append("No confirmed armor stats over 100.")
        if priority["masterworked"]:
            n=priority["masterworked"]
            notes.append(f"{n} of 5 armor pieces marked Masterworked by Bungie.")
        if weapon_count:=sum(g.get("masterworked") is True for g in guns):
            notes.append(f"{weapon_count} of 3 weapons marked Masterworked by Bungie.")
        if notes:
            b["armor_sets"]={**b["armor_sets"],"note":b["armor_sets"]["note"]+" "+" ".join(notes)}
    if variant:
        b["variant"] = variant
    if mode == "PvP":
        fit = group["pvp_fit"]
        b["pvp_map"] = fit["map_fit"]
        b["pvp_why"] = pvp_fit.reason(focus, fit["distance"], guns, None)
        b["situations"] = [fit["map_fit"]]
        if note:=route.get("pvp_synergy"):
            b["pvp_why"]=(b["pvp_why"]+" "+note)[:450]
        b["rotation"] = b["pvp_why"]
        b["artifact"] = {"status":"unknown","picks":[],"fallback":"No Artifact effect assumed in PvP."}
    else:
        b["rotation"] = {
            "survival": f"Use {route['grenade']} from cover. Trigger the listed protection before crossing open ground.",
            "dps": f"Use {route['super']['name']} if it can reach the target. Use {guns[-1]['name']} in the damage window when ammo and range allow.",
            "orbs": "Use the listed Siphon on matching rapid kills. If using Reaper, cast your class ability then land a weapon kill.",
        }[focus]
        opts = route.get("artifact_options", [])
        b["artifact"] = ({"name":opts[0]["name"],"status":"conditional","picks":opts[0]["picks"],
                          "fallback":"Verify the Artifact and unlocks. Use the same core setup if a pick is unavailable."}
                         if opts and len(opts[0]["picks"]) == 7 else
                         {"status":"unknown","picks":[],"fallback":"No verified Artifact allocation. Use the gear and subclass loop without it."})
    return b


def fingerprint(row):
    return tuple(p["identify"] for kind in ("armor", "weapons") for p in row[kind]["pieces"])


def weapon_exotic(candidate):
    return next((w for w in candidate["weapons"]["pieces"] if w["exotic"]),None)


def weapon_comparison(best, peer, group, shown):
    exotic=weapon_exotic(best) or weapon_exotic(peer)
    slot=WEAPON_SLOTS[exotic["slot"]]
    is_default=weapon_exotic(best) is not None
    non_exotic=peer if is_default else best
    index=list(WEAPON_SLOTS).index(exotic["slot"])
    opponent=non_exotic["weapons"]["pieces"][index]["name"]
    if is_default:
        opening=f"The default uses {exotic['name']} ({slot}). Its full build ranked ahead of or tied the best no-Exotic-weapon setup, which used {opponent} there."
    else:
        opening=f"The default uses {opponent} ({slot}). Its full build ranked ahead of or tied the best evaluated build with {exotic['name']}."
    if group["mode"]=="PvP":
        reason="The estimate uses weapon stats, engagement range and weapon pairing; it does not model this Exotic’s unique effect in PvP."
    else:
        fit=exotic.get("exotic_fit",{})
        if fit.get("base_points") and fit.get("role"):
            reason=f"Exotic role: {fit['role']}. {fit.get('limitation','')}".strip()
        elif fit.get("role") and fit.get("limitation"):
            reason=f"No scenario bonus for the Exotic effect here. {fit['limitation']}"
        else:
            reason="The Exotic’s unique effect does not have a curated rating for this goal."
    close="A checked alternative is available for comparison." if shown else "The other setup is outside the range used for close alternatives."
    return " ".join((opening,reason,close))


def card_set(group, player, family):
    rec = group["recommendations"]
    best = rec.get("performance")
    if not best:
        return []
    main = recipe(group, best, player)
    mat = group.get("weapon_matrix") or {}
    routes = mat.get("routes", [])
    replacements = bool(mat.get("owned_replacement"))
    if len(routes) >= 2 and fingerprint(routes[-1 if replacements else 0]) == fingerprint(best):
        cards = []
        if replacements:
            main = recipe(group, routes[0], player, role="ready")
            old, new = next((a,b) for a,b in zip(best["weapons"]["pieces"], routes[0]["weapons"]["pieces"])
                            if a["availability"] != "exported")
            main["matrix_replacement_note"] = (f"{old['name']} was not in the snapshot. "
                f"{new['name']} fills the same slot but does not reproduce the Exotic effect.")
        for i, row in enumerate(routes):
            planned = replacements and i == len(routes)-1
            card = (main if i == 0 else recipe(group,row,player,
                main["name"][:63]+f" · {'Collections' if planned else 'Weapon mix '+str(i)}",
                "performance" if planned else "variety"))
            card.update(weapon_matrix_id=family, choice_label="Default weapons" if i == 0 else f"Weapon mix {i}",
                        choice_summary="Checked weapons for this setup.",
                        matrix_weapon_notes={p["slot"]:p["type"] for p in row["weapons"]["pieces"]})
            if i == 0:
                card["weapon_matrix_default"] = True
            if planned:
                card["weapon_matrix_planned"] = True
            cards.append(card)
        # A bad option must not discard the legal main build.
        try:
            build_choices.validate(cards)
        except ValueError:
            cards = [recipe(group, best, player)]
    else:
        cards = [main]
    already = {(tuple(c["armor_copies"]),tuple(c["weapon_copies"])) for c in cards}
    if ready := rec.get("ready"):
        if any(p["availability"] != "exported" for k in ("armor","weapons") for p in best[k]["pieces"]):
            if tuple(tuple(p["identify"] for p in ready[k]["pieces"]) for k in ("armor","weapons")) not in already:
                cards.append(recipe(group,ready,player,main["name"][:64]+" · Confirmed gear","ready"))
    if peer := group.get("weapon_rarity_peer"):
        close=best["route"]["combined_score"]-peer["route"]["combined_score"]<=shortlist.weapon_portfolio.FIT_MARGIN
        if close and tuple(tuple(p["identify"] for p in peer[k]["pieces"]) for k in ("armor","weapons")) not in already:
            exotic=weapon_exotic(peer)
            variant="Try "+exotic["name"] if exotic else "No Exotic weapon alternative"
            cards.append(recipe(group,peer,player,variant[:85],"variety"))
        # Use the same comparison across the radio variants. It describes the
        # default, not a made-up head-to-head for every legal combination.
        if best.get("weapons") and all(p["availability"]=="exported" for p in best["weapons"]["pieces"]):
            choice=weapon_comparison(best,peer,group,close)
            for card in cards:
                card["rank_exotic_note"]=choice
    return cards


def load_capture(capture, fixture_items=None, *, progress=None):
    progress = progress or RankProgress()
    progress.write("read_capture")
    definitions={}
    def read_definitions(source, snapshot):
        picked=shared_public_subset(source,snapshot,Path(cache_dir) if cache_dir else None)
        definitions.update(picked)
        return picked
    cache_dir = os.environ.get("BUILDCRAFT_PUBLIC_MANIFEST_CACHE")
    @contextmanager
    def tracked_source(url):
        progress.write("public_manifest")
        with public_manifest(url, Path(cache_dir)) as src:
            yield src
        progress.write("normalize_capture")

    source = tracked_source if cache_dir else None
    inv = load_inventory([capture], fixture_items, public_items_reader=read_definitions, public_items_source=source)
    if fixture_items is not None:
        definitions=json.loads(fixture_items.read_text())
    if not inv.provenance.get("handoff_eligible") and fixture_items is None:
        raise ValueError("Refresh the Bungie capture first.")
    return inv,definitions


def owned_gear_catalog(capture, fixture_items=None, *, progress=None):
    inv,definitions=load_capture(capture,fixture_items,progress=progress)
    if progress:
        progress.write("build_cards")
    grouped={}
    for kind,slots in (("weapon",WEAPON_SLOTS),("armor",ARMOR_SLOTS)):
        for row in inv.rows.get(kind,[]):
            name=row["Name"]
            cls="" if kind=="weapon" else row.get("Equippable","")
            slot=slots.get(row.get("Category") if kind=="weapon" else shortlist.armor_slot(row))
            if not slot or len(name)>120:continue
            item=grouped.setdefault((kind,name,cls),{"kind":kind,"name":name,"class":cls,"slots":set(),"elements":set(),
                 "locations":set(),"types":set(),"copies":0,"icon":""})
            if kind=="weapon" and isinstance(row.get("Type"),str) and 0<len(row["Type"])<=48:
                item["types"].add(row["Type"])
            owner=row.get("Owner")
            if owner in (*CLASSES,"Vault"):item["locations"].add(owner)
            item["slots"].add(slot)
            if row.get("Element"):item["elements"].add(row["Element"])
            item["copies"]+=1
            icon=definitions.get(row.get("Hash"),{}).get("displayProperties",{}).get("icon")
            if not item["icon"] and isinstance(icon,str) and public_art.ICON_PATH.fullmatch(icon):
                item["icon"]=icon
    values=sorted(grouped.values(),key=lambda r:(r["kind"],r["name"].casefold(),r["class"]))
    for item in values:
        for field in ("slots","elements","locations","types"):item[field]=sorted(item[field])
    return {"capturedAt":inv.provenance["captured_at"],"items":values}


def generate(capture, player, subclass, mode, *, weapon='', armor='', armor_class='', target_focus='', fixture_items=None, include_art=True, art_fetch=public_art.thumbnails, progress=None, gear_links=False, pvp_cache=None, preparation=None):
    progress = progress or RankProgress()
    started=monotonic()
    automatic=(player,subclass)==("auto","auto") and mode in TARGET_FOCUSES
    if not automatic and (player not in CLASSES or subclass not in (*SUBS, "all") or mode not in MODES):
        raise ValueError("Choose a class, subclass, and mode.")
    if target_focus and (not automatic or target_focus not in TARGET_FOCUSES[mode]):
        raise ValueError("Choose a focus for this Target mode.")
    goal=target_focus or "all"
    requested_player,requested_subclass=player,subclass
    prepared = explore_memo.prepared_inventory(preparation) if preparation is not None and fixture_items is None else None
    if prepared is not None:
        progress.write("reuse_inventory")
        rows, provenance, definitions = prepared
        inv = Inventory(rows, provenance=provenance)
    else:
        inv,definitions = load_capture(capture, fixture_items, progress=progress)
        if preparation is not None and fixture_items is None:
            preparation["inventory"] = {"rows": inv.rows, "provenance": inv.provenance,
                                        "definitions": explore_memo.public_gear_metadata(definitions)}
            # Use the same metadata shape on a cold and warm run.
            definitions = preparation["inventory"]["definitions"]
    progress.write("find_pins")
    pins = {"weapon": validate(weapon), "armor": validate(armor)}
    anchored=any(pins.values())
    if anchored and (subclass=="all" or mode=="both"):
        raise ValueError("Choose a single subclass and either PvE or PvP.")
    keys = {kind:shortlist.exotic_pool.key(name) for kind,name in pins.items()}
    if automatic:
        if not anchored or armor_class not in ("",*CLASSES) or armor_class and not keys["armor"]:
            raise ValueError("Choose owned gear for automatic Target.")
        classes=inv.provenance["character_classes"]
        preferred=inv.provenance.get("preferred_class") or classes[0]
        if keys["armor"]:
            matching={r.get("Equippable") for r in inv.rows["armor"]
                      if shortlist.exotic_pool.key(r["Name"])==keys["armor"]} & set(classes)
            if armor_class:
                matching &= {armor_class}
            if not matching:
                raise PinUnavailable("PIN_ARMOR_UNKNOWN")
            player=preferred if preferred in matching else next(cls for cls in classes if cls in matching)
        else:
            player=preferred
        subclass="all"
    elif armor_class:
        raise ValueError("Armor class hint is only available for automatic Target.")
    for kind, key in keys.items():
        if not key:
            continue
        rows = [r for r in inv.rows.get(kind, []) if shortlist.exotic_pool.key(r["Name"]) == key]
        if kind == "armor":
            slots = {shortlist.armor_slot(r) for r in rows if r.get("Equippable")==player} & set(ARMOR_SLOTS)
        else:
            slots = {r.get("Category") for r in rows if (r.get("Ammo") or "").lower() in ("primary", "special", "heavy")} & set(WEAPON_SLOTS)
        if not slots:
            raise PinUnavailable("PIN_"+kind.upper()+"_UNKNOWN")
        if len(slots) != 1:
            raise PinUnavailable("PIN_GEAR_AMBIGUOUS")
    options=[str(capture),"--class",player,"--subclass",subclass,"--mode",mode,
             "--owned-exotics-only","--require-weapon="+keys["weapon"]]
    options += ["--weapon-variety","best-fit"] if anchored else ["--weapon-matrix"]
    if automatic: options += ["--beam","72","--focus",goal]
    progress.write("rank_candidates")
    ranked = shortlist.rank(options,inventory_override=inv,required_armor=keys["armor"],balanced=anchored,target_pvp=automatic and mode=="pvp",prefer_armor_shape=True,pvp_cache=pvp_cache)
    progress.write("build_cards")
    if anchored:
        winner=ranked.get("all_rounder")
        cards=[]
        if winner:
            group,best=winner
            card=recipe(group,best,player)
            if automatic and (comparison:=ranked.get("pinned_element_comparison")):
                card["target_element_reason"]=target_element_explanation(comparison,group["subclass"],best)
            label="Best all-rounder" if goal=="all" else card["focus"]
            card.update(name=f"{group['subclass']} {player} · {label}",balanced_fit=(goal=="all"))
            if goal=="all":
                reason=("Balances boss damage, survivability and orb generation."
                        if mode=="pve" else "Balances duels, zone control and mobility.")
            else:
                reason={
                    "survival":"Prioritizes staying alive, including health, protection and repeatable defensive abilities.",
                    "dps":"Prioritizes boss-window damage from weapons, Super and applicable bonuses.",
                    "orbs":"Prioritizes repeatable Orb generation and the abilities that support it.",
                    "duels":"Prioritizes winning gunfights at useful range, with modeled time to kill when evidence is available.",
                    "control":"Prioritizes holding lanes and zones, including survivability and ability uptime.",
                    "mobility":"Prioritizes moving between cover and resetting fights, including handling and class ability uptime.",
                }[goal]
            card["tradeoff"]=reason+" Best estimated fit among evaluated complete setups, not a measured result."
            if automatic and mode=="pvp":
                weights=shortlist.wweights(group["focus"],group["subclass"])
                priorities=sorted(weights,key=weights.get,reverse=True)[:3]
                pieces=best["armor"]["pieces"]
                known={stat:sum(p["shown"][stat] for p in pieces) for stat in priorities
                       if all(p["shown"].get(stat) is not None for p in pieces)}
                card["mods"]="Prioritize "+", ".join(priorities)+"."
                if known:
                    card["mods"]+=" Bungie shown totals: "+", ".join(f"{stat} {n}" for stat,n in known.items())+". These can include current mods; unmodded totals are not verified."
                else:
                    card["mods"]+=" Bungie did not supply a complete stat breakdown for these priorities."
                benchmarks=[]
                for gun in best["weapons"]["pieces"]:
                    perf=gun.get("performance")
                    if not perf or "optimal_s" not in perf:continue
                    benchmarks.append({"label":gun["name"],"mode":"PvP","result":
                       f"{perf['optimal_s']:.3f}s optimal / {perf['body_s']:.3f}s body-only at {perf['target_hp']} health + shields. "+perf["assumptions"]})
                if not benchmarks:
                    benchmarks=[{"label":"Time to kill","mode":"PvP","result":"No matched weapon frame benchmark for this setup. Estimated weapon fit uses range, handling and pairing instead."}]
                card["weapon_performance"]=benchmarks
            elif not automatic:
                card["mods"]="Follow the slot-by-slot mod recommendations. Check unlocks and sockets in Destiny."
            cards=[card]
    else:
        cards = [card for i,g in enumerate(ranked["groups"]) for card in card_set(g,player,f"v44-{i}")]
    if not cards and any(pins.values()):
        raise PinUnavailable("PIN_NO_BUILD")
    if not cards:
        raise ValueError("No complete build could be ranked for this inventory.")
    captured = inv.provenance["captured_at"]
    counts = ranked["inventory_counts"]
    resolved=cards[0]["subclass"] if automatic else subclass
    title = f"All subclasses · {player}" if resolved == "all" else f"{resolved} {player}"
    d = {"title":f"{title} · Build Around Gear" if any(pins.values()) else f"{title} · Fresh Bungie builds",
         "summary":f"Ranked {counts['weapon']} weapon copies and {counts['armor']} armor pieces from the current Bungie capture. These are estimated fits, not play-tested winners.",
         "start_here":"Choose weapons and review Build details. Equip manually in Destiny. Only Exotics found in this capture are considered.",
         "builds":cards, "private_inventory":True, "inventory_source":inv.provenance,
         "vault_review":{"items":[], "scope":"Read-only Bungie review. Exact copies used by these builds are held. No clear recommendations."}}
    progress.write("validate_report")
    guard = vault_build_guard.build_guard(d,inv.rows)
    if not guard.complete:
        d["vault_review"]["scope"] += " Some exact matches could not be verified; keep all uncertain copies."
    report.validate(d)
    progress.write("equip_preview")
    art_by, ids=dim_handoff.make_index(inv.rows)
    images, planned = {}, {}
    preview = preview_recipes(sorted(cards, key=report.display_order), art_by, ids, definitions)
    if gear_links:
        # Paths come from the public definitions already needed for the snapshot.
        # No image HTTP calls, no raw copy IDs in this field.
        planned=public_art.requests_for(cards,art_by,definitions,limit=512)
    elif include_art and monotonic()-started<67:
        progress.write("gear_art")
        planned=public_art.requests_for(cards,art_by,definitions)
        images=art_fetch(planned)
    progress.write("render_report")
    with TemporaryDirectory() as folder:
        path = Path(folder)/"report.html"
        report.html_report(d,path,protection=guard,hosted=True,art_by=art_by,art_images=images,preview_markers=True)
        return {"capturedAt":captured,"weapons":counts["weapon"],"armor":counts["armor"],
                "pins":pins,"balancedFit":anchored, **({"targetFocus":goal} if automatic else {}), "builds":len(cards),"playerClass":requested_player,"subclass":requested_subclass,"resolvedClass":player,"resolvedSubclass":resolved,"mode":mode,"html":path.read_text(),"equipPreview":preview,
                "subclasses": [name for name in SUBS if any(card["subclass"] == name for card in cards)],
                "gearArt": {"included": len(images), "requested": len(planned)},
                **({"gearIcons": planned} if gear_links else {})}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    parser.add_argument("player",choices=(*CLASSES,"auto"))
    parser.add_argument("subclass",choices=(*SUBS, "all","auto"))
    parser.add_argument("mode",choices=MODES)
    parser.add_argument("--catalog",action="store_true")
    parser.add_argument("--gear-links",action="store_true")
    parser.add_argument("--weapon",default="")
    parser.add_argument("--armor",default="")
    parser.add_argument("--armor-class",default="")
    parser.add_argument("--target-focus",default="")
    parser.add_argument("--progress-file",type=Path,help=argparse.SUPPRESS)
    parser.add_argument("--explore-memo",type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args()
    memo=explore_memo.read(args.explore_memo)
    pvp_cache=memo.get("pvp")
    if not isinstance(pvp_cache,dict):
        pvp_cache={}
        if args.explore_memo:
            memo["pvp"]=pvp_cache
    before_inventory=memo.get("inventory")
    before_pvp_keys=set(pvp_cache)
    progress=RankProgress(args.progress_file)
    try:
        try:
            result=owned_gear_catalog(args.capture,progress=progress) if args.catalog else generate(
                args.capture,args.player,args.subclass,args.mode,weapon=args.weapon,armor=args.armor,
                armor_class=args.armor_class,target_focus=args.target_focus,progress=progress,gear_links=args.gear_links,pvp_cache=pvp_cache,
                preparation=memo if args.explore_memo else None)
        except PinUnavailable as exc:
            result={"pinError":exc.code}
        progress.write("serialize_result")
        sys.stdout.write(json.dumps(result,separators=(",",":")))
        if memo.get("inventory") is not before_inventory or set(pvp_cache)!=before_pvp_keys:
            explore_memo.write(args.explore_memo,memo)
    except Exception as error:
        progress.write(progress.phase,error)
        raise
