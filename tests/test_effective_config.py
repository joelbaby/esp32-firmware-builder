"""Explicit disabled settings agree at pre-compilation and final build verification."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from firmware_builder.assembly import BOARD_CONFIG, validate_build
from firmware_builder.profile import NATIVE_RECIPE

RUNNER = Path(__file__).resolve().parents[1] / "firmware_builder/native_build.py"
KEY = "CONFIG_APP_REPRODUCIBLE_BUILD"
CASES = (
    ("explicit disabled", KEY + "=n", True),
    ("Kconfig disabled", "# " + KEY + " is not set", True),
    ("enabled", KEY + "=y", False),
    ("conflicting assignments", KEY + "=n\n" + KEY + "=y", False),
    ("conflicting comment", "# " + KEY + " is not set\n" + KEY + "=y", False),
    ("missing symbol", "", False),
)


class EffectiveConfiguration(unittest.TestCase):
    def test_final_build_verifier_honors_explicit_disabled_settings(self):
        identity = {
            "profile": {"backend": "xiaozhi"},
            "sdk": {"target": "esp32s3"},
            "recipe": NATIVE_RECIPE,
            "configuration": {"sdkconfig": [KEY + "=n"]},
        }
        baseline = sorted(BOARD_CONFIG | {
            "CONFIG_USE_AFE_WAKE_WORD=y", "CONFIG_SR_WN_WN9_HIESP=y",
        })
        for label, setting, accepted in CASES:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                source = Path(temporary)
                (source / "sdkconfig").write_text("\n".join(baseline) + "\n" + setting + "\n")
                (source / "build").mkdir()
                for artifact in ("xiaozhi.bin", "generated_assets.bin"):
                    (source / "build" / artifact).write_bytes(b"fixture")
                if accepted:
                    validate_build(source, identity)
                else:
                    with self.assertRaises(ValueError):
                        validate_build(source, identity)

    def test_native_precompile_gate_uses_the_same_disabled_semantics(self):
        for label, setting, accepted in CASES:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                source = Path(temporary)
                (source / "scripts").mkdir()
                lock = b"unchanged component lock\n"
                (source / "dependencies.lock").write_bytes(lock)
                (source / "sdkconfig").write_text(setting + "\n")
                (source / "scripts/build.py").write_text(
                    "from pathlib import Path\n"
                    "def _run_idf(*args, **kwargs):\n"
                    "    Path('compiled').touch()\n"
                    "def main(options):\n"
                    "    _run_idf('build')\n"
                )
                result = subprocess.run(
                    [sys.executable, RUNNER, hashlib.sha256(lock).hexdigest(),
                     json.dumps([KEY + "=n"])],
                    cwd=source, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode == 0, accepted, result.stderr)
                self.assertEqual((source / "compiled").exists(), accepted)
