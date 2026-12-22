#!/usr/bin/env python3
"""Cold versus restored public crate archives; never reuse compiled Rust outputs."""
import argparse
import os
from pathlib import Path
import subprocess
import time
import importlib.util

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["cold", "warm"])
    args = parser.parse_args()
    assert os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and os.getuid() != 0
    checkout = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    assert checkout / "tools/upstream-sudo" == HERE
    temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    assert subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip() == os.environ["GITHUB_SHA"]
    spec = importlib.util.spec_from_file_location("crate_prefetch_bench", HERE / "ci-prefetch-crates.py")
    prefetch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prefetch)
    api = prefetch.load("crate_vm_bench", HERE / "composefs-backing/vm-run.py")
    cargo, rustc = (Path(subprocess.check_output(
        [str(Path.home() / ".cargo/bin/rustup"), "which", "--toolchain", api.RUST_VERSION, name],
        text=True).strip()).resolve(strict=True) for name in ("cargo", "rustc"))
    lock = checkout / api.MODULE / "probe/Cargo.lock"
    identity = {"root_commit": os.environ["GITHUB_SHA"], "github_run_id": os.environ["GITHUB_RUN_ID"],
                "github_run_attempt": os.environ["GITHUB_RUN_ATTEMPT"]}
    work = temp / ("crate-bench-" + args.mode)
    cache = temp / "public-crate-cache"
    started = time.monotonic()
    prefetch.prefetch(work, checkout, cargo, rustc, api, identity,
                      archive_origin=cache if args.mode == "warm" else None)
    print(f"CI_CRATE_CACHE mode={args.mode} total_seconds={time.monotonic()-started:.3f}", flush=True)
    # No Cargo metadata, extracted dependency sources, Git checkout, binaries,
    # or completion markers enter the persistent cache.
    destination = cache if args.mode == "cold" else temp / "verified-warm-crates"
    count = api.seed_locked_crates(lock, work, destination / "cargo-home")
    api.require(count > 0, "no locked crates verified")
    print(f"CI_CRATE_CACHE mode={args.mode} verified_archives={count}", flush=True)


if __name__ == "__main__":
    main()
