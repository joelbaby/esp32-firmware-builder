# Phase 3 software acceptance

The builder can assemble Fish Simplex on the pinned ESP32-S3 bread-compact-wifi-128x64 from a private owner's locked profile. Each selection starts with the same Xiaozhi v2.6.0 base. The existing public catalog continues to build native Xiaozhi.

| Criterion | Verification |
| --- | --- |
| Conversation-only Fish | The minimal profile uses stock Hi ESP. Its acquired sources and linked firmware omit Faces, sound generators, Willow and product wake models. |
| Optional features | Eight stock firmware builds cover every subset of Faces, Sounds and Willow. The builder selects Shared Playback once when Sounds or Willow needs it. Willow alone uses no public generators. |
| Product activation | A ninth profile selects all three add-ons and the product wake models. The private owner documents the differences from the preserved reference and provides direct integration commands. |
| Native isolation | All eight native profiles were assembled afresh using the published builder. Their firmware source trees, selected pins and component locks matched the accepted native builds. Their retained application hashes were rechecked. |
| Software behavior | Host tests exercised output drain, recovery, follow-up, microphone mute, transcript handling and late stock wake detection. Linked-image checks verified selection, asset inclusion and partition fit on each Fish profile. |
| Review and preservation | Independent Standards and Spec reviews covered owner source and consuming locks. The 30 builder tests passed. The working Ted checkout and the installed SDK retained their baseline state. |

The Fish builds used the published Git inputs, the pinned LiveKit archive and existing validated managed components. Stock profiles omit the four custom wake dependencies. The named product profile retains the historical resolution. The owner guide includes the nine profile names, selected dependencies, build commands and software evidence.

For a public native build, follow the [builder README](../README.md). For an authorized private build, use the profile and archive supplied by the owner with the [external recipe commands](external-recipes.md). Each completed firmware build retains its source identity, effective configuration and artifact hashes in its output directory.

Physical wake recognition, audio output, button handling and recovery on a device await separate acceptance. The [builder change](https://github.com/joelbaby/esp32-firmware-builder/pull/3) contains the public implementation.
