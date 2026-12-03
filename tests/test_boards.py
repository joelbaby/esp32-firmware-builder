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
            profile.write_text(original.replace('addons = []', 'addons = ["local-sounds"]'))
            sounds,_,_=resolve(profile)
            self.assertEqual(set(sounds['modules']), {'local-sounds','shared_playback'})
            self.assertEqual(set(sounds['sources']), {'xiaozhi','board_support','sounds'})
            self.assertEqual(sounds['board'], identity['board'])
            self.assertTrue(native_identity(sounds))
            profile.write_text(original)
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

class DeclaredPrivateSelections(unittest.TestCase):
    def test_all_subsets_keep_hardware_and_refuse_missing_owner(self):
        import hashlib
        import itertools
        from firmware_builder.assembly import native_identity
        from firmware_builder.profile import PUBLIC_SOURCES, WILLOW_PROFILES
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            board=(Path(__file__).parent/'fixtures/pocket-c3.json').read_bytes()
            (root/'board.json').write_bytes(board)
            (root/'components.lock').write_text('dependencies: {}\ntarget: esp32c3\nversion: 3.0.0\n')
            hardware='''
[hardware]
component_lock = "components.lock"
descriptor = "board.json"
descriptor_sha256 = "'''+hashlib.sha256(board).hexdigest()+'''"
descriptor_path = "boards/pocket-c3/board.json"
[hardware.source]
url = "https://github.com/joelbaby/esp32-board-support.git"
revision = "'''+ 'a'*40 +'''"
[development.public_sources]
'''
            expected_board=None
            for f,s,w in itertools.product((False,True),repeat=3):
                addons=[n for n,v in [('animated-faces',f),('local-sounds',s),('wish-willow',w)] if v]
                name='case-'+str(f).lower()+str(s).lower()+str(w).lower()
                profiles={('case-'+str(a).lower()+str(b).lower()+'true'):[*(['animated-faces'] if a else []),*(['local-sounds'] if b else []),'wish-willow'] for a,b in itertools.product((False,True),repeat=2)}
                contract={'schema_version':1,'base_revision':'4de00aed740595a8713b01f8332b9b2cf30685bc','board':'pocket-c3','target':'esp32c3','backend':'xiaozhi','conversation_mode':'native','requires':['shared_playback'],'profiles':profiles,'public_revisions':{n:p['revision'] for n,p in PUBLIC_SOURCES.items()},'sdkconfig':{'CONFIG_WISH_WILLOW':'y'}}
                data=json.dumps(contract).encode();(root/'contract.json').write_bytes(data)
                text='''schema_version = 1
base = "xiaozhi-2.6.0"
language = "en-US"
board = "pocket-c3"
backend = "xiaozhi"
conversation_mode = "native"
activation = "hiesp"
'''+f'name = "{name}"\naddons = {json.dumps(addons)}\n'+hardware
                private='''
[private]
kind = "native-s3-v1"
contract = "contract.json"
contract_sha256 = "'''+hashlib.sha256(data).hexdigest()+'''"
installer_sha256 = "'''+ 'b'*64 +'''"
[private.sources.willow]
url = "https://example.org/private.git"
revision = "'''+ 'c'*40 +'''"
'''
                path=root/'profile.toml';path.write_text(text+(private if w else ''))
                with self.subTest(addons=addons):
                    identity,_,_=resolve(path)
                    self.assertTrue(native_identity(identity))
                    if expected_board is None:expected_board=identity['board']
                    self.assertEqual(identity['board'],expected_board)
                    self.assertEqual('willow' in identity['sources'],w)
                    self.assertEqual('shared_playback' in identity['modules'],s or w)
                    self.assertEqual('local-sounds' in identity['modules'],s)
                    self.assertEqual('animated-faces' in identity['modules'],f)
                    self.assertEqual(identity['distribution'],'private' if w else 'public')
                    self.assertEqual(identity['install_order'].count('shared_playback'),int(s or w))
                    if w:
                        path.write_text(text)
                        with self.assertRaises(ValueError):resolve(path)
                        path.write_text(text+private.replace('"native-s3-v1"','"fish-s3-v1"'))
                        with self.assertRaises(ValueError):resolve(path)

class DeclaredBoardInstallation(unittest.TestCase):
    def test_private_board_override_reaches_installation_and_verification(self):
        import os
        import shutil
        import subprocess
        import sys
        if not os.environ.get('FIRMWARE_BUILDER_TEST_C3_PROFILE'):
            self.skipTest('Requires exact current C3 owner fixtures')
        original=Path(os.environ['FIRMWARE_BUILDER_TEST_C3_PROFILE'])
        sources=json.loads(os.environ['FIRMWARE_BUILDER_TEST_C3_SOURCES'])
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            shutil.copytree(original.parent,root/'profiles')
            profile=root/'profiles'/original.name
            profile.write_text(profile.read_text().replace(
                '[hardware]', '[pin_overrides]\nDISPLAY_SDA_PIN = 4\n[hardware]',1))
            builder=Path(__file__).resolve().parents[1]
            def cli(*args):
                result=subprocess.run([sys.executable,'-B','-m','firmware_builder',*map(str,args)],
                                      cwd=builder,text=True,capture_output=True)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            cli('lock',profile,'--refresh')
            output=root/'assembly'
            args=[]
            for name,path in sources.items():args+=['--source',name+'='+path]
            cli('assemble',profile,'--locked','--output',output,*args)
            cli('verify',output)
            receipt=json.loads((output/'source/.board-support-board.json').read_text())
            self.assertEqual(receipt['pins']['DISPLAY_SDA_PIN'],4)
            self.assertIn('#define DISPLAY_SDA_PIN GPIO_NUM_4',
                          (output/'source/main/boards/pocket-c3/config.h').read_text())
            identity=json.loads((output/'provenance.json').read_text())['identity']
            self.assertEqual(identity['profile']['pin_overrides'],{'DISPLAY_SDA_PIN':4})
            self.assertIn('wish-willow',identity['modules'])
