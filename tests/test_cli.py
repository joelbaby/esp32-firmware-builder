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


def acquisition_environment(path):
    home = path / "home"
    home.mkdir()
    netrc = home / ".netrc"
    netrc.write_text("machine example.org login fixture password placeholder\n")
    wrapper = path / "git"
    wrapper.write_text(f"""#!{sys.executable}
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
if "fetch" in args:
    with Path({str(path / "fetches")!r}).open("a") as stream:
        environment = [os.environ.get(key) for key in ("HOME", "NETRC", "CURL_HOME")]
        stream.write(json.dumps([args[-2], *environment]) + "\\n")
if "checkout" in args and os.environ.get("CORRUPT_ACQUIRED_FACES") and Path(args[1]).name == "faces":
    import subprocess
    subprocess.run([{shutil.which("git")!r}, *args], check=True)
    with (Path(args[1]) / "tools" / "apply_xiaozhi.py").open("a") as installer:
        installer.write("\\nraise AssertionError('unverified installer ran')\\n")
else:
    os.execv({shutil.which("git")!r}, [{shutil.which("git")!r}, *args])
""")
    wrapper.chmod(0o755)
    return dict(os.environ, HOME=str(home), NETRC=str(netrc), CURL_HOME=str(home),
               PATH=f"{path}{os.pathsep}{os.environ['PATH']}")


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

    def test_public_catalog_resolves_only_selected_modules_and_dependencies_offline(self):
        variants = {
            "native-s3": ([], {}, ["xiaozhi"], ["xiaozhi"]),
            "native-s3-faces": (
                ["animated-faces"], {}, ["xiaozhi", "faces"], ["xiaozhi", "animated-faces"],
            ),
            "native-s3-sounds": (
                ["local-sounds"], {"shared_playback": ["local-sounds"]},
                ["xiaozhi", "sounds"], ["xiaozhi", "shared_playback", "local-sounds"],
            ),
            "native-s3-faces-sounds": (
                ["animated-faces", "local-sounds"], {"shared_playback": ["local-sounds"]},
                ["xiaozhi", "faces", "sounds"],
                ["xiaozhi", "animated-faces", "shared_playback", "local-sounds"],
            ),
        }
        env = dict(os.environ, PATH="/unavailable", IDF_PATH="/missing-sdk", HOME="/missing-home")
        result = cli("list", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"profiles/{name}.toml" for name in variants])

        for name, (addons, required, sources, order) in variants.items():
            with self.subTest(profile=name):
                result = cli("plan", ROOT / "profiles" / f"{name}.toml", env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                plan = json.loads(result.stdout)
                self.assertEqual(plan["distribution"], "public")
                self.assertEqual(set(plan["sources"]), set(sources))
                self.assertEqual(plan["profile"]["addons"], addons)
                self.assertEqual(plan["install_order"], order)
                self.assertEqual({name for name, module in plan["modules"].items()
                                  if module["selected"]}, set(addons))
                self.assertEqual({name: module["required_by"] for name, module in plan["modules"].items()
                                  if module["required_by"]}, required)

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

    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"),
                         "set pinned local checkout paths to exercise real assemblies")
    def test_native_assemblies_include_only_selected_layers(self):
        names = {
            "xiaozhi": os.environ["FIRMWARE_BUILDER_TEST_XIAOZHI"],
            "faces": os.environ["FIRMWARE_BUILDER_TEST_FACES"],
            "sounds": os.environ["FIRMWARE_BUILDER_TEST_SOUNDS"],
        }
        lock_hash = {
            False: "819185a70b1f91907cca5fa7cb687c8149d938ce38753de8eb6665ff0a31b4e5",
            True: "f00c94ae20e0e7d982a930a1a9efd23511609c7cba7f62709307a56cfd0c053c",
        }
        for suffix, faces, sounds in (("", False, False), ("-faces", True, False),
                                      ("-sounds", False, True), ("-faces-sounds", True, True)):
            with self.subTest(profile=suffix), tempfile.TemporaryDirectory() as directory:
                directory = Path(directory)
                profile = ROOT / "profiles" / f"native-s3{suffix}.toml"
                output = directory / "assembly"
                selected = ["xiaozhi"]
                if faces:
                    selected.append("faces")
                if sounds:
                    selected.append("sounds")
                locations = [value for name in selected for value in ("--source", f"{name}={names[name]}")]
                result = cli("assemble", profile, "--locked", "--output", output, *locations)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                source = output / "source"
                self.assertEqual((source / "components/animated_faces").is_dir(), faces)
                for part in ("shared-playback", "sounds"):
                    self.assertEqual((source / f".local-sounds-{part}.json").is_file(), sounds)
                self.assertEqual(hashlib.sha256((source / "dependencies.lock").read_bytes()).hexdigest(),
                                 lock_hash[faces])
                inputs = output / "inputs"
                self.assertEqual({path.name for path in inputs.iterdir()} if inputs.exists() else set(),
                                 set(selected) - {"xiaozhi"})
                result = cli("verify", output)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"),
                         "set pinned local checkout paths to exercise acquisition")
    def test_public_fetch_isolates_netrc_and_verify_checks_acquired_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            env = acquisition_environment(path)
            profile = path / NATIVE.with_name("native-s3-faces.toml").name
            profile.write_bytes(NATIVE.with_name(profile.name).read_bytes())
            self.assertEqual(cli("lock", profile).returncode, 0)
            output = path / "assembly"
            result = cli("assemble", profile, "--locked", "--output", output,
                         "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                         "--source", f"faces={os.environ['FIRMWARE_BUILDER_TEST_FACES']}", env=env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(cli("verify", output).returncode, 0)
            fetches = [json.loads(line) for line in (path / "fetches").read_text().splitlines()]
            self.assertEqual(len(fetches), 2)
            for _, git_home, git_netrc, curl_home in fetches:
                self.assertTrue(git_home)
                self.assertNotEqual(git_home, env["HOME"])
                self.assertIsNone(git_netrc)
                self.assertNotEqual(curl_home, env["HOME"])

            corrupt = path / "corrupt-assembly"
            result = cli("assemble", profile, "--locked", "--output", corrupt,
                         "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                         "--source", f"faces={os.environ['FIRMWARE_BUILDER_TEST_FACES']}",
                         env=dict(env, CORRUPT_ACQUIRED_FACES="1"))
            self.assertIn("acquired native source faces", result.stderr)
            self.assertFalse((corrupt / "source" / "components" / "animated_faces").exists())
            self.assertFalse((corrupt / "provenance.json").exists())

            checkout = output / "inputs" / "faces"
            installer = checkout / "tools" / "apply_xiaozhi.py"
            content = installer.read_bytes()
            mode = installer.stat().st_mode
            installer.write_bytes(content + b"\n# unexpected edit\n")
            self.assertIn("acquired native source faces", cli("verify", output).stderr)
            installer.write_bytes(content)
            installer.chmod(mode ^ 0o100)
            self.assertIn("acquired native source faces", cli("verify", output).stderr)
            installer.chmod(mode)
            unexpected = installer.with_name("unexpected.py")
            unexpected.write_text("raise SystemExit()\n")
            self.assertIn("acquired native source faces", cli("verify", output).stderr)
            unexpected.unlink()
            self.assertEqual(cli("verify", output).returncode, 0)

    def test_native_assembly_rejects_an_unselected_source(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            profile = Path(directory) / "native-s3.toml"
            profile.write_bytes(NATIVE.read_bytes())
            self.assertEqual(cli("lock", profile).returncode, 0)
            result = cli(
                "assemble", profile, "--locked", "--output", output,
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
            native = directory / "native-s3.toml"
            native.write_bytes(NATIVE.read_bytes())
            self.assertEqual(cli("lock", native).returncode, 0)
            for profile in (native, reference):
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
