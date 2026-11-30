# Phase 1 independent review — 1 December 2026

Two independent root-created Sol reviewers assessed the changes against the
agreed Phase 1 specification and repository standards. Each reviewed the
corrected implementation after a consolidated correction pass.

- Builder reviewed tree: `9b26bff9ce37d37407dc975329415d9d384d235c`.
- Fish reviewed tree: `9dfd02a02e80b7360a7beaea91a0cb846d8bd53c`.
- Both repositories started from empty baseline
  `54991efcfa148637d1ab8f94508912305c691095`.

## Standards

Pass after correction. The initial review found two issues: private profile
metadata could disagree with a fixed recipe, and a supplied managed component
could use rewritten local checksums not tied to a trusted source. The corrections
bind the private profile contract to the exact executable adapter digest and
require managed payloads to match the locked directory digest or an independently
authenticated exact registry manifest. Link and special-file refusals are retained.

## Specification

Pass after correction. Unsupported private feature selections now fail during
offline planning and locking. The Fish repository documents direct integration
and compilation without requiring the builder. Full optionality and hardware
acceptance remain outside Phase 1.

## Validation at review

The full builder suite passed 17 tests, including five installed-component-manager
integration tests with verified fixtures. The reviewer independently ran all
12 CLI tests and validated both actual private recipe contracts offline. Fish's
11 installer tests, three unchanged host policy tests and standalone example
passed. Existing Fish source and the LiveKit patch were preserved byte for byte.

Actual compilation exposed the generated locale header at
`main/assets/lang_config.h`. The corrected wrapper records and checks that exact
build artifact while preserving source-only and arbitrary-source mutation guards.
Native and experimental compiler output was produced; initial wrapper completion
refused that generated file before the correction. Final fresh remote-build
results are recorded separately when complete. No device acceptance is implied.

## Final delivery acceptance

The root completed the fresh remote-input native, pinned Fish and edited Fish
builds and verified their provenance. The fresh reference assembly also passed.
See [software acceptance](../validation/phase1.md). The generated private profile
tree `da2d33a7eb0c423cb4500c8502110055f15e2fbd` passed independent Standards and
Spec followup review: exact published pins, adapter bytes, builder identity and
unchanged dependency lock; no archive, model or credential payload in the commit.
