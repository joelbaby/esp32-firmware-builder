# Phase 1: isolated Fish development

Confirmed 30 November 2026. This portable plan records the agreed implementation
scope; private audit history and device configuration remain outside this repo.

Deliver a small Python 3.11+ profile CLI around exact Xiaozhi v2.6.0 inputs,
an extracted Fish Simplex module, an immutable reference and an isolated S3 Fish
development path. Retain the existing board/recipe and installed SDK/toolchains.
Native Xiaozhi must never receive Fish-only sources, SDK changes or overrides.

The board is ESP32-S3 bread-compact-wifi-128x64 with the known 16 MiB/octally
connected PSRAM configuration. Existing C3 evidence does not establish Fish C3
support. Reject unsupported combinations explicitly.

## Ownership

The builder owns profiles, exact locks, acquisition, scheduling, isolated assembly,
build execution and provenance. Fish owns transport/session/audio-policy source,
its LiveKit patch and narrowly versioned integration. Existing optional modules
retain ownership of their implementations. Product activation models and private
integration remain outside public Fish source.

Phase 1 may retain the existing all-features integration dependency. Document it
honestly; full optionality and the sixteen-profile matrix are later work. Retain
the existing transcript action routing. No cloud tool migration or behaviour fixes.

## Contracts

- `plan` validates local metadata without fetching, installers or credentials.
- Explicit locks select immutable commits, profile/catalog identity, installation
  order, patch/component digests and SDK/toolchain identity. Ordinary builds do not
  update them. Native and Fish use their own compatible component resolution.
- Builds acquire only selected inputs and use fresh isolated assembly; strict
  installers retain their refusal semantics. Cache reuse validates identity.
- Local Fish overrides are explicit, content-digested and development-only.
  Native/reference profiles reject overrides that would change their identity.
- Missing installed prerequisites produce actionable errors without setup/downloads.
- Human-readable module integration and reproducible CLI commands accompany delivery.

## Validation and delivery

Test at the CLI, installer and build-output boundaries, reusing existing Fish
policy tests. Compile the experimental S3 build and representative native path;
establish a fresh reference baseline. Prove a Fish-only edit changes experimental
assembly while native source and reference pins/source remain unchanged.

Review Standards and Spec independently before publication. Publish only reviewed
redistributable source. The builder is public; existing repository visibility is
preserved. Private profiles, recordings, credentials and historical audit artifacts
remain private. Publish module revisions before builder locks that consume them.
Deliver scoped commits through codex/ branches and reviewed merges, respect branch
protections and validate a fresh checkout of pushed sources with remote pins and
existing tools. Record concrete blockers rather than claiming completion.

No SDK/IDE/toolchain installation, upstream upgrade, firmware flashing, connected
Fish session, cloud-agent modification or later phase is authorized here.
