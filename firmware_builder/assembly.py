import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

from .profile import fingerprint, sha256, write_json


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


def git(*args, capture=False, public=False):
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
        )
        env.pop("GIT_CONFIG_PARAMETERS", None)
    return subprocess.run(
        ["git", *map(str, args)], check=True, text=True, capture_output=capture, env=env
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
    if identity["recipe"] != "experimental":
        raise ValueError("Fish overrides are only supported by experimental profiles.")
    name, separator, location = items[0].partition("=")
    if len(items) != 1 or not separator or name != "fish" or not location:
        raise ValueError("--override expects one fish=PATH to a local Fish source directory.")
    path = Path(location).resolve()
    if not path.is_dir() or not (path / "tools/install.py").is_file():
        raise ValueError(f"Fish override at {path} must contain tools/install.py.")
    if output.is_relative_to(path) or path.is_relative_to(output):
        raise ValueError("Fish override and output must be separate directories.")
    return path


def acquire(destination, remote, revision, public):
    git("init", "--quiet", destination, public=public)
    git("-C", destination, "fetch", "--quiet", "--no-tags", "--no-recurse-submodules",
        "--depth=1", "--", remote, revision, public=public)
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
    required = set(BOARD_CONFIG)
    if identity["profile"]["backend"] == "xiaozhi":
        required.update({"CONFIG_USE_AFE_WAKE_WORD=y", "CONFIG_SR_WN_WN9_HIESP=y"})
    missing = sorted(required - config)
    if missing:
        raise ValueError(f"The build is missing required settings {', '.join(missing)}.")

    # The stock 16 MiB layout has 0x3f0000-byte OTA slots and 0x800000 bytes for assets.
    for relative, limit in (("build/xiaozhi.bin", 0x3F0000),
                            ("build/generated_assets.bin", 0x800000)):
        size = (source / relative).stat().st_size
        if not 0 < size <= limit:
            raise ValueError(f"{relative} has {size} bytes and cannot fit its partition.")


def validate_source(source, identity):
    component_lock = source / "dependencies.lock"
    if sha256(component_lock) != identity["component_lock_sha256"]:
        raise ValueError("The assembled component lock differs from the pinned component lock.")
    if sha256(source / PARTITION) != identity["partition_sha256"]:
        raise ValueError("The assembly modified the stock partition table.")


def assemble(identity, components, files, output, locations, component_seeds, override=None):
    compile_firmware = component_seeds is not None
    public = identity["distribution"] == "public"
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
        destination = source if public else output / "inputs" / name
        if name == "fish" and override is not None:
            snapshot_fish(override, destination, override_sha)
        else:
            acquire(destination, locations.get(name, metadata["url"]), metadata["revision"], public)
    if not public:
        recipe.mkdir()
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
        subprocess.run(["bash", recipe / "installer", "assemble", source, output], check=True)

    revision = git("-C", source, "rev-parse", "HEAD", capture=True, public=True).strip()
    if revision != identity["sources"]["xiaozhi"]["revision"]:
        raise ValueError("Assembly did not retain the pinned Xiaozhi base.")
    shutil.copyfile(components, source / "dependencies.lock")
    validate_source(source, identity)
    digest = tree_digest(source, GENERATED)
    artifacts = {}
    if compile_firmware:
        for name, seed in component_seeds.items():
            shutil.copytree(seed, source / "managed_components" / name)
        env = dict(os.environ, IDF_COMPONENT_CHECK_NEW_VERSION="0",
                   IDF_COMPONENT_STRICT_CHECKSUM="1", IDF_COMPONENT_OVERWRITE_MANAGED_COMPONENTS="0")
        if public:
            command = [sys.executable, "scripts/build.py", *identity["build_options"]]
        else:
            command = ["bash", recipe / "installer", "build", source, output]
        subprocess.run(command, cwd=source, env=env, check=True)
        validate_build(source, identity)
        for name in ARTIFACTS:
            path = output / name
            if path.stat().st_size == 0:
                raise ValueError(f"Empty output {name}.")
            artifacts[name] = sha256(path)

    validate_source(source, identity)
    excluded = BUILD_GENERATED if compile_firmware else GENERATED
    if tree_digest(source, excluded) != digest:
        raise ValueError("Build changed assembled source outside generated output paths.")
    overrides = {}
    if override is not None:
        check_fish_snapshot(output / "inputs" / "fish", override_sha)
        overrides["fish"] = {"tree_sha256": override_sha}
    write_json(output / "provenance.json", {
        "schema_version": 1,
        "phase": "build" if compile_firmware else "assembly",
        "identity": identity,
        "development_only": bool(overrides),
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
        overrides = receipt.get("overrides", {})
        if receipt.get("development_only", False) is not bool(overrides):
            raise ValueError("Invalid development marker in provenance.")
        if overrides:
            if identity["recipe"] != "experimental" or set(overrides) != {"fish"}:
                raise ValueError("Unexpected override in provenance.")
            check_fish_snapshot(output / "inputs" / "fish", overrides["fish"]["tree_sha256"])
        validate_source(source, identity)
        revision = git("-C", source, "rev-parse", "HEAD", capture=True, public=True).strip()
        if revision != identity["sources"]["xiaozhi"]["revision"]:
            raise ValueError("Assembled Xiaozhi revision does not match provenance.")
        for relative, expected in identity.get("recipe_inputs", {}).items():
            if sha256(output / "recipe" / relative) != expected:
                raise ValueError(f"Recipe input {relative} does not match provenance.")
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
