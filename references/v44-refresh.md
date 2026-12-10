# v44 · In-app Bungie refresh

This release candidate adds a read-only pipeline behind the existing private Site. The first live acceptance test is **Hunter → Void → PvE and PvP**. No account has been used for development tests.

## Flow

1. Select class, subclass, and mode and tap **Refresh and build**.
2. The owner-only Site calls its existing signed-in Bungie inventory read. It forwards only the normalized ranking capture to a private Python ranker over HTTPS. The ranker never receives Bungie tokens, cookies, a Site user ID, or credentials for gear actions.
3. The Python service streams the public English item Manifest matching the capture's versioned path from Bungie, retains only referenced item and socket definitions, then runs the existing recommendation engine and browser renderer. Only Exotics present in the current snapshot are considered in this first pass.
4. A sandboxed private report in the same page shows updated manual setup cards, weapon choices, and Private Crucible. The panel shows capture time and net weapon/armor counts versus the last refresh. A refresh failure preserves the last successful report in the current tab; the saved report remains below. This is not a per-copy inventory change log.
5. Vault safeguards match exact copies across the final build variants and withhold all Clear suggestions for direct Bungie captures. The feature does not equip, move, lock, or dismantle anything.

The quick generator covers setup details and selective playstyle notes; it includes exact-match Bungie item thumbnails when available after the artwork update is deployed. Thumbnail fetches are time-bounded and receive public asset paths only. It leaves the pre-existing curated report and downloadable HTML workflow unchanged.

## Private deployment

- Run the dedicated Python service from the **same reviewed commit** with a private HTTPS origin controlled by the owner. The Site Worker does not run Python. No hosted ranking service is provisioned by this repository. Do not use a public demo endpoint, an ad hoc device tunnel, or a third-party ranking API.
- Build from repository root: `docker build -f refresh/Dockerfile -t buildcraft-ranker .`. Run behind an owner-approved TLS ingress with request/time limits, or use a production WSGI runner calling `service.app(secret)`. The included standard-library server is suited to a private test container behind ingress, not unprotected internet hosting. It binds locally outside the container and has an 80-second rank subprocess deadline.
- Set a unique random token of at least 32 ASCII characters privately as `BUILDCRAFT_RANK_TOKEN` on both the ranker and Site. On the Site set `BUILDCRAFT_RANK_ORIGIN` to the exact HTTPS service origin, with no path or query. Never commit either value or expose them to the browser.
- Keep the Site owner-only, with the same existing Bungie OAuth setup. With no ranker configured, the refresh panel stays hidden and saved reports work as before. Do not enable gear writes. Do not log, persist, or share private captures or reports. Temporary files used for one request are removed afterward; ingress logging must omit auth headers and bodies.
- Run the synthetic tests listed in the README. On Safari, confirm a fresh capture time, both modes, a weapon choice, a manual Private Crucible roll, and that a failed refresh leaves the previous result on screen. Compare visible copies against Destiny and verify no part of the report was applied.

## Local benchmark

`python3 refresh/benchmark.py` uses 1,000 synthetic weapons and 320 synthetic armor pieces to exercise Hunter/Void in both modes. It measures local rank/render time and RSS separately from the cold public Manifest download. A public definition table is much larger than the synthetic table; never materialize the full table for each refresh.

On the development machine, synthetic rank/render took about one second and 44 MiB peak RSS. A separate cold pass across the real 190 MiB public table took about 12 seconds with a tiny selection. The full-table parse used about 1.3 GiB peak RSS. These are local, one-run measurements, not mobile latency or production capacity claims.

### All subclasses and gear pictures
Choose **All subclasses** to queue six separate reports for the selected class and mode. Each uses its own fresh capture. Keep the tab open and use **Show finished subclass** as results arrive; the report’s own filters and Crucible roll apply to that selected subclass. A timeout does not discard the completed reports. One-subclass refresh remains available when speed matters. No ranker change is needed to use the progressive Site flow; `GET /healthz` on the updated ranker reports feature support without requesting any inventory.
Gear pictures come from public Bungie icons and are embedded when available. A report with zero embedded pictures says so. Missing images do not block ranking or require changing Bungie permissions.
