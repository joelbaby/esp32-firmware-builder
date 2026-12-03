"""Normal upstream configuration cannot silently change a locked build."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RUNNER=Path(__file__).resolve().parents[1]/'firmware_builder/native_build.py'
class NativeRunner(unittest.TestCase):
    def test_compilation_gate_checks_lock_and_effective_configuration(self):
        for changed_lock,configured,success in [(False,'4',True),(True,'4',False),(False,'3',False)]:
            with self.subTest(changed_lock=changed_lock,configured=configured), tempfile.TemporaryDirectory() as t:
                root=Path(t);(root/'scripts').mkdir()
                initial=b'exact-lock\n';(root/'dependencies.lock').write_bytes(initial)
                script="""from pathlib import Path
def _run_idf(*args,**kwargs):
    if args[0]=='build': Path('compiled').touch()
def main(options):
    Path('sdkconfig').write_text(%r)
    %s
    _run_idf('build')
""" % ('CONFIG_ESP_WIFI_STATIC_RX_BUFFER_NUM='+configured+'\n',
       "Path('dependencies.lock').write_text('changed')" if changed_lock else 'pass')
                (root/'scripts/build.py').write_text(script)
                result=subprocess.run([sys.executable,RUNNER,hashlib.sha256(initial).hexdigest(),
                                       json.dumps(['CONFIG_ESP_WIFI_STATIC_RX_BUFFER_NUM=4'])],cwd=root,capture_output=True,text=True)
                self.assertEqual(result.returncode==0,success,result.stderr)
                self.assertEqual((root/'compiled').exists(),success)
