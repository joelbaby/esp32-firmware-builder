# 03: Isolation proof and reviewed GitHub delivery

Status: ready-for-agent
Resolution: completed; final delivery is the maintained-branch merge of PR #1
Blocked by: 01, 02

## What to build

Evidence that a Fish-only edit changes only experimental output, followed by
independent review and maintained-branch delivery with a fresh remote-input check.

## Acceptance criteria

- [x] A meaningful Fish-only edit changes experimental source/output identity.
- [x] Reference pins/source and representative native assembly remain unchanged.
- [x] Working product tracked files and revision match the initial baseline.
- [x] Standards and Spec reviews have no unresolved blocking findings.
- [x] Source, docs, spec/tickets and review records are published without private material.
- [x] Module revisions are pushed before consuming builder locks.
- [x] Scoped reviewed changes reach maintained branches respecting protections.
- [x] A fresh pushed checkout validates remote input revisions with installed tools.
- [x] Repository/PR URLs, commit IDs, build commands and limitations are recorded.

## Comments

Root owns independent review, integration and publication. No device/cloud access
is included. Private evidence stays outside public repositories.


Final acceptance: fresh GitHub native, pinned Fish and explicit Fish-override
builds and CLI verification passed; reference assembly and preserved-baseline
checks passed. All 17 builder checks and the Fish installer/policy checks pass.
Independent Standards and Spec reviews have no unresolved findings. Dependency
locks, working Ted and installed tools are preserved. Fish remains private by the
user's latest decision. See `docs/validation/phase1.md` and the final GitHub PR.
