#!/usr/bin/env python3
"""Check the issued profile lock and its immutable source-version records."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from firmware_builder.assembly import git
from firmware_builder.profile import check_lock, lock_path, resolve, sha256


def check_tag(record, public):
    tag = record["tag"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", tag):
        raise ValueError(f"Invalid release tag {tag!r}")
    ref = f"refs/tags/{tag}"
    with tempfile.TemporaryDirectory(prefix="release-tag-") as isolated:
        output = git("ls-remote", "--exit-code", "--tags", record["url"], ref, ref + "^{}",
                     capture=True, public=public, credential_home=isolated if public else None)
    refs = {name: revision for revision, name in (line.split() for line in output.splitlines())}
    if refs.get(ref + "^{}", refs.get(ref)) != record["revision"]:
        raise ValueError(f"Tag {tag} differs from the issued commit for {record.get('source') or record.get('name')}")


def read_catalog(root, visibility):
    data = json.loads((root / "release/catalog.json").read_text())
    if data.get("schema_version") != 1 or data.get("visibility") != visibility:
        raise ValueError(f"Expected the {visibility} release catalog")
    return data


def verify_catalog(profile, *, remote_tags=False):
    profile = Path(profile).resolve()
    identity, _, _ = resolve(profile)
    lock = lock_path(profile)
    check_lock(lock, identity)
    name = identity["profile"]["name"]
    public = read_catalog(ROOT, "public")
    catalogs = [public]
    if identity["distribution"] == "private":
        catalogs.append(read_catalog(profile.parent.parent, "private"))
    if catalogs[-1]["profiles"].get(name) != sha256(lock):
        raise ValueError(f"The issued lock digest differs or is missing for {name}; review the release catalog")
    selected = {}
    for source, pin in identity["sources"].items():
        # Composed profiles can select one Fish commit as both recipe and firmware.
        records = [(record, catalog["visibility"] == "public") for catalog in catalogs
                   for record in catalog["versions"] if source in record["roles"]
                   and record["url"] == pin["url"] and record["revision"] == pin["revision"]]
        if len(records) != 1:
            raise ValueError(f"Expected one catalog version matching the locked {source} for {name}")
        record, public_source = records[0]
        state = record["publication"]
        if state not in ("tagged", "commit-only", "withheld") or not record["version"]:
            raise ValueError(f"Invalid release catalog publication for {source}")
        if (state == "tagged") != ("tag" in record):
            raise ValueError(f"A published tag and its release state disagree for {source}")
        if state != "tagged" and not record.get("reason"):
            raise ValueError(f"Missing catalog publication reason for {source}")
        if remote_tags and state == "tagged":
            check_tag(record, public_source)
        selected[source] = record
    dependencies = {(record["url"], record["revision"]) for record in selected.values()}
    standalone = [package for package in public.get("standalone_packages", [])
                  if (package["url"], package["source_revision"]) in dependencies]
    if remote_tags:
        for package in standalone:
            check_tag(package, True)
    return {"profile": name, "lock_sha256": sha256(lock), "versions": selected,
            "standalone_packages": standalone}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path, nargs="+")
    parser.add_argument("--remote-tags", action="store_true", help="Also verify published Git tag targets")
    args = parser.parse_args()
    try:
        results = [verify_catalog(profile, remote_tags=args.remote_tags) for profile in args.profiles]
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"release catalog: {exc}\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
