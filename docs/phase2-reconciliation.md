# Phase 2 acceptance reconciliation

Final results: [Phase 2 acceptance](phase2-acceptance.md).

Scope confirmed 1 December 2026: native Xiaozhi v2.6.0 on the existing S3
bread-compact-wifi-128x64 board, with optional Faces, public Sounds and private
Willow. Phase 3 Fish optionality is excluded. This phase assembles independently
maintained GitHub modules; it does not recreate completed integrations.

| Plan requirement | Completed evidence to reuse | Phase 2 work |
| --- | --- | --- |
| Owning Willow compatibility fix replaces temporary manifest edit | Reviewed owning-module fix already merged | Consume the merged fix; retain exact receipt/refusal behavior |
| Public generic compressed playback interface and private consumer | PCM shared ownership already exists; compressed hooks remain in private integration | Extract only generic composition hooks to Shared Playback; migrate Willow without changing private policy/assets |
| Native Willow with shared-only, Faces, public Sounds, or both compiles | Historical shared-only and all-add-on builds exist at older module groups | Four declared private profiles and targeted compilation for changed inputs and missing combinations |
| Four non-Willow configurations work | Matching Base and Faces builds exist; older Sounds combinations exist | Prove Base/Faces assembly equivalence; compile two changed Sounds configurations |
| Private outputs stay private; omitted Willow is neither fetched nor embedded | Existing source ownership and private repositories; native isolation from Phase 1 | Verify selection-based acquisition without private credentials and feature/asset absence in public outputs |
| Compiled resource policy follows selection | Existing public defaults and private Willow policy | Verify defaults versus Willow queue/scratch policy and exact private asset identity |
| Collisions, corrupt receipts and unsupported revisions fail explicitly | Existing strict installer/refusal tests | Retain and extend focused tests for the coordinated source transitions |
| Owning releases and builder profiles/locks delivered together | Independent repositories already exist; Phase 1 delivery complete | Publish reviewed owner commits before consuming locks, verify remote inputs, merge reviewed changes |
| Human-readable direct integration | Existing module docs and commands | Fill only new interface/composition gaps; document optional generators and supported pins |

The evidence boundary is input identity, not a similar profile name. Historical
compilation is reused only where selected source/configuration matches. Firmware
compilation is not hardware acceptance. No SDK/toolchain installation, flashing,
cloud sessions or upstream upgrades are included.

Approved internal slices are public native composition; generic playback hooks
with private consumer migration; and private composition/acceptance/delivery
blocked by both. Tests use the existing CLI, installer commands, assembly/build
outputs and module host-test entry points. The final acceptance report marks
each requirement with its evidence and delivery links.
