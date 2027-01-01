#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collect paired timings from the real Darling loader host fixtures."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import time

WORKLOADS = ("select", "thin", "universal")
LINE = re.compile(r"(select|thin|universal) ([0-9]+(?:\.[0-9]+)?) ns/op")


def parse(output):
    result = {}
    for line in output.splitlines():
        match = LINE.fullmatch(line.strip())
        if not match:
            continue
        name, raw = match.groups()
        value = float(raw)
        if name in result or not math.isfinite(value) or value <= 0:
            raise ValueError(f"invalid or duplicate metric: {line}")
        result[name] = value
    if set(result) != set(WORKLOADS):
        raise ValueError(f"incomplete benchmark: {result}")
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()
    return {"head": git("rev-parse", "HEAD"),
            "status": git("status", "--porcelain", "--untracked-files=normal")}


def run(command, timeout):
    completed = subprocess.run(command, capture_output=True, text=True,
                               timeout=timeout, check=True)
    return completed.stdout


def summary(values):
    med = statistics.median(values)
    return {"median": med, "min": min(values), "max": max(values),
            "mad": statistics.median(abs(x - med) for x in values),
            "samples": len(values)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", required=True, type=Path, help="existing paired Release host build")
    p.add_argument("--darling", required=True, type=Path)
    p.add_argument("--burdettie", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path, help="new JSON report")
    p.add_argument("--rounds", type=int, default=6, help="ABBA rounds, minimum 2")
    p.add_argument("--timeout", type=float, default=120)
    p.add_argument("--perf", action="store_true", help="separate perf stat/record runs; requires permission")
    args = p.parse_args()
    if args.rounds < 2 or args.timeout <= 0 or args.output.exists():
        p.error("require >=2 rounds, positive timeout and a new output path")
    binaries = {name: (args.build / f"mldr_segment_mapping{suffix}_test").resolve()
                for name, suffix in (("c", ""), ("rust", "_rust"))}
    if not all(x.is_file() and os.access(x, os.X_OK) for x in binaries.values()):
        p.error("both host fixtures must be built")
    if binaries["c"].samefile(binaries["rust"]):
        p.error("the C and Rust binaries must be distinct")
    paths = {"darling": args.darling, "burdettie": args.burdettie}
    sources = {name: source(path) for name, path in paths.items()}
    hashes = {name: digest(path) for name, path in binaries.items()}
    if hashes["c"] == hashes["rust"]:
        p.error("the C and Rust binaries are byte-identical")
    # Require both correctness fixtures before any measurement.
    for binary in binaries.values():
        run([str(binary)], args.timeout)
        parse(run([str(binary), "--benchmark"], args.timeout))
    samples = []
    ratios = {name: [] for name in WORKLOADS}
    for round_no in range(args.rounds):
        order = ("c", "rust", "rust", "c") if round_no % 2 == 0 else ("rust", "c", "c", "rust")
        block = []
        for variant in order:
            data = parse(run([str(binaries[variant]), "--benchmark"], args.timeout))
            sample = {"round": round_no, "variant": variant, "ns_per_op": data}
            samples.append(sample)
            block.append(sample)
        for name in WORKLOADS:
            c = statistics.median(s["ns_per_op"][name] for s in block if s["variant"] == "c")
            rust = statistics.median(s["ns_per_op"][name] for s in block if s["variant"] == "rust")
            ratios[name].append(rust / c)
    profiles = {}
    if args.perf:
        for name, binary in binaries.items():
            prefix = args.output.parent / (args.output.name + "." + name)
            stat = str(prefix) + ".stat"
            data = str(prefix) + ".data"
            if Path(stat).exists() or Path(data).exists():
                raise ValueError("perf output already exists")
            run(["perf", "stat", "-x", ",", "-o", stat, "-e",
                 "task-clock,cycles,instructions,branches,branch-misses,cache-misses,page-faults,context-switches",
                 "--", str(binary), "--benchmark"], args.timeout)
            run(["perf", "record", "-o", data, "-g", "--call-graph", "dwarf",
                 "--", str(binary), "--benchmark"], args.timeout)
            profiles[name] = {"stat": stat, "data": data}
    if sources != {name: source(path) for name, path in paths.items()} or hashes != {
        name: digest(path) for name, path in binaries.items()
    }:
        raise RuntimeError("source status or binaries changed during collection")
    report = {
        "schema": 1, "scope": "host-loader-fixture-not-guest", "created_unix": time.time(),
        "machine": platform.uname()._asdict(), "page_size": os.sysconf("SC_PAGE_SIZE"),
        "cpu_affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
        "sources": sources, "binaries_sha256": hashes,
        "cmake_cache_sha256": digest(args.build / "CMakeCache.txt") if (args.build / "CMakeCache.txt").is_file() else None,
        "rounds": args.rounds, "samples": samples, "profiles": profiles,
        "summary": {name: {
            **{variant: summary([s["ns_per_op"][name] for s in samples if s["variant"] == variant])
               for variant in binaries},
            "paired_rust_over_c": summary(ratios[name]),
            "paired_ratios": ratios[name],
        } for name in WORKLOADS},
    }
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
