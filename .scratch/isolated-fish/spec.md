# Isolated S3 Fish development

Status: ready-for-agent

## Problem Statement

Fish changes currently live inside a fixed product recipe, making it difficult to
experiment without risking the working product or native Xiaozhi builds.

## Solution

Provide named pinned profiles and isolated generated builds, extract Fish-owned
source into its own repository, and allow explicit local Fish overrides for quick
development. Deliver reviewed, tested and remotely reproducible source on GitHub.

## User Stories

1. As a firmware developer, I can list supported profiles so I select validated combinations.
2. As a developer, I can plan offline without source acquisition or credential access.
3. As a developer, I can lock exact revisions so ordinary builds cannot drift.
4. As a developer, I get an explicit error for stale or missing locks.
5. As a developer, I can build a pinned reference in isolation from maintained checkouts.
6. As a Fish developer, I can edit the owning Fish module without editing the product recipe.
7. As a Fish developer, I can select a local override and identify its content in provenance.
8. As a maintainer, I can distinguish non-release development output from locked output.
9. As a native developer, I can assemble without Fish code, configuration or private credentials.
10. As a maintainer, I can compare a Fish edit against unchanged native and reference inputs.
11. As a builder user, I can reuse an existing compatible SDK and component cache.
12. As a builder user, missing prerequisites fail without automatic installation.
13. As a module consumer, I can integrate supported Fish sources using repository documentation.
14. As a maintainer, I can see remaining add-on coupling and hardware validation limits.
15. As a consumer, I can fetch delivered revisions remotely and reproduce software checks.
16. As an owner, my working checkout, deployed firmware and cloud agent remain unchanged.
17. As an owner, private profiles, recordings and credentials remain outside public publication.
18. As a maintainer, I can inspect independent review records and exact merged revisions.

## Implementation Decisions

- Use the existing recipes and immutable Xiaozhi v2.6.0/SDK/module inputs. Keep
  the known S3 board configuration; reject undeclared combinations.
- A small Python CLI uses TOML profiles and JSON locks/evidence. Begin with a
  finite supported catalog, not a general package manager.
- Separate immutable acquisition, writable assembly and maintained module sources.
- Extract Fish transport, session/audio-policy helpers and the versioned LiveKit
  patch. Keep product models and private implementation in private owners.
- Preserve existing transcript action routing. Shared integration changes are
  narrow, versioned and explicit; compatibility changes belong to their owner.
- Phase 1 can retain the full-feature integration dependency. Do not advertise
  minimal Fish or independent add-on support without evidence.
- Explicit private profile extensions are separate from public catalog planning.
- Root coordinates dependent slices, independent reviewers and GitHub delivery.

## Testing Decisions

- The public profile CLI is the primary seam: supported selection, offline plan,
  locked identity/refusals, source acquisition, development overrides and provenance.
- The module installer is the integration seam: supported inputs produce exact
  source transformations; unexpected input/overlap is rejected.
- Generated source and actual firmware artifacts are the end-to-end seam: selected
  backend/configuration, dependency lock, stock partition fit and artifact hashes.
- Reuse existing Fish policy regression tests rather than recreating their internals.
- Red/green one observable behaviour at a time. Compile only affected representative
  profiles; no historical full matrix. Hardware success is never inferred.
- Record pre/post tracked source hashes for preserved checkouts privately.

## Out of Scope

Full Fish optionality, sixteen combinations, C3 Fish, Duplex, upstream upgrades,
tool-routing changes, cloud sessions, flashing, hardware acceptance, new SDKs or
toolchains, private source publication and general-purpose package management.

## Further Notes

The agreed plan is the authority. GitHub delivery is required, including scoped
reviewed merges and a fresh remotely sourced validation. A local-only result is
incomplete. The source baseline is distinct from deployed binary identity.
