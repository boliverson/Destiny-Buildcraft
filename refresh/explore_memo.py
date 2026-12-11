"""Private, bounded handoff between a rank request and its subprocess."""
import json
from datetime import datetime, timedelta, timezone

MAX_MEMO = 8 * 1024 * 1024


def read(path):
    if path is None:
        return {}
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_MEMO + 1)
        if len(raw) <= MAX_MEMO:
            value = json.loads(raw)
            if isinstance(value, dict):
                return value
    except (OSError, ValueError):
        pass
    return {}


def write(path, value):
    if path is not None and value:
        try:
            raw = json.dumps(value, separators=(",", ":")).encode()
            if len(raw) > MAX_MEMO and value.get("pvp"):
                # An unusually large capture must not disable the small PvP memo.
                raw = json.dumps({"pvp": value["pvp"]}, separators=(",", ":")).encode()
            if len(raw) <= MAX_MEMO:
                path.write_bytes(raw)
        except (OSError, ValueError, TypeError):
            pass


def prepared_inventory(memo):
    """Accept only fresh normalized rows produced by the rank subprocess."""
    value = memo.get("inventory")
    if not isinstance(value, dict):
        return None
    rows, provenance, definitions = (value.get(k) for k in ("rows", "provenance", "definitions"))
    if not all(isinstance(x, dict) for x in (rows, provenance, definitions)):
        return None
    if not all(isinstance(rows.get(kind), list) for kind in ("weapon", "armor")):
        return None
    if provenance.get("handoff_eligible") is not True:
        return None
    try:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(provenance["captured_at"])
    except (KeyError, TypeError, ValueError):
        return None
    if not timedelta(minutes=-5) <= age <= timedelta(days=1):
        return None
    return rows, provenance, definitions


def public_gear_metadata(definitions):
    """Retain just the Manifest fields that report art and exact equip need."""
    result = {}
    for h, item in definitions.items():
        if not isinstance(item, dict):
            continue
        kind = item.get("itemType")
        if kind not in (2, 3):
            continue
        display = item.get("displayProperties") or {}
        result[h] = {
            "itemType": kind, "displayProperties": {k: display.get(k) for k in ("name", "icon")},
            "inventory": {"tierType": (item.get("inventory") or {}).get("tierType")},
            "equippable": item.get("equippable"), "allowActions": item.get("allowActions"),
            "nonTransferrable": item.get("nonTransferrable"), "classType": item.get("classType"),
            "equippingBlock": {"equipmentSlotTypeHash": (item.get("equippingBlock") or {}).get("equipmentSlotTypeHash")},
        }
    return result
