# Private native profile integration

An authorized user supplies an explicit private profile from the owning
repository. Public `list` and public profile resolution use the files in the
builder's own public catalog.

From the builder checkout, use a compatible private profile and its sibling
JSON lock and contract snapshot.

```sh
python3 -m firmware_builder plan "$PRIVATE_PROFILE"
python3 -m firmware_builder assemble "$PRIVATE_PROFILE" --locked --output "$PRIVATE_ASSEMBLY"
python3 -m firmware_builder verify "$PRIVATE_ASSEMBLY"
```

Use Git authentication configured for the private source, or provide the pinned
commit via `--source willow=/path/to/authorized/git-checkout`. Supply local
checkouts for the other source IDs in the plan to assemble offline. With the
existing SDK and managed component payloads activated, use `build` in place of
`assemble` and choose a fresh private output directory. Keep profiles, locks,
plans, source checkouts, logs and artifacts in authorized locations.

The fixed native recipe applies Faces first when selected, installs Shared
Playback using its public owner, then runs the selected private owner's
`tools/install_xiaozhi.py` with `--target esp32s3`. Shared Playback and Local
Sounds use one source checkout. The builder selects the installer's
`--part shared-playback` when only the playback dependency is needed and
`--part all` when Local Sounds is selected.

The private owner supplies the HTTPS source and full commit, a local contract
snapshot, and SHA-256 digests for the snapshot and installer. The snapshot is
a copy of `integrations/xiaozhi/native-s3-builder.json` from that revision. It
declares the supported base, board, target, mode, all four named add-on
combinations, required Shared Playback, compatible public source revisions and
expected boolean SDK settings. Planning checks the snapshot offline. Before invoking any installer,
assembly compares acquired files and executable modes with their pinned Git
trees and checks the private contract and installer hashes. Verification checks
the pinned add-on checkouts, marked distribution, expected source features and
firmware SDK settings when a build is present.
