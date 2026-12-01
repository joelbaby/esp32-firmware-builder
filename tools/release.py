#!/usr/bin/env python3
"""Plan changes and compile a release lane from reviewed profile locks."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from firmware_builder.assembly import ARTIFACTS
from firmware_builder.profile import PUBLIC_PROFILES, check_lock, lock_path, resolve, sha256, write_json
from release_catalog import read_catalog, verify_catalog


def profile_list(suite):
    if suite is None:
        return "public", [ROOT / "profiles" / (name + ".toml") for name in PUBLIC_PROFILES]
    names = json.loads(suite.read_text())
    if (not isinstance(names, list) or not names
            or any(not isinstance(n, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", n) for n in names)
            or len(names) != len(set(names))):
        raise ValueError("Expected a nonempty array of unique profile names in the private suite.")
    return "private", [suite.resolve().parent / (name + ".toml") for name in names]


def selection(args):
    distribution, profiles = profile_list(args.suite)
    owner = profiles[0].parent.parent
    if set(read_catalog(owner, distribution)["profiles"]) != {path.stem for path in profiles}:
        raise ValueError("The release suite must include every issued profile in its owner catalog.")
    candidates = {}
    for value in args.candidate:
        name, equals, revision = value.partition("=")
        if not equals or not re.fullmatch(r"[a-z][a-z0-9_]*", name) or not re.fullmatch(r"[a-f0-9]{40}", revision):
            raise ValueError("Specify a candidate with SOURCE=40-character-lowercase-commit.")
        if name in candidates and candidates[name] != revision:
            raise ValueError(f"Conflicting candidates for {name}")
        candidates[name] = revision

    changed = set(args.changed_source)
    seen_candidates = set()
    available = set()
    result = []
    for path in profiles:
        identity, components, _ = resolve(path)
        check_lock(lock_path(path), identity)
        if identity["distribution"] != distribution or identity["profile"]["name"] != path.stem:
            raise ValueError(f"Profile name or distribution disagrees with suite: {path.name}")
        sources = identity["sources"]
        available.update(sources)
        matches = {source for source, pin in sources.items() if candidates.get(source) == pin["revision"]}
        seen_candidates.update(matches)
        if (changed or candidates) and not (matches or changed.intersection(sources)):
            continue
        result.append({"name": path.stem, "distribution": distribution, "profile": str(path),
                       "component_lock": str(components), "lock_sha256": sha256(lock_path(path)),
                       "sources": sources, "sdk": identity["sdk"]})
    if candidates.keys() - seen_candidates:
        raise ValueError("No profile in this lane locks the candidate for "
                         + ", ".join(sorted(candidates.keys() - seen_candidates)) + ".")
    unknown = changed - available
    if unknown:
        raise ValueError("Unknown source in this lane: " + ", ".join(sorted(unknown)))
    if args.profile is not None:
        result = [row for row in result if row["name"] == args.profile]
        if not result:
            raise ValueError("Requested profile is absent from the selected lane or change set.")
    for row in result:
        record = verify_catalog(Path(row["profile"]))
        row["versions"] = record["versions"]
    if args.since:
        result = affected_since(owner, args.since, result)
    if args.remote_tags:
        for row in result:
            verify_catalog(Path(row["profile"]), remote_tags=True)
    return result


def git_output(owner, *args):
    return subprocess.check_output(["git", "-C", owner, *args], text=True)


def affected_since(owner, base, rows):
    if not re.fullmatch(r"[a-f0-9]{40}", base):
        raise ValueError("The comparison base must be a full Git commit.")
    subprocess.run(["git", "-C", owner, "merge-base", "--is-ancestor", base, "HEAD"], check=True)
    changed = git_output(owner, "diff", "--name-only", "-z", base, "HEAD").split("\0")
    common = ("firmware_builder/", "tools/release", "tools/prepare_components", ".github/workflows/",
              "release/builder.json", "release/request.json", "release/image-assets.json",
              "profiles/release-suite.json")
    if any(path.startswith(common) for path in changed):
        return rows
    if not git_output(owner, "ls-tree", "--name-only", base, "release/catalog.json").strip():
        return rows
    previous = json.loads(git_output(owner, "show", f"{base}:release/catalog.json"))
    current = read_catalog(owner, rows[0]["distribution"]) if rows else {}
    if previous.get("standalone_packages", []) != current.get("standalone_packages", []):
        return rows

    def versions_for(versions, row):
        return [record for record in versions if any(
            role in record["roles"] and pin["revision"] == record["revision"] and pin["url"] == record["url"]
            for role, pin in row["sources"].items())]
    return [row for row in rows if previous["profiles"].get(row["name"]) != row["lock_sha256"]
            or versions_for(previous["versions"], row) != versions_for(current["versions"], row)]


def committed_checkout(root):
    dirty = git_output(root, "status", "--porcelain", "--untracked-files=all", "--",
                       "firmware_builder", "tools", "profiles", "release", ".github", ".codex", "recipes")
    if dirty:
        raise ValueError("Uncommitted release tooling, catalog, profile or workflow. "
                         "Build from the reviewed checkout.")
    return git_output(root, "rev-parse", "HEAD").strip()


def run(*args, env=None):
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def build_rows(rows, prerequisites, output, scope):
    builder = committed_checkout(ROOT)
    owner = Path(rows[0]["profile"]).parent.parent
    owner_revision = committed_checkout(owner) if owner != ROOT else builder
    registry = prerequisites / "registry-replay"
    if not registry.is_dir():
        raise ValueError("Missing registry-replay. Run prepare with these selected profiles first.")
    component_dirs = {}
    for row in rows:
        seeds = prerequisites / "managed_components" / Path(row["component_lock"]).name
        if not seeds.is_dir():
            raise ValueError(f"Missing prepared components for {row['name']}. Run prepare first.")
        component_dirs[row["name"]] = seeds
    from prepare_components import require_manager
    from release_image import verify_image
    manager = require_manager()
    workflow = {key: os.environ[key] for key in ("GITHUB_WORKFLOW_REF", "GITHUB_SHA", "GITHUB_RUN_ID",
                                                  "GITHUB_RUN_ATTEMPT") if key in os.environ}
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for row in rows:
        name = row["name"]
        with tempfile.TemporaryDirectory(dir=output, prefix=".building-") as stage:
            work = Path(stage)
            assembly = work / "run"
            env = dict(os.environ, IDF_COMPONENT_LOCAL_STORAGE_URL=registry.as_uri(),
                       IDF_COMPONENT_CACHE_PATH=str(work / "registry-cache"),
                       CCACHE_DISABLE="1", IDF_CCACHE_ENABLE="0")
            run(sys.executable, "-m", "firmware_builder", "build", row["profile"], "--locked",
                "--output", assembly, "--managed-components", component_dirs[name], env=env)
            run(sys.executable, "-m", "firmware_builder", "verify", assembly, env=env)
            receipt = json.loads((assembly / "provenance.json").read_text())
            if receipt["phase"] != "build" or receipt["development_only"]:
                raise ValueError(f"Missing locked firmware build for {name}")
            package = work / "verified"
            package.mkdir()
            verify_image(assembly, Path(row["profile"]), package / "image-checks.json")
            for relative in (*ARTIFACTS, "provenance.json"):
                dest = package / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(assembly / relative, dest)
                if relative in ARTIFACTS and sha256(dest) != receipt["artifact_sha256"][relative]:
                    raise ValueError(f"Firmware digest changed in the release package for {name}")
            write_json(package / "release.json", {"builder_revision": builder, "profile_owner_revision": owner_revision,
                       "workflow": workflow, "idf_component_manager": manager, "profile": name,
                       "lock_sha256": row["lock_sha256"], "versions": row["versions"], "sdk": row["sdk"]})
            package.rename(output / name)
    if committed_checkout(ROOT) != builder or committed_checkout(owner) != owner_revision:
        raise ValueError("Release checkout changed while building.")
    write_json(output / "verified.json", {"scope": scope, "profiles": [
        {"name": row["name"], "lock_sha256": row["lock_sha256"],
         "release_sha256": sha256(output / row["name"] / "release.json"),
         "image_checks_sha256": sha256(output / row["name"] / "image-checks.json"),
         "provenance_sha256": sha256(output / row["name"] / "provenance.json")} for row in rows]})
    print(f"Verified {len(rows)} compiled profiles in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for op in ("plan", "test", "prepare", "build"):
        cmd = commands.add_parser(op)
        cmd.add_argument("--suite", type=Path, help="Private owner release-suite.json (public by default)")
        cmd.add_argument("--since", metavar="BASE_SHA", help="Select changed consuming locks/versions since this commit")
        cmd.add_argument("--remote-tags", action="store_true", help="Verify published tag targets")
        cmd.add_argument("--profile", metavar="NAME", help="Verify one row separately")
        cmd.add_argument("--changed-source", action="append", default=[], metavar="SOURCE")
        cmd.add_argument("--candidate", action="append", default=[], metavar="SOURCE=COMMIT",
                         help="Require the exact proposed source pin on affected profiles")
        if op in {"prepare", "build"}:
            cmd.add_argument("--prerequisites", type=Path, required=True)
        if op == "build":
            cmd.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        rows = selection(args)
        if args.operation == "plan":
            print(json.dumps(rows, indent=2))
        elif args.operation == "test":
            run(sys.executable, "-m", "unittest", "discover", "-s", "tests")
        elif not rows:
            print("No consuming input changed. No firmware compiled.")
        elif args.operation == "prepare":
            locks = sorted({row["component_lock"] for row in rows})
            run(sys.executable, ROOT / "tools/prepare_components.py", "--output",
                args.prerequisites.resolve(), *locks)
        else:
            scope = "selected" if args.since or args.profile or args.changed_source or args.candidate else "full-lane"
            build_rows(rows, args.prerequisites.resolve(), args.output.resolve(), scope)
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as err:
        parser.exit(1, f"release: {err}\n")


if __name__ == "__main__":
    main()
