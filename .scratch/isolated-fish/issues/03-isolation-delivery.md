# 03: Isolation proof and reviewed GitHub delivery

Status: ready-for-agent
Blocked by: 01, 02

## What to build

Evidence that a Fish-only edit changes only experimental output, followed by
independent review and maintained-branch delivery with a fresh remote-input check.

## Acceptance criteria

- [ ] A meaningful Fish-only edit changes experimental source/output identity.
- [ ] Reference pins/source and representative native assembly remain unchanged.
- [ ] Working product tracked files and revision match the initial baseline.
- [ ] Standards and Spec reviews have no unresolved blocking findings.
- [ ] Source, docs, spec/tickets and review records are published without private material.
- [ ] Module revisions are pushed before consuming builder locks.
- [ ] Scoped reviewed changes reach maintained branches respecting protections.
- [ ] A fresh pushed checkout validates remote input revisions with installed tools.
- [ ] Repository/PR URLs, commit IDs, build commands and limitations are recorded.

## Comments

Root owns independent review, integration and publication. No device/cloud access
is included. Private evidence stays outside public repositories.
