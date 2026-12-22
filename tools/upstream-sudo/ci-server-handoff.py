#!/usr/bin/env python3
"""Transport a fresh selected Server build's exact verification closure, never VM state."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAX_FILE = 256 * 1024**2
MAX_TOTAL = 512 * 1024**2
MAX_HEADER = 16 * 1024**2
PAYLOAD = ("build-receipt.json", "build-inventory.json", "runtime.json",
           "darlingserver", "server-startup-test", "initial-macho-receipt.json", "initial-macho-test")
EXECUTABLE = {"darlingserver", "server-startup-test", "initial-macho-test"}
BUILD = "server-startup-build/build/"
PREFIX = "server-startup/"
LINKS = {"production": "src/external/darlingserver/CMakeFiles/darlingserver.dir/link.txt",
         "fixture": "CMakeFiles/initial-macho-test.dir/link.txt"}

def require(value, message):
    if not value:
        raise ValueError(message)

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

contract = load("initial_macho_read", HERE / "initial-macho/contract.py")

def identity(work):
    require(os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and os.getuid() != 0,
            "ordinary hosted runner required")
    source = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    require(source == os.environ["GITHUB_SHA"] and re.fullmatch("[0-9]+", run)
            and re.fullmatch("[0-9]+", attempt), "source or attempt differs")
    expected = Path(os.environ["RUNNER_TEMP"]) / f"composefs-vm-{run}-{attempt}"
    require(work == expected and work.resolve() == work, "native proof path differs")
    return {"source": source, "run": run, "attempt": attempt, "profile": "selected-native-server",
            "work": str(work)}

def safe_name(name):
    path = PurePosixPath(name)
    require(name == str(path) and not path.is_absolute() and ".." not in path.parts
            and "." not in path.parts and "\\" not in name and 0 < len(name) < 4096
            and (name in {PREFIX + leaf for leaf in PAYLOAD} or
                 (name.startswith(BUILD) and len(name) > len(BUILD))), "invalid proof member")
    return path

def ref(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def expected_rows(work):
    """Run the existing production verifier, then enumerate the exact proof files it consumes."""
    api = load("selected_server_vm", HERE / "composefs-backing/vm-run.py")
    sources = api.server_build_api().source_inventory(ROOT, initial_macho=True)
    api.verify_server_build(ROOT, work, sources, initial_macho=True, selected_fork=True)
    inv = json.loads(contract.read_regular(work / PREFIX / "build-inventory.json", api.MAX_SERVER_INVENTORY))
    receipt = json.loads(contract.read_regular(work / PREFIX / "build-receipt.json", api.MAX_SERVER_RECEIPT))
    initial = inv["initial_macho"]
    rows = {}
    def add(name, expected=None, mode=0o444):
        safe_name(name)
        path = work / name
        require(path.resolve(strict=True).is_relative_to(work), "proof input leaves build root")
        data = contract.read_regular(path.resolve(strict=True), MAX_FILE)
        actual = ref(data)
        require(expected is None or actual == expected, "bound proof bytes differ: " + name)
        row = {**actual, "mode": mode}
        require(name not in rows or rows[name] == row, "conflicting proof input")
        rows[name] = row
    for name in PAYLOAD:
        add(PREFIX + name, mode=0o555 if name in EXECUTABLE else 0o444)
    for name, row in inv["generated_inputs"].items():
        add(BUILD + name, row)
    for name, row in (("production", receipt["binaries"]["darlingserver"]["built"]),
                      ("fixture", receipt["binaries"]["server-startup-test"]["built"]),
                      ("initial_fixture", initial["fixture"]["built"])):
        path = Path(inv["configuration"]["target_summary"][name])
        require(path.is_relative_to(work / BUILD), "built executable outside proof root")
        add(path.relative_to(work).as_posix(), row, 0o555)
    for proof in (initial["native_deallocation_link"], initial["native_submission_link"]):
        for name, row in proof["objects"].items():
            add(BUILD + row["path"], {key: row[key] for key in ("bytes", "sha256")})
        for label, path in LINKS.items():
            add(BUILD + path, proof["link_commands"][label])
    add(BUILD + "compile_commands.json")
    validate_rows(rows)
    return rows

def validate_rows(rows):
    require(isinstance(rows, dict) and 0 < len(rows) <= 30000, "proof entry count exceeds bound")
    total = 0
    for name, row in rows.items():
        safe_name(name)
        require(set(row) == {"bytes", "sha256", "mode"} and type(row["bytes"]) is int
                and 0 <= row["bytes"] <= MAX_FILE and re.fullmatch("[0-9a-f]{64}", row["sha256"])
                and row["mode"] in (0o444, 0o555), "invalid proof file reference")
        total += row["bytes"]
    require(total <= MAX_TOTAL, "proof exceeds byte budget")

def write_bundle(work, archive, bound, rows):
    validate_rows(rows)
    raw = json.dumps({"format": 1, "kind": "native-server-build-inputs-only",
                      "binding": bound, "files": rows}, sort_keys=True).encode()
    require(len(raw) <= MAX_HEADER, "proof receipt too large")
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        info = tarfile.TarInfo("proof.json"); info.mode = 0o444; info.size = len(raw)
        tar.addfile(info, io.BytesIO(raw))
        for name, row in sorted(rows.items()):
            data = contract.read_regular((work / name).resolve(strict=True), MAX_FILE)
            require(ref(data) == {key: row[key] for key in ("bytes", "sha256")}, "proof changed during packing")
            info = tarfile.TarInfo(name); info.mode = row["mode"]; info.size = row["bytes"]
            tar.addfile(info, io.BytesIO(data))
    print(f"CI_SERVER_HANDOFF package_entries={len(rows)} archive_bytes={archive.stat().st_size}", flush=True)

def read_bundle(work, archive, bound):
    require(archive.stat().st_size <= MAX_TOTAL, "proof archive exceeds limit")
    for path in (work / PREFIX, work / "server-startup-build"):
        require(not path.exists() and not path.is_symlink(), "proof destination already exists")
    with tarfile.open(archive, "r:gz") as tar:
        first = tar.next()
        require(first is not None and first.name == "proof.json" and first.isfile()
                and first.size <= MAX_HEADER, "missing bounded proof receipt")
        header = json.loads(tar.extractfile(first).read())
        require(set(header) == {"format", "kind", "binding", "files"} and header["format"] == 1
                and header["kind"] == "native-server-build-inputs-only"
                and header["binding"] == bound, "proof source/attempt differs")
        rows = header["files"]; validate_rows(rows)
        seen = set()
        while (member := tar.next()) is not None:
            name = member.name
            require(name in rows and name not in seen and member.isfile()
                    and not member.islnk(), "unexpected or unsafe proof member")
            row = rows[name]
            require(member.size == row["bytes"] and member.mode == row["mode"], "proof size or mode differs")
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as source, path.open("xb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            path.chmod(row["mode"])
            require(ref(contract.read_regular(path, MAX_FILE)) ==
                    {key: row[key] for key in ("bytes", "sha256")}, "restored proof bytes differ")
            seen.add(name)
        require(seen == set(rows), "missing proof members")
    print(f"CI_SERVER_HANDOFF restored_entries={len(rows)}", flush=True)
    return rows

def package(work, archive, bound):
    write_bundle(work, archive, bound, expected_rows(work))

def restore(work, archive, bound):
    rows = read_bundle(work, archive, bound)
    require(expected_rows(work) == rows, "native verification closure differs")
    print("CI_SERVER_HANDOFF production source/tool/ELF verification passed", flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("package", "restore"))
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--archive", type=Path, required=True)
    a = p.parse_args()
    bound = identity(a.work)
    if a.mode == "restore":
        a.work.mkdir(mode=0o700)
    start = time.monotonic()
    (package if a.mode == "package" else restore)(a.work, a.archive, bound)
    print(f"CI_SERVER_HANDOFF {a.mode}_seconds={time.monotonic()-start:.3f}", flush=True)

if __name__ == "__main__":
    main()
