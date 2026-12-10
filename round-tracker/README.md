# Tracked rounds in Buildcraft

In the hosted Buildcraft report, open **Private Crucible → Track and return round gear**. Connect Bungie, choose your character, and roll from complete builds already in the report. Open the result in DIM or use Copy DIM link with DIM’s Import Loadout. Once you equip in orbit, return to the same Buildcraft tab and verify the round. You can then review and return previous borrows. To end a tracked session, put on your usual loadout, tap **Reset round gear**, review the exact pieces, and confirm. The app never moves gear that is still equipped, moves untracked gear, dismantles equipment, or overwrites loadout slots.

Quick Rolls and Downloadable HTML work without a Bungie connection. Only tracked rolls require a live baseline; earlier, untracked rolls cannot be reconstructed as loans. The optional Read vault inventory panel is under the same Buildcraft address.

## Deploy and enable

Deploy via an owner-only ChatGPT Site using its trusted identity gateway. Do not deploy the personal report on public or group hosting. The renderer stages exact inventory references, which are private.

1. Render the personal report with the skill and keep the HTML outside the shareable source tree.
2. Set the Site Worker manifest for the existing project (no static field). From the source tree run `node hosting/build.mjs /path/to/private-report.html /path/to/.openai/hosting.json /path/to/dist`, then package the Worker with Sites. Optionally add a fourth argument, `/path/to/private-bungie-report.html`, to serve a read-only manual Buildcraft report at `/bungie-builds`. Build it from a Bungie snapshot without the DIM preview flags. The home page links to it without changing the tracked roll catalog. Do not put any generated report or Worker containing that report into GitHub.
3. Register a confidential Bungie developer app at [Bungie Applications](https://www.bungie.net/en/Application). The callback is `https://<your-buildcraft-site>/bungie/return`. Use read access plus **Move or equip Destiny items** only when the owner opts in. Credentials for a different host should not be copied here or exposed in chat.
4. In this private Site’s runtime settings use `BUILDCRAFT_ORIGIN` with its exact HTTPS origin, `BUNGIE_CLIENT_ID`, `BUNGIE_CLIENT_SECRET`, `BUNGIE_API_KEY`, and a newly generated random `BUILDCRAFT_SESSION_KEY` of at least 32 characters. Mark keys and credentials as secrets. `BUNGIE_CRUCIBLE_WRITES` stays off by default; enable it only after permissions are confirmed, then reconnect.
5. Run the sample first. Live returns are never part of automated tests. Signed receipts are scoped to the Site user, Bungie account, and character and expire after six hours.

See [Bungie OAuth documentation](https://github.com/Bungie-net/api/wiki/OAuth-Documentation) and the [Destiny 2 transfer API](https://www.bungie.net/platform/destiny2/help/).
