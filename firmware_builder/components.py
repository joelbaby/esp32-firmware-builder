from hashlib import file_digest
from pathlib import Path


# Independently fetched ESP Component Registry checksum manifests, keyed by lock identity.
_REGISTRY_MANIFEST_HASHES = {
    (
        "cube32esp/xpowerslib",
        "https://components.espressif.com/",
        "0.3.3",
        "2514666cb8528bfd155d57b8e9f8b7eea2f8d5ceec8de1a937a063106d8c266e",
    ): "ce22719766591ca40c34689f509105cbc2f15610d47b89073965bf31fa14f09a",
    (
        "78/esp-wifi-connect",
        "https://components.espressif.com/",
        "3.3.3",
        "f9150db21483df0879a11426e043a8feeee7557b470b293891b69aa66971fb33",
    ): "83e5d50eaa81fe5bfb21a5f37c18e26c9c3f30fddddbdcd9a9772bd47a1d2af4",
}


def _validate_managed_seed(seed, component, expected_manifest_hash):
    from idf_component_tools.hash_tools.checksums import ChecksumsManager
    from idf_component_tools.hash_tools.constants import CHECKSUMS_FILENAME, HASH_FILENAME
    from idf_component_tools.hash_tools.validate import (
        validate_checksums_eq_hashdir,
        validate_hash_eq_hashdir,
        validate_hash_eq_hashfile,
    )

    if seed.is_symlink():
        raise ValueError(f"unexpected links in {seed}")
    entries = list(seed.rglob("*"))
    if any(path.is_symlink() or not (path.is_file() or path.is_dir()) for path in entries):
        raise ValueError(f"unexpected links or special files in {seed}")

    validate_hash_eq_hashfile(seed, component.component_hash)
    checksums = ChecksumsManager(seed)
    if expected_manifest_hash is None:
        validate_hash_eq_hashdir(seed, component.component_hash)
    else:
        if not checksums.exists():
            raise ValueError("expected a regular registry manifest in the managed directory")
        with (seed / CHECKSUMS_FILENAME).open("rb") as contents:
            digest = file_digest(contents, "sha256").hexdigest()
        if digest != expected_manifest_hash:
            raise ValueError("registry manifest SHA-256 differs from the pinned manifest")

    if not checksums.exists():
        return

    manifest = checksums.load()
    files = {path.relative_to(seed).as_posix() for path in entries if path.is_file()}
    expected = {item.path for item in manifest.files} | {HASH_FILENAME, CHECKSUMS_FILENAME}
    if files != expected:
        raise ValueError(f"unexpected or missing files in {seed}")
    validate_checksums_eq_hashdir(seed, manifest)


def offline_seeds(component_lock, managed, target="esp32s3"):
    # Use the activated SDK's package manager to interpret its lock and verify
    # cache identity. Planning and source-only assembly do not import it.
    try:
        from idf_component_tools.errors import LockError
        from idf_component_tools.hash_tools.errors import ChecksumsParseError, ValidatingHashError
        from idf_component_tools.hash_tools.validate import validate_hash_eq_hashdir
        from idf_component_tools.lock.manager import LockManager
    except ImportError as exc:
        raise ValueError("Run build with the installed ESP-IDF Python environment active.") from exc

    try:
        solution = LockManager(component_lock).load()
    except LockError as exc:
        raise ValueError(f"Invalid ESP-IDF component lock {component_lock}.") from exc
    if solution.target != target or not solution.dependencies:
        raise ValueError("The component lock must contain a resolved dependency set for the selected target.")

    seeds = {}
    missing = []
    for component in solution.dependencies:
        if component.source.type == "idf":
            continue
        if component.source.type != "service" or not component.component_hash:
            raise ValueError(f"Unsupported component source for {component.name}.")
        directory_name = component.name.replace("/", "__")
        seed = managed / directory_name if managed else None
        has_seed = seed is not None and seed.is_dir()
        pin = (
            component.name, component.source.registry_url,
            str(component.version), component.component_hash,
        )
        expected_manifest_hash = _REGISTRY_MANIFEST_HASHES.get(pin)
        if not (has_seed and expected_manifest_hash):
            cache = Path(component.source.component_cache_path(component))
            if cache.is_dir():
                try:
                    validate_hash_eq_hashdir(cache, component.component_hash)
                except ValidatingHashError:
                    pass
                else:
                    continue
        label = f"{component.name} {component.version} ({component.component_hash})"
        if has_seed:
            try:
                _validate_managed_seed(seed, component, expected_manifest_hash)
            except (ChecksumsParseError, OSError, ValidatingHashError, ValueError) as exc:
                missing.append(f"{label}: {exc}")
            else:
                seeds[directory_name] = seed
        else:
            missing.append(label)
    if missing:
        raise ValueError(
            "Exact installed component cache entries are unavailable for "
            + ", ".join(missing)
            + ". Supply matching existing managed components with --managed-components."
        )
    return seeds
