"""Explicit development pins preserve ordinary resolution and receipt integrity."""
import json
import unittest
from test_cli import cli, NATIVE
import test_private_native
from firmware_builder.profile import fingerprint
from firmware_builder.assembly import native_identity

class DevelopmentInputs(unittest.TestCase):
    def setUp(self):
        self.fixture = test_private_native.PrivateNativeCLI()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def profile(self):
        path = self.fixture.profile('native-s3-willow', ['wish-willow'], contract_changes={
            'public_revisions': {'faces': 'b32f91021d41bece84ef8179a9a2c558c6837623', 'sounds': 'c' * 40}})
        path.write_text(path.read_text() + '\n[development.public_sources.sounds]\n'
                        'url = "https://github.com/joelbaby/esp32-local-sounds.git"\n'
                        'revision = "' + 'c' * 40 + '"\n')
        return path

    def test_explicit_pin_ordinary_isolation_and_receipt_conflict(self):
        ordinary = cli('plan', NATIVE).stdout
        path = self.profile()
        result = cli('plan', path, env=self.fixture.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        identity = json.loads(result.stdout)
        self.assertEqual(identity['sources']['sounds']['revision'], 'c' * 40)
        self.assertIn('development_inputs', identity)
        self.assertTrue(native_identity(identity))
        self.assertEqual(cli('plan', NATIVE).stdout, ordinary)
        self.assertEqual(cli('lock', path).returncode, 0)
        identity['sources']['sounds']['revision'] = 'd' * 40
        meta = {'profile', 'distribution', 'schema_version', 'builder_sha256', 'catalog_sha256'}
        identity['catalog_sha256'] = fingerprint({k:v for k,v in identity.items() if k not in meta})
        with self.assertRaises(ValueError):
            native_identity(identity)

    def test_wrong_owner_unselected_unknown_refused(self):
        for extra in ['\n[development.public_sources.faces]\nurl = "https://github.com/joelbaby/esp32-oled-animated-faces.git"\nrevision = "' + 'a'*40 + '"\n', '\n[development.extra]\nkey = true\n']:
            path = self.profile(); path.write_text(path.read_text() + extra)
            self.assertNotEqual(cli('plan', path).returncode, 0)
        path = self.profile()
        path.write_text(path.read_text().replace('https://github.com/joelbaby/esp32-local-sounds.git', 'https://example.org/wrong.git'))
        self.assertNotEqual(cli('plan', path).returncode, 0)

    def test_public_profile_cannot_smuggle_pins(self):
        path = self.fixture.path / 'public.toml'
        path.write_text(NATIVE.read_text() + '\n[development.public_sources.sounds]\nurl = "https://github.com/joelbaby/esp32-local-sounds.git"\nrevision = "' + 'a'*40 + '"\n')
        self.assertNotEqual(cli('plan', path).returncode, 0)

    def test_fish_development_pin_and_receipt_tamper(self):
        from test_fish_composition import write_profile
        from firmware_builder.profile import validate_fish_identity
        import tomllib
        path = write_profile(self.fixture.path / "fish", ["wish-willow"])
        path.write_text(path.read_text() + '\n[development.public_sources.sounds]\nurl = "https://github.com/joelbaby/esp32-local-sounds.git"\nrevision = "' + 'c'*40 + '"\n')
        result = cli('plan', path, env=self.fixture.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        identity = json.loads(result.stdout)
        native = tomllib.loads(NATIVE.read_text())
        validate_fish_identity(identity, native)
        identity['development_inputs']['public_sources']['sounds']['revision'] = 'd'*40
        meta = {'profile', 'distribution', 'schema_version', 'builder_sha256', 'catalog_sha256'}
        identity['catalog_sha256'] = fingerprint({k:v for k,v in identity.items() if k not in meta})
        with self.assertRaises(ValueError):
            validate_fish_identity(identity, native)

    def test_current_declaration_requires_recognized_annotations(self):
        from firmware_builder.profile import current_native_declaration
        contract = {'public_revisions': {'sounds': 'c'*40, 'shared_playback': 'd'*40},
            'development_delivery': {'status': 'draft', 'other_profiles': 'unqualified',
                'firmware_qualification': ['native-s3-willow'], 'public_dependency': {
                    'repository': 'https://github.com/joelbaby/esp32-local-sounds',
                    'maintenance_revision': 'c'*40, 'shared_playback_revision': 'd'*40,
                    'status': 'draft', 'installed_shared_playback_equivalence': 'equal',
                    'full_sounds_distribution': 'held'}}}
        current_native_declaration(contract)
        contract['development_delivery']['unknown'] = True
        with self.assertRaises(ValueError):
            current_native_declaration(contract)

    def test_issued_catalog_and_strict_tooling_fingerprint_remain_unchanged(self):
        issued = json.loads(NATIVE.with_suffix('.lock.json').read_text())
        current = json.loads(cli('plan', NATIVE).stdout)
        self.assertEqual({k:v for k,v in issued.items() if k != 'builder_sha256'},
                         {k:v for k,v in current.items() if k != 'builder_sha256'})
        if current['builder_sha256'] != issued['builder_sha256']:
            from firmware_builder.profile import check_lock
            with self.assertRaisesRegex(ValueError, 'Stale lock'):
                check_lock(NATIVE.with_suffix('.lock.json'), current)
