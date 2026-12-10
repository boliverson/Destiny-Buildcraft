# Native equip: read-only preflight

The planner is pure and rejects the entire preview when an exact copy, slot, class, or transfer status cannot be verified. It requires all eight gear slots, protects against duplicate IDs (including conflicting source records), and checks Exotic limits. It only describes moves and equips: no live API route or write adapter is connected.

## Before enabling gear writes

- Resolve the build on the server using a current, account-bound recipe. Preserve exact instance IDs internally. Never treat IDs or Manifest definitions from the browser as authoritative.
- Use a complete Bungie profile from the same membership and verify the selected character and freshness. Confirm inventory capacity and that equipping is available in the current activity. Do not move an equipped item off another character.
- Show expected moves and any unsupported settings, then require explicit user confirmation. Bind the confirmation to the user, account, character, and exact plan with a short expiry. Recheck the live state before sending actions and stop on unexpected changes.
- Check the result for each gear item and read the equipped inventory back. Stop on a partial error and explain the current locations; don't claim success after a transfer alone. Any replay, reset, or compensation needs its own reviewed rules.
- Keep subclass, Artifact, and mods manual until supported and tested independently. Neither this preview nor automated tests use live game writes.

Official Bungie references: [TransferItem](https://bungie-net.github.io/multi/operation_post_Destiny2-TransferItem.html), [EquipItems](https://bungie-net.github.io/multi/operation_post_Destiny2-EquipItems.html), and [transfer statuses](https://bungie-net.github.io/multi/schema_Destiny-TransferStatuses.html).
