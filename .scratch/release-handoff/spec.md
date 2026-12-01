# Release workflow and clean checkout handoff

Status: ready-for-agent

## Problem and scope

A maintainer needs to reproduce a supported S3 build on a computer with the pinned ESP-IDF and toolchain, and to know exactly which versions were tested together. The accepted profiles already specify the firmware inputs. Phase 4 adds independently identifiable module versions, explicit profile release records, and a repeatable release check.

## Maintainer outcomes

1. Prepare only the required locked component versions, manifests and verified files from official sources or a valid installed cache. Build from fresh Git checkouts using the documented prerequisites.
2. Determine which supported profiles consume a changed module. Validate all supported combinations at release. Public native jobs use public inputs without private credentials. Private owners keep their inputs, logs, caches and outputs in authorized environments.
3. Identify each selected module by the recorded immutable commit. Updating a module version does not change an issued profile. A maintainer deliberately reviews a new pin and lock to make it part of a new profile release.
4. Run the documented CLI from a shell, Codex action or CI runner. Collect module/SDK revisions and output hashes. Record which checks ran and the compiler evidence used.
5. Inspect complete source and notices before publishing a module. Respect the distribution terms of each selected input and distinguish software verification from device acceptance.

## Validation

Exercise prepare/plan/build/verify via their command-line interfaces, version and lock verification against Git refs, complete and affected profile selection, cache identity and public/private isolation. Validate the supported S3 matrix and the named product regression. Exercise valid cached files and refusal of changed content. Reuse installed tools. Device operations, paid sessions, SDK upgrades, new boards and protocol changes are outside this phase.
