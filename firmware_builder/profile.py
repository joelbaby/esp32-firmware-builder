import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import tomllib
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = Path(__file__).resolve().parent
NATIVE_PROFILE = ROOT / "profiles" / "native-s3.toml"
PUBLIC_PROFILES = {
    "native-s3": [],
    "native-s3-faces": ["animated-faces"],
    "native-s3-sounds": ["local-sounds"],
    "native-s3-faces-sounds": ["animated-faces", "local-sounds"],
}
BASE = {
    "url": "https://github.com/78/xiaozhi-esp32.git",
    "revision": "4de00aed740595a8713b01f8332b9b2cf30685bc",
}
PUBLIC_SOURCES = {
    "faces": {
        "url": "https://github.com/joelbaby/esp32-oled-animated-faces.git",
        "revision": "b32f91021d41bece84ef8179a9a2c558c6837623",
    },
    "sounds": {
        "url": "https://github.com/joelbaby/esp32-local-sounds.git",
        "revision": "fff28916b04327599652d5f50e37ba2187359b7d",
    },
}
# Catalog order is installation order, with each prerequisite before its consumers.
PUBLIC_MODULES = {
    "animated-faces": ("faces", ()),
    "shared_playback": ("sounds", ()),
    "local-sounds": ("sounds", ("shared_playback",)),
}
NATIVE_RECIPE = "native-s3-v1"
WILLOW_ADDON = "wish-willow"
FISH_RECIPE = "fish-s3-v1"
FISH_ADDONS = ("animated-faces", "local-sounds", WILLOW_ADDON)
TED_ACTIVATION = "ted-dual-wake"
TED_PROFILE = "ted-s3-legacy-equivalent"
TOOL_PROFILES = {"fish-s3-device-tools", "ted-s3-device-tools"}
TOOL_INSTALLER = "recipes/composed-tools.sh"
WILLOW_PROFILES = {f"{name}-willow": [*addons, WILLOW_ADDON]
                   for name, addons in PUBLIC_PROFILES.items()}
WILLOW_CONTRACT = "integrations/xiaozhi/native-s3-builder.json"
WILLOW_INSTALLER = "tools/install_xiaozhi.py"
SDK = {
    "target": "esp32s3",
    "revision": "9a97f6c54ec638111ce55cd36581b3c192f15207",
    "compiler": "xtensa-esp32s3-elf-gcc",
    "compiler_version": "15.2.0",
    "compiler_release": "esp-15.2.0_20251204",
}
PARTITION_SHA = "58a8787d486fe89bac4055acc310b7a0d6edd33e90c61d2ca6a705d251460333"
BUILD_OPTIONS = [
    "bread-compact-wifi", "--name", "bread-compact-wifi-128x64",
    "--language", "en-US", "--wake-word", "hiesp",
]
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*")
LABEL = re.compile(r"[a-z][a-z0-9_-]*")
COMMIT = re.compile(r"[a-f0-9]{40}")
SHA256 = re.compile(r"[a-f0-9]{64}")
CONTRACT_PREFIX = b"# firmware-builder-contract "


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint(value):
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def valid_name(value, pattern=IDENTIFIER):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def distinct_names(values, pattern=IDENTIFIER):
    return (isinstance(values, list) and all(valid_name(item, pattern) for item in values)
            and len(values) == len(set(values)))


def local_file(parent, value, *, required=True):
    if not isinstance(value, str) or Path(value).is_absolute():
        raise ValueError("Private recipe files must be paths relative to the profile.")
    path = (parent / value).resolve()
    if path == parent or not path.is_relative_to(parent):
        raise ValueError(f"Private recipe file {value!r} must be inside the profile directory.")
    if required and not path.is_file():
        raise ValueError(f"Private recipe file {value!r} is missing.")
    return path


def pinned_installer(value, sources):
    if set(value) != {"source", "path", "sha256"}:
        raise ValueError("A pinned installer requires source, path and sha256.")
    name = value["source"]
    path = value["path"]
    if (not valid_name(name) or name not in sources or not isinstance(path, str)
            or not Path(path).parts or Path(path).is_absolute() or ".." in Path(path).parts
            or not valid_name(value["sha256"], SHA256)):
        raise ValueError("Declare a selected source, relative path and SHA-256 for the pinned installer.")
    return value


def check_recipe_contract(adapter, expected):
    declarations = [line[len(CONTRACT_PREFIX):] for line in adapter.splitlines() if line.startswith(CONTRACT_PREFIX)]
    if len(declarations) != 1:
        raise ValueError("The installer must declare one firmware-builder-contract.")
    if json.loads(declarations[0]) != expected:
        raise ValueError("The private profile does not match its recipe contract.")


def private_source(name, source):
    if not valid_name(name) or not isinstance(source, dict) or set(source) != {"url", "revision"}:
        raise ValueError(f"Invalid private source declaration {name!r}.")
    url = urlsplit(source["url"]) if isinstance(source["url"], str) else None
    if (not url or url.scheme != "https" or not url.hostname or not url.path
            or url.username or url.password or url.query or url.fragment):
        raise ValueError(f"Source {name} requires an HTTPS repository URL without credentials.")
    if not valid_name(source["revision"], COMMIT):
        raise ValueError(f"Source {name} requires a full 40-character commit ID.")
    return source


def read_recipe_inputs(parent, inputs, files, recipe_inputs):
    if not isinstance(inputs, dict) or "installer" in inputs:
        raise ValueError("Private recipe inputs must be a table of named local files.")
    for name, value in inputs.items():
        if not valid_name(name):
            raise ValueError(f"Invalid private recipe input name {name!r}.")
        if isinstance(value, dict):
            if set(value) != {"path", "sha256"} or not valid_name(value["sha256"], SHA256):
                raise ValueError(f"Recipe input {name} requires a relative path and SHA-256.")
            files[name] = local_file(parent, value["path"], required=False)
            recipe_inputs[name] = value["sha256"]
        else:
            files[name] = local_file(parent, value)
            recipe_inputs[name] = sha256(files[name])


def private_recipe(path, metadata, selected, native):
    if selected.get("name") in TOOL_PROFILES:
        raise ValueError("Device-tool profiles require the composed Fish recipe.")
    expected = dict(native, backend="fish", conversation_mode="simplex", activation="product")
    for key in ("name", "addons"):
        expected.pop(key)
    details = {key: value for key, value in selected.items() if key not in {"name", "addons"}}
    if (details != expected or type(details["schema_version"]) is not int
            or not valid_name(selected.get("name"), LABEL)
            or not distinct_names(selected.get("addons"), LABEL)):
        raise ValueError("Unsupported private profile. Use the S3 Fish Simplex product recipe.")

    required = {"kind", "installer", "component_lock", "install_order", "sources"}
    if (not isinstance(metadata, dict) or not required <= metadata.keys()
            or metadata.keys() - required - {"inputs", "contract"}):
        raise ValueError("Invalid private recipe metadata.")
    if metadata["kind"] not in ("reference", "experimental"):
        raise ValueError("Private recipe kind must be reference or experimental.")

    extras = metadata["sources"]
    if not isinstance(extras, dict) or "xiaozhi" in extras or not extras:
        raise ValueError("Declare private recipe sources alongside the fixed Xiaozhi base.")
    sources = {"xiaozhi": BASE}
    for name, source in extras.items():
        sources[name] = private_source(name, source)

    order = metadata["install_order"]
    if not distinct_names(order) or order[:1] != ["xiaozhi"] or not sources.keys() <= set(order):
        raise ValueError("Install order must start with xiaozhi and include each selected source once.")
    parent = path.parent.resolve()
    components = local_file(parent, metadata["component_lock"])
    files = {}
    recipe_inputs = {}
    recipe_selection = {}
    installer = metadata["installer"]
    if isinstance(installer, dict):
        recipe_selection["installer_source"] = pinned_installer(installer, sources)
        if "contract" not in metadata:
            raise ValueError("A pinned installer requires a local copy for recipe contract verification.")
        adapter = local_file(parent, metadata["contract"]).read_bytes()
        if hashlib.sha256(adapter).hexdigest() != installer["sha256"]:
            raise ValueError("Recipe contract does not match the pinned installer SHA-256.")
        recipe_inputs["installer"] = installer["sha256"]
    else:
        if "contract" in metadata:
            raise ValueError("A local installer declares its recipe contract directly.")
        files["installer"] = local_file(parent, installer)
        adapter = files["installer"].read_bytes()
        recipe_inputs["installer"] = hashlib.sha256(adapter).hexdigest()
    check_recipe_contract(adapter, {
        "kind": metadata["kind"],
        "addons": selected["addons"],
        "install_order": order,
        "sources": sorted(sources),
    })
    if metadata["kind"] == "experimental":
        if "fish" not in sources:
            raise ValueError("An experimental profile requires an independently pinned fish source.")
        if recipe_selection and installer["source"] == "fish":
            raise ValueError("Pin the experimental recipe adapter separately from the Fish source.")
    inputs = metadata.get("inputs", {})
    read_recipe_inputs(parent, inputs, files, recipe_inputs)
    return {
        "recipe": metadata["kind"],
        "sources": sources,
        "install_order": order,
        "recipe_inputs": recipe_inputs,
        **recipe_selection,
    }, components, files


def development_sources(development, selected):
    """Allow exact pins only for selected public owners in an explicit development input."""
    if development is None:
        return {}
    if (not isinstance(development, dict) or development.keys() != {"public_sources"}
            or not isinstance(development["public_sources"], dict)):
        raise ValueError("Development inputs require explicit public_sources only.")
    pins = development["public_sources"]
    for name, pin in pins.items():
        if name not in PUBLIC_SOURCES or name not in selected:
            raise ValueError("Development source must be a selected public dependency.")
        private_source(name, pin)
        if pin["url"] != PUBLIC_SOURCES[name]["url"]:
            raise ValueError("Development source must retain its catalog owner URL.")
    return pins


def current_native_declaration(contract, profiles=None):
    """Validate recognized draft annotations; they cannot redefine source selection."""
    pins = contract.get("public_revisions")
    if not isinstance(pins, dict):
        raise ValueError("Native public revisions must be an explicit mapping.")
    note = contract.get("development_delivery")
    if (not isinstance(note, dict)
            or note.keys() != {"status", "public_dependency", "firmware_qualification", "other_profiles"}
            or not all(isinstance(note[k], str) and note[k] for k in ("status", "other_profiles"))
            or not isinstance(note["firmware_qualification"], list)
            or not note["firmware_qualification"]
            or any(not isinstance(n, str) or n not in (profiles or WILLOW_PROFILES) for n in note["firmware_qualification"])):
        raise ValueError("Unrecognized native development declaration.")
    dep = note["public_dependency"]
    keys = {"repository", "maintenance_revision", "shared_playback_revision", "status",
            "installed_shared_playback_equivalence", "full_sounds_distribution"}
    if (not isinstance(dep, dict) or dep.keys() != keys
            or not all(isinstance(v, str) and v for v in dep.values())
            or dep["repository"] + ".git" != PUBLIC_SOURCES["sounds"]["url"]
            or dep["maintenance_revision"] != contract["public_revisions"].get("sounds")
            or dep["shared_playback_revision"] != contract["public_revisions"].get("shared_playback")):
        raise ValueError("Native development provenance conflicts with public revisions.")


def resolve_addons(addons, willow, development=None):
    catalog = dict(PUBLIC_MODULES)
    sources_by_name = dict(PUBLIC_SOURCES)
    if willow is not None:
        catalog[WILLOW_ADDON] = ("willow", ("shared_playback",))
        sources_by_name["willow"] = willow

    required_by = {}
    for name, (_, requirements) in catalog.items():
        if name in addons or name in required_by:
            for requirement in requirements:
                required_by.setdefault(requirement, []).append(name)

    modules = {
        name: {"source": source, "selected": name in addons, "required_by": required_by.get(name, [])}
        for name, (source, _) in catalog.items()
        if name in addons or name in required_by
    }
    sources = {"xiaozhi": BASE}
    for module in modules.values():
        source = module["source"]
        sources[source] = sources_by_name[source]
    sources.update(development_sources(development, sources))
    return sources, modules


def fish_device_tools(profile):
    """Explicit capability selection; old issued profiles retain their recorded default."""
    value = profile.get("device_tools", profile["name"] in TOOL_PROFILES)
    if type(value) is not bool:
        raise ValueError("device_tools must be a boolean capability selection.")
    return value


def fish_sources(profile, native):
    expected = dict(native, backend="fish", conversation_mode="simplex")
    for key in ("name", "activation", "addons"):
        expected.pop(key)
    details = {key: value for key, value in profile.items() if key not in {"name", "activation", "addons", "device_tools"}}
    name = profile.get("name")
    activation = profile.get("activation")
    addons = profile.get("addons")
    ted = activation == TED_ACTIVATION
    fish_device_tools(profile)
    if (details != expected or type(details["schema_version"]) is not int
            or not valid_name(name, LABEL)
            or not distinct_names(addons, LABEL)
            or addons != [addon for addon in FISH_ADDONS if addon in addons]
            or activation not in ("stock-hiesp", TED_ACTIVATION)
            or ("device_tools" not in profile and (
                ted != (name in (TED_PROFILE, "ted-s3-device-tools"))
                or (ted and tuple(addons) != FISH_ADDONS)
                or (name == "fish-s3-device-tools" and addons)))):
        raise ValueError("Unsupported private Fish S3 board, mode, activation or add-on selection.")

    required = {"fish", "recipe"}
    if WILLOW_ADDON in addons:
        required.add("willow")
    if ted:
        required.add("product")
    return required


def fish_recipe(profile, private_sources, installer, development=None):
    tool_installer = Path(installer["path"]).as_posix() == TOOL_INSTALLER
    if (tool_installer and installer["path"] != TOOL_INSTALLER) or fish_device_tools(profile) != tool_installer:
        raise ValueError("Device-tool profiles require their explicitly selected recipe.")
    sources, modules = resolve_addons(profile["addons"], private_sources.get("willow"), development)
    sources.update(private_sources)
    ted = profile["activation"] == TED_ACTIVATION
    return {
        "recipe": FISH_RECIPE,
        "sources": sources,
        "modules": modules,
        "install_order": ["xiaozhi", *modules, "livekit", *(["product"] if ted else []), "fish"],
        "build_options": [*BUILD_OPTIONS[:-1], "disabled" if ted else BUILD_OPTIONS[-1]],
        "installer_source": installer,
    }


def private_fish_recipe(path, metadata, profile, native, development=None):
    required = fish_sources(profile, native)
    if metadata.keys() != {"kind", "sources", "installer", "contract", "component_lock", "inputs"}:
        raise ValueError("Declare composed Fish source pins, installer, component lock and LiveKit input.")
    pins = metadata["sources"]
    if not isinstance(pins, dict) or pins.keys() != required:
        raise ValueError("Private Fish sources must match the selection: " + ", ".join(sorted(required)) + ".")
    pins = {name: private_source(name, value) for name, value in pins.items()}

    installer = metadata["installer"]
    if not isinstance(installer, dict) or installer.get("source") != "recipe":
        raise ValueError("Pin the composed Fish installer separately under the recipe source.")
    installer = pinned_installer(installer, pins)
    parent = path.parent.resolve()
    adapter = local_file(parent, metadata["contract"]).read_bytes()
    if hashlib.sha256(adapter).hexdigest() != installer["sha256"]:
        raise ValueError("Recipe contract does not match the pinned installer SHA-256.")
    check_recipe_contract(adapter, {"kind": FISH_RECIPE})

    inputs = metadata["inputs"]
    if not isinstance(inputs, dict) or inputs.keys() != {"livekit"} or not isinstance(inputs["livekit"], dict):
        raise ValueError("Declare the LiveKit archive path and SHA-256 as the only composed Fish recipe input.")
    files = {}
    recipe_inputs = {"installer": installer["sha256"]}
    read_recipe_inputs(parent, inputs, files, recipe_inputs)
    components = local_file(parent, metadata["component_lock"])
    return dict(fish_recipe(profile, pins, installer, development), recipe_inputs=recipe_inputs), components, files


def validate_fish_identity(identity, native):
    required = fish_sources(identity["profile"], native)
    sources = identity["sources"]
    pins = {name: private_source(name, sources[name]) for name in required}
    installer = pinned_installer(identity["installer_source"], pins)
    if installer["source"] != "recipe":
        raise ValueError("Invalid composed Fish installer source in provenance.")

    development = identity.get("development_inputs")
    expected = fish_recipe(identity["profile"], pins, installer, development)
    if development is not None:
        expected["development_inputs"] = development
    for source in (sources.keys() & PUBLIC_SOURCES.keys()) if development is None else ():
        pin = private_source(source, sources[source])
        # A receipt retains the public module revisions it built with.
        if source in expected["sources"]:
            expected["sources"][source] = dict(expected["sources"][source], revision=pin["revision"])

    metadata = {"profile", "distribution", "schema_version", "builder_sha256", "catalog_sha256"}
    catalog = {key: value for key, value in identity.items() if key not in metadata}
    inputs = catalog["recipe_inputs"]
    if (type(identity["schema_version"]) is not int or identity["schema_version"] != 1
            or identity["distribution"] != "private"
            or not valid_name(identity["builder_sha256"], SHA256)
            or fingerprint(catalog) != identity["catalog_sha256"]
            or catalog.keys() != expected.keys() | {"sdk", "component_lock_sha256", "partition_sha256",
                                                   "recipe_inputs"}
            or any(expected[key] != catalog[key] for key in expected)
            or catalog["sdk"] != SDK or catalog["partition_sha256"] != PARTITION_SHA
            or not valid_name(catalog["component_lock_sha256"], SHA256)
            or not isinstance(inputs, dict) or inputs.keys() != {"installer", "livekit"}
            or inputs["installer"] != installer["sha256"] or not valid_name(inputs["livekit"], SHA256)):
        raise ValueError("Invalid composed Fish catalog, distribution or selection in provenance.")


def native_recipe(addons, willow=None, development=None):
    sources, modules = resolve_addons(addons, willow, development)
    installers = []
    if "animated-faces" in modules:
        installers.append({"source": "faces", "path": "tools/apply_xiaozhi.py", "options": []})
    if "shared_playback" in modules:
        part = "all" if "local-sounds" in modules else "shared-playback"
        installers.append({
            "source": "sounds", "path": "tools/install_xiaozhi.py", "options": ["--part", part],
        })
    if willow is not None:
        installers.append({"source": "willow", "path": WILLOW_INSTALLER, "options": []})
    return {
        "recipe": NATIVE_RECIPE,
        "sources": sources,
        "modules": modules,
        "install_order": ["xiaozhi", *modules],
        "installers": installers,
        "build_options": BUILD_OPTIONS,
    }


def native_components(addons):
    name = "native-s3-faces" if "animated-faces" in addons else "native-s3"
    return NATIVE_PROFILE.with_name(f"{name}.components.lock")


def private_native_recipe(path, metadata, profile, native, development=None, board=None):
    expected = {key: value for key, value in native.items() if key not in {"name", "addons"}}
    selection_fields = {"name", "addons"} | ({"pin_overrides"} if board is not None else set())
    details = {key: value for key, value in profile.items() if key not in selection_fields}
    if board is not None:
        expected["board"] = board["id"]
    name = profile.get("name")
    addons = profile.get("addons")
    if (details != expected or type(details["schema_version"]) is not int
            or not valid_name(name, LABEL)
            or addons not in WILLOW_PROFILES.values()):
        raise ValueError("Unsupported private native board, base, mode or add-on selection.")

    if (metadata.keys() != {"kind", "sources", "contract", "contract_sha256", "installer_sha256"}
            or not isinstance(metadata["sources"], dict) or metadata["sources"].keys() != {"willow"}
            or not all(valid_name(metadata[key], SHA256)
                       for key in ("contract_sha256", "installer_sha256"))):
        raise ValueError("Declare the private native source and pinned contract and installer hashes.")
    willow = private_source("willow", metadata["sources"]["willow"])

    snapshot = local_file(path.parent.resolve(), metadata["contract"]).read_bytes()
    if hashlib.sha256(snapshot).hexdigest() != metadata["contract_sha256"]:
        raise ValueError("Private native contract does not match its pinned SHA-256.")
    contract = json.loads(snapshot.decode("utf-8"))
    supported = {
        "schema_version": 1,
        "base_revision": BASE["revision"],
        "board": profile["board"],
        "target": board["target"] if board else SDK["target"],
        "backend": profile["backend"],
        "conversation_mode": profile["conversation_mode"],
        "requires": ["shared_playback"],
    }
    profiles = contract.get("profiles") if board and isinstance(contract, dict) else WILLOW_PROFILES
    if (not isinstance(profiles, dict) or len(profiles) != 4
            or any(not valid_name(n, LABEL) for n in profiles)
            or sorted(profiles.values()) != sorted(WILLOW_PROFILES.values())):
        raise ValueError("Native owner must declare all four Willow selections")
    current = development is not None and isinstance(contract, dict) and "development_delivery" in contract
    if current:
        current_native_declaration(contract, profiles)
    if (not isinstance(contract, dict)
            or contract.keys() != supported.keys() | {"profiles", "public_revisions", "sdkconfig"} | ({"development_delivery"} if current else set())
            or type(contract["schema_version"]) is not int
            or any(contract[key] != value for key, value in supported.items())
            or contract["profiles"] != profiles or profiles.get(name) != addons):
        raise ValueError("Selected profile does not match the private native integration contract.")
    recipe = native_recipe(addons, willow, development)
    pins = contract["public_revisions"]
    pin_keys = PUBLIC_SOURCES.keys() | ({"shared_playback"} if current else set())
    if not isinstance(pins, dict) or pins.keys() != pin_keys:
        raise ValueError("Private native contract has unrecognized public source revisions.")
    selected_pins = dict(pins)
    if current and "local-sounds" not in addons:
        selected_pins["sounds"] = pins.get("shared_playback")
    if (not isinstance(pins, dict) or pins.keys() != pin_keys
            or not all(valid_name(value, COMMIT) for value in pins.values())
            or any(selected_pins[source] != pin["revision"] for source, pin in recipe["sources"].items()
                   if source in PUBLIC_SOURCES)):
        raise ValueError("Private native contract is incompatible with selected public source revisions.")
    config = contract["sdkconfig"]
    if (not isinstance(config, dict) or config.get("CONFIG_WISH_WILLOW") != "y"
            or any(re.fullmatch(r"CONFIG_[A-Z0-9_]+", key) is None or value not in ("y", "n")
                   for key, value in config.items())):
        raise ValueError("Private native contract requires valid boolean SDK configuration settings.")

    recipe["private_native"] = {
        "contract_sha256": metadata["contract_sha256"],
        "installer_sha256": metadata["installer_sha256"],
        "sdkconfig": config,
    }
    if board is not None:
        recipe["private_native"]["contract_path"] = f'integrations/xiaozhi/native-{board["target"]}-builder.json'
    return recipe, native_components(addons), {}


def resolve(path):
    with path.open("rb") as stream:
        profile = tomllib.load(stream)
    with NATIVE_PROFILE.open("rb") as stream:
        native = tomllib.load(stream)
    development = profile.pop("development", None)
    private = profile.pop("private", None)
    hardware = profile.pop("hardware", None)
    configuration = profile.pop("configuration", None)
    if hardware is None and development is not None and private is not None and (not isinstance(private, dict) or private.get("kind") not in {NATIVE_RECIPE, FISH_RECIPE}):
        raise ValueError("Development public pins require a composed private native/Fish profile.")
    if hardware is not None:
        from .boards import resolve_board
        recipe, components, files = resolve_board(path, profile, hardware, configuration, development, native, private)
        distribution = "private" if private is not None else "public"
    elif configuration is not None:
        raise ValueError("Explicit configuration requires a declared hardware input")
    elif private is None:
        name = profile.get("name")
        addons = PUBLIC_PROFILES.get(name) if isinstance(name, str) else None
        if (addons is None or profile != dict(native, name=name, addons=addons)
                or type(profile["schema_version"]) is not int):
            raise ValueError("Unsupported profile. Choose a public catalog profile from list.")
        distribution = "public"
        components = native_components(addons)
        files = {}
        recipe = native_recipe(addons, development=development)
    else:
        distribution = "private"
        kind = private.get("kind") if isinstance(private, dict) else None
        if kind == NATIVE_RECIPE:
            resolver = private_native_recipe
        elif kind == FISH_RECIPE:
            resolver = private_fish_recipe
        else:
            resolver = private_recipe
        recipe, components, files = (resolver(path, private, profile, native, development)
                                     if development is not None else resolver(path, private, profile, native))

    if development is not None:
        recipe["development_inputs"] = development
    catalog = {
        **recipe,
        "sdk": dict(SDK, target=recipe["board"]["target"], compiler=recipe["board"]["compiler"]) if hardware is not None else SDK,
        "component_lock_sha256": sha256(components),
        "partition_sha256": recipe["board"]["partition"]["sha256"] if hardware is not None else PARTITION_SHA,
    }
    return {
        "schema_version": 1,
        "profile": profile,
        "distribution": distribution,
        "builder_sha256": fingerprint({path.name: sha256(path) for path in PACKAGE.glob("*.py")}),
        "catalog_sha256": fingerprint(catalog),
        **catalog,
    }, components, files


def lock_path(profile_path):
    return profile_path.with_suffix(".lock.json")


def write_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def check_lock(path, identity):
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Missing lock {path}. Run lock for this profile.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid lock {path}. Run lock --refresh for this profile.") from exc
    if fingerprint(saved) != fingerprint(identity):
        raise ValueError(f"Stale lock {path}. Review plan and run lock --refresh to update it.")
