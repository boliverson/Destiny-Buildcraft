"""Build server-only preview inputs from exact, unique Bungie copies."""
from dim_handoff import instance, intended_gear, numeric


def preview_recipes(cards, by, id_counts, manifest):
    recipes, definitions, weapon_settings = [], {}, []
    for card in cards:
        picks = []
        intended = intended_gear(card, by)
        for kind in ("weapon", "armor"):
            for label in card.get(kind + "_copies", ()):
                hits = by.get((kind, label), ())
                if len(hits) != 1:
                    continue
                row, slot = hits[0]
                iid, item_hash = instance(row), numeric(row.get("Hash"))
                if not iid or id_counts[iid] != 1 or not item_hash or not 0 < item_hash < 2**32:
                    continue
                name = row.get("Name")
                if intended.get(slot, (None,))[0] != name:
                    continue
                # Match the eight slots in the Site planner.
                shown = {"KineticSlot": "Kinetic", "Power": "Heavy", "Gauntlets": "Arms", "Chest Armor": "Chest", "Leg Armor": "Legs", "Class Item": "Class item"}.get(slot, slot)
                picks.append({"slot": shown, "hash": item_hash, "id": iid})
                raw = manifest.get(str(item_hash), {})
                tier = (raw.get("inventory") or {}).get("tierType")
                if type(tier) is not int or not 2 <= tier <= 6 or raw.get("itemType") != {"armor": 2, "weapon": 3}[kind]:
                    continue
                if raw.get("equippable") is not True or raw.get("allowActions") is not True:
                    continue
                definitions[str(item_hash)] = {
                    "name": name, "kind": kind, "bucket": (raw.get("equippingBlock") or {}).get("equipmentSlotTypeHash"),
                    "classType": raw.get("classType"), "exotic": tier == 6,
                    "nonTransferable": raw.get("nonTransferrable"),
                }
        recipes.append(picks if len(picks) == 8 else None)
        switches = []
        if len(picks) == 8:
            for weapon in card.get("native_weapon_changes", ()):
                exact = next((p for p in picks if p["slot"] == weapon["slot"]), None)
                if exact and definitions.get(str(exact["hash"]), {}).get("name") == weapon["name"]:
                    for change in weapon["picks"]:
                        switches.append({"slot": exact["slot"], "index": change["index"], "old": change["old"],
                                         "hash": change["hash"], "name": change["recommended"]})
        weapon_settings.append(switches)
    return {"recipes": recipes, "definitions": definitions,
            **({"weaponSettings": weapon_settings} if any(weapon_settings) else {})}
