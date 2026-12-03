"""Issue current-tooling locks only inside isolated release-test fixtures."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def stage_current_builder(source, destination):
    for name in ('tools', 'release', 'profiles', 'firmware_builder'):
        shutil.copytree(source / name, destination / name,
                        ignore=shutil.ignore_patterns('__pycache__'))
    catalog_path = destination / 'release/catalog.json'
    catalog = json.loads(catalog_path.read_text())
    for name in catalog['profiles']:
        profile = destination / 'profiles' / (name + '.toml')
        subprocess.run([sys.executable, '-B', '-m', 'firmware_builder', 'lock',
                        str(profile), '--refresh'], cwd=destination,
                       check=True, capture_output=True)
        catalog['profiles'][name] = hashlib.sha256(profile.with_suffix('.lock.json').read_bytes()).hexdigest()
    catalog_path.write_text(json.dumps(catalog, indent=2) + '\n')
    return destination
