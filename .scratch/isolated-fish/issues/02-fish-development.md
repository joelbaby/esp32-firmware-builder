# 02: Independent experimental Fish development

Status: ready-for-agent
Blocked by: 01

## What to build

An owning Fish source repository and experimental S3 profile that permit Fish-only
edits without editing the working product. Extract transport/session/audio policy
and LiveKit patch; retain current action routing and document remaining coupling.

## Acceptance criteria

- [ ] Fish-owned source and LiveKit patch have their own installer and version identity.
- [ ] Public payload excludes private implementations, models, recordings and credentials.
- [ ] Product/shared integration remains explicit and narrowly scoped.
- [ ] Experimental builds consume Fish source independently of reference source.
- [ ] Explicit local overrides record content digests and development-only provenance.
- [ ] Installer refusal tests and existing Fish policy regressions pass.
- [ ] Experimental S3 firmware compiles with installed tools and pinned dependencies.
- [ ] Human integration and exact reference/experimental build commands are documented.

## Comments

Wrapping the existing product build alone does not satisfy this ticket. Full
optional-add-on independence remains later work; retained coupling must be visible.
