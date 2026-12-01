# Phase 2 — Native S3 add-on composition

Status: ready-for-agent

## Problem Statement

Native users need independently selected Faces, public Sounds and private Willow
through the pinned builder, without installing public generators merely to obtain
Shared Playback. Existing owning modules and historical builds already cover much
of the integration; their work must be reused and their source ownership retained.

## Solution

Provide four public and four private native S3 configurations on the unchanged
Xiaozhi v2.6.0 board and installed SDK. Resolve selected and required modules with
reasons, install only those modules in disposable source trees, verify output and
privacy, and deliver reviewed owning-module revisions and consuming profile locks.

## User Stories

1. As a native user, I can build the base profile without any add-ons.
2. As a native user, I can select Faces without an audio add-on.
3. As a native user, I can select public Sounds without Faces.
4. As a native user, I can combine Faces and Sounds in a supported order.
5. As an authorized Willow user, I can use Willow with Shared Playback alone.
6. As an authorized Willow user, I can add Faces without public generators.
7. As an authorized Willow user, I can add public Sounds without Faces.
8. As an authorized Willow user, I can select all three add-ons.
9. As a user, I see automatically required playback modules and why they are needed.
10. As a public user, I need no private authentication and never access Willow.
11. As an owner, private assets, policy, profiles and artifacts remain private.
12. As a developer, ordinary builds retain exact source and dependency pins.
13. As a maintainer, generic playback hooks live in their public owning module.
14. As a PCM producer, my existing behavior is preserved by defaulted extensions.
15. As a Willow user, reply retention and selected resource policy are unchanged.
16. As a maintainer, collisions, corrupt receipts and unsupported revisions fail explicitly.
17. As a module consumer, I can follow direct integration instructions without this builder.
18. As an existing user, my working checkouts and accepted Phase 1 source pins remain unchanged.
19. As a reviewer, I can distinguish reused matching evidence from fresh validation.
20. As a user, I receive fetchable, reviewed and merged GitHub source plus usable profiles.

## Implementation Decisions

- Reuse the merged Willow receipt-compatibility fix; do not recreate it or edit
  sibling manifests during installation.
- Faces is optional and precedes audio layers when selected. Public Sounds and
  Willow require Shared Playback, but neither implies the other. Acquire a shared
  source repository once when it provides more than one selected module.
- Preserve the existing explicit CLI, exact locks, independent assemblies,
  authenticated component checks, SDK requirements and source/artifact provenance.
- Public selections are resolved without loading private configuration or probing
  private repositories. Native Willow profiles live in its private owner.
- Move only generic compressed playback hooks needed for composition into the
  Shared Playback owner; keep recognition, retention, recording, diagnostics and
  selected resource policy private. Do not invent a general playback framework.
- Preserve released installer behavior and supported old inputs, including C3;
  adding new C3 combinations or building a C3 matrix is outside this phase.
- Refresh builder identity fields deliberately if implementation changes make
  locks stale; do not change existing Phase 1 module pins or dependency resolutions.
  Keep the accepted Phase 1 builder revision available for its existing locks.
- Root owns review and publication. Use only Sol/Astra/Luna, with no child delegation.

## Testing Decisions

User confirmed the existing CLI, installer-command, assembled/build-output and
module host-test entry points. Use red/green behavior tests for changed contracts,
existing runtime fixtures for generic/consumer behavior and exact negative
installer checks. Match historical evidence by source and configuration before
reuse. Fresh builds address changed compiled code and missing combinations;
source-equivalence proof may reuse matching prior compilation. Verify selected
resources and private asset bytes, not merely symbol names. Record device and
cloud behavior as untested. Independently review Standards and Spec.

## Out of Scope

Phase 3 Fish optionality; Duplex; new boards; SDK/toolchain installation; upstream
upgrades; flashing; connected sessions; device/cloud migration; unrelated fixes.

## Further Notes

The user accepted three slices: public composition; generic playback ownership
and private consumer migration; private composition with acceptance/delivery
blocked by both. Phase 1 is accepted and must remain usable at its pinned revision.
The final report marks each Phase 2 acceptance criterion met or blocked.

Final outcome: [Phase 2 acceptance](../../docs/phase2-acceptance.md). Six fresh builds and two matching historical builds cover all eight profiles. Phase 3 remains unstarted.

## Comments

Resolution: completed

Completion takes effect with the merge of builder PR #2 and the coordinated owning-module PRs. Evidence is linked in the Phase 2 acceptance report.
