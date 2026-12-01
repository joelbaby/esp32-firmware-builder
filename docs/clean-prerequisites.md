# Build from a fresh checkout

Use a Bash shell, Git, Python 3.11 or newer and an existing ESP-IDF installation.
The ESP32-S3 profiles pin ESP-IDF commit
`9a97f6c54ec638111ce55cd36581b3c192f15207`, including its Git submodules. Use a
clean SDK checkout and activate its installed Python environment with
`idf-component-manager` 3.1.2. The compiler is Xtensa GCC 15.2.0
(`esp-15.2.0_20251204`). Have CMake and Ninja available. Installations can live
wherever you keep development tools.

```bash
# Point these variables at your installed SDK, tool store, and Xtensa bin directory.
export IDF_TOOLS_PATH="$MY_IDF_TOOLS"
source "$MY_IDF_CHECKOUT/export.sh"
export PATH="$MY_XTENSA_BIN:$PATH"
git -C "$IDF_PATH" rev-parse HEAD
git -C "$IDF_PATH" status --short
git -C "$IDF_PATH" submodule status --recursive
python -m pip show idf-component-manager
xtensa-esp32s3-elf-gcc --version
```


If your registered ESP-IDF installation and clean source checkout are separate, activate the registered environment first. Set `MY_REGISTERED_IDF` to the installed checkout with its configured target list, `MY_CLEAN_IDF` to a clean source checkout of the required revision and submodules, and `MY_XTENSA_BIN` to the installed compiler directory. This path also supports an installation where the compiler is stored separately from the Python tools.

```bash
export IDF_TOOLS_PATH="$MY_IDF_TOOLS"
source "$MY_REGISTERED_IDF/export.sh"
export IDF_PATH="$MY_CLEAN_IDF"
export PATH="$MY_XTENSA_BIN:$PATH"
python -c 'from importlib.metadata import version; assert version("idf-component-manager") == "3.1.2"'
xtensa-esp32s3-elf-gcc --version
```

The first Git command should print the pinned commit. The status should be empty,
and populated submodules should match the revisions recorded by the SDK.
Planning, assembly and host tests use the builder checkout directly. Compilation
also requires the activated SDK and its exact locked components.

## Prepare ESP Component Registry inputs

From the builder repository root, choose a new work directory. The preparation
command accepts the ESP-IDF component locks for the profiles you intend to
compile. It uses the activated Component Manager to acquire and validate exact
public registry packages. Public profiles require no private credentials.

```bash
work="$(mktemp -d)"
python tools/prepare_components.py --output "$work/prerequisites" \
  profiles/native-s3.components.lock profiles/native-s3-faces.components.lock

export IDF_COMPONENT_LOCAL_STORAGE_URL="$(python -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).resolve().as_uri())' "$work/prerequisites/registry-replay")"
export IDF_COMPONENT_CACHE_PATH="$work/build-component-cache"

python -m firmware_builder build profiles/native-s3.toml --locked \
  --managed-components "$work/prerequisites/managed_components/native-s3.components.lock" \
  --output "$work/native-s3-build"
python -m firmware_builder verify "$work/native-s3-build"
```

The manager checks the prepared component payloads using the local registry
replay. The new build-cache path makes the build use the prepared payloads
regardless of any pre-existing machine cache. Profiles with Faces use the
`native-s3-faces.components.lock` seed directory. For an authorized private
profile, include its owning repository's ESP-IDF component lock in the
preparation command, use the corresponding lock basename as the seed directory
and follow its owner instructions for additional inputs. Each lock gets its
own view because different profiles can lock different versions of a package.
Treat the prepared views as read-only. They share regular files internally to
limit disk use, and the builder copies them into each build output.

Preparation reads suitable existing Component Manager cache entries, downloading
an official archive only when the exact cache entry is absent. It downloads
each package's public metadata, verifies the exact locked identity and retains
only locked versions in the replay. It validates every file and its inventory
against official checksums. For the two published manifests covered by
[component validation](component-validation.md), it also verifies the separately
pinned manifest digest. The installed Component Manager writes the matching
managed-component receipt after validation. If a cache entry fails validation,
preparation reports the component and stops. To bypass a damaged cache without
editing it, rerun preparation with `IDF_COMPONENT_CACHE_PATH` pointed at a new,
empty cache directory.

Keep `receipts.json` with build evidence. It records the Component Manager version,
component lock hashes, each package's source and the URL, bytes and SHA-256 of
each downloaded registry response or archive. Keep it alongside the builder's
`provenance.json`, which records the selected source and SDK revisions plus
artifact digests. Separate public and private build directories, logs, caches
and artifact destinations. Successful verification records software acceptance.
Device acceptance requires a separate hardware validation.
