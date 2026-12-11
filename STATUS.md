# Status

Buildcraft v43 direct inventory is on `main` after PR #1 and the hosted follow-up in PR #2. v44 in-app refresh is merged and a private Safari refresh has succeeded; see [the roadmap](ROADMAP.md). This repository contains the portable source and tests, not the owner's deployed reports.

| Area | State |
| --- | --- |
| Direct Bungie inventory | Private download, CLI ranking, and manual setup report. Missing base stats and uncertain perk layouts stay unverified. Live read-only capture and ranking worked; device rendering and in-game spot checks remain to be done. |
| In-app refresh (v44) | Class, subclass, mode, fresh capture, manual report, and count changes. All subclasses queues single-subclass reports, showing finished ones even if another times out. Playtest reuses the same cached capture and ranker-side inventory preparation when the request has identical capture bytes, class, and mode. Brief ranker outages get one delayed retry; ranker health checks can run during ranking. Repeated refreshes reuse the same public Manifest on a running ranker. Equivalent Fragment and armor scoring is reused without narrowing candidates. Gear-art coverage is reported; a fresh report from the updated ranker is needed. |
| Native equip preview (v45) | Read-only preview is integrated in fresh reports for a unique matching character. Requires updating both the ranker and private Site. No gear actions. |
| Native equip rehearsal (v45) | Synthetic-only confirm, pre-action recheck and exact-copy readback for gear on the selected character. No live route, Bungie permission change or transfers. |
| Bungie equip candidate (v45) | Server-only, disabled and not routed. Mocked gear-only action and exact-copy readback verified; needs owner-session/UI integration and an explicitly confirmed in-game test before release. |
| Report formats | Mobile web app and downloadable HTML. |
| Pre-beta weapon ranking | Bounded Exotic weapon search and a rarity comparison in the fresh report; PvP Exotic-only effects remain unmodeled. Synthetic tests verify both modes. Private and live gameplay validation still required. |
| Build Around Gear | One inventory-confirmed setup per chosen class, subclass and PvE/PvP mode. Keep one named weapon, one named armor piece, or both; no substitutes or variants. Balances the three existing objectives within the selected mode. The Playtest is the only target for new hosted features. |
| Complementary PvE weapon roles | Prefers complementary range and ammo without banning same-type weapons. Explains same-type results and gives reviewed ammo pickup healing limited, conditional weight. |
| Elemental weapon fit | PvE build rankings favor an owned matching Primary or Special for repeatable subclass triggers. Other slots can serve a distinct role; PvP keeps its range and pairing model. Cards show damage types and explain off-element Exotic choices. |
| Explore PvP weapon ranking | Reuses generic per-goal work for identical inventory captures; each subclass still evaluates armor and full loadouts. Two documented Exotic armor interactions can add owned weapon candidates. Effects are heuristic utility, not damage/TTK claims. |
| Native weapon perks | Fresh Bungie snapshots compare verified, unlocked choices per exact weapon socket across PvE and PvP. Modeled effects are heuristic; no perk-effect DPS or TTK promises. Hosted apply must still recheck the exact selected copy and socket. |
| Weapon picker | Checked combinations in all three weapon slots; owned substitutions where possible; manual setup in Destiny. |
| Owned gear catalog | Provides Target with grouped owned items, damage types, slots, and locations without exposing instance IDs. A matching public definition subset can be reused for ranking. |
| Automatic Target | A gear-first request evaluates compatible subclasses for one estimated build in PvE or PvP, with all-round or mode-specific objectives. PvP weighs matched-frame time to kill and available armor stats without claiming measured TTK or unmodded stats. Armor determines the class when chosen; otherwise prefer the latest played class from Bungie. Off-element pinned weapons get a visible comparison to the best evaluated matching subclass when one exists. |
| Hosted armor stat preference | Favors up to three confirmed armor totals strictly over 100, with a small tie-break for armor and weapon copies Bungie marks Masterworked. Uses currently shown item stats; no added upgrades or new eligibility requirements. |
| Playtest gear art | The hosted consumer can request public icon paths without waiting for image downloads. Default embedded art remains available for standalone reports. |
| Ranker diagnostics | Internal failure logs label the failing stage and a bounded error category, not inventories, pins, credentials, or exception text. Client response behavior is unchanged. |
| Private Crucible | Roll any PvE or PvP build and jump to its exact setup. No external handoff. |
| Tracked returns | Paused until native loadout application can establish which pieces were borrowed; the web app blocks the retired tracker routes. |
| Vault Decisions | Recommendations only; synthetic tests exercise exact-copy and build-use protection. |
| Test result | 135 Python tests, four round-tracker suites, and three hosting suites use synthetic fixtures. Live gear actions were not tested. |

Keep personal deploys and inventory separate from this source tree. Start a new task by reading this file and AGENTS.md, then inspect the affected code and tests.

See [the v43 workflow and field audit](references/bungie-inventory.md). Before marking the device workflow verified, compare a few exact copies in Destiny and test filters and weapon choices on the owner-only report in Safari. Obtain owner approval before merging future releases.
