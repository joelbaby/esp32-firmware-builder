# ESP32 firmware builder

Build pinned Xiaozhi firmware in disposable ESP32-S3 source directories. The public
profile selects Xiaozhi v2.6.0, ESP32-S3 bread-compact-wifi-128x64, 16 MiB flash,
octal PSRAM, SSD1306 128×64, English and the stock Hi ESP wake model.

## Plan and assemble

Run these commands from the repository root with Python 3.11 or newer and Git.

```sh
python3 -m firmware_builder list
python3 -m firmware_builder plan profiles/native-s3.toml
python3 -m firmware_builder assemble profiles/native-s3.toml --locked --output .work/native-source
python3 -m firmware_builder verify .work/native-source
```

`plan` reads local profile and recipe data. The public profile assembles only the
pinned Xiaozhi commit. Supply `--source xiaozhi=/path/to/existing/git-checkout` to
reuse a local commit object. Assembly leaves the existing checkout intact and
does not require ESP-IDF.

The supplied JSON lock pins the builder source identity, revisions, recipe, partition layout and
component resolution. To create a missing lock, run
`python3 -m firmware_builder lock profiles/native-s3.toml`. After reviewing a
deliberate input or builder implementation change with `plan`, use
`lock --refresh` to update the lock.

## Compile

Activate an existing clean ESP-IDF checkout at
`9a97f6c54ec638111ce55cd36581b3c192f15207` with its pinned submodules and Python
environment. Put the installed ESP32-S3 Xtensa GCC 15.2.0
(`esp-15.2.0_20251204`), CMake and Ninja on `PATH`. The selected profile requires
the exact component versions and hashes in its `.components.lock` file.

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
Verification checks source, configuration and artifact digests. The build also
checks that the application and generated assets fit the pinned partitions.
Firmware compilation and verification are software checks.

See [external recipe integration](docs/external-recipes.md) for the private
profile interface.
