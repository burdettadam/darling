#!/usr/bin/env python3
"""Transport a bounded real native VM runtime closure, not guest state or results."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

receipt_api = load("artifact_receipt", HERE / "ci-build-artifacts.py")
FIXED = {"native-payload", "authority-consumer", "probe-runtime.json", "runtime-inventory.json"}
LIB = re.compile(r"probe-runtime/[A-Za-z0-9_.+-]+")
MAX_RECEIPT = 256 * 1024

def binding():
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.getuid() == 0:
        raise ValueError("ordinary hosted runner required")
    source = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    if source != os.environ["GITHUB_SHA"]:
        raise ValueError("checkout differs")
    tools = {}
    for name in ("cc", "c++"):
        path = Path(shutil.which(name)).resolve(strict=True)
        with path.open("rb") as handle:
            tools[name] = hashlib.file_digest(handle, "sha256").hexdigest()
        tools[name + "-version"] = subprocess.check_output([str(path), "--version"], text=True)
    return receipt_api.validate_binding(source, os.environ["GITHUB_RUN_ID"] + ":" +
        os.environ["GITHUB_RUN_ATTEMPT"], "vm-native-runtime", hashlib.sha256(
        json.dumps(tools, sort_keys=True).encode()).hexdigest())

def validate_names(names):
    names = set(names)
    if not FIXED <= names or len(names) > 36 or any(
            name not in FIXED and not LIB.fullmatch(name) for name in names):
        raise ValueError("runtime payload names differ")
    if "probe-runtime/ld-linux-x86-64.so.2" not in names:
        raise ValueError("runtime loader missing")

def pack(root, archive, bound):
    names = [path.relative_to(root).as_posix() for path in root.rglob("*") if not path.is_dir()]
    validate_names(names)
    receipt = receipt_api.receipt(root, names, bound)
    raw = json.dumps(receipt, sort_keys=True).encode()
    if len(raw) > MAX_RECEIPT:
        raise ValueError("receipt exceeds limit")
    import io
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        meta = tarfile.TarInfo("receipt.json")
        meta.size = len(raw)
        meta.mode = 0o444
        tar.addfile(meta, io.BytesIO(raw))
        for name in sorted(names):
            tar.add(root / name, arcname=name, recursive=False)
    print("CI_VM_TRANSPORT pack bytes=" + str(archive.stat().st_size), flush=True)

def unpack(archive, root, bound):
    # Never use tar.extract: no traversal, link, special file, owner or privileged mode.
    if archive.stat().st_size > receipt_api.MAX_TOTAL:
        raise ValueError("archive exceeds limit")
    root.mkdir(mode=0o700)
    with tarfile.open(archive, "r:gz") as tar:
        first = tar.next()
        if first is None or first.name != "receipt.json" or not first.isfile() or first.size > MAX_RECEIPT:
            raise ValueError("missing bounded receipt")
        receipt = json.loads(tar.extractfile(first).read())
        files = receipt["files"]
        if receipt != {"format": 1, "kind": "ci-build-inputs-only", "binding": bound, "files": files}:
            raise ValueError("artifact source, run or toolchain differs")
        validate_names(files)
        total = 0
        for name, item in files.items():
            if (set(item) != {"bytes", "sha256", "mode"} or type(item["bytes"]) is not int or
                    not 0 <= item["bytes"] <= receipt_api.MAX_FILE or
                    not re.fullmatch("[0-9a-f]{64}", item["sha256"]) or
                    item["mode"] not in (0o444, 0o555, 0o644, 0o755)):
                raise ValueError("invalid file receipt")
            total += item["bytes"]
        if total > receipt_api.MAX_TOTAL:
            raise ValueError("artifact exceeds bound")
        seen = set()
        while (member := tar.next()) is not None:
            name = member.name
            if (name not in files or name in seen or not member.isfile() or
                    member.size != files[name]["bytes"] or member.mode != files[name]["mode"]):
                raise ValueError("unexpected, duplicate or unsafe archive member")
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            target.chmod(files[name]["mode"])
            seen.add(name)
        if seen != set(files) or receipt_api.receipt(root, list(files), bound) != receipt:
            raise ValueError("runtime artifact verification failed")
    inventory = json.loads((root / "runtime-inventory.json").read_text())
    if set(inventory) != {name.split("/")[1] for name in files if name.startswith("probe-runtime/")}:
        raise ValueError("runtime inventory differs")
    for name, item in inventory.items():
        row = files["probe-runtime/" + name]
        if row["sha256"] != item["sha256"] or row["bytes"] != item["bytes"]:
            raise ValueError("runtime library bytes differ")
    print("CI_VM_TRANSPORT verified files=" + str(len(files)) + " bytes=" + str(total), flush=True)

def build(work):
    vm = load("composefs_vm_runtime", HERE / "composefs-backing/vm-run.py")
    work.mkdir(mode=0o700)
    payload = work / "native-payload"
    authority = work / "authority-consumer"
    subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(HERE / "erofs-backing/payload.c"), "-o", str(payload)], check=True)
    subprocess.run(["sh", str(ROOT / "src/external/darlingserver/tests/build-composefs-authority.sh"),
                    str(authority)], check=True)
    subprocess.run([str(authority), "--ordinary-refusal"], check=True)
    # The command receipts remain outside the transported closure.
    commands_dir = work.parent / "runtime-commands"
    commands_dir.mkdir(mode=0o700)
    inventory, _ = vm.pack_runtime(payload, work, vm.shared.Commands(commands_dir), (authority,))
    vm.runtime_sources_stable(inventory)
    (work / "runtime-inventory.json").write_text(json.dumps(inventory, sort_keys=True))
    payload.chmod(0o555)
    authority.chmod(0o555)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "restore"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    bound = binding()
    start = time.monotonic()
    if args.mode == "build":
        build(args.root)
        print(f"CI_VM_TRANSPORT build_seconds={time.monotonic()-start:.3f}", flush=True)
        start = time.monotonic()
        pack(args.root, args.archive, bound)
    else:
        unpack(args.archive, args.root, bound)
    print(f"CI_VM_TRANSPORT {args.mode}_package_seconds={time.monotonic()-start:.3f}", flush=True)

if __name__ == "__main__":
    main()
