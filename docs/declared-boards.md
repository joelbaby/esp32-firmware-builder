# Declared board development inputs

Issued profiles and their original Builder fingerprints remain immutable.
New native public development consumers can pin selected public module revisions;
unselected sources, private overrides and conflicting pins are refused.

A native profile may add a hardware table declaring:

- source: the exact public board-owner URL and 40-character revision;
- descriptor_path: the descriptor's repository-relative source path;
- descriptor and descriptor_sha256: the local, byte-identical descriptor snapshot;
- component_lock: the ordinary target-specific Component Manager lock.

The acquired descriptor must match both the lock's snapshot/hash and the selected
source commit. It declares target/compiler, flash/PSRAM, partition path/hash/fit,
build options, capabilities, pins, permitted override values and effective required
configuration. Firmware implementation remains in the owner. The existing S3
implementation stays upstream; legacy public/private/Fish profiles retain their
ordinary paths. Fish C3 and native Ted activation are unsupported.

The optional pin_overrides table selects only supported, nonconflicting pins.
A configuration table separately declares sdkconfig lines and selected compatibility
integrations. The update-policy integration is profile-selected, never implicit in
the board descriptor. Hardware-defining symbols cannot be overridden as ordinary
profile configuration. Profile settings apply after selected-target defaults.
Generated configuration and unchanged Component Manager locks are checked before
native compilation and again with source/artifact/fit verification.

Use the normal plan, lock, assemble, build and verify commands. Source acquisition
is public and credential-isolated for public combinations. New exact owner pins use
the development table and produce development-only receipts. No hidden sibling
paths are resolved; --source is an explicit local Git acquisition option whose
exact pinned source is still checked. Old issued locks remain stale under changed
Builder fingerprints until deliberately adopted in new consumer metadata.

Direct integration uses the owner tools documented by each module. Board support
is installed once before selected display integration. C3 base/Faces never need
Sounds, Willow, Fish or Ted source. Later C3 Sounds/Willow qualification remains a
separate obligation.

The component preparation CLI accepts an explicit --target esp32c3 or esp32s3;
its default remains S3 for existing callers. Acquisition permissions are a separate
operational prerequisite: do not run its network-capable preparation without the
appropriate authorization. Already verified offline bundles use build's existing
--managed-components option.

## Native add-on subsets

Declared native boards support the four public subsets and the four subsets with
the private native owner contract. Hardware declarations do not grant private
access: omitted private sources are never resolved or acquired. A private selection
uses the existing `[private]` declaration with pinned owner contract and installer
hashes, plus the same `[hardware]`, `[configuration]` and explicit development pins.
The owner contract binds board, target, base, all four supported private subsets,
public dependencies and required SDK settings. Profile names are owner declarations,
not firmware feature gates. Provenance records the target-specific contract path.

On canonical C3 the required install sequence is board, optional Faces, Shared
Playback once for Sounds or the private producer, optional Sounds, optional private
owner, and selected generic profile integration. The Builder verifies each selected
owner's exact transition when their registration files overlap. It contains no
private playback policy or canonical board firmware. Existing S3 catalogs and issued
locks keep their meaning; development pins never update them implicitly.
