# Direct Bungie inventory in v43

Buildcraft reads Bungie inventory through the existing owner-only Site and OAuth session. You can generate a private shortlist and report with your DIM app closed. In v43, a private snapshot file connects the Site to the existing recommendation and report tools. In-app ranking and report generation are planned for v44.

## Capture and generate a private report

1. Use a verified owner-only Buildcraft Site running the feature branch. Configure the existing Bungie credentials and read authorization as described in [the Site instructions](../round-tracker/README.md). Leave `BUNGIE_CRUCIBLE_WRITES` off for read-only testing. Check that a signed-out Safari session cannot open the report or inventory endpoint.
2. On iPhone or iPad, open the Site in Safari and expand **Read vault inventory (optional)**. Tap **Connect Bungie** if needed, then **Download ranking snapshot**. Check Safari Downloads or Files for `Buildcraft-Bungie-Inventory.json`. Keep the file in a private location. If Bungie asks you to reconnect, reconnect and download a fresh copy.
3. On a trusted machine with Python, run the feature branch against the download. Change the class and subclass to match your character. The CLI downloads the public English item definitions identified by the capture, without sending the snapshot to Bungie.

   ```sh
   python3 scripts/shortlist.py /path/to/private/Buildcraft-Bungie-Inventory.json \
     --class Hunter --subclass Void --mode both --owned-exotics-only --vault-review \
     > /path/to/private/shortlist.json
   ```

4. Use the shortlist to prepare the usual [curated Buildcraft report JSON](report-output.md), including `inventory_source`, complete card setups, and exact copy labels. Render it with the same capture.

   ```sh
   python3 scripts/render_report.py /path/to/private/curated.json \
     --bungie-source /path/to/private/Buildcraft-Bungie-Inventory.json \
     --format web --out-dir /path/to/private/report
   ```

5. Package `report/index.html` using the [existing Site build steps](../round-tracker/README.md) and deploy only to your verified owner-only Site. On Safari verify that the Bungie capture time appears, test both mode filters and a zero-match search, inspect a known equipped copy and a known vault copy, and use Private Crucible to roll a manual setup. Compare power, selected perks and armor energy against the game without moving gear. For an offline report, use `--format html`.

To run without a public Manifest download, pass `--bungie-items /path/to/DestinyInventoryItemDefinition.json` to both commands. Buildcraft flags that file's version as unverified. To opt into the existing DIM preview workflow, use `--bungie-dim-preview` at both ranking and rendering time, keep the shortlist's `inventory_source` in the curated report, and let Buildcraft retrieve the versioned public definitions. Captures older than 24 hours are for historical ranking only. Staged tracked rounds still require a complete DIM preview. Manual Private Crucible works with the direct inventory report.

## Inventory field audit

Both sources feed the same inventory rows and use the same ranking, copy labels, report renderer and build protection. DIM ZIP and CSV parsing remain supported. Bungie inventory comes from GetProfile and public definitions, with raw socket positions retained independently of the flattened perk names used by existing callers.

| Consumer and fields | Bungie mapping or handling |
| --- | --- |
| All consumers: `Id`, `Hash`, `Name`, `Rarity`, `Owner`, `Equipped` | Exact decimal item instance ID, item definition hash, English name and inventory tier from the Manifest, and membership in vault, character inventory, or character equipment. Character IDs are unnecessary in the file. Postmaster and lost items are outside the ranking pool. Missing or duplicate IDs are excluded. |
| Weapon selection: `Type`, `Category`, `Ammo`, `Element`, `Archetype` | Manifest item type label, equipment-slot hash and ammo type. Prefer instance damage type when supplied. Recognize a visible enabled intrinsic in socket 0 as an archetype cue. Missing archetypes limit benchmark matching. |
| Weapon performance and roll fingerprints: `Power`, `Tier`, `ROF`, `Mag`, `Range`, `Stability`, `Handling`, `AA`, `Reload`, `Recoil`, `Impact`, `Zoom`, `Blast Radius`, `Velocity`, `Charge Time`, `Draw Time`, `Accuracy`, `Airborne Effectiveness` | Instance primary stat and gear tier, plus mapped ItemStats values. Absent values stay unknown. Additional inputs used by the legacy vault comparison such as `Persistence`, `Charge Rate`, `Guard Resistance`, `Guard Endurance`, `Swing Speed`, `Shield Duration`, `Ammo Generation`, `Heat Generated`, `Cooling Efficiency` remain unmapped. Static definition stats are not substituted for an instance roll. |
| Perks, catalysts, armor effects and DIM socket overrides: `Perks …` | ItemSockets supplies current plug hashes and indexes. ItemReusablePlugs supplies enabled, insertable alternate hashes at each index. Manifest supplies names. A recognized four-column layout and exact current hashes are required for changes, and the chosen alternate must be valid in its own socket. Identical player-facing fingerprints protect all matching copies and block exact stage selection. |
| Armor selection: `Type`, `Equippable`, `Power`, `Tier`, `Energy Capacity`, set eligibility | Manifest equipment-slot hash and class, instance primary stat, gear tier and `energy.energyCapacity`. Set eligibility uses item definition hashes and the existing set catalog. Current capacity and mod unlocks are different inputs. |
| Armor stats and copy detail: `Weapons`, `Health`, `Class`, `Grenade`, `Super`, `Melee`, their `(Base)` columns, `Archetype`, `Tuning Stat`, `Tertiary Stat`, `Seasonal Mod` | ItemStats supplies shown values. There is no verified randomized base vector in this adapter, so all base columns stay unknown and earn no stat-ranking credit. Armor archetype, tuning and the other specialized DIM copy fields remain unmapped. |
| Vault safety and investment: `Locked`, `Holofoil`, `Crafted`, `Crafted Level`, `Kill Tracker`, `Masterwork Type`, `Masterwork Tier`, `Tag`, `Loadouts`, `Notes` | Raw item state is retained in the snapshot. These DIM comparison flags and investment fields are not populated for v43. Bungie cannot provide DIM-specific tags, notes or loadout usage. Clear decisions are withheld. Builds and alternatives still protect matching exact copies. |
| Rendering and subclass handoff | Official artwork lookup can use the item definition hash. Subclass, Artifact, mod sockets and mod hashes still come from existing indexes and generated card configuration. GetProfile inventory is insufficient to prove the corresponding unlocks. Ghost CSVs remain accepted by the legacy path. |

Bungie's [instance](https://bungie-net.github.io/multi/schema_Destiny-Entities-Items-DestinyItemInstanceComponent.html), [stats](https://bungie-net.github.io/multi/schema_Destiny-Entities-Items-DestinyItemStatsComponent.html), [energy](https://bungie-net.github.io/multi/schema_Destiny-Entities-Items-DestinyItemInstanceEnergy.html), [socket](https://bungie-net.github.io/multi/schema_Destiny-Entities-Items-DestinyItemSocketState.html) and [Manifest](https://bungie-net.github.io/multi/schema_Destiny-Config-DestinyManifest.html) schemas define the inputs. The snapshot keeps exact gear references, so keep it, derived reports and generated hosting packages out of GitHub.
