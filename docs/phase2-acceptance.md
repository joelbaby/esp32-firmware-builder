# Phase 2: native S3 composition acceptance

Scope: pinned Xiaozhi v2.6.0 on ESP32-S3 bread-compact-wifi-128x64.
No new boards, upstream upgrades, hardware/cloud operations or Phase 3 work.
Validated 2 December 2026 (Australia/Perth): six fresh GitHub-input builds and
two source-equivalent historical builds pass. Delivery completes with the scoped
PR merges linked below.

## Acceptance criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| Reuse the owning Willow compatibility fix | Met | The private integration inherits the already merged fix and retains its historical receipt/refusal paths. |
| Public generic compressed playback; private consumer policy/assets remain private | Met | Independent source reviews passed. Eight lifecycle regressions cover drain, re-admission, rejection and Stop; portable PCM and historical C3 paths remain supported. |
| Four declared private native combinations compile | Met | All four fresh GitHub-input builds pass compilation and builder verification: shared-only, Faces, public Sounds and both optional add-ons. |
| Four non-Willow profiles work | Met | Final remote Base/Faces assemblies exactly match retained successful firmware inputs. Sounds and Faces+Sounds pass fresh compilation and verification. |
| Omitted Willow is neither acquired nor embedded; private outputs stay private | Met | Public Git traces contain only selected public endpoints, credential-isolation tests pass, and all four public images omit the exact private asset. Private profiles/images remain private. |
| Compiled resource policy matches selection | Met | Public builds retain the two-frame queue and full-frame codec path. Preprocessed compiler inputs and linked private images match their declared private resource policy; optional generators appear only when selected. |
| Collision, corrupt-receipt and unsupported-revision failures stay explicit | Met | Owning installer round trips and refusal checks pass, including historical C3/S3 receipt paths. |
| Coordinated owner releases and builder profiles/locks reach GitHub | Met by the scoped PR merges | Reviewed owner commits were published before consuming locks. Final validation acquired those exact GitHub objects without local overrides. See delivery links below. |
| Human-readable direct integration and profile instructions | Met | The [Builder README](../README.md), the private owner profile guide and owner installation documents explain supported pins, ordering, required infrastructure and optional generators. |

## Inputs and review

- Xiaozhi: `4de00aed740595a8713b01f8332b9b2cf30685bc`.
- Faces: `b32f91021d41bece84ef8179a9a2c558c6837623`.
- Shared Playback/public Sounds: `fff28916b04327599652d5f50e37ba2187359b7d`.
- ESP-IDF: `9a97f6c54ec638111ce55cd36581b3c192f15207`.
- ESP32-S3 compiler: GCC 15.2.0, `esp-15.2.0_20251204`.

Private source pins, contracts and asset identities remain in the private owner
and authorized local evidence. Public profiles contain no private source location.
The stock/Sounds and Faces component locks retain the same 74 resolved components;
their only difference is the base integration's manifest hash. No dependency
version/hash changes or SDK/toolchain installations were made.

Independent Standards and Specification reviews passed the module changes,
builder changes and final generated profile/lock data. See the
[review record](reviews/phase2-native.md). All 24 builder tests pass with the
published pins, without skips. Module host suites and targeted installer checks
passed; firmware evidence complements those tests rather than replacing them.

## Firmware matrix

| Native profile | Compile evidence | Verification |
| --- | --- | --- |
| Base | Reused after whole-source/configuration equality | Pass |
| Faces | Reused after whole-source/configuration equality | Pass |
| Sounds | Fresh, 304.79 s | Pass |
| Faces + Sounds | Fresh, 309.63 s | Pass |
| Willow + Shared Playback | Fresh | Pass |
| Faces + Willow + Shared Playback | Fresh | Pass |
| Sounds + Willow + Shared Playback | Fresh | Pass |
| Faces + Sounds + Willow + Shared Playback | Fresh | Pass |

All applications and generated assets fit the pinned partitions. Native images
exclude Fish/LiveKit inputs and Ted custom model bytes. Shared-only private rows
exclude public generator source, receipts and linked functions. Exact private
asset bytes occur only in private app/merged images. Hardware and cloud behavior
were not tested.

Public image SHA-256 identities (binaries are retained as build evidence, not
published as device releases):

| Profile | App bytes | App SHA-256 |
| --- | ---: | --- |
| `native-s3` | 2,510,016 | `8bae7979383aa27edb94ff0282d2e792dea0d7ed6ed35606ca62e2f4fbeb2bf2` |
| `native-s3-faces` | 2,703,456 | `158588e817a30380a2b956f5a52babb0ca95adc58eb70b2ed2f20726c9b10e82` |
| `native-s3-sounds` | 2,531,120 | `82250b976de5b474dca02c72bbde90f0c09202e55d13166b83d59f3598da1a18` |
| `native-s3-faces-sounds` | 2,724,560 | `16c58403bc9e1f8d7016e2e7f5d3e0e96c2206c00a55cafda1a44981a10d708d` |

## Delivery and integration

- [Builder PR #2](https://github.com/joelbaby/esp32-firmware-builder/pull/2).
- [Shared Playback/Sounds PR #1](https://github.com/joelbaby/esp32-local-sounds/pull/1).
- Private consumer source/profiles and existing Fish lock identity updates are
  reviewed in their private owning repositories. Private URLs, pins and image
  hashes are recorded there and in authorized local delivery evidence.

The owner source commits remain reachable through merge commits; consuming locks
continue to select the reviewed source revision rather than floating branch heads.
Module instructions: [Shared Playback/Sounds](https://github.com/joelbaby/esp32-local-sounds/blob/fff28916b04327599652d5f50e37ba2187359b7d/docs/installation.md)
and [Faces](https://github.com/joelbaby/esp32-oled-animated-faces/tree/b32f91021d41bece84ef8179a9a2c558c6837623).
The private owner supplies equivalent direct installation and profile instructions.

## Preservation and use

The two existing private Fish profile locks change only their builder identity.
Source pins, recipe inputs and component resolutions remain identical. The final
builder verifies the accepted Phase 1 native, Fish experimental and Fish override
outputs. Working Ted's 37 tracked files and original module checkouts are unchanged;
the installed SDK's existing local edits are preserved.

Use the four public profiles listed in the [README](../README.md). Authorized
users obtain four corresponding Willow profiles and their matching lock/contract
files from the private owner; see [private native integration](private-native.md).
Shared Playback is required infrastructure. Generators are selected only by the
`local-sounds` add-on. Every configuration uses a separate disposable source/build
directory. Default acquisition reads exact GitHub objects, with no development
overrides. Firmware compilation does not establish device or cloud acceptance.
