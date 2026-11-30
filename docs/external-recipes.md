# External private recipes

Keep private profiles, source, recipe files, locks and outputs outside this
repository. The public catalog lists the stock S3 profile. Supply the path to an
external profile explicitly when planning, locking, assembling or building it.

The external profile uses `schema_version = 1`, `base = "xiaozhi-2.6.0"`,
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

An experimental profile selects a pinned source named `fish`. Keep the recipe
adapter under a different source ID so the adapter stays pinned during a local
override. The original profile and lock are still required.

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
