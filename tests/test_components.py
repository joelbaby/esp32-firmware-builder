import hashlib
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from firmware_builder.components import offline_seeds


FIXTURE = os.environ.get("FIRMWARE_BUILDER_TEST_XPOWERS_MANAGED")
COMPONENTS = (
    (
        "cube32esp/xpowerslib", "0.3.3",
        "2514666cb8528bfd155d57b8e9f8b7eea2f8d5ceec8de1a937a063106d8c266e",
    ),
    (
        "78/esp-wifi-connect", "3.3.3",
        "f9150db21483df0879a11426e043a8feeee7557b470b293891b69aa66971fb33",
    ),
)


@unittest.skipUnless(find_spec("idf_component_tools"), "requires the ESP-IDF Python environment")
@unittest.skipUnless(FIXTURE, "set FIRMWARE_BUILDER_TEST_XPOWERS_MANAGED to official managed staging")
class OfflineComponentPreflight(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        environment = patch.dict(os.environ, IDF_COMPONENT_CACHE_PATH=str(root / "cache"))
        environment.start()
        self.addCleanup(environment.stop)
        self.lock = root / "dependencies.lock"
        self.managed = root / "managed_components"

    def stage(self, pin):
        name = pin[0].replace("/", "__")
        component = self.managed / name
        shutil.copytree(Path(FIXTURE) / name, component)
        self.write_lock(*pin)
        return component

    def write_lock(self, name, version, component_hash, registry="https://components.espressif.com/"):
        self.lock.write_text(
            f"""dependencies:
  {name}:
    component_hash: '{component_hash}'
    source:
      registry_url: {registry}
      type: service
    version: {version}
direct_dependencies:
- {name}
manifest_hash: '{'0' * 64}'
target: esp32s3
version: 3.0.0
""",
            encoding="utf-8",
        )

    def test_reuses_the_official_managed_component_for_the_exact_lock(self):
        for pin in COMPONENTS:
            with self.subTest(component=pin[0]):
                component = self.stage(pin)
                self.assertEqual(offline_seeds(self.lock, self.managed), {component.name: component})

    def test_rejects_modified_payload_even_if_the_local_manifest_is_rewritten(self):
        for pin in COMPONENTS:
            with self.subTest(component=pin[0]):
                component = self.stage(pin)
                payload = component / "CMakeLists.txt"
                contents = payload.read_bytes() + b"\n# different source\n"
                payload.write_bytes(contents)
                with self.assertRaisesRegex(ValueError, pin[0]):
                    offline_seeds(self.lock, self.managed)

                manifest_path = component / "CHECKSUMS.json"
                manifest = json.loads(manifest_path.read_bytes())
                entry = next(item for item in manifest["files"] if item["path"] == payload.name)
                entry.update(hash=hashlib.sha256(contents).hexdigest(), size=len(contents))
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, pin[0]):
                    offline_seeds(self.lock, self.managed)

    def test_rejects_payload_not_listed_in_the_registry_manifest(self):
        for pin in COMPONENTS:
            with self.subTest(component=pin[0]):
                component = self.stage(pin)
                (component / "extra.c").write_bytes(b"/* unrelated source */\n")
                with self.assertRaisesRegex(ValueError, f"{pin[0]}.*unexpected"):
                    offline_seeds(self.lock, self.managed)

    def test_rejects_a_listed_file_replaced_with_an_external_symlink(self):
        for pin in COMPONENTS:
            with self.subTest(component=pin[0]):
                component = self.stage(pin)
                payload = component / "CMakeLists.txt"
                external = self.lock.with_name(f"{component.name}.cmake")
                payload.rename(external)
                payload.symlink_to(external)
                with self.assertRaisesRegex(ValueError, f"{pin[0]}.*links"):
                    offline_seeds(self.lock, self.managed)

    def test_rejects_a_receipt_for_a_different_lock_pin(self):
        for name, version, component_hash in COMPONENTS:
            self.stage((name, version, component_hash))
            exact_pin = {"name": name, "version": version, "component_hash": component_hash}
            for mismatch in (
                {"version": "0.0.1"},
                {"registry": "https://example.invalid/"},
                {"component_hash": "a" * 64},
            ):
                with self.subTest(component=name, **mismatch):
                    self.write_lock(**(exact_pin | mismatch))
                    with self.assertRaisesRegex(ValueError, name):
                        offline_seeds(self.lock, self.managed)
