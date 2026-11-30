import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "profiles" / "native-s3.toml"
BASE_REVISION = "4de00aed740595a8713b01f8332b9b2cf30685bc"


def cli(*args, env=None, cwd=ROOT):
    return subprocess.run(
        [sys.executable, "-m", "firmware_builder", *map(str, args)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


class ProfileCLI(unittest.TestCase):
    def test_native_plan_uses_only_public_metadata_without_an_sdk_or_git(self):
        env = dict(os.environ, PATH="/unavailable", IDF_PATH="/missing-sdk")
        result = cli("plan", NATIVE, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["profile"]["backend"], "xiaozhi")
        self.assertEqual(plan["profile"]["addons"], [])
        self.assertEqual(
            plan["sources"],
            {"xiaozhi": {
                "url": "https://github.com/78/xiaozhi-esp32.git",
                "revision": BASE_REVISION,
            }},
        )
        self.assertEqual(plan["distribution"], "public")

    def test_locked_build_refuses_missing_and_stale_locks_before_using_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / "native.toml"
            profile.write_bytes(NATIVE.read_bytes())
            output = Path(directory) / "output"
            args = ("build", profile, "--locked", "--output", output)
            env = dict(os.environ, PATH="/unavailable", IDF_PATH="/missing-sdk")

            result = cli(*args, env=env)
            self.assertIn("Missing lock", result.stderr)
            self.assertFalse(output.exists())

            result = cli("lock", profile, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            lock_path = profile.with_suffix(".lock.json")
            lock = json.loads(lock_path.read_text())
            lock["sources"]["xiaozhi"]["revision"] = "0" * 40
            lock_path.write_text(json.dumps(lock))

            result = cli(*args, env=env)
            self.assertIn("Stale lock", result.stderr)
            self.assertFalse(output.exists())

    def test_locked_assembly_refuses_changed_builder_code(self):
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory)
            shutil.copytree(ROOT / "firmware_builder", checkout / "firmware_builder",
                            ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(ROOT / "profiles", checkout / "profiles")
            profile = checkout / "profiles" / NATIVE.name
            result = cli("lock", profile, "--refresh", cwd=checkout)
            self.assertEqual(result.returncode, 0, result.stderr)

            with (checkout / "firmware_builder" / "assembly.py").open("a") as source:
                source.write("\n# Example local builder change.\n")
            output = checkout / "output"
            result = cli("assemble", profile, "--locked", "--output", output,
                         env=dict(os.environ, PATH="/unavailable"), cwd=checkout)
            self.assertIn("Stale lock", result.stderr)
            self.assertFalse(output.exists())

    def test_native_assembly_rejects_an_unselected_source(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            result = cli(
                "assemble", NATIVE, "--locked", "--output", output,
                "--source", "other=/unavailable",
            )
            self.assertIn("Source other is not selected", result.stderr)
            self.assertFalse(output.exists())

    def test_native_and_reference_refuse_a_fish_override_before_acquisition(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            reference = directory / "reference.toml"
            reference.write_text(PRIVATE_PROFILE)
            (directory / "recipe.sh").write_text(REFERENCE_RECIPE)
            (directory / "components.lock").write_text("fixture\n")
            self.assertEqual(cli("lock", reference).returncode, 0)
            for profile in (NATIVE, reference):
                with self.subTest(profile=profile.name):
                    output = directory / "output"
                    result = cli("assemble", profile, "--locked", "--output", output,
                                 "--override", f"fish={directory}")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("only supported by experimental profiles", result.stderr)
                    self.assertFalse(output.exists())

    def test_experimental_override_does_not_accept_another_module(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            profile = directory / "experimental.toml"
            profile.write_text(PRIVATE_PROFILE.replace('kind = "reference"', 'kind = "experimental"')
                               .replace('"product_assets"]', '"product_assets", "fish"]') + '''
[private.sources.fish]
url = "https://example.org/fish.git"
revision = "a7179def1b044ba9c5e884d53ca216952121dfe0"
''')
            (directory / "recipe.sh").write_text(EXPERIMENTAL_RECIPE)
            (directory / "components.lock").write_text("fixture\n")
            env = dict(os.environ, PATH="/unavailable")
            self.assertEqual(cli("lock", profile, env=env).returncode, 0)
            output = directory / "output"
            result = cli("assemble", profile, "--locked", "--output", output,
                         "--override", f"product={directory}", env=env)
            self.assertIn("--override expects one fish=PATH", result.stderr)
            self.assertFalse(output.exists())

    def test_private_plan_hashes_recipe_files_without_executing_them(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            profile = directory / "external.toml"
            profile.write_text(PRIVATE_PROFILE)
            (directory / "recipe.sh").write_text(REFERENCE_RECIPE)
            (directory / "components.lock").write_text("fixture\n")
            result = cli("plan", profile, env=dict(os.environ, PATH="/unavailable"))
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["distribution"], "private")
            self.assertEqual(plan["sources"]["product"]["revision"],
                             "d7179def1b044ba9c5e884d53ca216952121dfe0")
            self.assertIn("installer", plan["recipe_inputs"])

    def test_private_plan_can_pin_an_installer_from_a_source_without_fetching(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            profile = directory / "external.toml"
            contract = directory / "contract.sh"
            contract.write_text(REFERENCE_RECIPE)
            expected = hashlib.sha256(contract.read_bytes()).hexdigest()
            installer = (
                '{ source = "product", path = "tools/recipe.sh", '
                f'sha256 = "{expected}" }}'
            )
            profile.write_text(PRIVATE_PROFILE.replace('installer = "recipe.sh"',
                                                       f'installer = {installer}\ncontract = "contract.sh"'))
            (directory / "components.lock").write_text("fixture\n")
            result = cli("plan", profile, env=dict(os.environ, PATH="/unavailable"))
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["installer_source"]["path"], "tools/recipe.sh")
            self.assertEqual(plan["recipe_inputs"]["installer"], expected)

    def test_declared_archive_hash_allows_an_offline_plan_and_refuses_wrong_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            profile = directory / "reference.toml"
            profile.write_text(PRIVATE_PROFILE + '''
[private.inputs]
archive = { path = "archive.tar.gz", sha256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" }
''')
            (directory / "recipe.sh").write_text(REFERENCE_RECIPE)
            (directory / "components.lock").write_text("fixture\n")
            env = dict(os.environ, PATH="/unavailable")
            locked = cli("lock", profile, env=env)
            self.assertEqual(locked.returncode, 0, locked.stderr)
            (directory / "archive.tar.gz").write_bytes(b"corrupt")
            output = directory / "output"
            result = cli("assemble", profile, "--locked", "--output", output, env=env)
            self.assertIn("Recipe input archive does not match its pinned SHA-256", result.stderr)
            self.assertFalse(output.exists())

    def test_plan_and_lock_refuse_composition_or_order_the_recipe_does_not_support(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            profile = directory / "reference.toml"
            contract = directory / "contract.sh"
            contract.write_text(REFERENCE_RECIPE)
            sha = hashlib.sha256(contract.read_bytes()).hexdigest()
            definition = PRIVATE_PROFILE.replace(
                'installer = "recipe.sh"',
                f'installer = {{ source = "product", path = "tools/recipe.sh", sha256 = "{sha}" }}\n'
                'contract = "contract.sh"',
            )
            (directory / "components.lock").write_text("fixture\n")
            changes = (
                ('addons = ["example"]', 'addons = []'),
                ('addons = ["example"]', 'addons = ["unknown"]'),
                ('kind = "reference"', 'kind = "experimental"'),
                ('["xiaozhi", "product", "product_assets"]', '["xiaozhi", "product_assets", "product"]'),
            )
            for original, changed in changes:
                for command in ("plan", "lock"):
                    with self.subTest(profile=changed, command=command):
                        profile.write_text(definition.replace(original, changed))
                        result = cli(command, profile, env=dict(os.environ, PATH="/unavailable"))
                        self.assertIn("does not match its recipe contract", result.stderr)
                        self.assertFalse(profile.with_suffix(".lock.json").exists())

            profile.write_text(definition.replace('addons = ["example"]', 'addons = ["unknown"]'))
            contract.write_text(REFERENCE_RECIPE.replace('"example"', '"unknown"'))
            result = cli("lock", profile, env=dict(os.environ, PATH="/unavailable"))
            self.assertIn("Recipe contract does not match the pinned installer SHA-256", result.stderr)
            self.assertFalse(profile.with_suffix(".lock.json").exists())

    def test_verify_refuses_an_unexpected_locale_header_in_source_only_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            assets = output / "source" / "main" / "assets"
            assets.mkdir(parents=True)
            (assets / "lang_config.h").write_text("unexpected header\n")
            (output / "provenance.json").write_text(EMPTY_ASSEMBLY)

            result = cli("verify", output)
            self.assertIn("Assembled source digest does not match", result.stderr)

    def test_verify_refuses_changes_to_other_source_files_in_build_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            assets = output / "source" / "main" / "assets"
            assets.mkdir(parents=True)
            (assets / "lang_config.h").write_text("generated header\n")
            (assets / "other_source.h").write_text("unexpected source\n")
            (output / "provenance.json").write_text(EMPTY_ASSEMBLY.replace('"assembly"', '"build"'))

            result = cli("verify", output)
            self.assertIn("Assembled source digest does not match", result.stderr)


PRIVATE_PROFILE = """
schema_version = 1
name = "external"
base = "xiaozhi-2.6.0"
board = "bread-compact-wifi-128x64"
backend = "fish"
conversation_mode = "simplex"
activation = "product"
language = "en-US"
addons = ["example"]
[private]
kind = "reference"
installer = "recipe.sh"
component_lock = "components.lock"
install_order = ["xiaozhi", "product", "product_assets"]
[private.sources.product]
url = "https://example.org/product.git"
revision = "d7179def1b044ba9c5e884d53ca216952121dfe0"
"""


REFERENCE_RECIPE = (
    '# firmware-builder-contract {"kind":"reference","addons":["example"],'
    '"install_order":["xiaozhi","product","product_assets"],"sources":["product","xiaozhi"]}\n'
    'exit 100\n'
)
EXPERIMENTAL_RECIPE = (
    '# firmware-builder-contract {"kind":"experimental","addons":["example"],'
    '"install_order":["xiaozhi","product","product_assets","fish"],'
    '"sources":["fish","product","xiaozhi"]}\n'
    'exit 100\n'
)
EMPTY_ASSEMBLY = json.dumps({
    "phase": "assembly",
    "source_sha256": hashlib.sha256(b"[]").hexdigest(),
})
