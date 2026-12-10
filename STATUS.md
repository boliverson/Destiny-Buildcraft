# Status

Development: Buildcraft v43 on `feature/direct-bungie-inventory`. Stable baseline: v42. This repository contains the portable source and tests, not the owner's deployed reports.

| Area | State |
| --- | --- |
| Direct Bungie inventory | Private download, CLI ranking, and manual setup report. Missing base stats and uncertain perk layouts stay unverified. Live Bungie and Safari device checks are pending. |
| Report formats | Mobile web app and downloadable HTML. |
| Weapon picker | Checked combinations in all three weapon slots; owned substitutions where possible; partial DIM previews where needed. |
| Private Crucible | Roll and reopen the same build. Chrome verified; the installed iPhone app still does not open the loadout reliably from the web app. Manual path: copy the link, open DIM, choose Loadouts → Import Loadout, and paste. No verified native-app loadout URL scheme. |
| Tracked returns | On the same private Buildcraft Site, with no report-file upload. Mock reset tests passed. Live returns still need Bungie authorization with move permission, and a tracked round. |
| Vault Decisions | Recommendations only; synthetic tests exercise exact-copy and build-use protection. |
| Test result | 126 Python tests and three round-tracker suites with synthetic data. No live access, deployment, or gear actions were performed. |

Keep personal deploys and inventory separate from this source tree. Start a new task by reading this file and AGENTS.md, then inspect the affected code and tests.

See [the v43 workflow and field audit](references/bungie-inventory.md). Before merge, verify a private read-only capture on iPhone/iPad, compare a few exact copies in Destiny, review the report on owner-only hosting, and obtain owner approval.
