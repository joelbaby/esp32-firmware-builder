"""Pinned native build runner with a pre-compilation component-lock gate."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys



def effective_setting_matches(config, setting):
    """Require an explicit generated setting, accepting Kconfig's disabled form."""
    key, separator, expected = setting.partition("=")
    if not separator or not key.startswith("CONFIG_"):
        return False
    assignments = {line for line in config if line.startswith(key + "=")}
    disabled = "# " + key + " is not set" in config
    if expected == "n":
        return assignments == {setting} or (not assignments and disabled)
    return assignments == {setting} and not disabled

def run(expected_lock, requirements, options):
    script=Path('scripts/build.py').resolve()
    spec=importlib.util.spec_from_file_location('pinned_xiaozhi_build',script)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    upstream=module._run_idf

    def locked(*args,**kwargs):
        if args and args[0]=='build':
            actual=hashlib.sha256(Path('dependencies.lock').read_bytes()).hexdigest()
            if actual!=expected_lock:
                raise ValueError('Normal component resolution changed the declared lock; compilation refused')
            config=set(Path('sdkconfig').read_text().splitlines())
            for setting in requirements:
                if not effective_setting_matches(config, setting):
                    raise ValueError('Effective configuration differs before compilation: '+setting)
        return upstream(*args,**kwargs)

    module._run_idf=locked
    module.main(options)


if __name__=='__main__':
    run(sys.argv[1],json.loads(sys.argv[2]),sys.argv[3:])
