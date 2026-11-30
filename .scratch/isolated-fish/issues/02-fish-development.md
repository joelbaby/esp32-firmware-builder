# 02: Independent experimental Fish development

Status: ready-for-agent
Resolution: completed; final delivery is the maintained-branch merge of PR #1
Blocked by: 01

## What to build

An owning Fish source repository and experimental S3 profile that permit Fish-only
edits without editing the working product. Extract transport/session/audio policy
and LiveKit patch; retain current action routing and document remaining coupling.

## Acceptance criteria

- [x] Fish-owned source and LiveKit patch have their own installer and version identity.
- [x] Public payload excludes private implementations, models, recordings and credentials.
- [x] Product/shared integration remains explicit and narrowly scoped.
- [x] Experimental builds consume Fish source independently of reference source.
- [x] Explicit local overrides record content digests and development-only provenance.
- [x] Installer refusal tests and existing Fish policy regressions pass.
- [x] Experimental S3 firmware compiles with installed tools and pinned dependencies.
- [x] Human integration and exact reference/experimental build commands are documented.

## Comments

Wrapping the existing product build alone does not satisfy this ticket. Full
optional-add-on independence remains later work; retained coupling must be visible.


Final acceptance: fresh GitHub native, pinned Fish and explicit Fish-override
builds and CLI verification passed; reference assembly and preserved-baseline
checks passed. All 17 builder checks and the Fish installer/policy checks pass.
Independent Standards and Spec reviews have no unresolved findings. Dependency
locks, working Ted and installed tools are preserved. Fish remains private by the
user's latest decision. See `docs/validation/phase1.md` and the final GitHub PR.
