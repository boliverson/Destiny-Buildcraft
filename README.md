# Destiny Buildcraft

Buildcraft recommends Destiny 2 builds from a private Bungie inventory snapshot. A legacy export is also accepted locally. It can render a private mobile web app or a downloadable HTML report. Build choices and Private Crucible are read-only, with manual setup in Destiny.

- [Direct Bungie inventory and private testing](references/bungie-inventory.md)
- [v44 refresh and private ranker setup](references/v44-refresh.md)
- [Quick start](START-HERE.md)
- [Skill definition](SKILL.md)
- [Current status and known limitations](STATUS.md)
- [Release roadmap](ROADMAP.md)
- [Release notes](CHANGELOG.md)
- [Integrated round tracker](round-tracker/README.md)

## Verify changes

From this directory, run:

```sh
python3 -m unittest discover -s tests
(cd round-tracker && npm test)  # Node 22.13+ for the SQLite confirmation-store test
node hosting/test-reports.mjs
node hosting/test-refresh.mjs
node hosting/test-equip-preview.mjs
```

Use synthetic fixtures while developing. Keep real DIM exports, generated personal reports, loadout links, login details, OAuth secrets, and personal Site deployments out of Git.

This is an unofficial Destiny 2 tool. The project’s code is MIT licensed; Destiny 2 game data and third-party references are attributed in the relevant source files and are not relicensed by this project.
