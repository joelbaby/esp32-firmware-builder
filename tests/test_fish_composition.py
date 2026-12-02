import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_cli import cli


CONTRACT_LINE = '# firmware-builder-contract {"kind":"fish-s3-v1"}\n'
ADDONS = ["animated-faces", "local-sounds", "wish-willow"]
VARIANTS = (
    ([], [], []),
    (["animated-faces"], ["faces"], ["animated-faces"]),
    (["local-sounds"], ["sounds"], ["shared_playback", "local-sounds"]),
    (["animated-faces", "local-sounds"], ["faces", "sounds"],
     ["animated-faces", "shared_playback", "local-sounds"]),
    (["wish-willow"], ["sounds", "willow"], ["shared_playback", "wish-willow"]),
    (["animated-faces", "wish-willow"], ["faces", "sounds", "willow"],
     ["animated-faces", "shared_playback", "wish-willow"]),
    (["local-sounds", "wish-willow"], ["sounds", "willow"],
     ["shared_playback", "local-sounds", "wish-willow"]),
    (ADDONS, ["faces", "sounds", "willow"],
     ["animated-faces", "shared_playback", "local-sounds", "wish-willow"]),
)


def write_profile(directory, addons, *, activation="stock-hiesp", name="fish-s3",
                  sources=None, revisions=None, adapter=None):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.toml"
    if sources is None:
        sources = ["fish", "recipe"]
        if "wish-willow" in addons:
            sources.append("willow")
        if activation == "ted-dual-wake":
            sources.append("product")
    if revisions is None:
        revisions = {}
    if adapter is None:
        adapter = "#!/usr/bin/env bash\n" + CONTRACT_LINE + "exit 90\n"
    (directory / "composed.sh").write_text(adapter)
    (directory / "components.lock").write_text("fixture\n")
    digest = hashlib.sha256(adapter.encode()).hexdigest()
    archive_sha = hashlib.sha256(b"fixture archive\n").hexdigest()
    text = f"""schema_version = 1
name = "{name}"
base = "xiaozhi-2.6.0"
board = "bread-compact-wifi-128x64"
backend = "fish"
conversation_mode = "simplex"
activation = "{activation}"
language = "en-US"
addons = {json.dumps(addons)}
[private]
kind = "fish-s3-v1"
installer = {{source = "recipe", path = "recipes/composed.sh", sha256 = "{digest}"}}
contract = "composed.sh"
component_lock = "components.lock"
[private.inputs]
livekit = {{path = "livekit.tar.gz", sha256 = "{archive_sha}"}}
"""
    for source in sources:
        text += f"""[private.sources.{source}]
url = "https://example.org/{source}.git"
revision = "{revisions.get(source, 'a' * 40)}"
"""
    path.write_text(text)
    return path


def source_fixture(path, relative, content):
    path.mkdir()
    file = path / relative
    file.parent.mkdir(parents=True)
    file.write_text(content)
    subprocess.run(["git", "init", "--quiet", path], check=True)
    subprocess.run(["git", "-C", path, "add", "--", relative], check=True)
    subprocess.run(
        ["git", "-C", path, "-c", "user.name=Builder fixture",
         "-c", "user.email=fixture@example.org", "commit", "--quiet", "-m", "Fixture"],
        check=True,
    )
    return subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()


ASSEMBLY_ADAPTER = """#!/usr/bin/env bash
""" + CONTRACT_LINE + """set -eu
test "$1" = assemble
source_tree=$2
run=$3
git clone --quiet --no-hardlinks -- "$run/inputs/xiaozhi" "$source_tree"
python3 - "$run/recipe/selection.json" "$source_tree" <<'PYTHON'
import json
from pathlib import Path
import sys
selection = json.loads(Path(sys.argv[1]).read_text())
assert selection["profile"]["addons"] == []
assert set(selection["sources"]) == {"xiaozhi", "fish", "recipe"}
source = Path(sys.argv[2])
(source / "dependencies.lock").write_text("fixture\\n")
application = source / "main/application.cc"
code = application.read_text().replace("std::make_unique<MqttProtocol>()", "std::make_unique<FishProtocol>()")
application.write_text(code.replace("std::make_unique<WebsocketProtocol>()", "std::make_unique<FishProtocol>()"))
for path in ("components/livekit/CMakeLists.txt", "main/protocols/fish_protocol.cc",
             "main/protocols/fish_speaker_volume.cc", "main/wake_session.h"):
    file = source / path
    file.parent.mkdir(parents=True, exist_ok=True)
    fish = Path(sys.argv[1]).parent.parent / "inputs/fish/tools/install_composed.py"
    file.write_text(fish.read_text() if path.endswith("fish_protocol.cc") else "// selected fixture source")
PYTHON
"""


def assembly_fixture(root):
    fish = root / "fish"
    recipe = root / "recipe"
    fish_pin = source_fixture(fish, "tools/install_composed.py", "# Locked Fish source\n")
    recipe_pin = source_fixture(recipe, "recipes/composed.sh", ASSEMBLY_ADAPTER)
    profile = write_profile(root / "profiles", [], revisions={"fish": fish_pin, "recipe": recipe_pin},
                            adapter=ASSEMBLY_ADAPTER)
    return profile, fish, recipe


class FishCompositionCLI(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"), "requires the pinned local base")
    def test_tool_profile_validates_selected_action_sources_without_old_transcript_matchers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fish, recipe = root / "fish", root / "recipe"
            adapter = ASSEMBLY_ADAPTER.replace('"main/protocols/fish_speaker_volume.cc",',
                '"main/protocols/fish_client_tools.cc", "main/protocols/fish_device_actions.cc",')
            revisions = {
                "fish": source_fixture(fish, "tools/install_composed.py", "# Device tools fixture"),
                "recipe": source_fixture(recipe, "recipes/composed-tools.sh", adapter),
            }
            path = write_profile(root / "profiles", [], name="fish-s3-device-tools",
                                 revisions=revisions, adapter=adapter)
            path.write_text(path.read_text().replace("recipes/composed.sh", "recipes/composed-tools.sh"))
            (path.parent / "livekit.tar.gz").write_text("fixture archive\n")
            self.assertEqual(cli("lock", path).returncode, 0)
            output = root / "build"
            result = cli("assemble", path, "--locked", "--output", output,
                         "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                         "--source", f"recipe={recipe}", "--source", f"fish={fish}")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(cli("verify", output).returncode, 0)
            (output / "source/main/protocols/fish_speaker_volume.cc").write_text("// competing matcher")
            self.assertNotEqual(cli("verify", output).returncode, 0)

    def test_stock_profiles_only_resolve_selected_addons_and_required_shared_playback(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            env = dict(os.environ, PATH="/unavailable", IDF_PATH="/missing-sdk")
            for addons, addon_sources, stages in VARIANTS:
                with self.subTest(addons=addons):
                    profile = write_profile(directory, addons)
                    result = cli("plan", profile, env=env)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    plan = json.loads(result.stdout)
                    self.assertEqual(plan["distribution"], "private")
                    self.assertEqual(plan["profile"]["activation"], "stock-hiesp")
                    self.assertEqual(plan["build_options"][-2:], ["--wake-word", "hiesp"])
                    self.assertEqual(set(plan["sources"]), {"xiaozhi", "fish", "recipe", *addon_sources})
                    self.assertEqual(plan["install_order"], ["xiaozhi", *stages, "livekit", "fish"])
                    modules = plan["modules"]
                    self.assertEqual({module for module, value in modules.items() if value["selected"]},
                                     set(addons))
                    if "shared_playback" in stages:
                        self.assertEqual(modules["shared_playback"]["required_by"],
                                         [addon for addon in ("local-sounds", "wish-willow") if addon in addons])
                    else:
                        self.assertNotIn("shared_playback", modules)

    def test_tool_profiles_select_the_exact_recipe_activation_and_hardware(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, activation, addons in (("fish-s3-device-tools", "stock-hiesp", []),
                                             ("ted-s3-device-tools", "ted-dual-wake", ADDONS)):
                with self.subTest(name=name):
                    path = write_profile(Path(directory) / name, addons, activation=activation, name=name)
                    path.write_text(path.read_text().replace("recipes/composed.sh", "recipes/composed-tools.sh"))
                    result = cli("plan", path)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    identity = json.loads(result.stdout)
                    self.assertEqual(identity["installer_source"]["path"], "recipes/composed-tools.sh")
                    self.assertEqual(identity["profile"]["addons"], addons)
                    path.write_text(path.read_text().replace("recipes/composed-tools.sh", "recipes/composed.sh"))
                    self.assertNotEqual(cli("plan", path).returncode, 0)

    def test_tool_recipe_cannot_be_selected_under_a_legacy_name_or_partial_product(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, activation, addons, recipe in (
                ("fish-s3", "stock-hiesp", [], "recipes/./composed-tools.sh"),
                ("fish-s3", "stock-hiesp", [], "recipes//composed-tools.sh"),
                ("fish-s3-device-tools", "stock-hiesp", [], "recipes/./composed-tools.sh"),
                ("fish-s3-device-tools", "stock-hiesp", ["local-sounds"], "recipes/composed-tools.sh"),
                ("ted-s3-device-tools", "ted-dual-wake", [], "recipes/composed-tools.sh"),
            ):
                with self.subTest(name=name, recipe=recipe):
                    path = write_profile(Path(directory), addons, activation=activation, name=name)
                    path.write_text(path.read_text().replace("recipes/composed.sh", recipe))
                    self.assertNotEqual(cli("plan", path).returncode, 0)

    def test_ted_profile_resolves_product_wake_and_all_addons(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = write_profile(Path(directory), ADDONS, activation="ted-dual-wake",
                                    name="ted-s3-legacy-equivalent")
            result = cli("plan", profile, env=dict(os.environ, PATH="/unavailable"))
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["build_options"][-2:], ["--wake-word", "disabled"])
            self.assertEqual(plan["install_order"], [
                "xiaozhi", "animated-faces", "shared_playback", "local-sounds", "wish-willow",
                "livekit", "product", "fish",
            ])
            self.assertEqual(set(plan["sources"]), {
                "xiaozhi", "faces", "sounds", "willow", "fish", "product", "recipe",
            })

    def test_lock_refuses_unsupported_composition_before_source_acquisition(self):
        cases = [
            {"addons": ["local-sounds", "shared_playback"]},
            {"addons": [], "sources": ["fish", "recipe", "willow"]},
            {"addons": ["wish-willow"], "sources": ["fish", "recipe"]},
            {"addons": ["animated-faces"], "sources": ["fish", "recipe", "faces"]},
            {"addons": [], "sources": ["fish", "recipe", "product"]},
            {"addons": [], "activation": "ted-dual-wake", "name": "ted-s3-legacy-equivalent"},
            {"addons": [], "activation": "unavailable"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            for index, inputs in enumerate(cases):
                with self.subTest(inputs=inputs):
                    profile = write_profile(Path(directory) / str(index), **inputs)
                    result = cli("lock", profile, env=dict(os.environ, PATH="/unavailable"))
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("firmware-builder:", result.stderr)
                    self.assertFalse(profile.with_suffix(".lock.json").exists())

    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"), "requires the pinned local base")
    def test_assembly_and_verification_check_selected_inputs_and_adapter_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile, fish, recipe = assembly_fixture(root)
            result = cli("lock", profile)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = root / "out"
            assemble = ("assemble", profile, "--locked", "--output", output,
                        "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                        "--source", f"fish={fish}", "--source", f"recipe={recipe}")
            result = cli(*assemble)
            self.assertIn("Missing recipe input livekit", result.stderr)
            self.assertFalse(output.exists())

            archive = profile.parent / "livekit.tar.gz"
            archive.write_text("fixture archive\n")
            result = cli(*assemble)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(set(path.name for path in (output / "inputs").iterdir()),
                             {"xiaozhi", "fish", "recipe"})
            result = cli("verify", output)
            self.assertEqual(result.returncode, 0, result.stderr)

            selection = output / "recipe/selection.json"
            expected = selection.read_text()
            edited = json.loads(expected)
            edited["profile"]["addons"] = ["wish-willow"]
            selection.write_text(json.dumps(edited))
            self.assertIn("Recipe selection does not match provenance", cli("verify", output).stderr)
            selection.write_text(expected)

            acquired = output / "inputs/fish/tools/install_composed.py"
            acquired.write_text("# different Fish bytes\n")
            self.assertIn("acquired composed Fish source fish", cli("verify", output).stderr)


    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"), "requires the pinned local base")
    def test_development_override_changes_fish_snapshot_without_overriding_the_recipe(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile, fish, recipe = assembly_fixture(root)
            (profile.parent / "livekit.tar.gz").write_text("fixture archive\n")
            result = cli("lock", profile)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = root / "development"
            changed = "# Uncommitted development source\n"
            (fish / "tools/install_composed.py").write_text(changed)

            result = cli("assemble", profile, "--locked", "--output", output,
                         "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                         "--source", f"recipe={recipe}", "--override", f"fish={fish}")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((output / "source/main/protocols/fish_protocol.cc").read_text(), changed)
            self.assertEqual((output / "recipe/installer").read_text(), ASSEMBLY_ADAPTER)
            receipt = json.loads((output / "provenance.json").read_text())
            self.assertIs(receipt["development_only"], True)
            self.assertEqual(set(receipt["overrides"]), {"fish"})
            self.assertEqual(receipt["identity"], json.loads(profile.with_suffix(".lock.json").read_text()))
            self.assertFalse((output / "inputs/fish/.git").exists())
            result = cli("verify", output)
            self.assertEqual(result.returncode, 0, result.stderr)


    @unittest.skipUnless(os.environ.get("FIRMWARE_BUILDER_TEST_XIAOZHI"), "requires the pinned local base")
    def test_assembly_rejects_a_profile_lock_that_differs_from_the_recipe_component_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile, fish, recipe = assembly_fixture(root)
            (profile.parent / "livekit.tar.gz").write_text("fixture archive\n")
            (profile.parent / "components.lock").write_text("different profile component lock\n")
            result = cli("lock", profile)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = root / "out"
            result = cli("assemble", profile, "--locked", "--output", output,
                         "--source", f"xiaozhi={os.environ['FIRMWARE_BUILDER_TEST_XIAOZHI']}",
                         "--source", f"fish={fish}", "--source", f"recipe={recipe}")
            self.assertIn("assembled component lock differs from the pinned component lock", result.stderr)
            self.assertFalse((output / "provenance.json").exists())
