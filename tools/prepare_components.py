#!/usr/bin/env python3
"""Prepare strict-checksum managed components from exact public ESP-IDF locks."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from importlib.metadata import version
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firmware_builder.components import _REGISTRY_MANIFEST_HASHES


REGISTRY_URL = "https://components.espressif.com/"
STORAGE_URL = "https://components-file.espressif.com/"
NAME = re.compile(r"[a-z0-9_][a-z0-9_-]*/[a-z0-9_][a-z0-9_-]*")
VERSION = re.compile(r"[0-9][0-9A-Za-z.~+-]*")
SHA256 = re.compile(r"[0-9a-f]{64}")


def require_manager():
    installed = version("idf-component-manager")
    if installed != "3.1.2":
        raise ValueError(f"Expected installed idf-component-manager 3.1.2, found {installed}")
    return installed


def digest(path):
    with path.open("rb") as contents:
        return file_digest(contents, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def component_locks(paths, target="esp32s3"):
    from idf_component_tools.lock.manager import LockManager

    locks = {}
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Component lock must be a regular file: {path}")
        if path.name in locks:
            raise ValueError(f"Component lock basenames must be unique: {path.name}")
        solution = LockManager(path).load()
        if solution.target != target or not solution.dependencies:
            raise ValueError(f"Expected a resolved {target} component lock: {path.name}")
        resolved = {}
        for component in solution.dependencies:
            if component.source.type == "idf":
                continue
            name = component.name
            release = str(component.version)
            if component.source.type != "service" or component.source.registry_url not in (
                REGISTRY_URL, REGISTRY_URL.rstrip("/"),
            ):
                raise ValueError(f"{name} must use the official Espressif Component Registry")
            if not NAME.fullmatch(name) or not VERSION.fullmatch(release):
                raise ValueError(f"Invalid locked component name or version: {name} {release}")
            if not SHA256.fullmatch(component.component_hash or ""):
                raise ValueError(f"Missing or invalid locked SHA-256 for {name} {release}")
            if name in resolved:
                raise ValueError(f"Duplicate component {name} in {path.name}")
            resolved[name] = component
        if not resolved:
            raise ValueError(f"Component lock has no registry packages: {path.name}")
        locks[path.name] = (digest(path), resolved)
    return locks


def transfer(relative, destination, kind, transfers):
    from idf_component_tools.sources.web_service import download_file

    destination.parent.mkdir(parents=True, exist_ok=True)
    url = STORAGE_URL + relative
    downloaded = Path(download_file(url, str(destination.parent), filename=destination.name))
    receipt = {
        "kind": kind, "url": url, "bytes": downloaded.stat().st_size, "sha256": digest(downloaded),
    }
    transfers.append(receipt)
    return receipt


def prepare_metadata(name, releases, replay, downloads, transfers):
    relative = f"components/{name}.json"
    raw = downloads / relative
    receipt = transfer(relative, raw, "registry-metadata", transfers)
    metadata = json.loads(raw.read_bytes())
    rows = []
    for release, component in sorted(releases.items()):
        matching = [row for row in metadata["versions"] if row["version"] == release]
        if len(matching) != 1 or matching[0]["component_hash"] != component.component_hash:
            raise ValueError(f"Registry metadata differs from the locked identity for {name} {release}")
        row, = matching
        prefix = f"components/{name}/{release}/"
        if row["checksums"] != prefix + "CHECKSUMS.json":
            raise ValueError(f"Unexpected registry manifest path for {name} {release}")
        archive = row["url"].removeprefix(prefix)
        if archive == row["url"] or not re.fullmatch(r"[A-Za-z0-9_.~+-]+\.zip", archive):
            raise ValueError(f"Unexpected registry ZIP path for {name} {release}")
        rows.append(row)
    staged = replay / relative
    staged.parent.mkdir(parents=True, exist_ok=True)
    write_json(staged, metadata | {"versions": rows})
    receipt["replay_sha256"] = digest(staged)
    raw.unlink()
    return rows


def checksum_inventory(manifest):
    from idf_component_tools.hash_tools.checksums import ChecksumsManager
    from idf_component_tools.hash_tools.constants import CHECKSUMS_FILENAME, HASH_FILENAME

    checksums = ChecksumsManager(manifest.parent).load()
    files = {}
    for entry in checksums.files:
        path = PurePosixPath(entry.path)
        if (path.is_absolute() or path.as_posix() != entry.path or "\\" in entry.path
                or ".." in path.parts or entry.path in (".", CHECKSUMS_FILENAME, HASH_FILENAME)
                or entry.path in files or entry.size < 0):
            raise ValueError(f"Invalid registry checksum inventory entry: {entry.path!r}")
        files[entry.path] = entry.size
    if not files:
        raise ValueError("Registry checksum inventory is empty")
    return checksums, files


def validate_zip(archive, expected):
    # The installed manager's extractor trusts ZIP paths. Check the exact
    # payload inventory and uncompressed sizes before calling it.
    seen = set()
    files = {}
    with ZipFile(archive) as contents:
        for member in contents.infolist():
            raw = member.orig_filename.rstrip("/")
            path = PurePosixPath(raw)
            mode = stat.S_IFMT(member.external_attr >> 16)
            allowed_mode = stat.S_IFDIR if member.is_dir() else stat.S_IFREG
            if (path.is_absolute() or "\\" in raw or ":" in raw or ".." in path.parts
                    or path.as_posix() != raw or raw in seen or mode not in (0, allowed_mode)):
                raise ValueError(f"Unsafe registry ZIP entry: {member.orig_filename!r}")
            seen.add(raw)
            if not member.is_dir():
                files[raw] = member.file_size
    if files != expected:
        raise ValueError("Registry ZIP files or sizes differ from the official checksum inventory")


def validate_payload(directory, component, checksum_pin, manifest, expected, checksums):
    from idf_component_tools.hash_tools.constants import CHECKSUMS_FILENAME, HASH_FILENAME
    from idf_component_tools.hash_tools.validate import (
        validate_checksums_eq_hashdir,
        validate_hash_eq_hashdir,
        validate_hash_eq_hashfile,
    )

    paths = list(directory.rglob("*"))
    if directory.is_symlink() or any(
        path.is_symlink() or not (path.is_file() or path.is_dir()) for path in paths
    ):
        raise ValueError("Component contains symbolic links or special files")
    cached_checksums = directory / CHECKSUMS_FILENAME
    if cached_checksums.exists() and cached_checksums.read_bytes() != manifest.read_bytes():
        raise ValueError("Cached manifest differs from the official registry manifest")
    if (directory / HASH_FILENAME).exists():
        validate_hash_eq_hashfile(directory, component.component_hash)
    actual = {
        path.relative_to(directory).as_posix(): path.stat().st_size
        for path in paths if path.is_file() and path not in (cached_checksums, directory / HASH_FILENAME)
    }
    if actual != expected:
        raise ValueError("Component files or sizes differ from the official checksum inventory")
    if checksum_pin is None:
        validate_hash_eq_hashdir(directory, component.component_hash)
    validate_checksums_eq_hashdir(directory, checksums)


def prepare_component(component, row, cache, seed, replay, downloads, transfers):
    from idf_component_tools.archive_tools import unpack_archive
    from idf_component_tools.errors import FatalError
    from idf_component_tools.hash_tools.constants import CHECKSUMS_FILENAME
    from idf_component_tools.hash_tools.errors import ChecksumsParseError, ValidatingHashError
    from idf_component_tools.sources.fetcher import ComponentFetcher

    release = str(component.version)
    label = f"{component.name} {release}"
    manifest = replay / row["checksums"]
    try:
        checksum_receipt = transfer(row["checksums"], manifest, "registry-checksums", transfers)
        checksum_pin = _REGISTRY_MANIFEST_HASHES.get(
            (component.name, REGISTRY_URL, release, component.component_hash)
        )
        if checksum_pin is not None and checksum_receipt["sha256"] != checksum_pin:
            raise ValueError("Registry checksum manifest differs from its independently verified SHA-256")
        checksums, expected = checksum_inventory(manifest)
        origin = "installed-component-manager-cache"
        if cache.exists() or cache.is_symlink():
            validate_payload(cache, component, checksum_pin, manifest, expected, checksums)
            shutil.copytree(cache, seed, symlinks=True)
        else:
            origin = "official-registry-archive"
            archive = downloads / row["url"]
            transfer(row["url"], archive, "component-archive", transfers)
            validate_zip(archive, expected)
            unpack_archive(str(archive), str(seed))
            archive.unlink()
        # Check the staged files too, before the official manager writes its
        # managed-component receipt. This also catches incomplete cache copies.
        validate_payload(seed, component, checksum_pin, manifest, expected, checksums)
        shutil.copyfile(manifest, seed / CHECKSUMS_FILENAME)
        ComponentFetcher(component, seed).create_hash()
    except (BadZipFile, ChecksumsParseError, FatalError, OSError, ValidatingHashError, ValueError) as exc:
        raise ValueError(f"{label}: {exc}") from exc
    return {
        "name": component.name, "version": release, "component_hash": component.component_hash,
        "origin": origin, "file_count": len(expected), "unpacked_bytes": sum(expected.values()),
        "checksum_manifest_sha256": checksum_receipt["sha256"],
    }


def prepare(paths, output, transfers, target="esp32s3"):
    require_manager()
    if output.exists() or output.is_symlink():
        raise ValueError("Preparation output must be a new directory")
    locks = component_locks(paths, target=target)
    components = defaultdict(dict)
    for _, resolved in locks.values():
        for name, component in resolved.items():
            release = str(component.version)
            previous = components[name].setdefault(release, component)
            if previous.component_hash != component.component_hash:
                raise ValueError(f"Conflicting lock hashes for {name} {release}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".prepare-components-", dir=output.parent) as temporary:
        stage = Path(temporary) / "complete"
        stage.mkdir(mode=0o700)
        object_store = Path(temporary) / "verified"
        downloads = Path(temporary) / "downloads"
        replay = stage / "registry-replay"

        def collect_metadata(name):
            versions = components[name]
            return prepare_metadata(name, versions, replay, downloads, transfers)

        result = []
        # Fetch package metadata concurrently. Component archives are handled
        # one at a time to bound temporary disk use.
        names = sorted(components)
        with ThreadPoolExecutor(max_workers=6) as workers:
            for name, rows in zip(names, workers.map(collect_metadata, names)):
                for row in rows:
                    component = components[name][row["version"]]
                    seed = object_store / name / row["version"]
                    cache = Path(component.source.component_cache_path(component))
                    result.append(prepare_component(component, row, cache, seed, replay, downloads, transfers))
        for basename, (_, resolved) in locks.items():
            managed = stage / "managed_components" / basename
            for name, component in sorted(resolved.items()):
                seed = object_store / name / str(component.version)
                shutil.copytree(seed, managed / name.replace("/", "__"), copy_function=os.link)
        write_json(stage / "receipts.json", {
            "idf_component_manager": version("idf-component-manager"),
            "component_locks": {name: checksum for name, (checksum, _) in locks.items()},
            "components": result,
            "transfers": sorted(transfers, key=lambda entry: entry["url"]),
            "network_bytes": sum(entry["bytes"] for entry in transfers),
        })
        output.mkdir(mode=0o700)
        try:
            stage.rename(output)
        except OSError:
            output.rmdir()
            raise
    return len(result), len(transfers)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new directory for verified build inputs")
    parser.add_argument("locks", type=Path, nargs="+", help="exact .components.lock files")
    parser.add_argument("--target", choices=("esp32c3", "esp32s3"), default="esp32s3")
    args = parser.parse_args(argv)
    try:
        from idf_component_tools.errors import FatalError, LockError
    except ImportError:
        print("Activate the installed ESP-IDF Python environment before preparing components.", file=sys.stderr)
        return 1
    transfers = []
    try:
        packages, total = prepare(args.locks, args.output, transfers, target=args.target)
    except (FatalError, LockError, OSError, ValueError) as exc:
        print(f"Component preparation failed: {exc}", file=sys.stderr)
        if transfers:
            print(json.dumps({"incomplete_transfers": sorted(transfers, key=lambda entry: entry["url"])}),
                  file=sys.stderr)
        return 1
    print(f"Prepared {packages} locked components and recorded {total} transfers in {args.output}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
