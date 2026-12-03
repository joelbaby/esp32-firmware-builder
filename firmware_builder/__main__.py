import argparse
import json
from pathlib import Path
import subprocess
import sys

from .assembly import assemble, fish_override_location, require_sdk, source_locations, verify
from .components import offline_seeds
from .profile import PUBLIC_PROFILES, check_lock, lock_path, resolve, write_json


def main():
    parser = argparse.ArgumentParser(description="Build isolated ESP32 firmware profiles")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List public profiles")
    plan = commands.add_parser("plan", help="Resolve local profile metadata")
    plan.add_argument("profile", type=Path)
    lock = commands.add_parser("lock", help="Write the exact input lock")
    lock.add_argument("profile", type=Path)
    lock.add_argument("--refresh", action="store_true", help="Replace an existing lock explicitly")
    for name, help_text in (("assemble", "Assemble locked sources"),
                            ("build", "Compile a locked profile")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("profile", type=Path)
        command.add_argument("--locked", action="store_true", required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--source", metavar="ID=PATH", action="append", default=[],
                             help="Read the pinned commit from a local Git checkout")
        command.add_argument("--override", metavar="fish=PATH", action="append", default=[],
                             help="Snapshot local Fish source for a development run")
        if name == "build":
            command.add_argument("--managed-components", type=Path,
                                 help="Reuse verified components from an existing assembly")
    verification = commands.add_parser("verify", help="Verify a completed assembly or build")
    verification.add_argument("output", type=Path)
    args = parser.parse_args()

    try:
        if args.command == "list":
            for name in PUBLIC_PROFILES:
                print(f"profiles/{name}.toml")
            return 0
        if args.command == "verify":
            print(f"Verified {verify(args.output.resolve())} at {args.output}")
            return 0

        identity, components, files = resolve(args.profile)
        if args.command == "plan":
            print(json.dumps(identity, indent=2, sort_keys=True))
        elif args.command == "lock":
            path = lock_path(args.profile)
            if path.exists() and not args.refresh:
                check_lock(path, identity)
            else:
                write_json(path, identity)
            print(path)
        else:
            check_lock(lock_path(args.profile), identity)
            output = args.output.resolve()
            override = fish_override_location(args.override, identity, output)
            locations = source_locations(args.source, identity)
            if override is not None and "fish" in locations:
                raise ValueError("Use either --override fish=PATH or --source fish=PATH.")
            seeds = None
            if args.command == "build":
                require_sdk(identity["sdk"])
                seeds = offline_seeds(components, args.managed_components, identity["sdk"]["target"])
            assemble(identity, components, files, output, locations, seeds, override)
            print(args.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"firmware-builder: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
