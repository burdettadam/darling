#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pair verified private guest launches using the repository's qualification helper."""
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

PROBES = ("reader-guest", "hashes", "unsigned", "shared")
SPAWN = ("/usr/bin/true", "/usr/bin/false")


def parse(output, variant, count):
    if re.findall(r"^reader (\w+)$", output, re.M) != [variant]:
        raise ValueError("reader identity missing or incorrect")
    def one(pattern):
        matches = re.findall(pattern, output, re.M)
        if len(matches) != 1:
            raise ValueError(f"expected exactly one {pattern}")
        return matches[0]
    fresh = float(one(r"^fresh prefix ([0-9]+\.[0-9]+) s$"))
    highwater = int(one(r"^VmHWM:\s*([0-9]+) kB\s*$"))
    loader_hash = one(r"^([0-9a-f]{64})\s+/proc/\d+/exe$")
    timings = {}
    for path in SPAWN:
        values = [float(v) for v in re.findall(rf"^{re.escape(path)} ([0-9]+\.[0-9]+) ms$", output, re.M)]
        if len(values) != count or any(not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError(f"incomplete or invalid timing for {path}")
        timings[path] = values
    if not math.isfinite(fresh) or fresh <= 0 or highwater <= 0 or "mldr-complete" not in output.splitlines():
        raise ValueError("guest did not complete with valid measurements")
    return {"fresh_seconds": fresh, "launchd_hwm_kib": highwater,
            "spawn_ms": timings, "loader_sha256": loader_hash}


def hash_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def median_range(values):
    return {"median": statistics.median(values), "min": min(values),
            "max": max(values), "count": len(values)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--darling", required=True, type=Path)
    p.add_argument("--c-install", required=True, type=Path)
    p.add_argument("--rust-install", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--samples", type=int, default=8)
    p.add_argument("--mode", choices=("nonroot", "rootless"), required=True)
    p.add_argument("--environment", choices=("native", "kvm", "tcg"), required=True)
    args = p.parse_args()
    if args.rounds < 2 or not 1 <= args.samples <= 1000 or os.getuid() == 0:
        p.error("use a regular user, >=2 rounds, and 1..1000 samples")
    root = args.darling.resolve()
    helper = root / "tests/mldr/qualify-reader.sh"
    installs = {"c": args.c_install.resolve(), "rust": args.rust_install.resolve()}
    if installs["c"] == installs["rust"]:
        p.error("two distinct private installs are required")
    def inventory():
        return {variant: {
            "loader": hash_file(install / "libexec/darling/usr/libexec/darling/mldr"),
            "launcher": hash_file(install / "bin/darling"),
            "probes": {name: hash_file(install / "libexec/darling/usr/local/bin" / name)
                       for name in PROBES},
        } for variant, install in installs.items()}
    artifacts = inventory()
    if artifacts["c"]["probes"] != artifacts["rust"]["probes"]:
        p.error("the probe executables must match in both installations")
    if artifacts["c"]["loader"] == artifacts["rust"]["loader"]:
        p.error("loader executables are byte-identical")
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    helper_hash = hash_file(helper)
    env = os.environ.copy()
    env["DARLING_ROOTLESS"] = "1" if args.mode == "rootless" else "0"
    env.pop("DARLING_NONROOT", None)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    result = []
    for block in range(args.rounds):
        order = ("c", "rust", "rust", "c") if block % 2 == 0 else ("rust", "c", "c", "rust")
        for position, variant in enumerate(order):
            prefix = args.output_dir / f"{block:02}-{position}-{variant}"
            # The helper has per-operation deadlines and owns prefix cleanup.
            # Do not kill the helper from an outer timeout.
            with Path(str(prefix) + ".stdout").open("x") as out, Path(str(prefix) + ".stderr").open("x") as err:
                subprocess.run(["sh", str(helper), variant, str(installs[variant]), str(args.samples)],
                               env=env, stdout=out, stderr=err, check=True)
            sample = parse(Path(str(prefix) + ".stdout").read_text(), variant, args.samples)
            if sample["loader_sha256"] != artifacts[variant]["loader"]:
                raise RuntimeError("running loader does not match recorded install")
            result.append({"round": block, "variant": variant, **sample})
    if artifacts != inventory() or helper_hash != hash_file(helper):
        raise RuntimeError("install or qualification helper changed during run")
    summary = {}
    for variant in installs:
        rows = [row for row in result if row["variant"] == variant]
        summary[variant] = {key: median_range([row[key] for row in rows])
                            for key in ("fresh_seconds", "launchd_hwm_kib")}
        summary[variant]["spawn_ms"] = {path: median_range([value for row in rows for value in row["spawn_ms"][path]])
                                         for path in SPAWN}
    report = {"schema": 1, "scope": "private-guest-qualification",
              "mode": args.mode, "execution_environment": args.environment,
              "darling_head": head, "helper_sha256": helper_hash,
              "machine": platform.uname()._asdict(), "page_size": os.sysconf("SC_PAGE_SIZE"),
              "artifacts": artifacts, "samples": result, "summary": summary}
    with (args.output_dir / "report.json").open("x") as out:
        json.dump(report, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
