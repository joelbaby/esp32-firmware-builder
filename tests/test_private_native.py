import hashlib
import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest

from test_cli import BASE_REVISION, NATIVE, acquisition_environment, cli


FACES_REVISION = "b32f91021d41bece84ef8179a9a2c558c6837623"
VARIANTS = (
    ("native-s3-willow", ["wish-willow"]),
    ("native-s3-faces-willow", ["animated-faces", "wish-willow"]),
    ("native-s3-sounds-willow", ["local-sounds", "wish-willow"]),
    ("native-s3-faces-sounds-willow", ["animated-faces", "local-sounds", "wish-willow"]),
)
WILLOW_REVISION = "d7179def1b044ba9c5e884d53ca216952121dfe0"


class PrivateNativeCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.env = dict(os.environ, PATH="/unavailable", HOME="/missing-home")
        public = cli("plan", NATIVE.with_name("native-s3-sounds.toml"), env=self.env)
        self.assertEqual(public.returncode, 0, public.stderr)
        self.sounds_revision = json.loads(public.stdout)["sources"]["sounds"]["revision"]

    def profile(self, name, addons, *, contract_changes=None, profile_changes=None,
                revision=WILLOW_REVISION, installer_sha256="b" * 64):
        contract = {
            "schema_version": 1,
            "base_revision": BASE_REVISION,
            "board": "bread-compact-wifi-128x64",
            "target": "esp32s3",
            "backend": "xiaozhi",
            "conversation_mode": "native",
            "profiles": dict(VARIANTS),
            "requires": ["shared_playback"],
            "public_revisions": {"faces": FACES_REVISION, "sounds": self.sounds_revision},
            "sdkconfig": {"CONFIG_WISH_WILLOW": "y", "CONFIG_POCKET_WISH_RESPONSE_DIAGNOSTICS": "n"},
        }
        contract.update(contract_changes or {})
        snapshot = self.path / "native-s3-builder.json"
        snapshot.write_text(json.dumps(contract))
        digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        profile = self.path / f"{name}.toml"
        definition = (NATIVE.read_text().replace('name = "native-s3"', f'name = "{name}"')
                      .replace('addons = []', f'addons = {json.dumps(addons)}'))
        for before, after in (profile_changes or {}).items():
            definition = definition.replace(before, after)
        profile.write_text(definition + f"""
[private]
kind = "native-s3-v1"
contract = "native-s3-builder.json"
contract_sha256 = "{digest}"
installer_sha256 = "{installer_sha256}"

[private.sources.willow]
url = "https://example.org/private.git"
revision = "{revision}"
""")
        return profile

    def test_undeclared_native_board_rejects_pin_overrides_before_locking(self):
        profile = self.profile("native-s3-willow", ["wish-willow"])
        profile.write_text(profile.read_text().replace(
            "[private]", "[pin_overrides]\nDISPLAY_SDA_PIN = 4\n[private]", 1))
        for command in ("plan", "lock"):
            with self.subTest(command=command):
                result = cli(command, profile, env=self.env)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("Unsupported private native", result.stderr)
        self.assertFalse(profile.with_suffix(".lock.json").exists())

    def test_private_native_profiles_resolve_offline(self):
        for name, addons in VARIANTS:
            with self.subTest(profile=name):
                profile = self.profile(name, addons)
                result = cli("plan", profile, env=self.env)
                self.assertEqual(result.returncode, 0, result.stderr)
                plan = json.loads(result.stdout)
                faces = "animated-faces" in addons
                sounds = "local-sounds" in addons
                expected_sources = {"xiaozhi", "sounds", "willow"}
                if faces:
                    expected_sources.add("faces")
                self.assertEqual(set(plan["sources"]), expected_sources)
                self.assertEqual(plan["distribution"], "private")
                self.assertEqual(plan["profile"]["addons"], addons)
                self.assertEqual(plan["modules"]["shared_playback"], {
                    "source": "sounds", "selected": False,
                    "required_by": ["local-sounds", "wish-willow"] if sounds else ["wish-willow"],
                })
                order = ["xiaozhi"] + (["animated-faces"] if faces else []) + ["shared_playback"]
                self.assertEqual(plan["install_order"], order + (["local-sounds"] if sounds else [])
                                 + ["wish-willow"])
                self.assertEqual(plan["installers"][-2]["options"],
                                 ["--part", "all" if sounds else "shared-playback"])
                self.assertEqual(plan["installers"][-1]["source"], "willow")
                self.assertEqual(cli("lock", profile, env=self.env).returncode, 0)

    def test_plan_and_lock_reject_unsupported_private_composition(self):
        name, addons = VARIANTS[-1]
        cases = (
            ({"contract_changes": {"target": "esp32c3"}}, "integration contract"),
            ({"contract_changes": {"requires": []}}, "integration contract"),
            ({"contract_changes": {"profiles": {name: ["wish-willow"]}}}, "integration contract"),
            ({"contract_changes": {"public_revisions": {
                "faces": FACES_REVISION, "sounds": "1" * 40}}},
             "incompatible with selected public source revisions"),
            ({"contract_changes": {"public_revisions": {
                "faces": "1" * 40, "sounds": self.sounds_revision}}},
             "incompatible with selected public source revisions"),
            ({"contract_changes": {"sdkconfig": {"CONFIG_WISH_WILLOW": "n"}}},
             "boolean SDK configuration"),
            ({"profile_changes": {'board = "bread-compact-wifi-128x64"': 'board = "elsewhere"'}},
             "Unsupported private native"),
            ({"profile_changes": {'base = "xiaozhi-2.6.0"': 'base = "elsewhere"'}},
             "Unsupported private native"),
            ({"profile_changes": {'conversation_mode = "native"': 'conversation_mode = "simplex"'}},
             "Unsupported private native"),
        )
        for changes, message in cases:
            with self.subTest(changes=changes):
                profile = self.profile(name, addons, **changes)
                for command in ("plan", "lock"):
                    self.assertIn(message, cli(command, profile, env=self.env).stderr)
                self.assertFalse(profile.with_suffix(".lock.json").exists())

        contract = {"profiles": {name: ["wish-willow"] for name, _ in VARIANTS}}
        profile = self.profile(*VARIANTS[0], contract_changes=contract)
        for command in ("plan", "lock"):
            self.assertIn("integration contract", cli(command, profile, env=self.env).stderr)

        profile = self.profile(name, ["wish-willow", "shared_playback"])
        self.assertIn("Unsupported private native", cli("plan", profile, env=self.env).stderr)

        profile = self.profile(name, addons)
        (self.path / "native-s3-builder.json").write_text("{}")
        self.assertIn("does not match its pinned SHA-256", cli("lock", profile, env=self.env).stderr)

    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"),
                         "set pinned local checkout paths to exercise fetched-contract validation")
    def test_assembly_refuses_mismatched_fetched_contract_or_installer(self):
        willow = self.path / "willow"
        willow.mkdir()

        def git(*args):
            return subprocess.check_output(["git", "-C", willow, *args], text=True).strip()

        git("init", "-q")
        name, addons = VARIANTS[0]
        installer = willow / "tools" / "install_xiaozhi.py"
        installer.parent.mkdir()
        installer.write_text("raise AssertionError('must not run unvalidated installer')\n")
        contract = willow / "integrations" / "xiaozhi" / "native-s3-builder.json"
        contract.parent.mkdir(parents=True)
        profile = self.profile(name, addons)
        contract.write_bytes((self.path / "native-s3-builder.json").read_bytes())
        git("add", ".")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
            "commit", "-qm", "Create local Willow fixture")
        revision = git("rev-parse", "HEAD")

        for mismatch in ("contract", "installer"):
            with self.subTest(mismatch=mismatch):
                changes = None
                expected_installer = "b" * 64
                if mismatch == "contract":
                    changes = {"sdkconfig": {"CONFIG_WISH_WILLOW": "y"}}
                    expected_installer = hashlib.sha256(installer.read_bytes()).hexdigest()
                profile = self.profile(name, addons, revision=revision, contract_changes=changes,
                                       installer_sha256=expected_installer)
                self.assertEqual(cli("lock", profile, "--refresh", env=self.env).returncode, 0)
                output = self.path / mismatch
                result = cli("assemble", profile, "--locked", "--output", output,
                             "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                             "--source", f"sounds={os.environ['FIRMWARE_BUILDER_TEST_SOUNDS']}",
                             "--source", f"willow={willow}")
                self.assertIn(f"Private native {mismatch} does not match its pinned SHA-256",
                              result.stderr)
                self.assertFalse((output / "source" / ".local-sounds-shared-playback.json").exists())
                self.assertFalse((output / "provenance.json").exists())

    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_WILLOW_PROFILES"),
                         "set the generated private profile path to exercise all Willow assemblies")
    def test_generated_willow_profiles_assemble_and_verify(self):
        profiles = Path(os.environ["FIRMWARE_BUILDER_TEST_WILLOW_PROFILES"])
        env = acquisition_environment(self.path)
        for name, addons in VARIANTS:
            with self.subTest(profile=name):
                faces = "animated-faces" in addons
                sounds = "local-sounds" in addons
                selected = ["xiaozhi", "sounds", "willow"] + (["faces"] if faces else [])
                locations = [value for item in selected for value in (
                    "--source", f"{item}={os.environ[f'FIRMWARE_BUILDER_TEST_{item.upper()}']}",
                )]
                output = self.path / name
                result = cli("assemble", profiles / f"{name}.toml", "--locked",
                             "--output", output, *locations, env=env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                provenance = output / "provenance.json"
                receipt = json.loads(provenance.read_text())
                self.assertEqual(receipt["identity"]["distribution"], "private")
                self.assertEqual(output.stat().st_mode & 0o777, 0o700)
                source = output / "source"
                self.assertTrue((source / ".local-sounds-shared-playback.json").is_file())
                self.assertTrue((source / ".wish-willow.json").is_file())
                self.assertTrue((source / "main/assets/local/willow.ogg").is_file())
                self.assertEqual((source / ".local-sounds-sounds.json").is_file(), sounds)
                self.assertEqual((source / "main/audio/tone_noise_generator.cc").is_file(), sounds)
                self.assertEqual((source / "components/animated_faces").is_dir(), faces)
                result = cli("verify", output)
                self.assertEqual(result.returncode, 0, result.stderr)
                if name == "native-s3-willow":
                    fetches = [json.loads(line) for line in (self.path / "fetches").read_text().splitlines()]
                    self.assertEqual(len(fetches), 3)
                    for remote, home, netrc, curl_home in fetches:
                        if remote == os.environ["FIRMWARE_BUILDER_TEST_WILLOW"]:
                            self.assertEqual((home, netrc, curl_home),
                                             (env["HOME"], env["NETRC"], env["CURL_HOME"]))
                        else:
                            self.assertNotEqual(home, env["HOME"])
                            self.assertIsNone(netrc)
                    catalog_sha = receipt["identity"]["catalog_sha256"]
                    receipt["identity"]["catalog_sha256"] = "0" * 64
                    provenance.write_text(json.dumps(receipt))
                    self.assertIn("native catalog", cli("verify", output).stderr)
                    receipt["identity"]["catalog_sha256"] = catalog_sha
                    receipt["identity"]["distribution"] = "public"
                    provenance.write_text(json.dumps(receipt))
                    self.assertIn("privacy classification", cli("verify", output).stderr)
                    receipt["identity"]["distribution"] = "private"
                    modules = receipt["identity"].pop("modules")
                    receipt["identity"]["distribution"] = "public"
                    provenance.write_text(json.dumps(receipt))
                    self.assertIn("native catalog", cli("verify", output).stderr)
                    receipt["identity"]["modules"] = modules
                    receipt["identity"]["distribution"] = "private"
                    self.verify_private_build_settings(output, receipt)

    def verify_private_build_settings(self, output, receipt):
        # Stub only compiler outputs. CLI verification still reads the full acquired assembly.
        artifact_names = (
            "source/build/xiaozhi.bin", "source/build/merged-binary.bin",
            "source/build/bootloader/bootloader.bin",
            "source/build/partition_table/partition-table.bin", "source/build/ota_data_initial.bin",
            "source/build/generated_assets.bin", "source/main/assets/lang_config.h",
        )
        receipt["phase"] = "build"
        for name in artifact_names:
            file = output / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"simulated compiler output")
            receipt["artifact_sha256"][name] = hashlib.sha256(file.read_bytes()).hexdigest()
        settings = """CONFIG_IDF_TARGET="esp32s3"
CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y
CONFIG_PARTITION_TABLE_OFFSET=0x8000
CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions/v2/16m.csv"
CONFIG_SPIRAM_MODE_OCT=y
CONFIG_SPIRAM_SPEED_80M=y
CONFIG_BOARD_TYPE_BREAD_COMPACT_WIFI=y
CONFIG_OLED_SSD1306_128X64=y
CONFIG_LANGUAGE_EN_US=y
CONFIG_USE_AFE_WAKE_WORD=y
CONFIG_SR_WN_WN9_HIESP=y
"""
        path = "source/sdkconfig"
        provenance = output / "provenance.json"
        for config, expected_error in (
            ("CONFIG_WISH_WILLOW=y\n", None),
            ("# CONFIG_WISH_WILLOW is not set\n", "CONFIG_WISH_WILLOW=y"),
            ("CONFIG_WISH_WILLOW=y\nCONFIG_POCKET_WISH_RESPONSE_DIAGNOSTICS=y\n",
             "CONFIG_POCKET_WISH_RESPONSE_DIAGNOSTICS=n"),
        ):
            (output / path).write_text(settings + config)
            receipt["artifact_sha256"][path] = hashlib.sha256((output / path).read_bytes()).hexdigest()
            provenance.write_text(json.dumps(receipt))
            result = cli("verify", output)
            if expected_error is None:
                self.assertEqual(result.returncode, 0, result.stderr)
            else:
                self.assertIn(f"selected feature setting {expected_error}", result.stderr)
