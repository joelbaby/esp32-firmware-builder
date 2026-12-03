"""Board declarations drive the ordinary resolver without private probes."""
import json
from pathlib import Path
import tempfile
import unittest
from firmware_builder.profile import resolve, fingerprint

ROOT=Path(__file__).resolve().parents[2]
class BoardSelections(unittest.TestCase):
    def test_c3_target_is_declared_and_addon_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            descriptor=Path(__file__).parent/'fixtures/pocket-c3.json'
            import hashlib
            content=descriptor.read_bytes();(path/'board.json').write_bytes(content)
            (path/'components.lock').write_text('dependencies: {}\ntarget: esp32c3\nversion: 3.0.0\n')
            profile=path/'profile.toml'
            profile.write_text('''schema_version = 1
name = "native-c3"
base = "xiaozhi-2.6.0"
language = "en-US"
board = "pocket-c3"
backend = "xiaozhi"
conversation_mode = "native"
activation = "hiesp"
addons = []
[hardware]
component_lock = "components.lock"
descriptor = "board.json"
descriptor_sha256 = "'''+hashlib.sha256(content).hexdigest()+'''"
descriptor_path = "boards/pocket-c3/board.json"
[hardware.source]
url = "https://github.com/joelbaby/esp32-board-support.git"
revision = "'''+ 'a'*40 +'''"
[development.public_sources]
''')
            identity,_,_=resolve(profile)
            self.assertEqual(identity['sdk']['target'],'esp32c3')
            self.assertEqual(identity['sdk']['compiler'],'riscv32-esp-elf-gcc')
            self.assertEqual(set(identity['sources']),{'xiaozhi','board_support'})
            self.assertEqual(identity['board']['pins']['AUDIO_I2S_GPIO_BCLK'],2)
            self.assertEqual(identity['board']['psram_bytes'],0)
            self.assertEqual(identity['distribution'],'public')
            self.assertEqual(identity['install_order'],['xiaozhi','board_support'])
            from firmware_builder.assembly import native_identity
            self.assertTrue(native_identity(identity))
            original=profile.read_text()
            profile.write_text(original.replace('[hardware]', '[pin_overrides]\nDISPLAY_SDA_PIN = 4\n[hardware]',1))
            overridden,_,_=resolve(profile)
            self.assertEqual(overridden['profile']['pin_overrides'],{'DISPLAY_SDA_PIN':4})
            self.assertIn('4',overridden['installers'][0]['options'][-1])
            self.assertTrue(native_identity(overridden))
            for old,new in [
                ('board = "pocket-c3"','board = "unknown-board"'),
                ('backend = "xiaozhi"','backend = "fish"'),
                ('activation = "hiesp"','activation = "ted-dual-wake"'),
                ('addons = []','addons = ["wish-willow"]'),
            ]:
                profile.write_text(original.replace(old,new))
                with self.assertRaises(ValueError): resolve(profile)
            for override in ['DISPLAY_SDA_PIN = 2','BOOT_BUTTON_GPIO = 4','DISPLAY_SDA_PIN = 12','UNKNOWN = 4']:
                profile.write_text(original.replace('[hardware]', '[pin_overrides]\n'+override+'\n[hardware]',1))
                with self.assertRaises(ValueError): resolve(profile)
            profile.write_text(original)
            current,_,_=resolve(profile)
            self.assertEqual(current,identity)


if __name__=='__main__':unittest.main()
