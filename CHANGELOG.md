# Changelog

## Native perk selection in Playtest builds

- Rank freshly observed weapon choices on the exact owned copy, including Tier 5, for both Explore and Target. Preserve the current choice on ties unless an equivalent enhanced perk is already available.
- Render named changes in the build and pass validated slot metadata to the private Playtest equip planner. Stale, ambiguous, paid, protected, or missing options do not trigger changes; no recipe IDs are exposed in formatted HTML.

## Prefer complementary PvE weapon roles
- Apply a soft preference for complementary range and ammo in the Kinetic and Energy slots. Same-type weapons are still legal and the report explains the tradeoff. A Primary sidearm and a Special rocket sidearm get credit for different jobs.
- Give confirmed Twofold Crown ammo healing a small situational preference for carried Special ammo in survival and Orb builds, not a guaranteed brick or heal.

## Reuse Explore inventory preparation
- Reuse normalized inventory and only the public metadata needed for report art and exact equip previews across an unchanged Explore snapshot. Keep the existing three-minute bounded private memo; changed snapshots rebuild.
- Reduce repeated weapon lookups during loadout diversity comparisons without changing candidates, scoring weights, or tie order. PvE still evaluates each subclass independently.

## Explore PvP shortlist reuse and gear interactions
- Reuse per-goal generic PvP weapon candidates for an unchanged capture. Preserve progressive results, exact copies, and separate armor and subclass evaluation.
- Give owned Sidearms with Mechaneer's Tricksleeves and SMGs with Peacekeepers a bounded chance to earn a slot. Show the utility reason on winning builds; do not raise modeled damage or grant a blanket element bonus.

## Prefer balanced armor stats
- Favor hosted builds with three shown armor stats over 100 where the inventory supports them. Give verified Masterworked weapons and armor a small tie-break without adding stat points or overriding other build requirements.
## Load Playtest images independently
- Let Playtest request validated public icon paths instead of embedded thumbnails, so ranking finishes without waiting for image requests. Standalone reports retain embedded art.

## Restore hosted ranking
- Repair the report renderer so hosted ranking jobs can start again. Add redacted failure-stage diagnostics without changing recommendation logic or exposing private build inputs.
## Explain Target subclass choices
- Explain off-element pinned weapons near the build title. Compare against the best matching subclass in the same evaluated pool, call out the strongest estimated advantage when one is supported, and explain that the weapon keeps its own damage type. No ranking or gear-action changes.

## Target game modes and focus
- Automatic Target supports PvE all-round, survivability, boss damage and Orb generation, and PvP all-round, duels, zone control and mobility. PvP applies a bounded modeled-TTK preference and uses verified base or lower-weight Bungie shown armor stats. It still produces exactly one owned, pinned build and does not change Explore.

## Automatic Target
- Select a compatible class from the armor pick or most recently played character. Compare compatible subclasses for one estimated PvE all-rounder. The catalog exposes weapon type for searches like Arc Sidearm.

## Owned gear search
- Add the authenticated ranker catalog for Target, grouping owned copies by name and exposing no instance IDs. Reuse a bounded selection of public item definitions across matching inventory reads.

## Subclass and weapon synergy
- Prefer a practical subclass-matched Primary or Special in PvE, especially for survival and orb generation. Keep strong off-element options and explicit weapon pins.
- Show the actual weapon damage type separately from its equipment slot and explain elemental fit and off-element Exotic roles.

## Build Around Gear
- Rank one complete setup for a chosen subclass and PvE or PvP mode, keeping the named owned weapon, armor, or both. Standard recommendations are unchanged.

## Pre-beta weapon ranking review
- Keep a bounded set of distinct Exotic weapon candidates in each slot, even when many similar Legendary rolls fill the general shortlist. Keep the strongest evaluated setup as the default, regardless of rarity.
- Explain the default against the strongest evaluated owned setup of the other rarity lane in both modes. Offer a separately checked full setup when the comparison is close; the existing weapon picker stays intact.
- Keep curated PvE Exotic effects separate from PvP estimates. See [the ranking calibration guide](references/ranker-calibration.md).

## v45 guarded Bungie equip candidate
- Add the opt-in, server-only gear equip service and single-use review store; no production route or Bungie permission change. Only exact copies already carried by the selected character can be equipped.
- Re-read equipped gear before and after a confirmed attempt and report partial or unverified outcomes. Do not retry writes, move items, or change subclass settings.

## Keep the ranker responsive
- Serve readiness checks even when one ranking job is running. Keep one active ranking job and a bounded number of open connections.
- For a temporary hosting outage, wait and retry the current subclass once; stop the queue if hosting is still unavailable. Ordinary ranking errors are not retried.


## Progressive All subclasses refresh
- One tap ranks each subclass separately so a timeout does not discard reports that finished. Switch among finished subclasses as they arrive, or stop after the current request. Single-subclass refresh is unchanged.


## All-subclass ranking performance
- Reuse the current version of the public Bungie item Manifest between refreshes on a warm ranker. Never keep player inventory in the cache.
- Reuse equivalent Fragment scoring and per-piece armor scores, without changing the evaluation rules, candidate pool, or the 80-second rank limit.


## Fresh reports across all subclasses
- Rank all six subclasses for the selected class and mode from one private Bungie capture.
- Give Bungie artwork more time to arrive, show when none loaded, and add a public non-sensitive ranker capability check.


## v45 read-only preview in fresh builds
- Inspect the selected build’s exact weapons and armor, current location, and whether setup would require a move. If any copy cannot be verified, or multiple characters of that class exist, show the blocker instead.
- Keep instance IDs, transfer instructions, and the profile on the server. No new Bungie permissions or gear actions.


## v44 artwork and v45 preview groundwork

- Restore public Bungie weapon and armor thumbnails in newly generated reports by exact item definition. Missing or slow icons leave the card usable. Redeploy the ranking service after review to pick up this change.
- Add a read-only native gear preview planner for eight exact copies; no live app route, scopes, or gear writes are added.

## v44 · in-app refresh candidate

- Added owner-only, read-only Bungie refresh, class/subclass/mode selection, and an in-page manual build report using the existing ranker.
- Show capture time and count changes; retain the previous successful result if refresh fails. The saved report still works without a configured ranking service.
- Added a private Python ranker and streaming public Manifest reader. Live integration requires private HTTPS hosting and device verification.

## v43 follow-up · manual builds

- Removed web and downloadable report handoff buttons and payloads. Build details and weapon choices remain; select a rolled setup directly in Private Crucible.
- Retired the app’s DIM-dependent round tracking routes. Read-only Bungie inventory and report links stay available. Legacy exports can still be read locally; the app never needs DIM to render.

## v43 · direct Bungie inventory

- Added a read-only Bungie snapshot download to the existing private Buildcraft Site.
- Added shared Bungie and DIM inventory inputs for PvE/PvP ranking, exact-copy report previews, and build-use protection. Direct reports can run Private Crucible in manual setup mode.
- Preserved selected and alternate plug hashes by socket. The optional DIM preview requires matching fresh source evidence. Missing randomized base stats stay unknown and Bungie snapshots withhold Vault Clear decisions.
- Documented the private snapshot-to-report workflow. Confirmed read-only live capture and ranking. Device rendering and in-game gear checks are pending.
- Added portable support for a separate owner-only manual Bungie report alongside the tracked DIM report, plus the hosted OAuth compatibility fix and tested failure messages. No gear-write behavior was changed.

## v42 · 2026-12-10
- Moved round tracking, gear returns, and optional live inventory reading into the same private Buildcraft web app.
- Tracked rolls use the report already on screen, without a file upload. Quick roll and copy-to-DIM still work without Bungie sign-in.
- Added test coverage for hosted identity gating and actual embedded roll selection. Live transfers remain off until the owner authorizes Bungie.

## v41 · 2026-12-10
- Renamed the secondary Private Crucible action to **Open in DIM**. It keeps the picked loadout and opens a fresh tab.
- Added **Copy DIM link** and **Import help** for manual import of the same roll.
- Confirmed desktop Chrome behavior; direct handoff on iPhone remains unresolved.

## v40
- Prepared the roll URL before tap and persisted the picked loadout for reopening.
- Added Vault Scout's Reset round gear flow and checked it with mock inventories.

## v39
- Added owned, compatible same-slot weapon substitutes when recommended gear was missing. Kept partial DIM imports and preserved all three weapon pickers.
