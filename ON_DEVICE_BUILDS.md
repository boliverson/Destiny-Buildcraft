# Builds performance and mobile platform decision

Planning only • 2026-12-12 • baseline main b3fc23d • no runtime changes or rollout

## Start here when resuming

Read AGENTS.md, STATUS.md, README.md, SKILL.md and this file. Check current main, open work, and the actual Playtest client revision before coding. This branch is a planning snapshot. Carry this file onto a new feature branch from current main, preserving later work. Keep the plan updated there. Do not merge, deploy or change hosting tier without owner approval.

First authorized implementation task after the owner says go is milestone 1 below. Stop at a reproducible benchmark and a documented choice of the first local scoring slice if the client source is missing. Continue independent synthetic work. Never substitute an older report UI for the live Builds tab.

## Goals and evidence

Players need to submit multiple builds, browse Vault during generation, open each completed result immediately, and avoid competing for a single shared ranker. Keep the web link and desktop support. Avoid paid compute increases. Preserve existing ranking quality, inventory privacy and exact-copy safety.

- refresh/service.py uses a per-process semaphore of one with a nonblocking acquisition and a busy 503. This can explain cross-player contention. Check client restrictions separately. Raising concurrency alone can amplify CPU and memory contention.
- hosting/refresh.js and hosting/test-refresh.mjs cover hosted refresh and progressive results. Trace the deployed Playtest handler, job state, cache and network path before assuming they use those files.
- refresh/rank_report.py handles capture loading, generation and report assembly. Inspect refresh/explore_memo.py, refresh/manifest_subset.py, refresh/gear_pins.py and scripts/shortlist.py for reuse and dependencies.
- One local Python run of refresh/benchmark.py took 0.82 s for 1,000 synthetic weapons, 320 armor pieces and 48 Hunter Void setups across both modes. Repeated fixture shapes and local definitions omit network, browser and device costs. No mobile result or production bottleneck attribution yet.
- Baseline rerun on this revision passed 177 Python tests, six round-tracker scripts and three hosting suites. No personal data, live gear actions or deployed app validation.

## Branding milestone • Lightforge

The owner approved Lightforge and the original Forge icon for this same app. Keep the performance work independent of domain registration. No purchase, public launch, deployment or DNS change is authorized by this plan.

### Domain and name review • 2026-12-12

- Preferred candidate pending owner selection is lightforgeapp.com. Alternative is lightforgebuilds.com. Both returned HTTP 404 from Verisign RDAP, as did lightforged2.com, lightforgehq.com and playlightforge.com. This means no registration record was found at check time. Confirm availability, premium status and renewal cost at a registrar immediately before purchase.
- lightforge.com and getlightforge.com had Verisign registration records. lightforge.app had a Google registry record. lightforge.gg had delegated nameservers. Treat all four as taken.
- Repeat checks using https://rdap.verisign.com/com/v1/domain/lightforgeapp.com with the desired .com name, https://pubapi.registry.google/rdap/domain/lightforge.app and https://dns.google/resolve?name=lightforge.gg&type=NS.
- [Lightforge Games](https://find-and-update.company-information.service.gov.uk/company/BR023240) has used this name in gaming. Review current trademarks, app stores and possible consumer confusion before public release. Domain checks do not establish rights to a name.

### Implementation checklist for the actual Playtest client

1. Locate the approved original PNG from the branding conversation. Confirm SHA-256 `37bb9e620cd85c9df3439c110fdd11676edbe165823e3141a817b322e1e4483b`. Preserve the midnight navy background, cyan anvil and diamond, orange billet and four-point spark. If unavailable, request the original before exporting assets. No artwork is included in this planning commit.
2. On a feature branch, update app title, visible name and manifest name/short_name to Lightforge. Keep the existing repository, installed app identity, origin, scope, authentication callbacks, account keys and saved builds stable. Keep the current private site functional without a new domain.
3. Provide a 180 px Apple touch icon, 192 and 512 px PNG manifest icons, a separate maskable icon with sufficient padding around the horn and spark, and small favicons. Version asset URLs. Verify icon requests return images rather than sign-in HTML without exposing account data. Avoid caching private responses.
4. Test fresh and existing installs on iPad and iPhone Safari and Android Chrome, including small icon legibility, mask cropping, cold launch, sign-in return, saved builds and offline errors. Record any reinstall requirements. Verify no changes to ranking or gear actions.
5. Treat any domain migration as a separate release. Verify host support, TLS, owner access, OAuth redirects, origin-bound storage migration, session handling and rollback before switching. Keep the old origin available during validation. Never commit real deployment settings.

## 1. Measure before porting

1. Run the commands below and record revision, versions and machine. Create a repeatable synthetic benchmark with cold and warm runs. Retain the original fixture and add varied sockets, perk options, tier, armor, duplicate copies, missing components, multiple characters and realistic unique roll counts. Include small and 1,000+ weapon cases.
2. Time tap to acknowledgment, capture, network wait, retries, Manifest preparation, normalization, shortlist, scoring, report assembly, transfer, parsing, first usable card and final result. Separate client elapsed time from server durations. Avoid summing overlapping work. Log only phase names, anonymous per-run counters, durations and sizes locally. Never log bodies, headers, IDs, links or query strings.
3. Replay Explore and Target, PvE and PvP, one and three rapid requests, and independent simultaneous browser sessions using mocks. Count accepted, busy, cancelled, stale and completed jobs. Profile CPU and peak memory where available. Find server work still required per job, including recipe issuance.
4. Commit harness, synthetic fixtures and a short table of measured results. Identify the largest avoidable delay. If transfer or repeated preparation dominates, address it before porting arithmetic.

## 2. Let players submit more than one job

Build a strict TypeScript job manager behind a disabled-by-default switch. Keep it outside the Builds view so navigating to Vault does not discard work. Start with a mock executor, then wrap the existing service with bounded concurrency. Serialize remote requests per session, respect retry delays and limit retries to transient read-only failures. This intermediate step alone does not fix cross-player contention.

Each request has a unique local job ID, inventory revision, rules version, class, subclass, mode, goal and exact pins. Handle queued, running, ready, failed, interrupted and cancelled states. Show named phases, cancel, retry and open. Keep completed cards independently accessible. Coalesce identical in-flight requests. Ignore late events after cancellation or inventory changes. Never let the last response overwrite another job. Test reordered replies, session expiry, navigation, duplicate taps and partial failure.

## 3. Prove one end-to-end local path

- Define runtime-validated, versioned contracts for inventory, definitions, rules, request, progress, result and error. Preserve instance IDs as opaque strings throughout. Distinguish missing, modified and verified base stats. Carry energy, exact socket positions, active and alternate perks, availability and evidence freshness.
- Start with one representative pinned build for one subclass and mode. Export synthetic Python inputs, expected candidates, score breakdowns, tie order, exclusions and selected alternatives. Use Python as the reference. Port the measured expensive slice to a dedicated TypeScript Web Worker. Keep UI rendering and worker computation separate. No DOM, credentials or Bungie writes inside the worker.
- Load the minimal versioned definitions once per inventory revision. Measure serialization, startup and retained memory. Use compact indexed data when justified. Keep one warm worker initially, then compare two on real hardware. Test cancellation with cooperative chunks or terminate and recreate. Reuse prepared inputs across requests.
- Prove a supported fresh build can finish without calling the shared ranking endpoint. Check the network trace with the endpoint disabled. If preparation still takes the shared semaphore, remove that dependency before claiming independence. Keep unsupported requests explicitly on the old route.
- If useful, compare Pyodide startup and memory on the same workload. Only trial Rust/WASM on measured compute bottlenecks. Batch data across the language boundary. Do not maintain three full engines.

## 4. Expand safely

Port remaining Explore, Target, class and mode combinations incrementally. Compare exact items, legal sockets, alternatives, armor stats, set bonuses, exotic limits, artifact eligibility, score ordering and tie breaks. Document numeric tolerances without masking selection differences. Preserve DIM import, Private Crucible across eligible families, round tracking and report behavior. Protect every recommended and alternate copy. Suppress unsafe vault advice on incomplete or stale evidence.

Keep secrets and authorization on the backend. Treat local results as untrusted. Preserve fresh server validation and existing confirmation boundaries for any future gear action. If the existing server needs opaque recipes, keep local output read-only until a separate validation path is proven. Never move, equip, lock, dismantle or modify real gear during development or tests.

Cache public definitions by version. Start private data in memory. Before persistence, isolate by account, clear on logout or account change, expire stale snapshots and handle storage eviction. Key results by inventory, definitions, rules and complete request. Save minimal restart information when permitted. On resume, revalidate freshness and restart interrupted work safely. Never promise continuous execution while locked.

## 5. Device acceptance and platform decision

Use iPad Safari, iPhone Safari, midrange Android Chrome and desktop. Include a Home Screen launch where available. Run cold and warm trials, at least 20 warm runs per priority scenario. Report median, p95, worst time, failures, memory where available, throttling and observed battery impact. Track first result and total queue time separately.

Proposed targets for owner review, not measured promises

- Acknowledge taps within 100 ms. Accept three requests without blocking navigation. Open the first finished result while others run. Cancel the middle job and verify the others remain correct.
- Warm p95 under 2 s for a targeted build and 5 s for a subclass on agreed reference devices. Measure cold startup separately. Test two players simultaneously without a shared rank call for supported paths.
- Switch to Vault, scroll, background the app, lock the screen, return, interrupt network access and refresh inventory mid-job. No lost completed results within the session, stale substitutions, crashes or unsafe recommendations.
- Require correctness parity on all approved fixtures. Investigate any mismatch. Stage opt-in, retain a kill switch back to existing behavior, and roll back on correctness, privacy, crash or latency regressions.

Stay web-first if foreground responsiveness and safe recovery meet goals. If reliable progress outside the app is essential, prototype a native background job on both platforms. If compute alone misses targets, compare optimized worker and Rust/WASM first. For memory failures, test smaller data sets in memory and fewer copies before changing platforms. A WebView wrapper alone does not solve compute limits. Compare native performance, release effort and device coverage before funding two clients. Share contracts, fixtures and potentially a Rust core across future clients.

## 6. Optional intelligence after performance

Publish versioned, licensed evidence with patch applicability and source dates. Start with deterministic rules. Test an optional small local reranker on verified candidates only. Measure recommendation quality, download size, memory, energy and latency against the baseline. Keep model downloads opt-in and generation usable without AI. Never grant models authority over inventory validity, protection or gear actions.

## Verification and continuity

```sh
python3 -m unittest discover -s tests
(cd round-tracker && npm test)
node hosting/test-reports.mjs
node hosting/test-refresh.mjs
node hosting/test-equip-preview.mjs
python3 refresh/benchmark.py
```

Add worker contract, browser and parity commands as implemented. Use synthetic fixtures only. Keep private exports, credentials, deployment details and personal reports out of Git. At each milestone update this file with branch, commit, scope, exact checks, measured results, untested environments, blockers, rollback and next executable step. Update STATUS.md and CHANGELOG.md for behavior changes. Keep progress summaries compact and distinguish planned, implemented, tested, committed and deployed work.

### Resume checkpoint

Planning and initial domain research are complete. Branding and performance implementation remain pending. No runtime changes. Next step after approval is milestone 1, beginning with locating the current Playtest client and recording the baseline.
