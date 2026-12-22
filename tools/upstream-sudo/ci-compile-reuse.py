#!/usr/bin/env python3
"""Report conservative duplicate compilation candidates; never reuse outputs."""
import argparse
import collections
import json
import os
from pathlib import Path
import shlex


def candidate(entry):
    directory = entry["directory"]
    source = entry["file"]
    args = entry.get("arguments")
    if args is None:
        args = shlex.split(entry["command"])
    # No shell evaluation or response-file expansion. Ignore complex commands.
    if not args or "-c" not in args or any(
        arg.startswith("@") or arg in {";", "&&", "||", "|", ">", "<", "&"}
        for arg in args
    ):
        return None
    # Output-dependent debug/coverage/profile artifacts require separate review.
    if any(arg.startswith(("-gsplit-dwarf", "-fprofile", "-fcoverage", "-save-temps"))
           or arg == "--coverage" for arg in args):
        return None
    normalized = []
    outputs = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in {"-o", "-MF", "-MT", "-MQ"}:
            if i + 1 >= len(args):
                return None
            if arg == "-o":
                outputs.append(os.path.normpath(os.path.join(directory, args[i + 1])))
            i += 2
        else:
            normalized.append(arg)
            i += 1
    if len(outputs) != 1:
        return None
    # Retain the exact working directory, original file spelling, compiler,
    # argument ordering, target macros, architecture, sanitizer and ABI flags.
    # Only the explicit object and depfile locations/targets were removed.
    return (directory, source, tuple(normalized)), outputs[0]


def report(entries):
    groups = collections.defaultdict(set)
    eligible = 0
    for entry in entries:
        value = candidate(entry)
        if value is None:
            continue
        key, output = value
        groups[key].add(output)
        eligible += 1
    duplicates = [
        {"directory": key[0], "file": key[1], "outputs": sorted(outputs),
         "potential_redundant_compiles": len(outputs) - 1}
        for key, outputs in groups.items() if len(outputs) > 1
    ]
    duplicates.sort(key=lambda group: (-group["potential_redundant_compiles"],
                                       group["file"], group["outputs"]))
    return {"entries": len(entries), "eligible": eligible,
            "potential_redundant_compiles": sum(g["potential_redundant_compiles"]
                                                for g in duplicates),
            "groups": duplicates,
            "qualification": "Candidates only: verify generated dependencies, "
                             "output-dependent compiler behavior and link/test parity."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compile_commands", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(json.loads(args.compile_commands.read_text())), indent=2))


if __name__ == "__main__":
    main()
