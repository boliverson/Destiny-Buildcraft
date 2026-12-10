# Report artifacts

Generate one interactive report from the curated data. Ask for **Mobile web app** (a private, hosted browser link) or **Downloadable HTML** (an offline file to open in a browser). Render only the chosen output. Both use the same cards, radio choices, Vault decisions, and manual setup. Versioned handoff notes below are historical; do not follow their retired workflow. Do not generate a PDF. Use meaningful situation chips; don't tag everything or invent placeholder builds.

Save an intermediate JSON object conforming to the example below. All text fields are plain text; no Markdown, markup or credentials. Give real verification sources as HTTPS links. Use one primary entry per mode/subclass/focus; a genuinely different same-focus option may include a unique `variant` string.

```json
{
  "title": "Hunter build guide",
  "summary": "Mode and activity assumptions, export date, and verification limits.",
  "start_here": "Best first loadout from the owned gear and why.",
  "builds": [
    {
      "mode": "PvE",
      "subclass": "Solar",
      "focus": "Boss damage",
      "name": "Solar precision burst",
      "situations": ["Fireteam", "Ranged boss"],
      "setup": "Exact subclass aspects, fragments, Super and abilities.",
      "subclass_fit": {
        "class": "Hunter", "super": "Golden Gun: Marksman", "grenade": "Fusion Grenade",
        "aspects": ["Knock 'Em Down", "On Your Mark"], "fragment_slots": 5,
        "fragments": [{"name": "Ember of Torches", "effect": "A powered melee hit on a combatant grants Radiant, if you can get into range."}],
        "why": "Use the melee-triggered buff before shooting; coordinate with the team.",
        "swap_note": "For a distant boss, don’t rely on the melee trigger; coordinate Radiant with the fireteam.",
        "availability": "Verify the listed abilities are unlocked in game."
      },
      "armor": "Five named pieces and known set counts.",
      "armor_effects": "Optional. Trigger, effect, scope and uptime for the important pieces; not added to base stats.",
      "weapons": "Owned kinetic, energy and heavy weapons with actual roll cues.",
      "weapon_options": [
        {"label": "Sustained primary", "weapons": "Exact slot swap while the remaining weapons stay the same.", "tradeoff": "Feel, range or ammo tradeoff and any mod/rotation change."}
      ],
      "mods": "Stat priorities only; clearly distinguish base from modded totals.",
      "armor_mods": {
        "Helmet": {"capacity": 10, "mods": ["Kinetic Siphon"], "stat_mod": "Health Mod"},
        "Arms": {"capacity": 10, "mods": ["Firepower"], "stat_mod": "Grenade Mod", "note": "Only if your grenade gets final blows."},
        "Chest": {"capacity": 10, "mods": ["Concussive Dampener"], "stat_mod": "Health Mod"},
        "Legs": {"capacity": 10, "mods": ["Better Already"], "stat_mod": "Health Mod"},
        "Class item": {"capacity": 10, "mods": ["Reaper", "Powerful Attraction"], "stat_mod": "Class Mod"}
      },
      "artifact": {
        "status": "conditional",
        "name": "Queensfoil Censer",
        "picks": [{"name": "Argent Ordnance", "tier": 3, "effect": "Firing a rocket spends Armor Charge; check interactions and current tooltip."}],
        "fallback": "Describe how the build still works without these perks."
      },
      "rotation": "How to play, including armor and artifact activation and fallback.",
      "tradeoff": "Important limitations or an owned alternative."
    }
  ],
  "sources": [{"name": "Bungie's build guide", "url": "https://help.bungie.net/hc/en-us/articles/47117806971796--12-Creating-a-Good-Build"}]
}
```

- Subclasses: Solar, Arc, Void, Stasis, Strand, Prismatic.

### Selectable setups (v33)

Keep each choice as a **complete** entry in `builds`, not a patch that inherits the primary's gear or perks. The primary has no `variant`; alternatives have the same mode/subclass/focus and unique `variant` keys. Add `choice_label` (up to 55 characters) and `choice_summary` (up to 190) to the primary and each choice to group them. Give each entry a distinct name within its first 80 characters (the name DIM uses). Use 2–3 meaningful setups, at most five including the primary. State the change and why you would pick it. Untagged older variants remain standalone. Text-only `weapon_options` are research notes, not clickable setups; promote any recommended swap users should actually try to a complete choice instead.

- Start from the shortlist's full `setup_options`; use `--require-grenade "Shatter Grenade" --subclass Stasis` to compare an explicit grenade route. Use cited community builds to propose a meaningful different loop, not as popularity votes. Update the actual abilities, fragments, slot-labelled gear and exact copy fingerprints, owned/Collections status, mods, Artifact picks, power/range tradeoff and rotation. Each entry is validated and staged independently; a text note is not a DIM setting.
- HTML shows each setup label, short tradeoff and DIM gear readiness, then switches the entire selected card (including its direct Try It Out link). Filters still intersect, including search across options. The choice labels also link to the full cards when JavaScript is disabled. Choices do not cause live account writes or mixed payloads.
- Private Crucible chooses one build family uniformly, then one eligible listed setup within it (including manual-only setups). Adding more setups doesn't weight that build more heavily. The picker rolls on click across both modes regardless of filters. Every selectable option participates in the exact-copy Vault protection check, even when its card is hidden.

- PvE focus labels: Survivability, Boss damage, Orb generation. PvP: Duels, Zone control, Mobility.
- Situation labels: Solo, Fireteam, Ranged boss, Close range, No adds, Add-heavy, Hard PvE, 3v3, 6v6, Zone control. Trials and Competitive are additional PvP tags. Apply only the meaningful ones for the loadout.
- Every new output needs a `subclass_fit` block; old JSON can still render without it. Use a legal exact Super, grenade and two Aspects. Optional `swap` has `replace`, `name`, `effect` and must substitute one listed Fragment without exceeding capacity. In `setup`, give the full in-game subclass setup; in `subclass_fit`, explain each Fragment and the situation swap. The renderer checks membership, unique slots and capacity; it does not verify unlocks or live effect interactions.
- Every new build needs an `armor_mods` block (the renderer still accepts older JSON). Use `capacity` for the plan budget (11 for the normal full-build target), `current_capacity` for exported energy or null, `energy_policy` and a legal current-fit fallback where needed, exact active names in `mods` and a separate `stat_mod` (or null). `note` can name conditions or which mods to remove first. The renderer validates supported slot and standard energy using the bundled mod index. It cannot prove which sockets are open or which mods are unlocked.
- Every new output needs an `artifact` block. Use `conditional` for recommendations with unverified unlocks or `recommended` when verified. Use `disabled` in Trials/Competitive and `unknown` in other PvP until verified; neither of those statuses may contain picks. Preserve the no-artifact plan in `fallback` even when no artifact is recommended. Named, enabled Artifact recipes must contain exactly seven picks, and the renderer checks board membership, tier caps and duplicates; the author must still cross-check that every selected perk belongs to the named artifact and fits the actual encounter.

```sh
python3 <skill-dir>/scripts/render_report.py curated.json --format web --out-dir site/dist
# OR: python3 <skill-dir>/scripts/render_report.py curated.json --format html --out-dir results --stem Hunter-Builds
```

Add `--dim-source` only for a private report and use the exact ranking snapshot. The standard-library renderer writes one `index.html` for hosting or one named `.html` for download. For web delivery, use supported static hosting, verify the caller owns the Site and access is owner-only before every deployment, verify that unauthenticated visitors can't read report content, then send the live URL. Include only the rendered entry point in the build output: no CSVs, vault exports, tokens, or curated JSON. Do not repurpose a shared Site. If owner-only access can't be verified, don't publish; deliver an HTML fallback privately and explain. For file delivery attach the verified HTML only. Check a matching and a zero-match filter intersection, one actionable DIM button for the selected weapon, and a Vault link when applicable.

## v7 additions

- Optional per-build `weapon_performance` array of objects with `mode` (must match the build), `label` (weapon/frame) and `result` (numeric estimate or measured reference, scope, conditions and patch). Cite the test in `sources`; unknown coverage is not zero DPS or a slow TTK.
- When cleanup is requested, add top-level `vault_review` from the read-only audit: `scope`, `items` (each contains `kind`, `name`, `candidate`, `keep`, and `reason`). Verify final report keeps before rendering; this section goes last, after sources, in either browser delivery.
- Use the shortlist’s `weapon_benchmarks` to build an optional `benchmark_appendix` (`summary`, `items` with `mode`, `label`, `result`). This shows useful modeled weapons even if they did not finish first on a card. Render it before the vault review.

## v8 vault comparisons

The `vault_review.items` rows can include `confidence` and `build_status` beside the two detailed copy labels and rationale. Include masterwork, selected/alternate traits or armor stats/eligibility, unique DIM suffix and the keeper. A standalone audit can render with `builds: []` when `vault_review` is present.

## v10 player-facing checklist

- Copy `identify` labels from ranked pieces into `armor_copies` (5) and `weapon_copies` (3). Also identify swapped weapons under alternatives. These use snapshot location and player-visible stats/traits, not CSV instance IDs. Search the name and compare the fingerprint in DIM or in-game. If two still look identical, say so and leave both out of removal advice.
- Copy a selected armor candidate's `armor_sets` object, not a set table for some other route. It contains `active` (rows with `set`, `name`, `equipped`, `pieces`, `trigger`, `effect`, `evaluation`) and a short `note`, including when no threshold is verified. Exact owned pieces and activity caveats matter.
- Add deciding independent build guides to `sources` and mention their role in `tradeoff`. A known combo can earn a variant card, without replacing all existing goals with it.

## v11 access and damage labels

Copy the report's top-level `exotic_access` metadata to render its policy and exclusions. The five armor and three weapon copy labels say **Assumed access · not in DIM** when applicable, and do not manufacture stats or inventory IDs. Use a separate variant or clear swap to show a confirmed-inventory alternative. In a DPS card's `weapon_performance` rows, identify scope and show benchmark, starting assumptions and required perks; write “not benchmarked” when appropriate. Add an actionable verdict to `tradeoff`: preferred for which phase, what could change that, and acquisition/setup caveats. Use the top-level `observed_rotation_evidence` to render author tests in their own labeled block. Select only relevant rows and cite the author worksheet in `sources`. Never treat them as Heavy-only baseline numbers.

## v12 report-wide loadouts

Lead with `recommendations.performance`. Show `recommendations.variety` as a separate playstyle; use `recommendations.ready` for export-confirmed gear and `recommendations.experimental` for an explicitly scoped comparison. Verify the chosen `route`, armor and weapons together. Use ranged, control and close options only where they fit the claimed role. Use `varied_options` to find alternatives that change the front pair, and recompute or explicitly tell the reader which mods and Artifact effects change. Before shipping, count distinct main trios, distinct Kinetic/Energy pairings, and repeats by slot separately; identical front pairs with different Heavy are not independent playstyles. Keep any repeat a materially better fit or the player's pinned choice rather than force a weaker loadout.

## Try It Out handoff

For private reports, add `--dim-source` with the matching export; see [DIM handoff](dim-handoff.md) for direct preview links and readiness limits. Match unique exact copies, not same-name placeholders; keep the human-readable `armor_copies` and `weapon_copies` labels as returned by the inventory helper rather than paraphrasing them. Do not include payloads in the curated JSON or shareable reports. The renderer creates them locally and only when given the exact export.

## v14 PvE weapon choice

Add a `weapon_choice` object to PvE cards where a comparison is meaningful: `exotic`, `legendary`, `catalyst`, `verdict` (short plain text). Show both actual role-fit candidates, the equipped/no-Catalyst or conditional upgrade case, and why the winner fits the encounter better. It renders in both browser deliveries. An Exotic benefit outside the current scenario belongs in the alternate description, not the headline score. Full DPS still requires compatible tests.

## Private Crucible wildcard draw

Personal reports rendered with a DIM source add a Private Crucible picker across all suggested build cards. It rolls at click time and opens a verified DIM preview when possible, or shows the rolled setup without substituting another build. No game state changes.

## Scan-friendly vault review (v24)

Render from the exact snapshot used for the audit. `--dim-source` also enables private DIM preview links; use `--vault-source` instead when you want only visible vault fingerprints without those links. The renderer matches the full audited labels, then highlights exported Power and the DIM-starred gameplay traits, followed by other selected sockets, masterwork, tier and stats. It warns if the fast cues are shared by another same-name copy. Never treat a thumbnail or shared traits as sufficient to identify a copy. Unmatched or ambiguous full fingerprints fall back to the audited text.

For official weapon, armor and Vault thumbnails embedded in either browser output, run `python3 scripts/fetch_vault_icons.py curated.json --dim-source Destiny.zip --out-dir item-icons` and add `--vault-icon-dir item-icons` when rendering. The optional fetch uses the [public Bungie inventory definitions](https://bungie-net.github.io/multi/schema_Destiny-Definitions-DestinyInventoryItemDefinition.html) and exact item hash; no instance IDs or account data are sent. Match build art by explicit gear slot and exact public definition, never by name alone. An offline file embeds the same thumbnails; there are no image calls from the viewer. If art is unavailable, keep the text and never substitute another edition’s picture. Do not package players’ images, reports or exports in the skill ZIP.

## Vault coverage and weapon labels (v25)

Show damage element, weapon category and actual frame as separate cues, e.g. Strand · Auto Rifle · Support Frame. Use the exact DIM copy. The vault audit reports exported weapons vs. vault weapons, protections, remaining candidates tested, and qualifying vs. shown exact copies. It considers each copy without a per-weapon-name cap; the report lists up to 30 exact-copy candidates. Do not equate absent candidates with permanent keeps or an exact count of what a human can clear. The manual comparison shortlist shows as-yet-unresolved rolls apart from the copy-specific recommendations; those groups are not dismantle lists.

## Guided manual roll comparisons (v26)

The optional `vault_review.compare_groups` entries can include up to three named examples from one item-definition edition. Start from the audit’s eligible comparison pool, excluding build-protected, other guarded, already recommended review copies and their designated keepers. Rank the actual selected traits for PvE utility, PvE damage setup and PvP consistency using the local perk heuristics. Show competing roles and different trait options, not a universal winner. Only-representative perks are labeled relative to the displayed rolls. Keep selected traits and alternate traits separate; the flat export does not prove an alternate combination can be equipped together. Identify copies with Power, fitted sockets, masterwork and other visible cues. Withhold ambiguous full fingerprints and never mark anything in this section for removal.

The browser puts the example rolls side by side on a wide screen and stacks them on a phone. Render with the same exported snapshot and optionally embed official thumbnails. The comparison changes no gear or tags.

## Community roll evidence and cleanup holds (v27)

Pass `--roll-evidence references/roll-evidence-snapshot.json` alongside the exact DIM export when rendering. The bundled public December 10, 2026 snapshot covers 23 exact definitions. Refresh edition-specific sources when available; neither this snapshot nor absence of a match proves a roll is bad. `compile_roll_evidence.py --light light.json --wishlist voltron.txt --inventory DestinyInventoryItemDefinition.json --plugs DestinyPlugSetDefinition.json --date YYYY-MM-DD --out roll-evidence.json` accepts public light.gg edition records keyed by hash with `url`, `crawl` and ordered `pairs` (each has two `perks` and a numeric `percent`), the DIM default Voltron wishlist, and matching English Bungie definitions. Only positive wishlist rows with an edition match and one known perk from each of the two trait sockets count. Never borrow data from a same-name edition.

Buildcraft grades the selected trait pair: S is a curator-marked god-roll pair or a curated pair also in the light.gg top three; A is another curated pair or top-three community usage; B is a verified published pair at #4–8 only; Unrated is no verified selected-pair match. [light.gg’s actual Appraiser letters](https://www.light.gg/announcements/76/lightgg-patch-v21-notes-popularity-ranks-roll-appraiser-item-detail-page-updates-and-more/) describe popularity across the roll and are not replicated by this grade. [DIM’s default wishlist](https://github.com/DestinyItemManager/DIM/wiki/Wish-Lists) is curated, not measured performance. When both traits of an A/S pair appear among options, hold the copy and verify the sockets in DIM even if another pair is selected; never assume a legal combo from a flattened export. An unrated copy is held for manual verification. A B-ranked copy is only a review candidate if it already passed the existing audit, and never an instruction to dismantle. Prefer grade evidence from the responsible PvE or PvP role when choosing between rolls.

## One vault decision list (v28 default)

The earlier recommended-removals, community-holds and manual comparison analyses now feed one weapon-only **Vault decisions** section. Group by exact edition, lead with weapons that have a clear pick, and show the thumbnail, element, category and frame. Under **Keep**, retain necessary replacement copies and verified high-priority rolls, with a small selection for distinct roles. Under **Clear**, require a distinguishable copy in the earlier strict audit, a B match with dated evidence no more than 45 days old, and no known A/S alternate. Never clear an unrated or ambiguous copy; never give a copy conflicting labels. Give Power, selected traits and extra copy cues for both decisions, with one short reason or a material condition. Leave everything not named under Clear alone. No account action is taken.

Use `--vault-detail` only when a player asks for the expanded audit with underlying matched pairs, community hold reasons, or full guided manual comparisons. Do not add those sections to the default checklist.

## Selected-slot-only vault cards (v29 default)

The default **Vault decisions** checklist lists Power plus the four starred DIM choices, matched by exact weapon definition to the public Bungie socket/plug-set index. Use Barrel/Mag, Blade/Guard, Bowstring/Arrow, or Haft/Mag as appropriate, then Trait 1 and Trait 2. Preserve the real exported names. No origin trait, intrinsic, mods, alternate traits or masterwork are displayed on these cards by default. Continue to use alternates and community evidence internally for protection. If Power and all four selected choices do not uniquely identify one visible copy, or any slot is unverified, do not show it under Clear. Show a missing selection as Not verified, never fill it with an alternate. The expanded `--vault-detail` format is available only if explicitly requested. Use `scripts/build_vault_slot_index.py` with the matched English InventoryItem and PlugSet definition tables to refresh the all-public index; it contains no player data.

## v30 compact layout and final build protection

Use the final cards as the protection source. The renderer resolves each main weapon and every alternative against the exact export, with a conservative name-wide hold on a legacy reference and no Clear entries if a recommendation cannot be resolved. For precise coverage, put the actual alternative fingerprints in `weapon_options[].weapon_copies` (one to three entries, only for the swapped slots). Full instance IDs stay internal to the audit. Refuse to use mismatched snapshots for a Clear decision. The opt-in expanded vault audit is historical evidence, not a Clear list.

On each card, use optional `recommendation_role`: `performance`, `variety`, `ready`, or `experimental`. Feed the exact candidate from the matching shortlist envelope; don't give a performance label to an overridden editorial build. The best estimated fit stays visible even in balanced-variety mode. A confirmed export is not a guarantee of live readiness, and a heuristic score is neither measured DPS nor a comparison across unrelated scenarios.

The HTML starts with a small Builds/Vault navigation bar, native detail drawers for full build evidence, and a vault All/Keep/Clear filter. Individual build cards keep readiness, immediate actions and DIM links visible. The default vault checklist shows only the four selected roll slots and Power as identity, plus a brief reason and an explicit keep-both/all warning. Under Evidence in HTML put a labeled Buildcraft grade, source links and optional stats for a lookalike; include the evidence date in the expandable audit. The phone layout leads with a progress meter and gear tiles, preserves clickable anchor links without JavaScript, and uses a stacked Keep/Clear comparison on narrow screens. Surface stale/unavailable state and distinguish exported, in-vault, protected, eligible and shortlisted inventory counts. Supporting research stays expandable.

## v31 build and vault cards

Both browser outputs render the three weapon and five armor slots in grouped overview cards. Use explicit slot names in the recipe and copy labels; never infer the slot from list position. Keep an unstaged recommended item visible as a setup task, not a verified transfer. Keep the DIM preview, readiness and remaining steps on the build card. HTML folds the subclass, armor and mods, Artifact, weapon rolls and gameplay evidence into separate detail cards. In Vault Decisions, each copy gets a Keep or Review to Clear label, Power and a two-by-two grid of the selected perks; reasons and lookalike warnings stay with that copy. Presentation changes do not change the rankings or Clear rules.

## v34: Weapon radio picks and quick equip

When the player is choosing a gun, not a different build, keep the same exact armor, subclass and other two guns. Use a short `choice_summary` (ideally eight to twelve words) that describes what the gun brings. Extend the v33 same-goal choice schema with the same `weapon_pick_slot` field on all entries, including the default: `KineticSlot`, `Energy`, or `Power`. Use unique standalone preset names (gun names work as `choice_label`). Each choice still contains a complete vetted build. The validator rejects multiple changed slots, changed armor, different subclass setups and identical gun names. Keep all three exact weapon fingerprints. Use the shortlist's `weapon_option_routes` as a starting point. If no compatible option was verified, show just the base build instead of inventing a gun combination.

Browser reports render native radio controls inside one build card with one visible DIM action. In both outputs, put choice, short benefit and action up front; roll evidence and configuration are secondary. Untagged v33 variants can still represent substantially different builds.

Rank the actual selected perks unless a matching weapon socket snapshot proves the replacement is an enabled, uniquely identifiable free plug on that exact item. Pass the same `--weapon-sockets` file to shortlist and rendering for verified changes. When uncertain, leave that perk unchanged; do not claim a build benefits from a perk that neither comes selected nor gets sent. Preserve raw snapshot traits for finding gear and Vault Decisions. Never put a manual weapon-perk step on quick-equip reports. The link still previews in DIM; the player confirms Apply there.

## Three-slot weapon picker (v38)

Run shortlist with `--weapon-matrix`. A group's `weapon_matrix` reports whether the base is `performance` or `ready`, followed by up to eight fully checked routes. Render them as canonical full build rows. Use a unique `weapon_matrix_id` shared by all rows, `weapon_matrix_default: true` on exactly one row, distinct names and variant labels, and `choice_label`/`choice_summary` for group identity. `matrix_weapon_notes` may show a short type or benefit per slot (using `KineticSlot`, `Energy`, `Power`). The report stages a separate exact preview for each tuple. It never merges live payloads or swaps gear outside the selected slots. A choice that would make the tuple illegal or fall below the candidate margin is disabled. Keep all matrix rows in the processed data so Vault safety and Private Crucible account for them. Private Crucible still picks a build family first, then one complete setup. Without JavaScript readers see a usable default DIM preview. Keep the gear overview open by default but the longer explanations collapsible.

## Missing-piece choices (v39)

When shortlist emits `weapon_matrix.owned_replacement`, its first route is the fully matched same-slot replacement. Make it the default on the original build; use `matrix_replacement_note` to explain unavailable vs unverified and the difference in Exotic effects. The final route is the optional original with an unconfirmed weapon. Mark that non-default row `weapon_matrix_planned: true`, explicitly label the slot and Collections item, and do not synthesize an item ID. If armor alone is unconfirmed, the same matrix may have verified weapons with an explicitly named missing armor slot. Include a separate owned armor fallback where the ability loop changes. Only declared Collections slots may be missing from a matrix DIM preview; any unexplained mismatch fails closed. Continue validating exact ownership and one Exotic per gear category.
