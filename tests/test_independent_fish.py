"""Independent selections at the normal profile resolver seam."""
from pathlib import Path
import tempfile
import unittest
from test_fish_composition import write_profile, VARIANTS
from firmware_builder.profile import resolve, validate_fish_identity, NATIVE_PROFILE
import tomllib

class IndependentFish(unittest.TestCase):
    def test_all_32_selections_have_only_required_sources_and_modules(self):
        native = tomllib.loads(NATIVE_PROFILE.read_text())
        for activation in ('stock-hiesp', 'ted-dual-wake'):
            for tools in (False, True):
                for addons, sources, modules in VARIANTS:
                    with self.subTest(activation=activation, tools=tools, addons=addons), tempfile.TemporaryDirectory() as td:
                        profile = write_profile(Path(td), addons, activation=activation, name='independent-selection')
                        text = profile.read_text().replace('[private]', f'device_tools = {str(tools).lower()}\n[private]')
                        if tools:
                            text = text.replace('path = "recipes/composed.sh"', 'path = "recipes/composed-tools.sh"')
                        profile.write_text(text)
                        identity, _, _ = resolve(profile)
                        self.assertEqual(set(identity['sources']), {'xiaozhi', 'fish', 'recipe', *sources} | ({'product'} if activation == 'ted-dual-wake' else set()))
                        self.assertEqual(list(identity['modules']), modules)
                        self.assertEqual(identity['profile']['device_tools'], tools)
                        validate_fish_identity(identity, native)

    def test_capability_types_entry_points_and_unsupported_target_refuse(self):
        for declaration, replacement in (
            ('device_tools = "yes"', None),
            ('device_tools = true', None),
            ('device_tools = false', ('recipes/composed.sh', 'recipes/composed-tools.sh')),
            ('device_tools = false', ('bread-compact-wifi-128x64', 'custom-c3')),
        ):
            with self.subTest(declaration=declaration, replacement=replacement), tempfile.TemporaryDirectory() as td:
                path = write_profile(Path(td), [])
                text = path.read_text().replace('[private]', declaration+'\n[private]')
                if replacement:
                    text = text.replace(*replacement)
                path.write_text(text)
                with self.assertRaises(ValueError):
                    resolve(path)

    def test_no_public_addon_can_be_explicit_development_without_acquisition(self):
        with tempfile.TemporaryDirectory() as td:
            path = write_profile(Path(td), [])
            path.write_text(path.read_text()+'\n[development.public_sources]\n')
            identity, _, _ = resolve(path)
            self.assertEqual(identity['development_inputs'], {'public_sources': {}})
            self.assertEqual(set(identity['sources']), {'xiaozhi','fish','recipe'})
