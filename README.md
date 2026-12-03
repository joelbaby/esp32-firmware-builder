# ESP32 firmware builder

Build pinned Xiaozhi firmware in disposable ESP32-S3 source directories. Every public
profile uses Xiaozhi v2.6.0, ESP32-S3 bread-compact-wifi-128x64, 16 MiB flash,
octal PSRAM, SSD1306 128×64, English and the stock Hi ESP wake model.

| Profile | Add-ons |
| --- | --- |
| `profiles/native-s3.toml` | Base firmware |
| `profiles/native-s3-faces.toml` | Animated Faces |
| `profiles/native-s3-sounds.toml` | Local Sounds |
| `profiles/native-s3-faces-sounds.toml` | Animated Faces and Local Sounds |

## Plan and assemble

Run these commands from the repository root with Python 3.11 or newer and Git.

```sh
python3 -m firmware_builder list
python3 -m firmware_builder plan profiles/native-s3-faces-sounds.toml
python3 -m firmware_builder assemble profiles/native-s3-faces-sounds.toml --locked --output .work/native-faces-sounds
python3 -m firmware_builder verify .work/native-faces-sounds
```

`plan` works offline and reports pinned sources, selected add-ons, automatically
required modules and installation order. Local Sounds requires Shared Playback.
The two audio modules come from one repository, and the builder installs Faces
first when selected. Public profiles use public sources and need no credentials.
Public source fetches run with an isolated credential home. Build tools continue
to use the activated SDK and component cache environment.

To assemble offline, supply `--source ID=/path/to/existing/git-checkout` once for
each ID reported under `sources` in the plan. For Faces and Sounds together those
IDs are `xiaozhi`, `faces` and `sounds`. Each local repository must contain the
pinned commit, and the builder reads that commit without changing your checkout.
Assembly does not require ESP-IDF.

The supplied JSON lock pins the builder source identity, revisions, recipe, partition layout and
component resolution. To create a missing lock, run
`python3 -m firmware_builder lock profiles/native-s3.toml`. After reviewing a
deliberate input or builder implementation change with `plan`, use
`lock --refresh` to update the lock.

## Compile

Activate an existing clean ESP-IDF checkout at
`9a97f6c54ec638111ce55cd36581b3c192f15207` with its pinned submodules and Python
environment. Put the installed ESP32-S3 Xtensa GCC 15.2.0
(`esp-15.2.0_20251204`), CMake and Ninja on `PATH`. Profiles with Faces use
`profiles/native-s3-faces.components.lock`. Base and Sounds use
`profiles/native-s3.components.lock`. Both locks pin the exact component versions
and hashes. Use the same `--source` options with `build` for offline source acquisition.

```sh
python -m firmware_builder build profiles/native-s3.toml --locked --output .work/native-build
python -m firmware_builder verify .work/native-build
```

For either assembly or build, choose a fresh output directory. Existing local
component cache entries are validated with the activated SDK's component
manager. Use `--managed-components /path/to/existing/managed_components` to
reuse a component with a matching local receipt and valid file checksums. The
builder reports missing prerequisites and leaves tool installations untouched.

A successful run writes `provenance.json` and the generated tree under `source/`.
A successful compile includes the app and merged images in `source/build/`.
Verification checks source, configuration and artifact digests. Native add-on
checkouts must contain the exact pinned Git files and executable modes.
The build also checks that the application and generated assets fit the pinned
partitions.
Firmware compilation and verification are software checks.

See [external recipe integration](docs/external-recipes.md) for private Fish
Simplex composition, pinned inputs, development overrides and lock refreshes.

See [private native integration](docs/private-native.md) for using compatible
profiles supplied by a private add-on owner.

Validation and delivery: [Phase 2 acceptance](docs/phase2-acceptance.md).

[Phase 3 acceptance](docs/phase3-acceptance.md) covers Fish optionality and the native isolation check.

## Release and fresh-checkout builds

Start with [clean prerequisites](docs/clean-prerequisites.md), then use the [release workflow](docs/release-workflow.md) to test a changed module or build the full public suite. The [version update guide](docs/module-versions.md) explains which exact commits and lock digests identify an issued profile.

See the [Phase 4 software release results](docs/phase4-acceptance.md) for validated coverage and publication status.

For reviewed private development consumers, see [explicit development dependency inputs](docs/development-inputs.md). Ordinary catalog selections and issued locks remain unchanged.
