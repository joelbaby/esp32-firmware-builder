# Phase 4 software release

The release CLI builds the pinned ESP32-S3 configurations from fresh Git checkouts. The four public native configurations passed full-lane validation. Authorized private owners also validated their complete lanes. Each compiled package records the builder and profile owner revisions, source revisions, SDK and compiler identity, component lock, linked features, image checks and artifact hashes.

| Release requirement | Result |
| --- | --- |
| Clean public build | A fresh native build succeeded with private authentication disabled. The only remote Git source in its trace was the selected public Xiaozhi repository. The trace recorded no credential-helper invocation. |
| Independent versions | The catalog records the required commit for each source release tag. The checked-in catalog binds each issued profile lock to a digest. The release CLI rejects stale profile/version records. Running `plan --remote-tags` also rejects a changed tag target. |
| Affected profiles and full release | A reviewed source version is promoted through explicit consumer locks. Changed profile inputs select affected configurations. An unfiltered release validates every supported profile in its lane. Each lane records whether its selection was full or partial. |
| Prerequisites and isolation | The installed toolchain built the firmware. The acquisition utility verifies exact registry versions, package contents and file checksums. Writable build and component cache directories are isolated per row. Hosted workflows upload no firmware or cache. |
| CI and Codex | Public pull-request host checks ran on GitHub. Firmware compilation ran locally on the pinned toolchain. A dedicated online runner is a prerequisite for hosted firmware. The Codex local environment actions use the same release CLI. |
| Publication | The builder and separately reviewed module source have immutable release identities. Shared Playback has its own source-only package. The full Sounds tag and Sounds-bearing binary uploads are withheld because the musical fixture has no recorded redistribution clearance. Existing locked Sounds builds remain supported. |

Follow the [fresh-checkout prerequisites](clean-prerequisites.md), [release commands](release-workflow.md), and [version update procedure](module-versions.md). The [builder pull request](https://github.com/joelbaby/esp32-firmware-builder/pull/4) contains the reviewed release implementation. Device acceptance remains pending.
