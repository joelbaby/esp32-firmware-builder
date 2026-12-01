# 02: Generic playback hooks and private consumer

Status: ready-for-agent
Blocked by: None

## What to build

Release only the generic compressed playback hooks needed for composition from the Shared Playback owner and migrate Willow while preserving its private behavior.

## Acceptance criteria

- [ ] The merged Willow compatibility fix is reused.
- [ ] Generic hooks are public, default PCM behavior is preserved, and public generators stay optional.
- [ ] Willow policy, assets and resource choices remain private and unchanged.
- [ ] Exact installer histories and collision/corruption/revision refusals survive new supported transitions.
- [ ] Existing host tests plus targeted regression checks pass; owning-module integration docs are accurate.

## Comments

User approved this split and the test boundaries on 1 December 2026. Root owns commits, review and delivery.
