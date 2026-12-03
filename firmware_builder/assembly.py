import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib

from .native_build import effective_setting_matches

from .profile import (
    COMMIT, FISH_RECIPE, NATIVE_PROFILE, NATIVE_RECIPE, PUBLIC_PROFILES, PUBLIC_SOURCES, SHA256, TOOL_PROFILES,
    TED_ACTIVATION, WILLOW_ADDON, WILLOW_CONTRACT, WILLOW_INSTALLER, WILLOW_PROFILES,
    check_recipe_contract, fingerprint, fish_device_tools, native_recipe, private_source, sha256,
    valid_name, validate_fish_identity, write_json,
)


GENERATED = {".git", "build", "managed_components", "releases", "sdkconfig", "sdkconfig.old"}
LANG_HEADER = "main/assets/lang_config.h"
BUILD_GENERATED = GENERATED | {LANG_HEADER}
ARTIFACTS = (
    "source/build/xiaozhi.bin",
    "source/build/merged-binary.bin",
    "source/build/bootloader/bootloader.bin",
    "source/build/partition_table/partition-table.bin",
    "source/build/ota_data_initial.bin",
    "source/build/generated_assets.bin",
    "source/sdkconfig",
    f"source/{LANG_HEADER}",
)
PARTITION = "partitions/v2/16m.csv"
OVERRIDE_EXCLUDED = {".git"}
PHASE1_BASE_CATALOG_SHA = "6e6ab84d9dcc40deb06ce472a5d7ba40e097c15154b73c860aff34aff0832b6e"
BOARD_CONFIG = {
    'CONFIG_IDF_TARGET="esp32s3"',
    'CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y',
    'CONFIG_PARTITION_TABLE_OFFSET=0x8000',
    'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions/v2/16m.csv"',
    'CONFIG_SPIRAM_MODE_OCT=y',
    'CONFIG_SPIRAM_SPEED_80M=y',
    'CONFIG_BOARD_TYPE_BREAD_COMPACT_WIFI=y',
    'CONFIG_OLED_SSD1306_128X64=y',
    'CONFIG_LANGUAGE_EN_US=y',
}


ADDON_FILES = {
    "animated-faces": ("components/animated_faces/CMakeLists.txt",),
    "shared_playback": (".local-sounds-shared-playback.json", "main/audio/local_audio_source.h"),
    "local-sounds": (".local-sounds-sounds.json", "main/audio/tone_noise_generator.cc"),
    WILLOW_ADDON: (".wish-willow.json", "main/audio/willow_source.cc", "main/assets/local/willow.ogg"),
}
FISH_FILES = (
    "components/livekit/CMakeLists.txt",
    "main/protocols/fish_protocol.cc",
    "main/wake_session.h",
)
FISH_VOLUME_FILES = ("main/protocols/fish_speaker_volume.cc",)
FISH_TOOL_FILES = ("main/protocols/fish_client_tools.cc", "main/protocols/fish_device_actions.cc")
FISH_SOUNDS_FILES = ("main/protocols/fish_sounds.cc",)
PRODUCT_WAKE_FILES = (
    "main/hey_ted.tflite",
    "main/ted_how_you_going.tflite",
    "main/audio/hey_ted_model.cc",
    "main/audio/hey_ted_features.cc",
)
FISH_SDK_INCREASES = {"CONFIG_WS_BUFFER_SIZE=8192", "CONFIG_FREERTOS_TIMER_TASK_STACK_DEPTH=8192"}
FISH_OVERRIDE_INSTALLER = {"experimental": "tools/install.py", FISH_RECIPE: "tools/install_composed.py"}


def git_environment(public):
    env = os.environ.copy()
    # Respect the explicit checkout even when called from a Git hook.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                 "GIT_COMMON_DIR", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(name, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    if public:
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_COUNT="0",
            GIT_ASKPASS="/bin/false",
            GIT_TEMPLATE_DIR="",
            GIT_NO_REPLACE_OBJECTS="1",
        )
        env.pop("GIT_CONFIG_PARAMETERS", None)
    return env


def git(*args, capture=False, public=False, credential_home=None, text=True):
    env = git_environment(public)
    if credential_home is not None:
        # Git's HTTP transport allows libcurl's netrc lookup even with Git config disabled.
        env.update(HOME=credential_home, CURL_HOME=credential_home, XDG_CONFIG_HOME=credential_home)
        env.pop("NETRC", None)
    return subprocess.run(
        ["git", *map(str, args)], check=True, text=text, capture_output=capture,
        env=env,
    ).stdout


def source_locations(items, identity):
    locations = {}
    for item in items:
        name, separator, location = item.partition("=")
        if not separator or not location:
            raise ValueError("--source expects ID=PATH to a local Git checkout.")
        if name not in identity["sources"]:
            raise ValueError(f"Source {name} is not selected by this profile.")
        if name in locations:
            raise ValueError(f"Source {name} was supplied twice.")
        path = Path(location).resolve()
        if not path.is_dir():
            raise ValueError(f"Source {name} checkout is missing at {path}.")
        revision = identity["sources"][name]["revision"]
        try:
            actual = git("-C", path, "rev-parse", "--verify", f"{revision}^{{commit}}",
                         capture=True, public=True).strip()
        except subprocess.CalledProcessError as exc:
            raise ValueError(f"Source {name} at {path} lacks pinned commit {revision}.") from exc
        if actual != revision:
            raise ValueError(f"Source {name} does not contain pinned commit {revision}.")
        locations[name] = path
    return locations


def fish_override_location(items, identity, output):
    if not items:
        return None
    installer = FISH_OVERRIDE_INSTALLER.get(identity["recipe"])
    if installer is None:
        raise ValueError("Fish overrides are only supported by experimental profiles or composed Fish profiles.")
    name, separator, location = items[0].partition("=")
    if len(items) != 1 or not separator or name != "fish" or not location:
        raise ValueError("--override expects one fish=PATH to a local Fish source directory.")
    path = Path(location).resolve()
    if not path.is_dir() or not (path / installer).is_file():
        raise ValueError(f"Fish override at {path} must contain {installer}.")
    if output.is_relative_to(path) or path.is_relative_to(output):
        raise ValueError("Fish override and output must be separate directories.")
    return path


def acquire(destination, remote, revision, public):
    git("init", "--quiet", destination, public=public)
    fetch = ("-C", destination, "fetch", "--quiet", "--no-tags", "--no-recurse-submodules",
             "--depth=1", "--", remote, revision)
    if public:
        with tempfile.TemporaryDirectory(prefix="firmware-builder-git-") as home:
            git(*fetch, public=True, credential_home=home)
    else:
        git(*fetch)
    git("-C", destination, "checkout", "--quiet", "--detach", "FETCH_HEAD", public=public)
    actual = git("-C", destination, "rev-parse", "HEAD", capture=True, public=public).strip()
    if actual != revision:
        raise ValueError(f"Source {destination.name} resolved to {actual}, expected {revision}.")


def walk_error(error):
    raise error


def tree_digest(directory, excluded=(), *, allow_symlinks=True):
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError(f"Expected a source directory at {directory}.")
    files = []
    for root, dirs, names in os.walk(directory, onerror=walk_error):
        base = Path(root)
        if base == directory:
            dirs[:] = [name for name in dirs if name not in excluded]
            names = [name for name in names if name not in excluded]
        for name in list(dirs):
            if (base / name).is_symlink():
                dirs.remove(name)
                names.append(name)
        for name in names:
            path = base / name
            relative = path.relative_to(directory).as_posix()
            if relative in excluded:
                continue
            if path.is_symlink():
                if not allow_symlinks:
                    raise ValueError(f"Fish override contains a symbolic link at {path}.")
                files.append((relative, "link", path.readlink().as_posix()))
            elif path.is_file():
                files.append((relative, path.stat().st_mode & stat.S_IXUSR, sha256(path)))
            else:
                raise ValueError(f"Unsupported source file {path}.")
    return fingerprint(sorted(files))


def fish_override_digest(path):
    return tree_digest(path, OVERRIDE_EXCLUDED, allow_symlinks=False)


def check_fish_snapshot(path, expected):
    if fish_override_digest(path) != expected:
        raise ValueError(f"Fish override tree digest changed at {path}.")


def snapshot_fish(path, destination, expected):
    def ignore_metadata(directory, names):
        return OVERRIDE_EXCLUDED & set(names) if Path(directory) == path else set()

    shutil.copytree(path, destination, symlinks=True, ignore=ignore_metadata)
    check_fish_snapshot(path, expected)
    check_fish_snapshot(destination, expected)


def require_sdk(sdk):
    raw_path = os.environ.get("IDF_PATH")
    if not raw_path:
        raise ValueError(f"Activate installed ESP-IDF at {sdk['revision']} using its export script.")
    path = Path(raw_path)
    if not (path / "tools/idf.py").is_file():
        raise ValueError(f"IDF_PATH does not contain ESP-IDF tools/idf.py. Expected {sdk['revision']}.")
    try:
        revision = git("-C", path, "rev-parse", "HEAD", capture=True, public=True).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"IDF_PATH must be a Git checkout at pinned revision {sdk['revision']}.") from exc
    if revision != sdk["revision"]:
        raise ValueError(f"ESP-IDF is at {revision}. Expected pinned revision {sdk['revision']}.")
    status = git("-C", path, "status", "--porcelain", "--ignore-submodules=none",
                 capture=True, public=True).strip()
    if status:
        raise ValueError(f"The installed ESP-IDF checkout has local changes at {path}.\n{status}")
    submodules = git("-C", path, "submodule", "status", "--recursive",
                     capture=True, public=True).splitlines()
    if not submodules or any(not line.startswith(" ") for line in submodules):
        raise ValueError("Use an installed ESP-IDF with all pinned submodule revisions present.")
    compiler = shutil.which(sdk["compiler"])
    if not compiler:
        raise ValueError(f"Add the installed {sdk['compiler']} {sdk['compiler_version']} to PATH.")
    version = subprocess.check_output([compiler, "-dumpfullversion"], text=True).strip()
    if version != sdk["compiler_version"]:
        raise ValueError(f"{sdk['compiler']} is {version}. Expected {sdk['compiler_version']}.")
    distribution = subprocess.check_output([compiler, "--version"], text=True).splitlines()[0]
    if f"(crosstool-NG {sdk['compiler_release']})" not in distribution:
        raise ValueError(f"Expected compiler release {sdk['compiler_release']}. Found {distribution}.")
    missing = [tool for tool in ("cmake", "ninja") if shutil.which(tool) is None]
    if missing:
        raise ValueError(f"Activate the existing tools before building. Missing {', '.join(missing)}.")


def validate_build(source, identity):
    config = set((source / "sdkconfig").read_text(encoding="utf-8").splitlines())
    required = set(identity.get("board", {}).get("required_config", BOARD_CONFIG))
    required.update(identity.get("configuration", {}).get("sdkconfig", []))
    if identity["profile"]["backend"] == "xiaozhi":
        required.update({"CONFIG_USE_ESP_WAKE_WORD=y", "CONFIG_SR_WN_WN9S_HIESP=y"}
                        if identity["sdk"]["target"] == "esp32c3" else
                        {"CONFIG_USE_AFE_WAKE_WORD=y", "CONFIG_SR_WN_WN9_HIESP=y"})
        if config & FISH_SDK_INCREASES:
            raise ValueError("Native build contains Fish SDK buffer or stack settings.")
    elif identity["recipe"] == FISH_RECIPE:
        required.update(FISH_SDK_INCREASES | {
            "CONFIG_MBEDTLS_SSL_PROTO_DTLS=y", "CONFIG_MBEDTLS_SSL_DTLS_SRTP=y",
            "CONFIG_MBEDTLS_X509_CREATE_C=y", "CONFIG_ESP_HTTP_CLIENT_ENABLE_HTTPS=y",
        })
        ted = identity["profile"]["activation"] == TED_ACTIVATION
        if ted:
            required.add("CONFIG_WAKE_WORD_DISABLED=y")
        else:
            required.update({"CONFIG_USE_AFE_WAKE_WORD=y", "CONFIG_SR_WN_WN9_HIESP=y"})
        validate_feature_setting(config, "CONFIG_WAKE_WORD_DISABLED", "y" if ted else "n")
        validate_feature_setting(config, "CONFIG_USE_AFE_WAKE_WORD", "n" if ted else "y")
        validate_feature_setting(config, "CONFIG_WISH_WILLOW",
                                 "y" if WILLOW_ADDON in identity["modules"] else "n")
        for key in ("CONFIG_USE_DEVICE_AEC", "CONFIG_USE_SERVER_AEC", "CONFIG_SEND_WAKE_WORD_DATA",
                    "CONFIG_WAKE_WORD_DETECTION_IN_LISTENING"):
            validate_feature_setting(config, key, "n")
    missing = sorted(setting for setting in required
                     if not effective_setting_matches(config, setting))
    if missing:
        raise ValueError(f"The build is missing required settings {', '.join(missing)}.")

    if identity["recipe"] == NATIVE_RECIPE:
        declared = identity.get("private_native", {}).get("sdkconfig", {"CONFIG_WISH_WILLOW": "n"})
        for key, expected in declared.items():
            validate_feature_setting(config, key, expected)

    # The stock 16 MiB layout has 0x3f0000-byte OTA slots and 0x800000 bytes for assets.
    partition = identity.get("board", {}).get("partition", {"app_bytes": 0x3F0000, "assets_bytes": 0x800000})
    for relative, limit in (("build/xiaozhi.bin", partition["app_bytes"]),
                            ("build/generated_assets.bin", partition["assets_bytes"])):
        size = (source / relative).stat().st_size
        if not 0 < size <= limit:
            raise ValueError(f"{relative} has {size} bytes and cannot fit its partition.")


def validate_feature_setting(config, key, expected):
    assignments = {line for line in config if line.startswith(f"{key}=")}
    valid = assignments == {f"{key}=y"} if expected == "y" else (
        not assignments or assignments == {f"{key}=n"}
    )
    if not valid:
        raise ValueError(f"The build does not match the selected feature setting {key}={expected}.")


def native_identity(identity):
    """Validate the native catalog embedded in a receipt, including the Phase 1 Base shape."""
    profile = identity["profile"]
    if "board" in identity:
        from .boards import validate_identity
        return validate_identity(identity, tomllib.loads(NATIVE_PROFILE.read_text()))
    if identity["recipe"] != NATIVE_RECIPE and profile["backend"] != "xiaozhi":
        if (identity["recipe"] not in ("reference", "experimental")
                or profile["backend"] != "fish" or profile["activation"] != "product"
                or profile["name"] in TOOL_PROFILES
                or identity["distribution"] != "private" or "modules" in identity):
            raise ValueError("Unrecognized firmware recipe or distribution in provenance.")
        return False

    metadata = {"profile", "distribution", "schema_version", "builder_sha256", "catalog_sha256"}
    catalog = {key: value for key, value in identity.items() if key not in metadata}
    native = tomllib.loads(NATIVE_PROFILE.read_text(encoding="utf-8"))
    valid = (type(identity["schema_version"]) is int and identity["schema_version"] == 1
             and valid_name(identity["builder_sha256"], SHA256)
             and fingerprint(catalog) == identity["catalog_sha256"])
    if "modules" not in identity:
        if (valid and identity["catalog_sha256"] == PHASE1_BASE_CATALOG_SHA
                and profile == native and identity["distribution"] == "public"):
            return True
        raise ValueError("Invalid native catalog or missing module selection in provenance.")

    name, addons = profile["name"], profile["addons"]
    willow = WILLOW_ADDON in addons
    profiles = WILLOW_PROFILES if willow else PUBLIC_PROFILES
    if (not valid or addons != profiles.get(name)
            or profile != dict(native, name=name, addons=addons)):
        raise ValueError("Invalid native catalog or profile in provenance.")

    sources = identity["sources"]
    willow_source = private_source("willow", sources["willow"]) if willow else None
    development = identity.get("development_inputs")
    expected = native_recipe(addons, willow_source, development)
    if development is not None:
        expected["development_inputs"] = development
    expected_fields = expected.keys() | {"sdk", "component_lock_sha256", "partition_sha256"}
    if willow:
        expected_fields.add("private_native")
    if sources.keys() != expected["sources"].keys():
        raise ValueError("Native catalog sources do not match its module selection.")
    # Old receipts retain their own module revisions even when a catalog pin advances.
    expected["sources"] = {
        source: dict(pin, revision=sources[source]["revision"])
        if source != "xiaozhi" and development is None else pin
        for source, pin in expected["sources"].items()
    }
    if (any(expected[key] != catalog[key] for key in expected)
            or not all(valid_name(pin["revision"], COMMIT) for pin in sources.values())
            or catalog.keys() != expected_fields):
        raise ValueError("Native catalog does not match its module selection.")
    return True


def validate_source(source, identity, native):
    component_lock = source / "dependencies.lock"
    if sha256(component_lock) != identity["component_lock_sha256"]:
        raise ValueError("The assembled component lock differs from the pinned component lock.")
    partition = identity.get("board", {}).get("partition", {}).get("path", PARTITION)
    if sha256(source / partition) != identity["partition_sha256"]:
        raise ValueError("The assembly modified the declared partition table.")
    if "board" in identity:
        from .boards import pins_for
        board = identity["board"]
        receipt = json.loads((source / ".board-support-board.json").read_text())
        if receipt["pins"] != pins_for(board, identity["profile"].get("pin_overrides", {})):
            raise ValueError("Installed board pins differ from selected hardware")
        accepted = receipt["after"] | receipt["copied"]
        if "animated-faces" in identity["modules"]:
            records = json.loads((source.parent / "inputs/faces/examples/xiaozhi/v2.6.0/canonical/patch-files.json").read_text())
            face_receipt = json.loads((source / ".animated-faces-canonical.json").read_text())
            if face_receipt["after"] != {n:r["after"] for n,r in records.items()}:
                raise ValueError("Faces receipt differs from acquired adapter")
            for name, record in records.items():
                if accepted.get(name) != record["before"]:
                    raise ValueError("Unreviewed board/Faces overlap")
                accepted[name] = record["after"]
        transitions = []
        if "shared_playback" in identity['modules']:
            manifest = json.loads((source.parent/'inputs/sounds/integrations/xiaozhi/v2.6.0/patch-files.json').read_text())
            transitions.append(('.local-sounds-shared-playback.json',manifest['shared-playback']))
            if 'local-sounds' in identity['modules']:
                transitions.append(('.local-sounds-sounds.json',manifest['sounds']))
        if WILLOW_ADDON in identity['modules']:
            manifest = json.loads((source.parent/'inputs/willow/integrations/xiaozhi/patch-files.v2.6.0.json').read_text())
            transitions.append(('.wish-willow.json',manifest))
        for marker, manifest in transitions:
            record=json.loads((source/marker).read_text())
            if record['after'].keys()!=manifest.keys() or record['originals'].keys()!=manifest.keys():
                raise ValueError('Invalid selected module receipt inventory')
            for name, after in record['after'].items():
                before=hashlib.sha256(record['originals'][name].encode()).hexdigest()
                if manifest[name].get(before)!=after or (name in accepted and accepted[name]!=before):
                    raise ValueError('Unreviewed selected module overlap: '+name)
                # Later selected owners may replace these files through reviewed transitions.
                accepted[name]=after
        if "update-policy" in identity["configuration"]["integrations"]:
            policy = json.loads((source / ".board-support-update-policy.json").read_text())
            if policy["part"] != "update-policy":
                raise ValueError("Invalid update policy receipt")
            for name, after in policy["after"].items():
                allowed = json.loads((source.parent / "inputs/board_support/integrations/xiaozhi/v2.6.0/patch-files.json").read_text())["update-policy"][name]
                before = hashlib.sha256(policy["originals"][name].encode()).hexdigest()
                if allowed.get(before) != after or (name in accepted and accepted[name] != before):
                    raise ValueError("Unreviewed update policy overlap")
                accepted[name] = after
        for name, expected in accepted.items():
            if sha256(source / name) != expected:
                raise ValueError("Installed board differs from its receipt: " + name)
    composed = identity["recipe"] == FISH_RECIPE
    if native or composed:
        modules = identity.get("modules", {})
        for module, paths in ADDON_FILES.items():
            validate_file_selection(source, paths, module in modules)
        validate_file_selection(source, FISH_FILES, composed)
        device_tools = composed and fish_device_tools(identity["profile"])
        validate_file_selection(source, FISH_TOOL_FILES, device_tools)
        validate_file_selection(source, FISH_VOLUME_FILES, composed and not device_tools)
        validate_file_selection(source, FISH_SOUNDS_FILES, composed and not device_tools and "local-sounds" in modules)
        ted = composed and identity["profile"]["activation"] == TED_ACTIVATION
        validate_file_selection(source, PRODUCT_WAKE_FILES, ted)
        code = (source / "main/application.cc").read_text(encoding="utf-8")
        fish_backend = "std::make_unique<FishProtocol>()" in code
        native_backend = any(f"std::make_unique<{protocol}>()" in code
                             for protocol in ("MqttProtocol", "WebsocketProtocol"))
        if fish_backend != composed or native_backend != native:
            raise ValueError("The source does not select the requested conversation backend.")


def validate_file_selection(source, paths, selected):
    for path in paths:
        entry = source / path
        present = entry.exists() or entry.is_symlink()
        if selected != present or (selected and (not entry.is_file() or entry.resolve() != entry)):
            expected = "present" if selected else "absent"
            raise ValueError(f"Expected {path} to be {expected} for this module selection.")


def validate_checkout(checkout, revision, label="native"):
    def mismatch():
        return ValueError(f"The acquired {label} source {checkout.name} differs from the selected commit.")

    metadata = checkout / ".git"
    if checkout.resolve() != checkout or not metadata.is_dir() or metadata.is_symlink():
        raise ValueError(f"Expected an acquired Git checkout for {label} source {checkout.name}.")
    actual = git("-C", checkout, "rev-parse", "HEAD", capture=True, public=True).strip()
    if actual != revision:
        raise mismatch()
    listing = git("-C", checkout, "ls-tree", "-r", "-z", revision,
                  capture=True, public=True, text=False)
    expected = {}
    for entry in listing.split(b"\0")[:-1]:
        description, name = entry.split(b"\t", 1)
        mode, kind, oid = description.split()
        if kind != b"blob":
            raise mismatch()
        expected[os.fsdecode(name)] = (mode, oid.decode("ascii"))

    for root, dirs, names in os.walk(checkout, onerror=walk_error):
        base = Path(root)
        if base == checkout:
            dirs.remove(".git")
        for name in dirs[:]:
            if (base / name).is_symlink():
                dirs.remove(name)
                names.append(name)
        for name in names:
            path = base / name
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                target = os.readlink(os.fsencode(path))
                blob = hashlib.sha1(f"blob {len(target)}\0".encode("ascii") + target)
                git_mode = b"120000"
            elif stat.S_ISREG(mode):
                with path.open("rb") as stream:
                    size = os.fstat(stream.fileno()).st_size
                    blob = hashlib.sha1(f"blob {size}\0".encode("ascii"))
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        blob.update(chunk)
                git_mode = b"100755" if mode & stat.S_IXUSR else b"100644"
            else:
                raise mismatch()
            if expected.pop(path.relative_to(checkout).as_posix(), None) != (git_mode, blob.hexdigest()):
                raise mismatch()
    if expected:
        raise mismatch()


def validate_native_inputs(output, identity):
    willow = WILLOW_ADDON in identity.get("modules", {})
    expected_distribution = "private" if willow else "public"
    if (identity["distribution"] != expected_distribution
            or willow != (WILLOW_ADDON in identity["profile"]["addons"])
            or willow != ("willow" in identity["sources"])
            or willow != ("private_native" in identity)):
        raise ValueError("Native source selection does not match its privacy classification.")

    inputs = output / "inputs"
    if inputs.is_symlink():
        raise ValueError("Expected a directory for acquired native inputs.")
    actual = {entry.name for entry in inputs.iterdir()} if inputs.exists() else set()
    if actual != identity["sources"].keys() - {"xiaozhi"}:
        raise ValueError("Acquired native inputs do not match the selected sources.")
    for name in sorted(actual):
        validate_checkout(inputs / name, identity["sources"][name]["revision"])
    if "board" in identity:
        hardware = identity["hardware"]
        descriptor = inputs / "board_support" / hardware["descriptor_path"]
        if (descriptor.resolve() != descriptor or sha256(descriptor) != hardware["descriptor_sha256"]
                or json.loads(descriptor.read_text()) != identity["board"]):
            raise ValueError("Acquired board descriptor does not match selected hardware")
    if not willow:
        return
    checkout = inputs / "willow"
    metadata = identity["private_native"]
    for name, path in (("contract", metadata.get("contract_path", WILLOW_CONTRACT)), ("installer", WILLOW_INSTALLER)):
        file = checkout / path
        if (file.resolve() != file or not file.is_file()
                or sha256(file) != metadata[f"{name}_sha256"]):
            raise ValueError(f"Private native {name} does not match its pinned SHA-256.")
    contract = json.loads((checkout / metadata.get("contract_path", WILLOW_CONTRACT)).read_text(encoding="utf-8"))
    profiles = contract["profiles"]
    valid_profiles = (len(profiles) == 4 and sorted(profiles.values()) == sorted(WILLOW_PROFILES.values())
                      and profiles.get(identity['profile']['name']) == identity['profile']['addons'])
    if not valid_profiles or ("board" not in identity and profiles != WILLOW_PROFILES):
        raise ValueError("Acquired Willow contract does not declare the four private native profile selections.")
    if contract["sdkconfig"] != metadata["sdkconfig"]:
        raise ValueError("Declared SDK configuration differs from the acquired private native contract.")


def validate_fish_inputs(output, identity, overridden):
    inputs = output / "inputs"
    if not inputs.is_dir() or inputs.is_symlink():
        raise ValueError("Expected a directory for acquired composed Fish inputs.")
    sources = identity["sources"]
    if {entry.name for entry in inputs.iterdir()} != sources.keys():
        raise ValueError("Acquired composed Fish inputs do not match the selected sources.")
    for name, metadata in sources.items():
        if name != "fish" or not overridden:
            validate_checkout(inputs / name, metadata["revision"], "composed Fish")

    installer = identity["installer_source"]
    path = inputs / installer["source"] / installer["path"]
    if path.resolve() != path or not path.is_file() or sha256(path) != installer["sha256"]:
        raise ValueError("Pinned composed Fish installer does not match its selected source and SHA-256.")
    check_recipe_contract(path.read_bytes(), {"kind": FISH_RECIPE})


def validate_recipe_staging(output, identity):
    recipe = output / "recipe"
    selection = recipe / "selection.json"
    if identity["recipe"] == FISH_RECIPE:
        if selection.resolve() != selection or json.loads(selection.read_text(encoding="utf-8")) != identity:
            raise ValueError("Recipe selection does not match provenance.")
    for relative, expected in identity.get("recipe_inputs", {}).items():
        path = recipe / relative
        if (identity["recipe"] == FISH_RECIPE and path.resolve() != path) or sha256(path) != expected:
            raise ValueError(f"Recipe input {relative} does not match provenance.")


def assemble(identity, components, files, output, locations, component_seeds, override=None):
    compile_firmware = component_seeds is not None
    public = identity["distribution"] == "public"
    native = identity["recipe"] == NATIVE_RECIPE
    composed = identity["recipe"] == FISH_RECIPE
    for name, path in files.items():
        if not path.is_file():
            raise ValueError(f"Missing recipe input {name} at {path}.")
        if sha256(path) != identity["recipe_inputs"][name]:
            raise ValueError(f"Recipe input {name} does not match its pinned SHA-256.")
    override_sha = fish_override_digest(override) if override is not None else None
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    source = output / "source"
    recipe = output / "recipe"
    for name, metadata in identity["sources"].items():
        destination = source if native and name == "xiaozhi" else output / "inputs" / name
        if name == "fish" and override is not None:
            snapshot_fish(override, destination, override_sha)
        else:
            public_source = public or ((native or composed) and (name in PUBLIC_SOURCES or name == "xiaozhi"))
            acquire(destination, locations.get(name, metadata["url"]), metadata["revision"], public_source)
    if native:
        validate_checkout(source, identity["sources"]["xiaozhi"]["revision"])
        validate_native_inputs(output, identity)
        for installer in identity["installers"]:
            path = output / "inputs" / installer["source"] / installer["path"]
            subprocess.run(
                [sys.executable, path, source, "--target", identity["sdk"]["target"],
                 *installer["options"]],
                cwd=source, env=dict(git_environment(True), PYTHONDONTWRITEBYTECODE="1"), check=True,
            )
    else:
        recipe.mkdir()
        if composed:
            validate_fish_inputs(output, identity, overridden=override is not None)
            write_json(recipe / "selection.json", identity)
        if installer := identity.get("installer_source"):
            checkout = output / "inputs" / installer["source"]
            path = (checkout / installer["path"]).resolve()
            if not path.is_relative_to(checkout) or not path.is_file():
                raise ValueError("Pinned installer is missing from its selected checkout.")
            files = dict(files, installer=path)
        for key, path in files.items():
            copied = recipe / key
            shutil.copyfile(path, copied)
            if sha256(copied) != identity["recipe_inputs"][key]:
                raise ValueError(f"Recipe input {key} changed during assembly.")
        env = dict(git_environment(True), PYTHONDONTWRITEBYTECODE="1") if composed else None
        subprocess.run(["bash", recipe / "installer", "assemble", source, output], env=env, check=True)

    revision = git("-C", source, "rev-parse", "HEAD", capture=True, public=True).strip()
    if revision != identity["sources"]["xiaozhi"]["revision"]:
        raise ValueError("Assembly did not retain the pinned Xiaozhi base.")
    if "board" in identity:
        settings = identity["configuration"]["sdkconfig"]
        defaults = source / ("sdkconfig.defaults." + identity["sdk"]["target"])
        previous = defaults.read_text() if defaults.exists() else ""
        defaults.write_text(previous + "\n" + "\n".join(settings) + "\n")
        shutil.copyfile(components, source / "dependencies.lock")
    if not composed and (not native or ("animated-faces" not in identity["modules"]
                                       and not (source / "dependencies.lock").exists())):
        shutil.copyfile(components, source / "dependencies.lock")
    validate_source(source, identity, native)
    digest = tree_digest(source, GENERATED)
    artifacts = {}
    if compile_firmware:
        for name, seed in component_seeds.items():
            shutil.copytree(seed, source / "managed_components" / name)
        env = dict(git_environment(True) if native or composed else os.environ, IDF_COMPONENT_CHECK_NEW_VERSION="0",
                   IDF_COMPONENT_STRICT_CHECKSUM="1", IDF_COMPONENT_OVERWRITE_MANAGED_COMPONENTS="0")
        if composed:
            env["PYTHONDONTWRITEBYTECODE"] = "1"
        if native:
            command = [sys.executable, Path(__file__).with_name("native_build.py"),
                       identity["component_lock_sha256"],
                       json.dumps(sorted(set(identity.get("board", {}).get("required_config", BOARD_CONFIG))
                                         | set(identity.get("configuration", {}).get("sdkconfig", [])))),
                       *identity["build_options"]]
        else:
            command = ["bash", recipe / "installer", "build", source, output]
        subprocess.run(command, cwd=source, env=env, check=True)
        validate_build(source, identity)
        for name in ARTIFACTS:
            path = output / name
            if path.stat().st_size == 0:
                raise ValueError(f"Empty output {name}.")
            artifacts[name] = sha256(path)

    validate_source(source, identity, native)
    excluded = BUILD_GENERATED if compile_firmware else GENERATED
    if tree_digest(source, excluded) != digest:
        raise ValueError("Build changed assembled source outside generated output paths.")
    if composed:
        validate_fish_inputs(output, identity, overridden=override is not None)
        validate_recipe_staging(output, identity)
    overrides = {}
    if override is not None:
        check_fish_snapshot(output / "inputs" / "fish", override_sha)
        overrides["fish"] = {"tree_sha256": override_sha}
    write_json(output / "provenance.json", {
        "schema_version": 1,
        "phase": "build" if compile_firmware else "assembly",
        "identity": identity,
        "development_only": bool(overrides) or "development_inputs" in identity,
        "overrides": overrides,
        "source_sha256": digest,
        "artifact_sha256": artifacts,
    })


def verify(output):
    try:
        receipt = json.loads((output / "provenance.json").read_text(encoding="utf-8"))
        source = output / "source"
        phase = receipt["phase"]
        excluded = BUILD_GENERATED if phase == "build" else GENERATED
        if not source.is_dir() or tree_digest(source, excluded) != receipt["source_sha256"]:
            raise ValueError("Assembled source digest does not match provenance.")
        identity = receipt["identity"]
        if "development_inputs" in identity and identity.get("recipe") not in {NATIVE_RECIPE, FISH_RECIPE}:
            raise ValueError("Development public pins cannot alter a reference/experimental recipe.")
        overrides = receipt.get("overrides", {})
        if receipt.get("development_only", False) is not (bool(overrides) or "development_inputs" in identity):
            raise ValueError("Invalid development marker in provenance.")
        if overrides:
            if identity["recipe"] not in FISH_OVERRIDE_INSTALLER or set(overrides) != {"fish"}:
                raise ValueError("Unexpected override in provenance.")
            check_fish_snapshot(output / "inputs" / "fish", overrides["fish"]["tree_sha256"])
        if identity["recipe"] == FISH_RECIPE:
            catalog = tomllib.loads(NATIVE_PROFILE.read_text(encoding="utf-8"))
            validate_fish_identity(identity, catalog)
            validate_fish_inputs(output, identity, overridden=bool(overrides))
            native = False
        else:
            native = native_identity(identity)
        validate_source(source, identity, native)
        if native:
            validate_native_inputs(output, identity)
        revision = git("-C", source, "rev-parse", "HEAD", capture=True, public=True).strip()
        if revision != identity["sources"]["xiaozhi"]["revision"]:
            raise ValueError("Assembled Xiaozhi revision does not match provenance.")
        validate_recipe_staging(output, identity)
        artifacts = receipt["artifact_sha256"]
        if phase == "build":
            if set(artifacts) != set(ARTIFACTS):
                raise ValueError("Firmware provenance is missing expected artifacts.")
            for relative, expected in artifacts.items():
                if sha256(output / relative) != expected:
                    raise ValueError(f"Artifact {relative} does not match provenance.")
            validate_build(source, identity)
        elif phase != "assembly" or artifacts:
            raise ValueError("Unrecognized provenance phase or artifact set.")
        return phase
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid provenance in {output}.") from exc
