import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseCatalogCLI(unittest.TestCase):
    def setUp(self):
        from current_builder_fixture import stage_current_builder
        from unittest.mock import patch
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = stage_current_builder(ROOT, Path(directory.name) / 'current-builder')
        replacement = patch(__name__ + '.ROOT', root)
        replacement.start()
        self.addCleanup(replacement.stop)

    def run_catalog(self, root, *args):
        return subprocess.run([sys.executable, '-B', root / 'tools/release_catalog.py', *args],
                              cwd=root, text=True, capture_output=True)

    def test_release_profile_and_version_update_are_explicit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'builder'
            for name in ('tools', 'release', 'firmware_builder', 'profiles'):
                shutil.copytree(ROOT/name, root/name, ignore=shutil.ignore_patterns('__pycache__'))
            profile = root/'profiles/native-s3-faces.toml'
            ok = self.run_catalog(root, profile)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn('b32f91021d41bece84ef8179a9a2c558c6837623', ok.stdout)
            catalog = root/'release/catalog.json'
            data = json.loads(catalog.read_text())
            faces = next(item for item in data['versions'] if item['source']=='faces')
            faces['revision']='a'*40
            catalog.write_text(json.dumps(data))
            rejected = self.run_catalog(root, profile)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('catalog', rejected.stderr.lower())

    def test_reformatting_a_locked_profile_requires_explicit_release_record_update(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/'builder'
            for name in ('tools','release','firmware_builder','profiles'):
                shutil.copytree(ROOT/name,root/name,ignore=shutil.ignore_patterns('__pycache__'))
            profile=root/'profiles/native-s3.toml'
            lock=profile.with_suffix('.lock.json')
            lock.write_bytes(lock.read_bytes()+b'\n')
            result=self.run_catalog(root,profile)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('issued lock',result.stderr)

    def test_remote_verification_checks_the_standalone_package_tag(self):
        import os
        with tempfile.TemporaryDirectory() as temp:
            commands=Path(temp)
            fixture=commands/'git'
            fixture.write_text("""#!/bin/sh
case "$*" in
  *shared-playback-v0.1.0*) echo '0000000000000000000000000000000000000000 refs/tags/shared-playback-v0.1.0' ;;
  *v2.6.0*) echo '4de00aed740595a8713b01f8332b9b2cf30685bc refs/tags/v2.6.0' ;;
  *) exit 2 ;;
esac
""")
            fixture.chmod(0o755)
            check=subprocess.run([sys.executable, '-B', ROOT/'tools/release_catalog.py', '--remote-tags',
                                  ROOT/'profiles/native-s3-sounds.toml'], cwd=ROOT, capture_output=True,
                                  text=True, env=dict(os.environ, PATH=str(commands)+os.pathsep+os.environ['PATH']))
            self.assertNotEqual(check.returncode, 0)
            self.assertIn('shared-playback-v0.1.0', check.stderr)
