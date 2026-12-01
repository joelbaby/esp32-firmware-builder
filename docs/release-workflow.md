# Check a firmware release

Run the following commands from the reviewed builder checkout. Each lane has an issued profile catalog. The public lane contains the four native S3 profiles. Private recipe owners supply separate suites and instructions to authorized maintainers.

## Build the public lane

Activate the existing pinned SDK, Xtensa compiler, CMake, Ninja and ESP-IDF Python environment as described in [Build from a fresh checkout](clean-prerequisites.md). Use a clean committed checkout. These commands acquire only public locked prerequisites and use a new location for the build.

```bash
work=$(mktemp -d)
python3 tools/release.py plan
python3 tools/release.py test
python3 tools/release.py prepare --prerequisites "$work/inputs"
python3 tools/release.py build --prerequisites "$work/inputs" --output "$work/result"
cat "$work/result/verified.json"
```

Use `plan --remote-tags` to check the current targets of published source tags. Historical reproduction continues to use exact Git objects. See [Module versions](module-versions.md) for the tag and publication records.

Each row runs the same locked `python3 -m firmware_builder build` and `verify` commands available for individual profiles. The release check also inspects the linked image. The wrapper keeps the verified binaries, configuration, artifact hashes, image checks and per-row version record. It releases the disposable source, ELF, object files and component cache after each row. The version record identifies the builder and profile-owner commits, selected sources and versions, SDK, compiler, Component Manager and GitHub workflow run when present. For a retained full assembly, use the individual build command in the clean-checkout guide.

The last `verified.json` appears only after the entire requested selection succeeds. A filtered build carries `scope = selected`. An unfiltered build carries `scope = full-lane`. Keep that file, the prerequisite `receipts.json` and the row directories together under the selected visibility. Check each module's publication record before distributing outputs.

## Check a changed module

1. Publish the reviewed owner source and record its immutable commit. Updating an owner branch or tag leaves all issued profile locks intact. The public module workflows run their own source checks at this stage.
2. In each consuming repository, review the version record, source/recipe selection and exact profile locks together. Update the consuming builder commit where its implementation changes. See [Module versions](module-versions.md). Reviewers can use the following commands against the proposed committed checkout before merging.
3. Merge the promotion into its maintained integration branch. The consuming workflow compares the before and after catalogs by source role, URL and revision, checks the actual lock digest for each row and includes every affected profile. Shared Playback is selected through the Sounds source even when the public generators are absent. Changes to the builder, owner builder pin, image checks or standalone package records can require the entire lane.
4. For consumers in another visibility boundary, send the public version and exact source commit to the authorized maintainer. They update their own locks and run the same comparisons privately. No public workflow calls a private API or receives downstream credentials.

```bash
# Which issued combinations use this source, including transitive consumers?
python3 tools/release.py plan --changed-source sounds

# Is this exact candidate consumed? A revision consumed by no profile in this lane fails clearly.
python3 tools/release.py plan --candidate "sounds=$REVIEWED_SOURCE_COMMIT"

# The base must be a full ancestor commit in the consuming repository.
work=$(mktemp -d)
python3 tools/release.py plan --since "$BEFORE_COMMIT"
python3 tools/release.py prepare --since "$BEFORE_COMMIT" --prerequisites "$work/inputs"
python3 tools/release.py build --since "$BEFORE_COMMIT" --prerequisites "$work/inputs" --output "$work/result"
```

A version filter builds only the profiles consuming that exact revision. A source-only filter covers every issued revision of that source in the suite. An unchanged promotion prints that no firmware was compiled. To verify one named row, use `--profile NAME`. The supported full-release check runs the public suite and every supported owner suite with no filters, including the designated product regression in its owner's lane. Record each lane's exact revisions and receipts in the authorized release record. A public result establishes the public lane only. Software verification leaves physical device acceptance pending.

## GitHub Actions

The public builder runs host tests on pull requests and pushes to `main`. Generic hosted Python runs the host subset. SDK and source-fixture tests declare their prerequisites and report skips on a generic host. Faces and Sounds run owner checks on pull requests and their maintained integration branches.

Firmware CI requires an existing dedicated Linux runner with the prerequisites installed. The public label is `firmware-public-s3`. It must be an isolated ephemeral public-only runner with no private credentials, shared home, writable compiler cache or volumes from another visibility. Restrict the runner group to reviewed workflows on trusted refs. Registering a persistent general-purpose runner against an untrusted public pull request can expose its host. Keep firmware runners disabled where the required isolation is unavailable.

Each private owner uses its own runner label, operating account and existing read-only access to the selected sources. Each compilation gets a fresh writable directory, a fresh Component Manager cache and disabled compiler cache. Preparation may read the dedicated runner's registry package cache and validate each package against the exact lock. These workflows do not restore or upload GitHub caches, binary artifacts, private source, audio assets or generated assemblies.

Set the repository variable `FIRMWARE_RUNNER_READY=true` only while the matching runner is online. Clear the variable when taking it offline. On the public lane, an unavailable firmware gate reports an error separately from host checks. A requested private firmware run with the runner disabled fails during runner selection before any service is allocated. Its run name reports unavailability. The private job labels are fixed by the workflow and private events have no hosted fallback.

On the builder's `main`, dispatch **Public locked firmware** with an empty candidate for a full public lane. A reviewed push changing `release/request.json` also requests a full lane. This file can contain a release identifier or sequence, for example `{"request":"s3-release-2"}`. A normal consuming-lock promotion automatically runs the affected selection. Push-based requests work on maintained integration branches even if GitHub has not registered the workflow on the default branch for manual dispatch. For an optional owner-side public candidate request, Faces and Sounds accept a reviewed `release/request.json` with the exact `builder_revision` and `source_revision`. Set a new request identifier to repeat the same pair. Run it after the builder contains the candidate's reviewed locks. An early request reports the missing candidate.

To reproduce a private lane locally, follow its owner guide to acquire the authorized profiles, exact builder commit, archive and private read access. Add `--suite "$OWNER/profiles/release-suite.json"` to the same commands above and use separate private work, prerequisite and output directories. The owner repository's workflow accepts a full-lane request on its maintained branch. A release authority should collect all required lane results and record whether each ran locally or on GitHub, along with any runner-unavailable result.

## Codex actions

Open the reviewed builder checkout in Codex and select its **Firmware builder** local environment. **Test public profiles** calls `python3 tools/release.py test`. **Build public firmware** calls the same `build` command as the terminal and CI. Use an activated SDK in the action environment. Set `FIRMWARE_PREREQUISITES` to the prepared directory and `FIRMWARE_OUTPUT` to a new path. The setup script is empty. [Codex local environments](https://developers.openai.com/codex/app/local-environments/)
