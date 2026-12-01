# 02: Generic playback hooks and private consumer

Status: ready-for-agent
Blocked by: None

## What to build

Release only the generic compressed playback hooks needed for composition from the Shared Playback owner and migrate Willow while preserving its private behavior.

## Acceptance criteria

- [x] The merged Willow compatibility fix is reused.
- [x] Generic hooks are public, default PCM behavior is preserved, and public generators stay optional.
- [x] Willow policy, assets and resource choices remain private and unchanged.
- [x] Exact installer histories and collision/corruption/revision refusals survive new supported transitions.
- [x] Existing host tests plus targeted regression checks pass; owning-module integration docs are accurate.

## Comments

Resolution: completed

Completion takes effect with the merge of builder PR #2 and the coordinated owning-module PRs. Evidence is linked in the Phase 2 acceptance report.


User approved this split and the test boundaries on 1 December 2026. Root owns commits, review and delivery.

Completed validation and owning-module delivery are recorded in [Phase 2 acceptance](../../../docs/phase2-acceptance.md). Independent Standards and Specification reviews passed.
