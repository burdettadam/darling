#!/usr/bin/env python3
"""Compile and run the owned-child feasibility probe; preserve its raw result."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cc", default=os.environ.get("CC_FOR_BUILD", "cc"))
    args = parser.parse_args()
    source = Path(__file__).with_name("probe.c").resolve()
    driver = Path(__file__).resolve()
    if args.output.exists():
        parser.error("output already exists; preserve the earlier receipt")
    receipt = {
        "schema": 1,
        "scope": "owned-child ordinary anonymous memory only",
        "runtime_qualified": False,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "driver_sha256": hashlib.sha256(driver.read_bytes()).hexdigest(),
    }
    with tempfile.TemporaryDirectory(prefix="retained-memory-") as directory:
        program = Path(directory) / "probe"
        command = shlex.split(args.cc) + ["-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                                       str(source), "-o", str(program)]
        compiled = subprocess.run(command, capture_output=True, text=True, timeout=30)
        receipt["compile"] = {"command": command, "returncode": compiled.returncode,
                              "stdout": compiled.stdout, "stderr": compiled.stderr}
        result = 1
        if compiled.returncode == 0:
            child = subprocess.Popen([str(program)], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, start_new_session=True)
            try:
                stdout, stderr = child.communicate(timeout=30)
                result = child.returncode
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                stdout, stderr = child.communicate()
                result = 124
            receipt["execution"] = {"returncode": result, "stdout": stdout, "stderr": stderr}
            try:
                receipt["observation"] = json.loads(stdout)
            except json.JSONDecodeError:
                receipt["observation_error"] = "probe did not emit one JSON observation"
                result = 1 if result == 0 else result
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    observation = receipt.get("observation", {})
    print(json.dumps({"receipt": str(args.output.resolve()), "returncode": result,
                      "result": observation.get("result", "fixture_failure"),
                      "runtime_qualified": False}, sort_keys=True))
    return result


if __name__ == "__main__":
    raise SystemExit(main())
