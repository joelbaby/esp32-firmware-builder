# External private recipes

Keep private profiles, source, recipe files, locks and outputs outside this
repository. The public catalog lists the native S3 profiles. Supply the path to an
external profile explicitly when planning, locking, assembling or building it.

## Composed Fish Simplex

Use the profiles and locks published by the private recipe owner. The
`fish-s3-v1` recipe supports the pinned Xiaozhi v2.6.0 S3 board with
`backend = "fish"`, `conversation_mode = "simplex"` and `language = "en-US"`.
With `activation = "stock-hiesp"`, all eight subsets of Animated Faces, Local
Sounds and Willow are supported. The input add-on IDs are `animated-faces`,
`local-sounds` and `wish-willow` in that order when present. Local Sounds and
Willow each require Shared Playback. A Willow-only profile acquires the Sounds
repository for Shared Playback and leaves the public generators out.

The owner also supplies `ted-s3-legacy-equivalent`. Its `ted-dual-wake`
activation selects the pinned product wake source and all three add-ons. The
owner documents its differences from historical firmware. The eight stock
activation profiles use the built-in Hi ESP wake model.

The assembled profile begins with the same base, board and locale fields as
the native S3 catalog. Under `[private]`, the profile declares `kind = "fish-s3-v1"`,
`component_lock`, a pinned `installer` referenced under source ID `recipe` and a
local `contract` copy of the adapter. The copy declares
`# firmware-builder-contract {"kind":"fish-s3-v1"}`. The private source IDs
`fish` and `recipe` are required. `willow` is required exactly when Willow is
selected, and `product` is required exactly when `ted-dual-wake` is selected.
The builder supplies the known public pins for the base and selected public
add-ons. Put the LiveKit archive at the location declared by the owner under
`[private.inputs]` as `livekit = { path = "...", sha256 = "..." }`. Its hash is
part of the lock. The archive may be absent when planning or locking.

```sh
python3 -m firmware_builder plan "$PRIVATE_PROFILE"
python3 -m firmware_builder assemble "$PRIVATE_PROFILE" --locked --output "$PRIVATE_ASSEMBLY"
python3 -m firmware_builder verify "$PRIVATE_ASSEMBLY"
```

Use existing Git authentication for the private inputs or pass their pinned
commit objects via `--source ID=/path/to/checkout`. Use `build` with a fresh
output after activating the pinned SDK and providing the exact managed
components. For a development run, `--override fish=/path/to/checkout`
substitutes a snapshot containing `tools/install_composed.py`. The separately
pinned adapter still applies the locked selection. See the development notes
below for the snapshot and provenance behavior.

The builder writes the locked identity to `RUN/recipe/selection.json` and calls
the verified owner adapter through the same `assemble` and `build` interface
described below. The adapter installs the selected component lock and the
builder verifies it against the profile's pinned digest. Verification checks the selected source checkouts, adapter,
archive, source feature paths and conversation backend. After a build it also
checks activation and Fish SDK settings, artifact hashes and partition fit.
Firmware compilation verifies software. Device acceptance remains pending.

## Historical reference and experimental recipes

The historical external profile uses `schema_version = 1`, `base = "xiaozhi-2.6.0"`,
`board = "bread-compact-wifi-128x64"`, `backend = "fish"`,
`conversation_mode = "simplex"`, `activation = "product"` and
`language = "en-US"`. Set `name` and explicitly list the `addons`.

The `[private]` table declares the following inputs.

| Key | Value |
| --- | --- |
| `kind` | `"reference"` or `"experimental"` |
| `installer` | Bash adapter path relative to the profile, or inline table with selected `source`, repository-relative `path` and `sha256` |
| `contract` | Profile-relative copy of the installer bytes, required for a pinned-source installer |
| `component_lock` | Resolved ESP32-S3 component lock relative to the profile |
| `install_order` | Ordered step IDs beginning with `xiaozhi` and including every selected source |
| `[private.sources.<id>]` | HTTPS `url` without credentials and full 40-character `revision` |
| `[private.inputs]` | Optional named files relative to the profile, or inline `{ path = "cache.tar.gz", sha256 = "…" }` entries |

Input names use lowercase letters, digits and underscores and start with a
letter. The builder pins the Xiaozhi base automatically. Files must reside in
the profile's directory or a subdirectory. An input with a declared SHA-256
may be absent during `plan` and `lock`. Place the exact cached file at its
declared path before `assemble` or `build`. Those commands verify the digest
before acquiring sources. The lock records exact source commits, builder source
identity and digests of the adapter, component lock and named files.
Use the pinned-source installer form to make a delivered adapter reproducible
from an exact Git commit. `plan` and `lock` check the local adapter copy against
the pinned installer SHA-256 and read its recipe contract. Assembly checks the
remote adapter bytes against the same digest before execution.

Every adapter declares one `# firmware-builder-contract ` comment followed by a
single JSON object. Its keys are `kind`, `addons`, `install_order` and `sources`.
The `sources` array lists the selected source IDs in alphabetical order including
`xiaozhi`. The other values must equal the corresponding values in the profile.
The adapter's owner updates the declaration together with reviewed installation
changes. This lets the builder refuse unsupported selections during offline planning.

The builder stages each selected source at `RUN/inputs/<id>` and each named
file at `RUN/recipe/<id>`. It invokes the trusted adapter using
`bash RUN/recipe/installer assemble SOURCE RUN`. The adapter creates
`SOURCE` as a writable checkout, retains the pinned Xiaozhi Git revision,
and performs the recipe's ordered installations. Keep strict installer
refusals and use the staged inputs. Build calls the same adapter with
`build SOURCE RUN` after SDK and component cache preflight. The adapter
compiles the assembled source and runs recipe-specific checks.

```sh
python3 -m firmware_builder plan /path/to/private/reference.toml
python3 -m firmware_builder lock /path/to/private/reference.toml
python3 -m firmware_builder assemble /path/to/private/reference.toml --locked --output /path/to/private/reference-source
python3 -m firmware_builder verify /path/to/private/reference-source
```

To compile the reference with an active SDK, use `build` with the same profile
and a fresh output directory. A private recipe must keep its reference revision
and installation steps fixed.

## Develop Fish independently

Experimental and composed profiles select a pinned source named `fish`. The
recipe adapter has a different source ID so it stays pinned during a local
override. Supply the profile with a current lock.

```sh
python -m firmware_builder build /path/to/private/experimental.toml --locked \
  --override fish=/path/to/fish-checkout --output /path/to/private/fish-development
python -m firmware_builder verify /path/to/private/fish-development
```

`--source fish=PATH` acquires the locked Git commit object. `--override fish=PATH`
snapshots regular files in the working directory, including uncommitted and
untracked content, with the root `.git` entry excluded. Use a separate output
directory. Reference and native profiles reject the override. Override outputs
record `development_only` and `overrides.fish.tree_sha256` in `provenance.json`.
`verify` checks the snapshot digest alongside the assembled source and artifact
digests. Outputs with the development marker are non-release builds.


## Refresh a previously issued lock

A lock includes the exact builder package digest. To use an existing private
reference, experimental or native-Willow profile with an updated builder,
preview the resolved metadata against its saved lock. This also works offline
when the profile declares an external archive by hash.

```bash
diff -u "${PRIVATE_PROFILE%.toml}.lock.json" <(python3 -m firmware_builder plan "$PRIVATE_PROFILE")
python3 -m firmware_builder lock "$PRIVATE_PROFILE" --refresh
```

For the Phase 3 builder update, the four native-Willow locks and the Fish
reference and experimental locks can be refreshed with only the builder digest
changing. Keep earlier locks paired with their earlier builder revisions when
reproducing historical runs.
