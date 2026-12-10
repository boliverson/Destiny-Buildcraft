# Status

Baseline: Buildcraft v42 (2026-12-10). This repository contains the portable source and tests, not the owner's deployed reports.

| Area | State |
| --- | --- |
| Report formats | Mobile web app and downloadable HTML. |
| Weapon picker | Checked combinations in all three weapon slots; owned substitutions where possible; partial DIM previews where needed. |
| Private Crucible | Roll and reopen the same build. Chrome verified; the installed iPhone app still does not open the loadout reliably from the web app. Manual path: copy the link, open DIM, choose Loadouts → Import Loadout, and paste. No verified native-app loadout URL scheme. |
| Tracked returns | On the same private Buildcraft Site, with no report-file upload. Mock reset tests passed. Live returns still need Bungie authorization with move permission, and a tracked round. |
| Vault Decisions | Recommendations only; synthetic tests exercise exact-copy and build-use protection. |
| Baseline test result | 119 Python tests and three round-tracker test suites. No live Apply, equip, or transfer was performed. |

Keep personal deploys and inventory separate from this source tree. Start a new task by reading this file and AGENTS.md, then inspect the affected code and tests.
