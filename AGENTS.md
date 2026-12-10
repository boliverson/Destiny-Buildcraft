# Buildcraft contributor guidance

Read STATUS.md before changing behavior. Update STATUS.md and CHANGELOG.md when a shipped behavior or known limitation changes.

- Ask whether the output should be a Mobile web app or Downloadable HTML for a fresh run unless specified. No PDF.
- Separate PvE from PvP and scenario fit from weapon variety. Exotics earn their slot. Explain a useful alternative rather than forcing novelty. Fit scores are not measured DPS or proof of gameplay results.
- Preserve checked Kinetic, Energy and Heavy combinations, verified set/Artifact eligibility, and exact-copy roll details. Reports are manual, use selected weapon perks, and call out unverified gear and unlocks. Never invent gear, unlocks, overrides or equip success.
- Protect every exact weapon instance used by any final build or alternative. Fail closed on ambiguous copies or stale/unknown roll evidence. Never dismantle anything.
- Private Crucible draws across eligible PvE and PvP build families, independent of filters. Open the exact rolled setup in the report. Do not add external loadout handoffs.
- Tracked transfers are paused until native gear actions are available. Do not move live gear in tests.
- Use synthetic fixtures; never commit or publish real exports, personal reports or import links, credentials, or owner-specific deployment state. This public repository is for source and synthetic fixtures only; personal reports, runtime settings, and user-specific deployments must remain private.
- Run the Python and round-tracker test suites in README.md. State untested environments and unverified live actions explicitly.
