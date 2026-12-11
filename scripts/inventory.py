"""Convert private Bungie snapshots and DIM exports to Buildcraft inventory rows."""
import collections
import csv
import io
import hashlib
import json
import pathlib
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.request import HTTPRedirectHandler, build_opener

from build_exotic_catalog import AMMO, ARMOR, CLASS, DAMAGE, WEAPON
import weapon_perks

FILERE=re.compile(r"destiny-(armor|weapon|ghost)s?(?:[ _-]?\(\d+\))?\.csv$",re.I)
MAX=48*1024*1024

def identity(path):
    m=FILERE.fullmatch(pathlib.PurePosixPath(str(path)).name)
    return m.group(1).lower() if m else None

def input_data(paths):
    data={}
    def accept(kind,b,origin):
        if kind in data: raise ValueError(f"Multiple {kind} exports found; supply one inventory snapshot at a time.")
        if len(b)>MAX: raise ValueError(f"{kind} CSV exceeds the 48 MiB safety limit.")
        f=csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline=""))
        if not {"Name","Rarity"}.issubset(f.fieldnames or []) or (kind=="armor" and not {"Type","Equippable"}.issubset(f.fieldnames or [])) or (kind=="weapon" and not {"Ammo","Category"}.issubset(f.fieldnames or [])):
            raise ValueError(f"{kind} CSV is missing required DIM columns ({origin}).")
        data[kind]=[r for r in f if (r.get("Name") or "").strip()]
    for p in paths:
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                if len(z.infolist())>10000:raise ValueError("Too many ZIP entries.")
                for e in z.infolist():
                    path=pathlib.PurePosixPath(e.filename)
                    if path.is_absolute() or '..' in path.parts or any(k.startswith('.') or k=='__MACOSX' for k in path.parts):continue
                    kind=identity(path)
                    if not kind or e.is_dir():continue
                    if e.file_size>MAX:raise ValueError(f"{kind} CSV exceeds the 48 MiB safety limit.")
                    with z.open(e) as f: accept(kind,f.read(MAX+1),path.name)
        else:
            kind=identity(p)
            if not kind:raise ValueError("Use DIM weapon, armor or ghost CSV names, or supply the original ZIP.")
            with p.open("rb") as f:accept(kind,f.read(MAX+1),p.name)
    return data

BUNGIE_FORMAT = "buildcraft-bungie-v1"
ITEM_PATH = re.compile(r"/common/destiny2_content/json/en/[a-zA-Z0-9_.-]+\.json")
INSTANCE_ID = re.compile(r"[1-9][0-9]{0,19}")
ARMOR_STATS = {
    "2996146975": "Weapons", "392767087": "Health", "1943323491": "Class",
    "1735777505": "Grenade", "144602215": "Super", "4244567218": "Melee",
}
WEAPON_STATS = {
    "2715839340": "Recoil", "1345609583": "AA", "4043523819": "Impact",
    "1240592695": "Range", "3555269338": "Zoom", "3614673599": "Blast Radius",
    "2523465841": "Velocity", "2762071195": "Stability", "4284893193": "ROF",
    "4188031367": "Reload", "3871231066": "Mag", "943549884": "Handling",
    "2961396640": "Charge Time", "447667954": "Draw Time", "1591432999": "Accuracy",
    "2714457168": "Airborne Effectiveness",
}


@dataclass
class Inventory:
    rows: dict
    sockets: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)
    observed_sockets: dict = field(default_factory=dict)


def read_json(source, limit):
    raw = source.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Inventory or Manifest exceeds its size limit.")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object for inventory or Manifest.")
    return value


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def load_inventory(paths, local_items=None, *, public_items_reader=None, public_items_source=None):
    if len(paths) != 1 or paths[0].suffix.lower() != ".json":
        if local_items:
            raise ValueError("--bungie-items requires one Bungie inventory JSON.")
        return Inventory(input_data(paths))
    with paths[0].open("rb") as src:
        snapshot = read_json(src, MAX)
    if snapshot.get("format") != BUNGIE_FORMAT:
        raise ValueError("Use the ranking snapshot downloaded from Buildcraft.")
    item_path = (snapshot.get("manifest") or {}).get("itemPath")
    if not isinstance(item_path, str) or not ITEM_PATH.fullmatch(item_path):
        raise ValueError("Invalid Bungie item Manifest path.")
    if local_items:
        with local_items.open("rb") as src:
            items = read_json(src, 250 * 1024 * 1024)
    else:
        # Only the public content path goes over the network. Never transmit
        # the inventory, an instance ID, a cookie, or a credential.
        url = "https://www.bungie.net" + item_path
        source = public_items_source(url) if public_items_source else build_opener(NoRedirect()).open(url, timeout=60)
        with source as src:
            items = (public_items_reader(src, snapshot) if public_items_reader is not None
                     else read_json(src, 250 * 1024 * 1024))
    result = normalize_bungie(snapshot, items, local_manifest=bool(local_items))
    result.provenance["snapshot_digest"] = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return result


def normalize_bungie(snapshot, items, *, local_manifest=False, now=None):
    """Keep exact references local. Never derive randomized base stats from totals."""
    manifest = snapshot.get("manifest") or {}
    version = manifest.get("version")
    if snapshot.get("format") != BUNGIE_FORMAT or not isinstance(version, str) or not version.strip():
        raise ValueError("Missing Buildcraft snapshot format or Manifest version.")
    captured = datetime.fromisoformat(snapshot.get("capturedAt", "").replace("Z", "+00:00"))
    now = now or datetime.now(timezone.utc)
    if captured.tzinfo is None or captured > now + timedelta(minutes=5):
        raise ValueError("Invalid inventory capture time.")
    stale = now - captured > timedelta(days=1)

    vault, characters = snapshot.get("vault"), snapshot.get("characters")
    if not isinstance(vault, list) or not isinstance(characters, list) or not characters or any(
        not isinstance(c, dict) or c.get("classType") not in CLASS or
        any(not isinstance(c.get(k), list) for k in ("inventory", "equipment")) for c in characters
    ):
        raise ValueError("Incomplete Bungie vault, character inventory or equipment.")
    containers = [(vault, "Vault", False)]
    for character in characters:
        owner = CLASS[character["classType"]]
        containers.extend([(character["inventory"], owner, False), (character["equipment"], owner, True)])
    comps = snapshot.get("components") or {}
    instances, stats, sockets, reusable = (
        comps.get(key) or {} for key in ("instances", "stats", "sockets", "reusablePlugs")
    )
    ids = collections.Counter(
        row.get("itemInstanceId") for rows, _, _ in containers for row in rows
        if isinstance(row.get("itemInstanceId"), str)
    )
    if not all(isinstance(c, dict) for c in (instances, stats, sockets, reusable)):
        raise ValueError("Invalid Bungie item components.")
    warnings = collections.Counter()
    rows = {"armor": [], "weapon": []}
    live = {}
    observed_sockets = {}
    for entries, owner, equipped in containers:
        for raw in entries:
            # Match the live tracker for vault, Postmaster and lost items.
            if owner == "Vault" and raw.get("bucketHash") != 138197802 and raw.get("location") != 2:
                continue
            if owner != "Vault" and (raw.get("location") == 4 or raw.get("bucketHash") == 215593132):
                continue
            iid = raw.get("itemInstanceId")
            h = str(raw.get("itemHash"))
            definition = items.get(h)
            if not definition:
                if iid:
                    warnings["missing item definition"] += 1
                continue
            category = definition.get("itemType")
            if category not in (2, 3):
                continue
            name = definition.get("displayProperties", {}).get("name")
            equip = definition.get("equippingBlock", {})
            rarity = definition.get("inventory", {}).get("tierTypeName")
            bucket = equip.get("equipmentSlotTypeHash")
            is_weapon = category == 3
            slot = (WEAPON if is_weapon else ARMOR).get(bucket)
            ammo = AMMO.get(equip.get("ammoType"))
            cls = CLASS.get(definition.get("classType"))
            if not (isinstance(iid, str) and INSTANCE_ID.fullmatch(iid) and 10**6 <= int(iid) < 2**64
                    and ids[iid] == 1 and type(raw.get("itemHash")) is int and 0 < int(h) < 2**32):
                warnings["missing or ambiguous instance identity"] += 1
                continue
            if not name or not rarity or not slot or not (ammo if is_weapon else cls):
                warnings["missing gear definition fields"] += 1
                continue

            instance = instances.get(iid, {})
            values = stats.get(iid, {}).get("stats") or {}
            actual = sockets.get(iid, {}).get("sockets") or []
            plugs = reusable.get(iid, {}).get("plugs") or {}
            row = {
                "Name": name, "Hash": h, "Id": iid, "Owner": owner, "Equipped": str(equipped).lower(),
                "Rarity": rarity, "Type": definition.get("itemTypeDisplayName") or slot,
            }
            state = raw.get("state")
            # Bungie's ItemState Masterwork bit is independent of tier and energy.
            if type(state) is int and 0 <= state < 2**31:
                row["Masterworked"] = "true" if state & 4 else "false"
            power = instance.get("primaryStat") or {}
            set_number(row, "Power", power.get("value"))
            set_number(row, "Tier", instance.get("gearTier"))
            if "Power" not in row or "Tier" not in row:
                warnings["missing instance power or gear tier"] += 1
            if is_weapon:
                row.update(Category=slot, Ammo=ammo.title())
                damage = instance.get("damageType", definition.get("defaultDamageType"))
                if damage in DAMAGE:
                    row["Element"] = DAMAGE[damage]
                if "Element" not in row or not any(k in values for k in WEAPON_STATS):
                    warnings["missing weapon element or instance performance data"] += 1
            else:
                row.update(Type=slot, Equippable=cls)
                set_number(row, "Energy Capacity", (instance.get("energy") or {}).get("energyCapacity"))
                if "Energy Capacity" not in row:
                    warnings["missing armor energy capacity"] += 1
                if not all(k in values for k in ARMOR_STATS):
                    warnings["incomplete shown armor stats"] += 1

            for stat_hash, field_name in (WEAPON_STATS if is_weapon else ARMOR_STATS).items():
                set_number(row, field_name, values.get(stat_hash, {}).get("value"))

            socket_map = {}
            perk_n = 0
            for position, socket in enumerate(actual):
                selected = socket.get("plugHash")
                visible = socket.get("isVisible") is True
                options = {plug["plugItemHash"] for plug in plugs.get(str(position), [])
                           if type(plug.get("plugItemHash")) is int and plug["plugItemHash"] > 0
                           and plug.get("canInsert") is True and plug.get("enabled") is not False}
                if not visible or type(selected) is not int or selected <= 0:
                    continue
                if socket.get("isEnabled") is not True:
                    continue
                socket_map[position] = (selected, options)
                for plug_hash in [selected, *sorted(options - {selected})]:
                    plug = items.get(str(plug_hash), {})
                    label = plug.get("displayProperties", {}).get("name")
                    if not label:
                        warnings["unresolved socket plug name"] += 1
                        continue
                    if is_weapon and position == 0 and plug_hash == selected and plug.get("itemTypeDisplayName") == "Intrinsic":
                        row["Archetype"] = label
                    perk_n += 1
                    row[f"Perks {perk_n}"] = label + ("*" if plug_hash == selected else "")
            observed_sockets[iid] = socket_map
            if not socket_map or (is_weapon and iid not in reusable):
                warnings["missing selected or alternate socket evidence"] += 1
            if is_weapon and not stale and not local_manifest:
                if choices := weapon_perks.native_columns(definition, socket_map, items):
                    # Kept in private normalized rows, including the exact-capture memo.
                    row["Native Weapon Sockets"] = choices
                # The legacy override consumer uses columns 1–4. Check each
                # selected hash against its own indexed column before exposing
                # any swaps. This also rejects unsupported socket layouts.
                observed = weapon_perks.option_columns(h, weapon_perks.exported(row))
                if observed and all(socket_map.get(i, (None,))[0] in column[selected]
                                    for i, (column, selected) in enumerate(zip(observed[0], observed[2]), 1)):
                    live[iid] = (h, socket_map)
                else:
                    warnings["unverified weapon override layout"] += 1
            rows["weapon" if is_weapon else "armor"].append(row)

    notes = ["Armor API stat values are shown totals. Randomized base stats are unverified and omitted.",
             "Vault Clear decisions are withheld for Bungie snapshots. DIM tags, notes and loadout membership are unavailable.",
             "Instance weapon stats can differ from in-game values. Subclass, Artifact and mod unlocks still need confirmation."]
    if stale:
        notes.append("Snapshot is over 24 hours old. Refresh before relying on current gear locations.")
    if local_manifest:
        notes.append("Local item Manifest version is unverified. Treat setup details as provisional.")
    notes.extend(f"{count} affected entries: {reason}." for reason, count in sorted(warnings.items()))
    return Inventory(rows, live, {"source": "Bungie", "captured_at": captured.isoformat(),
                                  "manifest_version": version, "handoff_eligible": not stale and not local_manifest,
                                  "preferred_class": snapshot.get("preferredClass") if snapshot.get("preferredClass") in
                                  {CLASS[c["classType"]] for c in characters} else None,
                                  "character_classes": list(dict.fromkeys(CLASS[c["classType"]] for c in characters)),
                                  "notes": notes}, observed_sockets)


def set_number(row, field_name, value):
    if type(value) is int and value >= 0:
        row[field_name] = str(value)
