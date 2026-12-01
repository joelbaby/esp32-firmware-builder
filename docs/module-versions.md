# Updating a released profile

Each owning repository versions its module independently. The [release catalog](../release/catalog.json) records the issued public profile locks and the module commits they select. Private profile owners supply their own companion catalogs. A version name helps a human find source. The builder always selects the exact commit and verifies the issued lock.

```sh
python3 tools/release_catalog.py profiles/native-s3-faces.toml
python3 tools/release_catalog.py --remote-tags profiles/native-s3-faces.toml
```

The second command also checks the published tag targets. It supports lightweight tags and annotated tags. A changed or missing published tag fails verification. The separate Shared Playback source package has its own tag and source inventory. The current profiles retain their reviewed integration commit. The catalog records the full Sounds package publication limit and module version.

For a deliberate dependency update:

1. Test the module in its owning repository. Review its notices, complete source and supported base versions. Publish the reviewed source commit before updating a consumer.
2. In a proposed builder or profile-owner change, edit the exact compatible source revision. Review the offline plan, regenerate the applicable JSON locks explicitly with `python3 -m firmware_builder lock PROFILE --refresh`, and update the matching version and lock SHA-256 in the owner catalog. For example, use `sha256sum profiles/native-s3-faces.lock.json` to compute its new release record. Changes to the builder implementation digest may require an explicit lock refresh across owners.
3. Run `python3 tools/release.py plan --changed-source faces --candidate faces=FULL_COMMIT` to identify and check all public consumers of that change. Use the same arguments with `build --prerequisites "$PREREQUISITES" --output "$FRESH_OUTPUT"`. Authorized profile owners run the same commands for their suites. A Shared Playback change affects every locked consumer of the Sounds repository, including selections that use only the playback infrastructure.
4. Before cutting a release, run the full supported suites. Confirm remote Git tag targets against the recorded commits, the exact issued profile locks, the tested build identities and the visibility of deliverables. Keep earlier commits and tags available to rebuild earlier profile versions.

A new tag or a branch advancing in a module repository leaves already-issued profiles on their existing source revisions. Run the [release workflow](release-workflow.md) and follow the relevant owner’s change and publication instructions.
