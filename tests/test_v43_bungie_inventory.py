import copy
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dim_handoff
import inventory
import render_report
import shortlist
import vault_build_guard
import weapon_perks

WEAPON_ID = "1900000000000000101"
COPY_ID = "1900000000000000102"
ARMOR_ID = "1900000000000000200"
NOW = datetime.now(timezone.utc)
PATH = "/common/destiny2_content/json/en/fixture.json"
WEAPON_HASH = 301
PLUGS = ["Fixture Frame", "Barrel", "Magazine", "Heal Clip", "Rangefinder", "Headseeker", "Locked perk"]
COLUMNS = [{"barrel": [501]}, {"magazine": [502]}, {"heal clip": [503], "headseeker": [505]},
           {"rangefinder": [504]}]


def fixture():
    profile = {
        "format": inventory.BUNGIE_FORMAT, "capturedAt": NOW.isoformat(),
        "manifest": {"version": "synthetic", "itemPath": PATH},
        "vault": [], "characters": [{"classType": 1, "inventory": [], "equipment": []}],
        "components": {key: {} for key in ("instances", "stats", "sockets", "reusablePlugs")},
    }
    items = {str(h): {"displayProperties": {"name": name}, "itemTypeDisplayName": "Intrinsic" if h == 500 else ""}
             for h, name in enumerate(PLUGS, 500)}

    def add(h, iid, slot, kind, container, ammo=None, power=400):
        items[str(h)] = {
            "itemType": kind, "itemTypeDisplayName": "Pulse Rifle" if ammo else inventory.ARMOR[slot],
            "displayProperties": {"name": f"Fixture {h}"}, "inventory": {"tierTypeName": "Legendary"},
            "equippingBlock": {"equipmentSlotTypeHash": slot, "ammoType": ammo},
            "classType": 1, "defaultDamageType": 2,
        }
        container.append({"itemHash": h, "itemInstanceId": iid,
                          "bucketHash": 138197802 if container is profile["vault"] else slot})
        c = profile["components"]
        c["instances"][iid] = {"primaryStat": {"value": power}, "gearTier": 5}
        if ammo:
            c["instances"][iid]["damageType"] = 4
            c["stats"][iid] = {"stats": {"4284893193": {"value": 450}, "1240592695": {"value": 60}}}
            c["sockets"][iid] = {"sockets": [{"plugHash": k, "isVisible": True, "isEnabled": True} for k in range(500, 505)]}
            c["reusablePlugs"][iid] = {"plugs": {"3": [{"plugItemHash": 505, "canInsert": True, "enabled": True},
                                                        {"plugItemHash": 506, "canInsert": False}]}}
        else:
            c["instances"][iid]["energy"] = {"energyCapacity": 9, "energyUsed": 6, "energyUnused": 3}
            c["stats"][iid] = {"stats": {k: {"value": 20} for k in inventory.ARMOR_STATS}}

    character = profile["characters"][0]
    for n, slot in enumerate(inventory.WEAPON):
        add(301+n, str(int(WEAPON_ID)+10*n), slot, 3, profile["vault"] if n==0 else character["inventory"], (1, 2, 3)[n])
    for n, slot in enumerate(inventory.ARMOR):
        add(400+n, str(int(ARMOR_ID)+n), slot, 2, character["equipment"])
    return profile, items


class DirectInventory(unittest.TestCase):
    def setUp(self):
        self.profile, self.items = fixture()
        index = patch.object(weapon_perks, "index", return_value={str(WEAPON_HASH): COLUMNS})
        index.start()
        self.addCleanup(index.stop)

    def normalize(self, **kwargs):
        return inventory.normalize_bungie(self.profile, self.items, now=NOW, **kwargs)

    def duplicate(self, power=None):
        self.profile["vault"].append(dict(self.profile["vault"][0], itemInstanceId=COPY_ID))
        for comp in self.profile["components"].values():
            comp[COPY_ID] = copy.deepcopy(comp[WEAPON_ID])
        if power is not None:
            self.profile["components"]["instances"][COPY_ID]["primaryStat"]["value"] = power

    def test_location_identity_and_instance_stats(self):
        self.duplicate(402)
        data = self.normalize()
        weapons = data.rows["weapon"]
        self.assertEqual([(w["Id"], w["Owner"], w["Power"]) for w in weapons[:2]],
                         [(WEAPON_ID, "Vault", "400"), (COPY_ID, "Vault", "402")])
        self.assertEqual([(w["Category"], w["Ammo"]) for w in weapons[2:]], [("Energy", "Special"), ("Power", "Heavy")])
        self.assertEqual((weapons[0]["Element"], weapons[0]["ROF"], weapons[0]["Range"]), ("Void", "450", "60"))
        self.assertEqual((weapons[2]["Owner"], weapons[2]["Equipped"]), ("Hunter", "false"))
        armor = data.rows["armor"][0]
        self.assertEqual((armor["Id"], armor["Equipped"], armor["Health"], armor["Energy Capacity"]), (ARMOR_ID, "true", "20", "9"))
        self.assertTrue(all(v is None for v in shortlist.item(armor, "armor", "Helmet")["base"].values()))
        self.assertEqual(shortlist.item(armor, "armor", "Helmet")["shown"]["Health"], 20)

    def test_exact_socket_options_and_wrong_column_do_not_stage(self):
        data = self.normalize()
        row = data.rows["weapon"][0]
        self.assertEqual(data.observed_sockets[WEAPON_ID][3], (503, {505}))
        self.assertIn(("Headseeker", False), weapon_perks.exported(row))
        self.assertIn(("Heal Clip", True), weapon_perks.exported(row))
        plan = weapon_perks.recommend(row["Hash"], weapon_perks.exported(row), row["Type"],
                                      {"headseeker": 5}, live=data.sockets[WEAPON_ID][1], push_only=True)
        self.assertEqual(plan["overrides"]["3"], 505)
        plugs = self.profile["components"]["reusablePlugs"][WEAPON_ID]["plugs"]
        plugs["4"] = plugs.pop("3")
        data = self.normalize()
        plan = weapon_perks.recommend(row["Hash"], weapon_perks.exported(row), row["Type"],
                                      {"headseeker": 5}, live=data.sockets[WEAPON_ID][1], push_only=True)
        self.assertEqual(plan["overrides"]["3"], 503)
        active = self.profile["components"]["sockets"][WEAPON_ID]["sockets"]
        active[3], active[4] = active[4], active[3]
        self.assertNotIn(WEAPON_ID, self.normalize().sockets)

    def test_visually_identical_copies_protected_and_not_handed_off(self):
        self.duplicate()
        data = self.normalize()
        a, b = data.rows["weapon"][:2]
        label = shortlist.reader_label(a, "weapon", a["Category"])
        self.assertEqual(label, shortlist.reader_label(b, "weapon", b["Category"]))
        card = {"name": "Fixture", "subclass": "Void", "weapon_copies": [label], "subclass_fit": {"class": "Hunter"}}
        guard = vault_build_guard.build_guard({"builds": [card]}, data.rows)
        self.assertEqual(guard.ids, {WEAPON_ID, COPY_ID})
        preview = dim_handoff.prep(card, *dim_handoff.make_index(data.rows), data.sockets, True)
        self.assertEqual(dim_handoff.gear_count(preview["payload"]), 0)
        self.assertIn("not uniquely matched", " ".join(preview["missing"]))

    def test_missing_components_duplicate_ids_and_old_capture(self):
        self.profile["components"] = None
        data = self.normalize()
        self.assertEqual(data.sockets, {})
        self.assertNotIn("Energy Capacity", data.rows["armor"][0])
        self.assertNotIn("Health", data.rows["armor"][0])
        self.assertIn("missing armor energy", " ".join(data.provenance["notes"]))
        self.profile["characters"][0]["inventory"].append(dict(self.profile["vault"][0]))
        self.assertNotIn(WEAPON_ID, [r["Id"] for r in self.normalize().rows["weapon"]])
        self.profile["capturedAt"] = (NOW-timedelta(days=2)).isoformat()
        self.assertFalse(self.normalize().provenance["handoff_eligible"])
        del self.profile["characters"][0]["equipment"]
        with self.assertRaisesRegex(ValueError, "Incomplete Bungie"):
            self.normalize()

    def test_offline_source_and_matching_dim_rankings_pve_and_pvp(self):
        data = {
            "weapon": [{"Name": f"Fixture {301+n}", "Id": str(int(WEAPON_ID)+10*n), "Hash": str(301+n),
                        "Type": "Pulse Rifle", "Category": slot, "Rarity": "Legendary", "Power": "400", "Tier": "5",
                        "Ammo": ("Primary","Special","Heavy")[n], "Element": "Void", "Equipped": "false",
                        "Owner": "Vault" if n==0 else "Hunter", "Archetype": "Fixture Frame", "ROF": "450", "Range": "60",
                        **{f"Perks {i}": perk for i, perk in enumerate((
                            "Fixture Frame*", "Barrel*", "Magazine*", "Heal Clip*", "Headseeker", "Rangefinder*"
                        ), 1)}} for n, slot in enumerate(("KineticSlot","Energy","Power"))],
            "armor": [{"Name": f"Fixture {400+n}", "Id": str(int(ARMOR_ID)+n), "Hash": str(400+n),
                       "Type": slot, "Rarity": "Legendary", "Power": "400", "Tier": "5", "Owner": "Hunter",
                       "Equippable": "Hunter", "Equipped": "true", "Energy Capacity": "9",
                       **dict.fromkeys(("Weapons","Health","Class","Grenade","Super","Melee"),"20")}
                      for n, slot in enumerate(("Helmet","Gauntlets","Chest Armor","Leg Armor","Class Item"))],
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot, manifest = root/"inventory.json", root/"manifest.json"
            snapshot.write_text(json.dumps(self.profile))
            manifest.write_text(json.dumps(self.items))
            paths = []
            for kind, rows in data.items():
                path = root/f"destiny-{kind}.csv"
                paths.append(path)
                with path.open("w", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=sorted({k for row in rows for k in row}))
                    writer.writeheader()
                    writer.writerows(rows)

            def run(*args):
                return json.loads(subprocess.check_output(
                    [sys.executable, shortlist.__file__, *map(str, args), "--class", "Hunter",
                     "--subclass", "Void", "--mode", "both", "--owned-exotics-only", "--vault-review"],
                    text=True,
                ))

            bungie = run(snapshot, "--bungie-items", manifest)
            dim = run(*paths)
            self.assertEqual({g["mode"] for g in bungie["groups"]}, {"PvE", "PvP"})
            for a, b in zip(bungie["groups"], dim["groups"]):
                self.assertIn("performance", a["recommendations"])
                self.assertEqual(a["recommendations"], b["recommendations"])
            self.assertFalse(bungie["inventory_source"]["handoff_eligible"])
            self.assertEqual(bungie["vault_review"]["items"], [])

            chosen = bungie["groups"][0]["recommendations"]["performance"]
            copies = {f"{kind}_copies": [i["identify"] for i in chosen[field]["pieces"]]
                      for kind, field in (("armor", "armor"), ("weapon", "weapons"))}
            card = dict.fromkeys((key for key, _ in render_report.FIELDS), "Synthetic setup.")
            card.update(name="Fixture Void", mode="PvE", subclass="Void", focus="Survivability", **copies)
            curated = root/"curated.json"
            curated.write_text(json.dumps({"title": "Fixture Buildcraft", "summary": "Synthetic inventory.",
                                          "start_here": "Pick a card.", "builds": [card],
                                          "inventory_source": bungie["inventory_source"],
                                          "vault_review": bungie["vault_review"]}))
            subprocess.run([sys.executable, render_report.__file__, str(curated), "--bungie-source", str(snapshot),
                            "--bungie-items", str(manifest), "--format", "web", "--out-dir", str(root)],
                           check=True, capture_output=True, text=True)
            html = (root/"index.html").read_text()
            self.assertIn("Bungie inventory", html)
            self.assertIn('id="crucible-pool"', html)
            self.assertNotIn(WEAPON_ID, html)
            self.assertNotIn('"payload":', html)
            self.assertIn('View rolled setup', html)

    def test_download_loader_uses_only_versioned_public_manifest_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            path.write_text(json.dumps(self.profile))
            with patch.object(inventory, "build_opener") as opener:
                opener.return_value.open.return_value = io.BytesIO(json.dumps(self.items).encode())
                parsed = inventory.load_inventory([path])
                opener.return_value.open.assert_called_once_with("https://www.bungie.net" + PATH, timeout=60)
                self.assertIn(WEAPON_ID, parsed.sockets)
                self.assertTrue(parsed.provenance["handoff_eligible"])
                self.assertEqual(len(parsed.provenance["snapshot_digest"]), 64)

    def test_current_only_with_unknown_armor_energy_has_no_mod_budget(self):
        from armor_mods import DIM_SLOTS, plan
        armor = {"pieces": [{"slot": slot, "energy": None} for slot in DIM_SLOTS.values()]}
        weapons = {"pieces": [{"element": "Void", "ammo": ammo} for ammo in ("primary","special","heavy")]}
        route = {"context": [], "grenade": "Suppressor Grenade", "aspects": []}
        mods = plan("duels", armor, weapons, route, "mixed", "current")
        for row in mods.values():
            self.assertEqual(row["mods"], [])
            self.assertIsNone(row["stat_mod"])
            self.assertIn("Current energy is unknown", row["note"])
