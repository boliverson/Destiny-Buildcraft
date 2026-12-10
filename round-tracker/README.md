# Buildcraft inventory and round tracking

The hosted app serves a manual setup report and read-only Bungie inventory. The old tracker routes are blocked by the hosting entry point. Transfer code and synthetic tests remain for reference for native application. Do not enable live gear writes.

Configure Bungie OAuth with private runtime values only: `BUILDCRAFT_ORIGIN` (exact HTTPS Site origin), `BUILDCRAFT_SESSION_KEY` (a high-entropy secret), `BUNGIE_CLIENT_ID`, `BUNGIE_CLIENT_SECRET`, and `BUNGIE_API_KEY`. The confidential app callback is `<origin>/bungie/return`. Only use read permission for this release.

Render a manual report from a matching private inventory capture using `scripts/render_report.py`, then run:

```sh
node hosting/build.mjs /path/to/private-report.html /path/to/.openai/hosting.json /path/to/dist
```

Use a Worker manifest with a project ID and no static directory. Both / and /bungie-builds serve the same report. Package and deploy only to owner-private hosting. The generated Worker embeds private recommendations: do not put it, the report, Site configuration, or captures in GitHub.

Run `npm test` here for synthetic inventory and round safeguards, and `node hosting/test-reports.mjs` from the repository root for the active hosting entry point.
