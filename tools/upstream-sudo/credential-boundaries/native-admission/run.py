#!/usr/bin/env python3
"""Build and observe the fixed native fork experiment; never qualify guest inheritance."""
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys

CASES = (
    "prepare_cycle", "syscall_entry", "kill_before_creation",
    "kill_before_event_message", "kill_after_recorded_birth",
)
SOURCES = (
    "src/startup/mldr/elfcalls/native_fork.c",
    "src/startup/mldr/elfcalls/native_fork.h",
    "src/startup/mldr/socket_bitmap.c",
    "src/startup/mldr/socket_bitmap.h",
)
ENVIRONMENT = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixed_output(command, cwd=None):
    result = subprocess.run(command, cwd=cwd, env=ENVIRONMENT, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=True)
    if len(result.stdout) > 2 * 1024 * 1024:
        raise RuntimeError("bounded fixed-command output exceeded")
    return result.stdout


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve(strict=True)
    work = args.work.absolute()
    work.mkdir(mode=0o700, parents=False, exist_ok=False)
    work = work.resolve(strict=True)
    here = Path(__file__).resolve().parent
    report = {
        "schema": 1,
        "status": "failed",
        "measurement_completed": False,
        "scope": "native libc/bridge/kernel observations with modeled mutation admission",
        "qualification": {
            "guest_fork_inheritance": False,
            "production_admission": False,
            "production_tracer_selected": False,
            "authenticated_orphan_registration": False,
            "independent_guest_witness_replaced": False,
            "privileged_entry": False,
        },
        "cases": [{"case": case, "status": "not_run"} for case in CASES],
    }
    exit_code = 1
    try:
        compiler = shutil.which("cc", path=ENVIRONMENT["PATH"])
        if compiler is None:
            raise RuntimeError("native cc is unavailable")
        compiler = str(Path(compiler).resolve(strict=True))
        head = fixed_output(["git", "rev-parse", "HEAD"], root).decode().strip()
        production = {}
        for relative in SOURCES:
            path = root / relative
            committed = fixed_output(["git", "show", head + ":" + relative], root)
            actual = path.read_bytes()
            if actual != committed:
                raise RuntimeError("actual bridge dependency differs from committed source: " + relative)
            production[relative] = {"sha256": digest(path), "bytes": len(actual)}
        local_sources = {
            name: {"sha256": digest(here / name), "bytes": (here / name).stat().st_size}
            for name in ("probe.c", "run.py", "README.md")
        }
        libc = ctypes.CDLL(None)
        libc.gnu_get_libc_version.restype = ctypes.c_char_p
        inventory = {
            "root_commit": head,
            "production_sources": production,
            "experiment_sources": local_sources,
            "compiler": {"path": compiler, "sha256": digest(Path(compiler)),
                         "version": fixed_output([compiler, "--version"]).decode()},
            "python": {"path": str(Path(sys.executable).resolve()),
                       "sha256": digest(Path(sys.executable).resolve()), "version": sys.version},
            "kernel": platform.uname()._asdict(),
            "libc_version": libc.gnu_get_libc_version().decode(),
            "native_identity": {"uid": os.getuid(), "euid": os.geteuid(), "gid": os.getgid(),
                                "egid": os.getegid(), "groups": os.getgroups()},
            "workflow": {key: os.environ.get(key) for key in
                         ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_REF", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")},
            "native_environment": ENVIRONMENT,
        }
        common = [compiler, "-std=gnu11", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-pthread",
                  "-I" + str(root / "src/startup/mldr")]
        commands = [
            common + ["-c", str(here / "probe.c"), "-o", str(work / "probe.o")],
            common + ["-c", str(root / SOURCES[0]), "-o", str(work / "native-fork.o")],
            # Preserve the existing bitmap's signed-comparison warning without
            # weakening diagnostics for the probe or changing production code.
            common + ["-Wno-error=sign-compare", "-c", str(root / SOURCES[2]), "-o", str(work / "bitmap.o")],
            [compiler, "-pthread", str(work / "probe.o"), str(work / "native-fork.o"),
             str(work / "bitmap.o"), "-o", str(work / "probe")],
        ]
        inventory["compile_commands"] = commands
        inventory["run_argv"] = [str(work / "probe")]
        write_json(work / "tool-inventory.json", inventory)
        with (work / "build.log").open("wb") as log:
            for command in commands:
                compiled = subprocess.run(command, env=ENVIRONMENT, stdin=subprocess.DEVNULL,
                                          stdout=log, stderr=subprocess.STDOUT, timeout=15)
                if compiled.returncode:
                    raise RuntimeError("strict native compilation failed; see build.log")
        inventory["probe_sha256"] = digest(work / "probe")
        inventory["probe_bytes"] = (work / "probe").stat().st_size
        inventory["loader_dependencies"] = fixed_output(["ldd", str(work / "probe")]).decode()
        write_json(work / "tool-inventory.json", inventory)
        report["inventory_sha256"] = digest(work / "tool-inventory.json")
        timed_out = False
        with (work / "native.jsonl").open("wb") as output, (work / "native.stderr").open("wb") as errors:
            process = subprocess.Popen([str(work / "probe")], stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=errors, env=ENVIRONMENT, start_new_session=True)
            try:
                returned = process.wait(timeout=55)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                returned = process.wait(timeout=5)
        report["native_returncode"] = returned
        report["native_outer_timeout"] = timed_out
        report["native_log_sha256"] = digest(work / "native.jsonl")
        records = [json.loads(line) for line in (work / "native.jsonl").read_text().splitlines()]
        if len(records) > len(CASES):
            raise RuntimeError("too many fixed-case native records")
        for index, item in enumerate(records):
            if item.get("schema") != 1 or item.get("case") != CASES[index]:
                raise RuntimeError("missing, duplicate or reordered fixed-case record")
            if item.get("status") not in ("measured", "failed", "blocked"):
                raise RuntimeError("unknown native case outcome")
            report["cases"][index] = item
        all_measured = len(records) == len(CASES) and all(item["status"] == "measured" for item in records)
        cleanup = bool(records) and all(item.get("cleanup_completed") is True and item.get("no_children") is True for item in records)
        report["native_cleanup_observed"] = cleanup and not timed_out
        if all_measured and cleanup and returned == 0 and not timed_out:
            entry = records[1]
            missing = records[3]
            retained = records[4]
            # Independent interpretation keeps measurement distinct from the
            # negative prepare result and the unresolved early-death binding.
            if (not records[0]["cycle_dependencies_observed"] or
                    not entry["entry_after_callbacks"] or not entry["post_mutation_parked"] or
                    not entry["post_mutation_before_child_resume"] or
                    missing["birth_binding"] != "unresolved_after_parent_death" or
                    not missing["parent_terminal_before_event_message"] or missing["child_resumed"] or
                    retained["birth_binding"] != "recorded_kernel_parent_event"):
                raise RuntimeError("native observations do not satisfy the stated fixed-case experiment")
            report["status"] = "measured"
            report["measurement_completed"] = True
            report["findings"] = {
                "prepare_spanning_owner_only_model_has_dependency_cycle": True,
                "syscall_entry_model_completed_this_fixture": True,
                "recorded_birth_survived_parent_death_in_this_fixture": True,
                "binding_after_pre_record_parent_death": "unresolved",
            }
            exit_code = 0
        elif returned == 2 and cleanup and not timed_out and records and records[-1]["status"] == "blocked":
            report["status"] = "blocked"
            exit_code = 2
        else:
            report["error"] = "native experiment did not complete its required observations"
        if production != {
            relative: {"sha256": digest(root / relative), "bytes": (root / relative).stat().st_size}
            for relative in SOURCES
        } or local_sources != {
            name: {"sha256": digest(here / name), "bytes": (here / name).stat().st_size}
            for name in local_sources
        }:
            raise RuntimeError("source inputs changed during the native experiment")
    except Exception as error:
        report["status"] = "failed"
        report["measurement_completed"] = False
        report["error"] = str(error)
        exit_code = 1
    write_json(work / "report.json", report)
    print(json.dumps({"status": report["status"], "measurement_completed": report["measurement_completed"],
                      "report": str(work / "report.json")}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
