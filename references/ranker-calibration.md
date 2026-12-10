# Calibrating Buildcraft’s ranker

The ranker scores candidate gear and complete builds against a scenario. It does not learn from a player's inventory or automatically adjust when somebody prefers another gun. Before beta, tune the existing rules against repeatable comparisons rather than train a model on a small group's preferences.

## Capture a useful disagreement

Record the mode and goal; class and subclass; distance, activity or PvP map; the suggested roll and exact challenger roll; and why one played better. Note trigger uptime, ammo and range, relevant Catalyst status, and whether teammates or easy adds were present. Record a tie or “depends” when appropriate. For a boss, compare repeated damage windows with the same team bonuses and boss conditions. For Crucible, record lane and playstyle, not just a single match’s score.

A useful first set: an add-heavy PvE clear, a short ranged boss window, and opposite close/long PvP lanes. Keep separate examples to check that changing a weight for one scenario doesn't hurt the others. Store only anonymized or synthetic fixture data here, not full inventories, player identifiers, or live reports.

## Diagnose before changing a weight

1. **Not in the capture:** live recommendations only use owned exact copies seen by Bungie. A Collections assumption is not a piece we can equip.
2. **Candidate shortlist:** many duplicate or highly rated rolls can crowd out a weapon before its best legal trio is considered. The ranker now retains up to two distinct Exotic candidates per slot beyond the general shortlist. It is not an exhaustive search of every trio.
3. **No legal pairing:** compare complete builds, not isolated guns. Check the Exotic weapon limit separately from the Exotic armor limit and preserve subclass and armor requirements.
4. **Scores lower or effect unmodeled:** a suitable Legendary can still win. The report compares the highest evaluated fit on both sides when both are available. It shows a separate full build if the alternative is within the existing variety margin. PvP currently scores stats, lane fit and pairing but does not give credit for unique Exotic effects; PvE credits modeled effects only under their assumptions.

For a named challenge, the existing offline shortlist command supports `--require-weapon "Name"` with the same `--class`, `--subclass`, `--mode`, and scenario flags as the baseline. Use `--owned-exotics-only` for parity with the private site. Compare candidate evidence and assumptions instead of subtracting scores across those two runs: the relative baseline is recalculated when the pool changes.

Promote a validated disagreement to a regression test. Tune one rule at a time and check held-back cases, inventory eligibility, top-choice stability, and runtime. “Better” scores are not measured DPS or guaranteed wins. One player’s preference can be a useful alternative without becoming a global bonus.
