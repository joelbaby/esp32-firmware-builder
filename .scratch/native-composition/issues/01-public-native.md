# 01: Public native composition

Status: ready-for-agent
Blocked by: None

## What to build

Deliver Base, Faces, Sounds and Faces+Sounds through the existing CLI with exact pins, no private access and direct human instructions.

## Acceptance criteria

- [x] All four public selections resolve selected/transitive modules and order offline.
- [x] Sources are fetched only when selected, with no Willow access or credentials.
- [x] Existing owning installers produce verified isolated sources; exact component locks remain supported.
- [x] Focused CLI/assembly tests and matching historical evidence establish the public configurations.

## Comments

Resolution: completed

Completion takes effect with the merge of builder PR #2 and the coordinated owning-module PRs. Evidence is linked in the Phase 2 acceptance report.


User approved this split and the test boundaries on 1 December 2026. Root owns commits, review and delivery.

Completed validation and owning-module delivery are recorded in [Phase 2 acceptance](../../../docs/phase2-acceptance.md). Independent Standards and Specification reviews passed.
