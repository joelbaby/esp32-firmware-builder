# Reuse locked ESP-IDF components

The builder checks the resolved ESP32-S3 component lock using the activated
ESP-IDF Python environment. It reuses installed cache entries that pass the
component manager's directory validation. Pass `--managed-components` to reuse
an existing manager-populated directory with matching component receipts.
Each managed seed must also match the locked directory hash or an independently
verified registry checksum manifest for its exact lock entry. The builder
rejects symbolic links and special files in managed seeds.

```sh
python -m firmware_builder build profiles/native-s3.toml --locked \
  --managed-components /path/to/verified/managed_components \
  --output .work/native-build
```

Use manager-prepared copies and retain the generated `.component_hash` and
`CHECKSUMS.json`. The builder pins the manifest SHA-256 for
`cube32esp/xpowerslib` 0.3.3 and `78/esp-wifi-connect` 3.3.3 against their exact
registry, version and component hashes. It verifies the hash of every listed
file and requires a matching file inventory. The component manager uses the
same per-file checksums for strict validation.
[XPowersLib registry manifest](https://components-file.espressif.com/components/cube32esp/xpowerslib/0.3.3/CHECKSUMS.json)
[Wi-Fi Connect registry manifest](https://components-file.espressif.com/components/78/esp-wifi-connect/3.3.3/CHECKSUMS.json)

The build runs the component manager with strict checks enabled. Reusing a
managed dependency can require a registry metadata and checksum lookup.
The local preflight reports missing or invalid prerequisites before assembly.

To run the component regression tests, activate the installed ESP-IDF Python
environment and point the tests to staging containing both exact managed
components. The tests work on temporary copies and perform no acquisition.

```sh
FIRMWARE_BUILDER_TEST_XPOWERS_MANAGED=/path/to/verified/managed_components \
  python -m unittest discover -s tests -p test_components.py -v
```
