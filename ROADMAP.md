# Destiny Buildcraft roadmap

Buildcraft is one app. Bungie is the primary inventory source; Legacy DIM exports remain an offline input only. The app has no DIM handoff. GitHub holds code and synthetic fixtures, never account captures or reports.

## v43: Direct inventory (merged in PR #1)

Bungie capture feeds the existing Python ranker and renderer. Full reports still require the snapshot-to-report workflow. The follow-up brings the generic hosted OAuth fix and separate manual report route into the portable source; it does not change gear-write permissions. See [status](STATUS.md) and [the workflow](references/bungie-inventory.md).

## v44: Refresh and generate inside Buildcraft

The feature branch now has a read-only vertical slice (see [v44 setup](references/v44-refresh.md)): choose a class and mode, tap **Refresh and build**, read the current Bungie inventory, and see newly ranked cards and a capture time without downloading a file. Start the first device test with Hunter and Void, PvE and PvP. Keep the existing ranking engine as the reference then verify the additional class/subclass choices, in-report interaction and deeper inventory comparisons after runtime parity and device checks.

- Benchmark the existing Python engine and pinned public Manifest on a realistic synthetic vault before selecting a runtime. Do not port the ranker wholesale or assume it fits the Site Worker.
- Reuse the Site's signed-in connection. If a separate private ranking runtime is needed, keep it behind Buildcraft; don't send Bungie OAuth credentials to it. Don't log captures, exact item IDs, or reports.
- Label stale results and keep the last successful report on failure. Validate synthetic parity and permissions, then test the iPhone/iPad path with live gear writes off. Keep Vault Clear off for unverified inputs.

## v45: Native loadout application

The private refresh code now shows a read-only preview for the selected build and one unambiguous matching character. Before adding application, validate capacity and equip availability, ask for explicit confirmation, then verify what Bungie applied. Report anything unavailable or unverified rather than quietly skipping it. Begin with gear only; expand to subclass, Artifact and perk settings only if independently verified. Keep manual setup as a fallback. Use mocks for automated tests.

## v46: Integrated vault review

Compare new drops with saved rolls and current builds. Protect recommended copies automatically. Consider explicit lock/tag actions only where supported and confirmed. Keep dismantling outside Buildcraft and do not recommend clearing ambiguous or unverified copies.
