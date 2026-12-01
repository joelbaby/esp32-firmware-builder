from contextlib import redirect_stderr
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import prepare_components


PAYLOAD = b"hello from an exact locked package\n"
PAYLOAD_HASH = "f3801fa3373463f5dc344b215b5cd740d84cb898b1affec6614c5c6c654026e6"
COMPONENT_HASH = "cee9dbe3e7f5aad05394c7698e04c1f88532ff1bfc8f370c7099f6e33144f4e3"
REGISTRY = "https://components-file.espressif.com/components/espressif/"
METADATA = "example.json"
CHECKSUMS = "example/1.0.0/CHECKSUMS.json"
ARCHIVE = "example/1.0.0/espressif__example-v1.0.0.zip"


@unittest.skipUnless(find_spec("idf_component_tools"), "requires the ESP-IDF Python environment")
class PrepareComponents(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.lock = self.root / "sample.components.lock"
        self.output = self.root / "prerequisites"
        cache = patch.dict(os.environ, IDF_COMPONENT_CACHE_PATH=str(self.root / "cache"))
        cache.start()
        self.addCleanup(cache.stop)

    def test_refuses_an_unvalidated_component_manager_before_acquisition(self):
        with patch.object(prepare_components, 'version', return_value='0.0.test'):
            self.write_lock()
            code, message = self.run_preparation()
        self.assertNotEqual(code, 0)
        self.assertIn('3.1.2', message)
        self.assertFalse(self.output.exists())

    def write_lock(self, registry="https://components.espressif.com/"):
        self.lock.write_text(
            f"""dependencies:
  espressif/example:
    component_hash: '{COMPONENT_HASH}'
    source:
      registry_url: {registry}
      type: service
    version: 1.0.0
direct_dependencies:
- espressif/example
manifest_hash: '{"0" * 64}'
target: esp32s3
version: 3.0.0
""",
            encoding="utf-8",
        )

    def run_preparation(self):
        errors = io.StringIO()
        with redirect_stderr(errors):
            code = prepare_components.main(["--output", str(self.output), str(self.lock)])
        return code, errors.getvalue()

    def registry_files(self, extra=None):
        archive = io.BytesIO()
        with ZipFile(archive, "w") as contents:
            contents.writestr("hello.txt", PAYLOAD)
            if extra is not None:
                contents.writestr(extra, "unexpected file")
        metadata = {
            "versions": [{
                "version": "1.0.0", "component_hash": COMPONENT_HASH,
                "url": "components/espressif/" + ARCHIVE,
                "checksums": "components/espressif/" + CHECKSUMS,
            }, {"version": "2.0.0"}],
        }
        checksums = {"files": [{"path": "hello.txt", "size": 35, "hash": PAYLOAD_HASH}]}
        responses = {
            REGISTRY + METADATA: json.dumps(metadata).encode(),
            REGISTRY + CHECKSUMS: json.dumps(checksums).encode(),
            REGISTRY + ARCHIVE: archive.getvalue(),
        }

        def download(url, directory, filename):
            path = Path(directory) / filename
            path.write_bytes(responses[url])
            return str(path)

        return patch("idf_component_tools.sources.web_service.download_file", side_effect=download)

    def test_refuses_third_party_registries_before_download(self):
        self.write_lock(registry="https://example.invalid/")
        with patch("idf_component_tools.sources.web_service.download_file") as download:
            code, error = self.run_preparation()
        self.assertEqual(code, 1)
        self.assertIn("official Espressif Component Registry", error)
        download.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_missing_cache_gets_exact_archive_and_a_managed_receipt(self):
        from firmware_builder.components import offline_seeds

        self.write_lock()
        with self.registry_files() as download:
            code, error = self.run_preparation()
        self.assertEqual(code, 0, error)
        self.assertEqual(self.output.stat().st_mode & 0o077, 0)
        seed = self.output / "managed_components" / self.lock.name
        component = seed / "espressif__example"
        self.assertEqual((component / "hello.txt").read_bytes(), PAYLOAD)
        self.assertEqual(offline_seeds(self.lock, seed), {"espressif__example": component})
        receipts = json.loads((self.output / "receipts.json").read_bytes())
        self.assertEqual(receipts["components"][0]["origin"], "official-registry-archive")
        self.assertEqual(
            {entry["url"] for entry in receipts["transfers"]},
            {REGISTRY + item for item in (METADATA, CHECKSUMS, ARCHIVE)},
        )
        self.assertEqual(download.call_count, 3)
        replay = self.output / "registry-replay" / "components" / "espressif" / METADATA
        self.assertEqual(
            [row["version"] for row in json.loads(replay.read_bytes())["versions"]],
            ["1.0.0"],
        )

    def test_archive_with_a_path_escape_never_produces_a_seed(self):
        self.write_lock()
        with self.registry_files(extra="../escape.txt"):
            code, error = self.run_preparation()
        self.assertEqual(code, 1)
        self.assertIn("Unsafe registry ZIP entry", error)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.rglob("escape.txt")))

    def test_install_cache_replays_without_archive_and_refuses_tampered_payload(self):
        from idf_component_tools.lock.manager import LockManager

        self.write_lock()
        component, = LockManager(self.lock).load().dependencies
        cache = Path(component.source.component_cache_path(component))
        cache.mkdir(parents=True)
        (cache / "hello.txt").write_bytes(PAYLOAD)
        with self.registry_files() as download:
            code, error = self.run_preparation()
        self.assertEqual(code, 0, error)
        self.assertEqual(download.call_count, 2)
        receipt = json.loads((self.output / "receipts.json").read_bytes())
        self.assertEqual(receipt["components"][0]["origin"], "installed-component-manager-cache")

        shutil.rmtree(self.output)
        (cache / "hello.txt").write_bytes(PAYLOAD.upper())
        with self.registry_files() as download:
            code, error = self.run_preparation()
        self.assertEqual(code, 1)
        self.assertIn("does not match expected hash", error)
        self.assertEqual(download.call_count, 2)
        self.assertFalse(self.output.exists())
