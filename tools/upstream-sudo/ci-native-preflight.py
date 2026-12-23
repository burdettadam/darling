#!/usr/bin/env python3
"""Benchmark independent native preflight groups, never guest qualification."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import subprocess
import time


def command(seconds, script, *args, isolated=True):
    return ["timeout", "-s", "KILL", str(seconds), "python3",
            *(["-I"] if isolated else []), "-B", script, *args]


def groups(phase, work, isolation_work=None):
    root = "tools/upstream-sudo/"
    if phase == "before":
        return {
            "diagnostics": [command(30, root + "tests/build-diagnostics.py")],
            "boundary": [command(60, root + "credential-boundaries/tests.py", isolated=False)],
            "lifecycle": [command(60, root + "lifecycle/tests.py", isolated=False)],
            "package-isolation": [
                command(60, root + "package-isolation/tests.py", isolated=False),
                command(180, root + "package-isolation/run.py", "--work",
                        str(isolation_work or work.with_name(work.name + "-isolation")), isolated=False),
            ],
        }
    if phase == "after":
        return {
            "ownership": [command(120, root + "ownership-persistence/tests.py")],
            # Independent suites get separate results even if the ledger fails.
            "ledger": [command(90, root + "tests/acceptance.py")],
            "entry": [command(30, root + "tests/credential-entry-metadata.py")],
            "direct-runner": [command(30, root + "tests/direct-runner.py")],
            "pam-policy": [command(60, root + "tests/pam-policy.py")],
            "pam-inputs": [command(90, root + "pam-contracts/test-inputs.py")],
            "pam-install": [command(90, root + "pam-contracts/test-install.py")],
            "llvm-archives": [command(30, "tools/host-llvm-toolchain/test-qualify-built-archives.py")],
        }
    raise ValueError("unknown phase")


def run_group(name, commands, work, cwd):
    started = time.monotonic()
    log = work / (name + ".log")
    status = 0
    with log.open("xb") as output:
        for args in commands:
            result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=subprocess.STDOUT)
            status = result.returncode
            if status:
                break
    return name, status, time.monotonic() - started, log


def run_batch(selected, workers, work, cwd, output_path=None):
    work.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    # All isolated groups are joined, even if another group fails.
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(run_group, name, commands, work, cwd)
                   for name, commands in selected.items()]
        results = [future.result() for future in futures]
    elapsed = time.monotonic() - started
    for name, status, duration, log in results:
        print(f"CI_NATIVE_GROUP workers={workers} group={name} seconds={duration:.3f} status={status}",
              flush=True)
        if output_path is not None:
            with output_path.open('a') as outputs:
                print(f"{name.replace('-', '_')}={'success' if status == 0 else 'failure'}", file=outputs)
        if status or output_path is not None:
            token = secrets.token_hex(16)
            print(f"::stop-commands::{token}", flush=True)
            try:
                print(log.read_bytes()[-32768:].decode("utf-8", errors="replace"), flush=True)
            finally:
                print(f"::{token}::", flush=True)
    # Preserve the workflow's aggregate. Ownership has its own result.
    if output_path is not None and "ledger" in selected:
        accepted = all(status == 0 for name, status, _, _ in results if name != "ownership")
        with output_path.open("a") as outputs:
            print("acceptance=" + ("success" if accepted else "failure"), file=outputs)
    print(f"CI_NATIVE_BATCH workers={workers} seconds={elapsed:.3f} "
          f"passed={sum(status == 0 for _,status,_,_ in results)}/{len(results)}", flush=True)
    return elapsed, all(status == 0 for _, status, _, _ in results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["before", "after"], required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=[1, 2], required=True)
    parser.add_argument("--isolation-work", type=Path)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    print(f"CI_NATIVE_PHASE phase={args.phase} workers={args.workers}", flush=True)
    _, success = run_batch(groups(args.phase, work, args.isolation_work), args.workers, work, Path.cwd(), args.github_output)
    raise SystemExit(0 if success else 1)


if __name__ == "__main__":
    main()
