#!/usr/bin/env python3
"""Inspect and reset exact component objects in a disposable CMake build."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex

TARGETS = {"icucore", "cxx_obj", "cxx_static", "x86_64-apple-darwin20-ld"}


def outputs(build, targets):
    root = build.resolve(strict=True)
    if not set(targets) or not set(targets) <= TARGETS:
        raise ValueError("unexpected component target")
    rows = json.loads((root / "compile_commands.json").read_text())
    found = {target: set() for target in targets}
    for row in rows:
        args = row.get("arguments") or shlex.split(row["command"])
        output = row.get("output")
        if not output:
            if args.count("-o") != 1:
                continue
            index = args.index("-o")
            output = args[index + 1]
        path = Path(row["directory"]) / output
        # Reject path traversal and symlinked build paths. Never reset sources.
        if path.suffix != ".o":
            continue
        owners = [target for target in targets
                  if f"{target}.dir" in path.parts and "CMakeFiles" in path.parts]
        if not owners:
            continue
        if len(owners) != 1 or not path.is_absolute() or ".." in path.parts:
            raise ValueError(f"invalid object path: {path}")
        if not path.is_relative_to(root) or path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"object outside canonical build or missing: {path}")
        found[owners[0]].add(path)
    if any(not group for group in found.values()):
        raise ValueError(f"missing compile objects for targets: {[k for k,v in found.items() if not v]}")
    return sorted(set().union(*found.values()))


def inventory(build, targets):
    result = {}
    for path in outputs(build, targets):
        with path.open("rb") as source:
            result[str(path.relative_to(build.resolve()))] = hashlib.file_digest(source, "sha256").hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("snapshot-reset", "verify"))
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--targets", nargs="+", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    build = args.build.resolve(strict=True)
    result = inventory(build, args.targets)
    if args.mode == "snapshot-reset":
        # Validate the entire inventory before unlinking any object.
        args.receipt.write_text(json.dumps(result, indent=2) + "\n")
        for path in outputs(build, args.targets):
            path.unlink()
        print(f"CI_COMPONENT_OBJECTS reset={len(result)} targets={','.join(args.targets)}")
    else:
        expected = json.loads(args.receipt.read_text())
        if expected != result:
            changed = sorted(name for name in expected.keys() | result.keys()
                             if expected.get(name) != result.get(name))
            raise SystemExit(f"component object inventory differs ({len(changed)}): {changed[:10]}")
        print(f"CI_COMPONENT_OBJECTS verified={len(result)} targets={','.join(args.targets)}")


if __name__ == "__main__":
    main()
