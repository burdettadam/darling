#!/usr/bin/env python3
"""Read-only full CLI compilation inventory for future object reuse work.

This does not establish byte-equivalence or authorize sharing an object.
In particular, output paths can influence debug info and compiler behavior.
Only completed output files from the fresh build are counted.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import shlex

# Only separate output/dependency argument pairs; preserve all other flags.
OUTPUT_ARGS = {"-o", "-MF", "-MT", "-MQ", "--serialize-diagnostics"}
FORWARDED = {"-Xclang", "-Xassembler", "-Xpreprocessor", "-Xlinker", "-mllvm"}
MAX_DATABASE_SIZE = 256 * 1024 * 1024


def absolute(directory, name):
    return os.path.normpath(os.path.join(directory, name))


def relative(name, root):
    try:
        return str(Path(name).relative_to(root))
    except ValueError:
        return None


def target_name(output):
    parts = Path(output).parts
    for index in range(len(parts) - 2, -1, -1):
        if parts[index] == "CMakeFiles" and parts[index + 1].endswith(".dir"):
            return "/".join(parts[:index + 2])
    return None


def normalize(entry, build_root):
    directory = entry["directory"]
    source = entry["file"]
    if not isinstance(directory, str) or not os.path.isabs(directory) or not isinstance(source, str):
        raise ValueError("malformed compilation entry")
    directory = os.path.normpath(directory)
    source = absolute(directory, source)
    args = entry.get("arguments")
    if args is None:
        args = shlex.split(entry["command"], posix=True)
    if not isinstance(args, list) or not args or any(not isinstance(a, str) for a in args):
        raise ValueError("malformed compiler arguments")
    # Compare exact ordinary response bytes, rather than treating target-
    # specific response filenames as different compiler inputs. Do not expand
    # or execute them; nested/opaque references remain unclassified.
    resolved_args = []
    for arg in args:
        if arg.startswith("@"):
            response = Path(absolute(directory, arg[1:]))
            if (not response.is_file() or response.is_symlink()
                    or relative(str(response.resolve()), build_root) is None
                    or response.stat().st_size > 1024 * 1024):
                return None, "opaque_response"
            data = response.read_bytes()
            if b"@" in data:
                return None, "nested_or_opaque_response"
            arg = "@sha256:" + hashlib.sha256(data).hexdigest()
        resolved_args.append(arg)
    args = resolved_args
    normalized = []
    outputs = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in FORWARDED and index + 1 < len(args):
            normalized.extend(args[index:index + 2])
            index += 2
            continue
        if arg in OUTPUT_ARGS:
            if index + 1 >= len(args):
                return None, "missing_option_value"
            if arg == "-o":
                outputs.append(absolute(directory, args[index + 1]))
            index += 2
            continue
        normalized.append(arg)
        index += 1
    if len(outputs) != 1:
        return None, "missing_or_multiple_outputs"
    output = outputs[0]
    if "output" in entry:
        # Make's database output may be relative to the top build directory
        # even when the actual command runs in a subdirectory.
        recorded = entry["output"]
        if output not in (absolute(directory, recorded), absolute(build_root, recorded)):
            return None, "output_mismatch"
    return (directory, source, tuple(normalized), output), None


def component(source, source_root, build_root):
    path = relative(source, source_root)
    if path is not None:
        parts = Path(path).parts
        if len(parts) > 2 and parts[:2] == ("src", "external"):
            return "/".join(parts[:3])
        return "/".join(parts[:2]) if len(parts) > 1 else path
    if relative(source, build_root) is not None:
        return "(generated build inputs)"
    return "(other inputs)"


def inventory(rows, source_root, build_root):
    signatures = defaultdict(set)
    sources = defaultdict(set)
    stats = Counter(entries=len(rows))
    components = Counter()
    for row in rows:
        try:
            parsed, reason = normalize(row, build_root)
        except (ValueError, KeyError, TypeError):
            parsed, reason = None, "malformed_entry"
        if parsed is None:
            stats["unparsed"] += 1
            stats["unparsed_" + reason] += 1
            continue
        directory, source, args, output = parsed
        output_rel = relative(output, build_root)
        if output_rel is None or not Path(output).is_file() or Path(output).is_symlink():
            stats["not_completed_build_output"] += 1
            continue
        target = target_name(output_rel)
        if target is None:
            stats["unclassified_output"] += 1
            continue
        signature = (directory, source, args)
        if output_rel in signatures[signature]:
            stats["duplicate_database_rows"] += 1
            continue
        signatures[signature].add(output_rel)
        sources[source].add(signature)
        components[component(source, source_root, build_root)] += 1
        stats["completed_outputs"] += 1
    opportunities = []
    for (_, source, _), outputs in signatures.items():
        targets = sorted({target_name(output) for output in outputs})
        if len(targets) < 2:
            continue
        opportunities.append({
            "source": relative(source, source_root) or relative(source, build_root) or source,
            "outputs": len(outputs),
            "targets": targets[:12],
            "target_count": len(targets),
            "potential_duplicate_outputs": len(outputs) - 1,
        })
    opportunities.sort(key=lambda row: (-row["potential_duplicate_outputs"], row["source"], row["targets"]))
    stats["distinct_sources"] = len(sources)
    stats["different_signatures_same_source"] = sum(len(signatures) > 1 for signatures in sources.values())
    stats["cross_target_candidate_groups"] = len(opportunities)
    stats["potential_duplicate_outputs"] = sum(row["potential_duplicate_outputs"] for row in opportunities)
    return dict(stats), components.most_common(20), opportunities[:25]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    build = str(args.build.resolve(strict=True))
    source = str(args.source.resolve(strict=True))
    database = args.build / "compile_commands.json"
    if not database.is_file() or database.is_symlink() or database.stat().st_size > MAX_DATABASE_SIZE:
        raise SystemExit("Compilation database is missing, non-regular or oversized")
    rows = json.loads(database.read_text())
    if not isinstance(rows, list):
        raise SystemExit("Compilation database is not a list")
    stats, components, candidates = inventory(rows, source, build)
    print("CI_FULL_COMPILE_INVENTORY " + json.dumps(stats, sort_keys=True))
    print("CI_FULL_COMPILE_COMPONENTS " + json.dumps(components))
    for candidate in candidates:
        print("CI_FULL_COMPILE_CANDIDATE " + json.dumps(candidate, sort_keys=True))
    print("Candidates are observations only; actual object equivalence requires a separate qualified build.")
    if not stats.get("completed_outputs"):
        raise SystemExit("No completed compilation outputs could be classified")

if __name__ == "__main__":
    main()
