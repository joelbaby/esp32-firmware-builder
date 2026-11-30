# Phase 1 software acceptance — 1 December 2026

Fresh GitHub checkouts completed native and experimental S3 compilation, image
merging and CLI provenance verification. No local Git source substitution was
used. A second experimental build used an explicit Fish-only diagnostic override.
All three builds reused the installed toolchain, clean SDK reconstructed from
existing Git objects, and authenticated local component payloads. No tools or
SDKs were installed or upgraded.

| Application | Bytes | SHA-256 |
| --- | ---: | --- |
| Native | 2,510,016 | `8bae7979383aa27edb94ff0282d2e792dea0d7ed6ed35606ca62e2f4fbeb2bf2` |
| Pinned Fish | 3,341,824 | `5899d87e733b9a89f20a1d53805f5425a4e4bf90bb4926568090c2c2f6f0a545` |
| Edited Fish | 3,341,856 | `235641de55ce25976fc19d3f28b139dff3a8f1aab386a98eef4349e185589d7a` |

All images fit the stock app partition (4,128,768 bytes). The generated locale
header is recorded as an artifact. Original dependency lock bytes remain
unchanged. The exact XPowersLib 0.3.3 representation passes the installed official
component manager's strict per-file validation; all 82 authenticated payload
entries match and a tampered copy is rejected. No legacy directory-hash gate is
added to that accepted representation.

The diagnostic marker occurs once in the edited app and zero times in native or
pinned Fish apps. Pinned and edited Fish builds use the same profile identity;
only the explicit override changes source and output. Fresh native and reference
source hashes match the corresponding pre-mutation baselines. The reference was
freshly assembled and verified; historical reference compilation was reused.
Native source contains no Fish protocol or LiveKit component. Working Ted's
37 tracked files, original commit and clean status are unchanged.

The 17 builder checks, 11 installer checks, three original Fish policy tests and
host example pass. Independent Standards and Spec reviews passed corrected code
and the generated private profile metadata. Full optional-add-on independence,
C3 expansion, hardware acceptance and cloud behavior are outside Phase 1. No
flashing, deployment or paid session was performed.
