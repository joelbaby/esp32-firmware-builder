"""Declared hardware inputs at the ordinary native recipe seam."""
import json
from pathlib import Path
import re

OWNER = 'https://github.com/joelbaby/esp32-board-support.git'
COMPILERS = {'esp32c3': 'riscv32-esp-elf-gcc', 'esp32s3': 'xtensa-esp32s3-elf-gcc'}
FIELDS = {'schema_version','id','base_revision','target','compiler','flash_bytes','psram_bytes',
          'partition','build_options','capabilities','pins','override_gpio_values','fixed_pins','required_config'}


def validate_descriptor(board, base):
    from .profile import valid_name, LABEL, SHA256
    if (not isinstance(board,dict) or board.keys()!=FIELDS or type(board['schema_version']) is not int or board['schema_version']!=1
            or not valid_name(board['id'],LABEL) or board['base_revision']!=base
            or board['target'] not in COMPILERS or board['compiler']!=COMPILERS[board['target']]
            or type(board['flash_bytes']) is not int or board['flash_bytes']<=0
            or type(board['psram_bytes']) is not int or board['psram_bytes']<0):
        raise ValueError('Invalid board descriptor identity or memory')
    partition=board['partition']
    if (not isinstance(partition,dict) or partition.keys()!={'path','sha256','app_bytes','assets_bytes'}
            or not isinstance(partition['path'],str) or Path(partition['path']).is_absolute()
            or '..' in Path(partition['path']).parts or not partition['path'].startswith('partitions/')
            or not valid_name(partition['sha256'],SHA256)
            or any(type(partition[k]) is not int or not 0<partition[k]<=board['flash_bytes'] for k in ('app_bytes','assets_bytes'))):
        raise ValueError('Invalid board partition declaration')
    for key in ('build_options','capabilities','required_config','fixed_pins'):
        if not isinstance(board[key],list) or any(not isinstance(x,str) or not x for x in board[key]):
            raise ValueError('Invalid board '+key)
    if (not isinstance(board['pins'],dict) or any(not re.fullmatch('[A-Z][A-Z0-9_]*',n) or type(v)is not int for n,v in board['pins'].items())
            or not set(board['fixed_pins'])<=board['pins'].keys()
            or not isinstance(board['override_gpio_values'],list)
            or any(type(v)is not int for v in board['override_gpio_values'])):
        raise ValueError('Invalid board pins')
    if f'CONFIG_IDF_TARGET="{board["target"]}"' not in board['required_config']:
        raise ValueError('Board target must be an effective config requirement')


def pins_for(board, overrides):
    if not isinstance(overrides,dict) or overrides.keys()-board['pins'].keys():
        raise ValueError('Unknown pin overrides')
    pins=dict(board['pins'])
    for name,value in overrides.items():
        if name in board['fixed_pins'] or type(value)is not int or value not in board['override_gpio_values']:
            raise ValueError('Unsupported pin override: '+name)
        pins[name]=value
    if len(set(pins.values()))!=len(pins):raise ValueError('Conflicting pin overrides')
    return pins


def recipe_for(profile, hardware, configuration, development, board, native):
    from .profile import BASE, NATIVE_RECIPE, native_recipe, private_source, valid_name, LABEL, SHA256
    validate_descriptor(board,BASE['revision'])
    fields={'source','descriptor','descriptor_path','descriptor_sha256','component_lock'}
    if (not isinstance(hardware,dict) or hardware.keys()!=fields
            or not valid_name(hardware['descriptor_sha256'],SHA256)
            or not isinstance(hardware['descriptor_path'],str)
            or Path(hardware['descriptor_path']).is_absolute() or '..' in Path(hardware['descriptor_path']).parts):
        raise ValueError('Invalid owned board source declaration')
    private_source('board_support',hardware['source'])
    if hardware['source']['url']!=OWNER:
        raise ValueError('Board source must retain its declared public owner')
    expected=dict(native,name=profile.get('name'),board=board['id'],addons=profile.get('addons'))
    overrides=profile.get('pin_overrides',{})
    if 'pin_overrides' in profile:expected['pin_overrides']=overrides
    if (profile!=expected or not valid_name(profile.get('name'),LABEL)
            or profile['addons'] not in ([],['animated-faces']) or 'native' not in board['capabilities']):
        raise ValueError('Unsupported declared native board selection')
    pins_for(board,overrides)
    if development is None:raise ValueError('New owned board inputs require explicit development provenance')
    recipe=native_recipe(profile['addons'],development=development)
    # This installer choice belongs to the explicitly acquired board owner.
    installer={'source':'board_support','path':'tools/install_xiaozhi.py',
               'options':['--part','board','--pins',json.dumps(overrides,sort_keys=True)]}
    recipe['sources']={'xiaozhi':BASE,'board_support':hardware['source'],**{k:v for k,v in recipe['sources'].items() if k!='xiaozhi'}}
    recipe['installers'].insert(0,installer)
    recipe['install_order'].insert(1,'board_support')
    if configuration is None:configuration={'sdkconfig':[],'integrations':[]}
    if (not isinstance(configuration,dict) or configuration.keys()!={'sdkconfig','integrations'}
            or configuration['integrations'] not in ([],['update-policy'])
            or not isinstance(configuration['sdkconfig'],list)):
        raise ValueError('Invalid explicit profile configuration')
    protected={s.split('=',1)[0] for s in board['required_config']}
    for line in configuration['sdkconfig']:
        if (not isinstance(line,str) or not re.fullmatch(r'CONFIG_[A-Z0-9_]+=(?:y|n|[0-9]+)',line)
                or line.split('=',1)[0] in protected
                or any(x in line.split('=',1)[0] for x in ('BOARD_TYPE','IDF_TARGET','FLASHSIZE','SPIRAM','PARTITION','GPIO'))):
            raise ValueError('Invalid/conflicting profile configuration')
    keys=[s.split('=',1)[0] for s in configuration['sdkconfig']]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate profile configuration')
    if ('CONFIG_XIAOZHI_DISABLE_AUTOMATIC_FIRMWARE_UPDATE=y' in configuration['sdkconfig']) != ('update-policy' in configuration['integrations']):
        raise ValueError('Automatic-update policy requires its effective compatibility integration')
    for part in configuration['integrations']:
        recipe['installers'].append({'source':'board_support','path':'tools/install_xiaozhi.py','options':['--part',part]})
    if 'animated-faces' in recipe['modules']:
        for item in recipe['installers']:
            if item['source']=='faces':item['options']=['--canonical-board']
    recipe.update(board=board,hardware=hardware,configuration=configuration,build_options=board['build_options'])
    return recipe


def resolve_board(path,profile,hardware,configuration,development,native):
    from .profile import local_file,sha256,BASE
    if not isinstance(hardware,dict) or not {"descriptor", "descriptor_sha256"} <= hardware.keys():
        raise ValueError("Declare a pinned board descriptor")
    descriptor=local_file(path.parent.resolve(),hardware['descriptor'])
    if sha256(descriptor)!=hardware['descriptor_sha256']:raise ValueError('Board descriptor hash mismatch')
    board=json.loads(descriptor.read_text())
    recipe=recipe_for(profile,hardware,configuration,development,board,native)
    components=local_file(path.parent.resolve(),hardware['component_lock'])
    # The manager checks full lock structure before build. Planning checks target
    # without requiring SDK Python, as with all other public resolver operations.
    if not re.search(r'^target: '+re.escape(board['target'])+r'$',components.read_text(),re.M):
        raise ValueError('Component lock target does not match board')
    return recipe,components,{}


def validate_identity(identity,native):
    from .profile import fingerprint,SDK,SHA256,valid_name
    expected=recipe_for(identity['profile'],identity['hardware'],identity['configuration'],identity['development_inputs'],identity['board'],native)
    expected.update(development_inputs=identity['development_inputs'],sdk=dict(SDK,target=identity['board']['target'],compiler=identity['board']['compiler']),component_lock_sha256=identity['component_lock_sha256'],partition_sha256=identity['board']['partition']['sha256'])
    metadata={'profile','distribution','schema_version','builder_sha256','catalog_sha256'}
    actual={k:v for k,v in identity.items() if k not in metadata}
    if (actual!=expected or identity['distribution']!='public' or type(identity['schema_version']) is not int or identity['schema_version']!=1
            or fingerprint(actual)!=identity['catalog_sha256']
            or not valid_name(identity['builder_sha256'],SHA256)
            or not valid_name(identity['component_lock_sha256'],SHA256)):
        raise ValueError('Invalid declared board provenance')
    return True
