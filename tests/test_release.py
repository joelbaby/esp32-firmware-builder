import hashlib
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def release(*args):
    return subprocess.run([sys.executable, str(ROOT / "tools/release.py"), *map(str, args)],
                          capture_output=True, text=True)


class ReleaseCLI(unittest.TestCase):
    def setUp(self):
        from current_builder_fixture import stage_current_builder
        from unittest.mock import patch
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = stage_current_builder(ROOT, Path(directory.name) / 'current-builder')
        replacement = patch(__name__ + '.ROOT', root)
        replacement.start()
        self.addCleanup(replacement.stop)

    def test_public_change_selects_only_users_of_the_locked_source(self):
        result = release("plan", "--changed-source", "sounds")
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual([p["name"] for p in plan], ["native-s3-sounds", "native-s3-faces-sounds"])
        self.assertTrue(all(p["distribution"] == "public" for p in plan))

    def test_candidate_refuses_the_old_pin_before_creating_build_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "firmware"
            result = release("build", "--candidate", "sounds=" + "0" * 40,
                             "--output", output, "--prerequisites", directory)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("candidate", result.stderr.lower())
            self.assertFalse(output.exists())

    def test_typo_in_a_change_filter_is_an_error(self):
        result = release("plan", "--changed-source", "typo")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown source", result.stderr.lower())

    def test_single_row_checks_require_an_explicit_supported_profile(self):
        single = release("plan", "--profile", "native-s3-faces")
        self.assertEqual(single.returncode, 0, single.stderr)
        self.assertEqual([p["name"] for p in json.loads(single.stdout)], ["native-s3-faces"])
        refused = release("plan", "--profile", "unsupported")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("profile", refused.stderr)

    def stage_builder(self, directory):
        root = Path(directory) / "checkout"
        root.mkdir()
        for folder in ("tools", "firmware_builder", "profiles", "release"):
            shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
        (root / ".gitignore").write_text("__pycache__/\nprofiles/local-input.bin\n")
        def git(*args):
            return subprocess.check_output(["git", "-C", str(root), "-c", "user.name=Fixture",
                                            "-c", "user.email=fixture@example.invalid", *args], text=True).strip()
        git("init", "-q")
        git("add", ".")
        git("commit", "-qm", "issue input locks")
        return root, git

    def test_consuming_catalog_change_selects_only_the_affected_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            root, git = self.stage_builder(directory)
            base = git("rev-parse", "HEAD")
            catalog = root / "release/catalog.json"
            data = json.loads(catalog.read_text())
            next(record for record in data["versions"] if record["source"] == "faces")["version"] = "next-fixture"
            catalog.write_text(json.dumps(data))
            git("add", ".")
            git("commit", "-qm", "review a source version")
            result = subprocess.run([sys.executable, root / "tools/release.py", "plan", "--since", base],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([row["name"] for row in json.loads(result.stdout)],
                             ["native-s3-faces", "native-s3-faces-sounds"])

    def test_dirty_release_tooling_is_rejected_and_ignored_prerequisites_are_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            root, git = self.stage_builder(directory)
            tool = root / "tools/release.py"
            (root / "profiles/local-input.bin").touch()
            args = [sys.executable, tool, "build", "--output", root / "result", "--prerequisites", root / "absent"]
            with tool.open("a") as stream:
                stream.write("\n# uncommitted fixture\n")
            dirty = subprocess.run(args, capture_output=True, text=True)
            self.assertIn("uncommitted", dirty.stderr.lower())
            git("restore", "tools/release.py")
            clean = subprocess.run(args, capture_output=True, text=True)
            self.assertIn("Missing registry-replay", clean.stderr)


    def test_private_promotion_builds_only_rows_consuming_the_new_pin(self):
        from test_fish_composition import write_profile
        with tempfile.TemporaryDirectory() as directory:
            owner = Path(directory)
            profiles = owner / "profiles"
            suite = profiles / "release-suite.json"
            names = ["fish-s3-willow", "fish-s3-faces-willow"]
            (owner / "release").mkdir()
            def git(*args):
                return subprocess.check_output(["git", "-C", owner, "-c", "user.name=Fixture",
                                                "-c", "user.email=fixture@example.invalid", *args], text=True).strip()
            def issue(pin):
                data = {"schema_version": 1, "visibility": "private", "profiles": {}, "versions": []}
                for name, addons, revision in [(names[0], ["wish-willow"], pin),
                                               (names[1], ["animated-faces", "wish-willow"], "a" * 40)]:
                    p = write_profile(profiles, addons, name=name, revisions={"willow": revision})
                    subprocess.run([sys.executable, "-m", "firmware_builder", "lock", p, "--refresh"],
                                   cwd=ROOT, capture_output=True, check=True)
                    lock = p.with_suffix(".lock.json").read_bytes()
                    data["profiles"][name] = hashlib.sha256(lock).hexdigest()
                    for source, record in json.loads(lock)["sources"].items():
                        if source in ("fish", "recipe", "willow"):
                            version = dict(record, source=source, roles=[source], version="fixture",
                                           publication="commit-only", reason="test fixture")
                            if version not in data["versions"]:
                                data["versions"].append(version)
                suite.write_text(json.dumps(names))
                (owner / "release/catalog.json").write_text(json.dumps(data))
                git("add", ".")
                git("commit", "-qm", "issue synthetic profile family")

            git("init", "-q")
            issue("a" * 40)
            base = git("rev-parse", "HEAD")
            issue("b" * 40)
            for flags in [("--since", base), ("--candidate", "willow=" + "b" * 40)]:
                result = release("plan", "--suite", suite, *flags)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([r["name"] for r in json.loads(result.stdout)], names[:1])
            result = release("plan", "--suite", suite, "--changed-source", "sounds")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r["name"] for r in json.loads(result.stdout)], names)
