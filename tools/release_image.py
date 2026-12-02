"""Check the linked S3 image against the selected mechanisms and the owner's asset inventory."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess


def matches(payload, entry):
    prefix = bytes.fromhex(entry["prefix_hex"])
    size = entry["bytes"]
    if len(prefix) < 16 or size < len(prefix):
        raise ValueError("Invalid owner image asset fingerprint")
    count = 0
    location = payload.find(prefix)
    while location >= 0:
        if sha256(payload[location:location + size]).hexdigest() == entry["sha256"]:
            count += 1
        location = payload.find(prefix, location + 1)
    return count


def verify_image(assembly: Path, profile_path: Path, proof_path: Path):
    record = json.loads((assembly / "provenance.json").read_text())
    identity = record["identity"]
    profile = identity["profile"]
    fish = profile["backend"] == "fish"
    stock = profile["activation"] in ("hiesp", "stock-hiesp")
    addons = set(profile["addons"])
    build = assembly / "source/build"
    symbols = subprocess.check_output(["xtensa-esp-elf-nm", "--defined-only", "-C", build / "xiaozhi.elf"], text=True)
    expected_symbols = {
        "FishProtocol::OpenAudioChannel(": fish,
        "livekit_room_connect": fish,
        "OledDisplay::UpdateAnimatedFaces()": "animated-faces" in addons,
        "tone_noise::Generator::Render(": "local-sounds" in addons,
        "AudioService::PollLocalAudio()": bool(addons & {"local-sounds", "wish-willow"}),
    }
    tool_profile = profile["name"] in {"fish-s3-device-tools", "ted-s3-device-tools"}
    if tool_profile:
        expected_symbols["FishExecuteDeviceAction("] = True
    elif "FishExecuteDeviceAction(" in symbols:
        raise ValueError(f"{profile['name']} unexpectedly linked the Fish device-tool adapter")
    for symbol, expected in expected_symbols.items():
        if (symbol in symbols) != expected:
            raise ValueError(f"{profile['name']} linked feature differs for {symbol}")
    if not fish and "WebsocketProtocol::OpenAudioChannel()" not in symbols:
        raise ValueError(f"{profile['name']} did not link the native WebSocket protocol")

    images = {name: (build / name).read_bytes() for name in
              ("xiaozhi.bin", "merged-binary.bin", "generated_assets.bin")}
    model = assembly / "source/managed_components/espressif__esp-sr/model/wakenet_model/wn9_hiesp"
    checks = {}
    for filename in ("wn9_index", "wn9_data", "_MODEL_INFO_"):
        body = (model / filename).read_bytes()
        counts = {name: images[name].count(body) for name in ("merged-binary.bin","generated_assets.bin")}
        if not body or any(count != int(stock) for count in counts.values()):
            raise ValueError(f"{profile['name']} stock activation image differs for {filename}")
        checks[filename] = counts

    if identity["distribution"] == "private":
        owner = json.loads((profile_path.parent.parent / "release/image-assets.json").read_text())
        if ("_binary_willow_ogg_start" in symbols) != ("wish-willow" in addons):
            raise ValueError(f"{profile['name']} private recording linkage differs")
        if {key for key in ("willow", "product") if key in identity["sources"]} - {a["source"] for a in owner["assets"]}:
            raise ValueError("The private asset inventory omits a selected source")
        for asset in owner["assets"]:
            selected = asset["source"] in identity["sources"]
            if selected:
                root = (assembly / "inputs" / asset["source"]).resolve()
                path = root / asset["path"]
                if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
                    raise ValueError("Expected a regular embedded asset inside its selected owner")
                if sha256(path.read_bytes()).hexdigest() != asset["sha256"]:
                    raise ValueError(f"Owner image input differs for {asset['name']}")
            counts = {name: matches(image, asset) for name, image in images.items()}
            if any(n != int(selected and name != "generated_assets.bin") for name, n in counts.items()):
                raise ValueError(f"{profile['name']} embedded asset differs for {asset['name']}")
            checks[asset["name"]] = counts
    fetched = {}
    for role, pin in identity["sources"].items():
        checkout = assembly / "inputs" / role
        if role == "xiaozhi" and not checkout.exists():
            checkout = assembly / "source"
        entry = (checkout / ".git/FETCH_HEAD").read_text().strip()
        revision = entry.split("\t", 1)[0]
        origin = entry.rsplit(" of ", 1)[-1].removesuffix(".git")
        if revision != pin["revision"] or origin != pin["url"].removesuffix(".git"):
            raise ValueError(f"{profile['name']} acquisition differs from the published {role} input")
        fetched[role] = {"revision": revision, "url": pin["url"]}
    proof_path.write_text(json.dumps(dict(profile=profile["name"], fetched=fetched,
                                          elf_sha256=sha256((build/"xiaozhi.elf").read_bytes()).hexdigest(),
                                          linked_symbols=expected_symbols, byte_occurrences=checks), indent=2) + "\n")
