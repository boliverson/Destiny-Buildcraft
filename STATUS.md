# Status

Buildcraft v43 direct inventory is on `main` after PR #1 and the hosted follow-up in PR #2. The next planned release is v44; see [the roadmap](ROADMAP.md). This repository contains the portable source and tests, not the owner's deployed reports.

| Area | State |
| --- | --- |
| Direct Bungie inventory | Private download, CLI ranking, and manual setup report. Missing base stats and uncertain perk layouts stay unverified. Live read-only capture and ranking worked; device rendering and in-game spot checks remain to be done. |
| Report formats | Mobile web app and downloadable HTML. |
| Weapon picker | Checked combinations in all three weapon slots; owned substitutions where possible; manual setup in Destiny. |
| Private Crucible | Roll any PvE or PvP build and jump to its exact setup. No external handoff. |
| Tracked returns | Paused until native loadout application can establish which pieces were borrowed; the web app blocks the retired tracker routes. |
| Vault Decisions | Recommendations only; synthetic tests exercise exact-copy and build-use protection. |
| Test result | 126 Python tests, three round-tracker suites, and the private report router test use synthetic fixtures. Live gear actions were not tested. |

Keep personal deploys and inventory separate from this source tree. Start a new task by reading this file and AGENTS.md, then inspect the affected code and tests.

See [the v43 workflow and field audit](references/bungie-inventory.md). Before marking the device workflow verified, compare a few exact copies in Destiny and test filters and weapon choices on the owner-only report in Safari. Obtain owner approval before merging future releases.
