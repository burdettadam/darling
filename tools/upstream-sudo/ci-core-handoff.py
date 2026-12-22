#!/usr/bin/env python3
"""Same-run selected core handoff, using the production initial-Mach-O manifest."""
import argparse
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("initial_macho_contract", HERE / "initial-macho/contract.py")
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)
require = contract.require
MAX_ARCHIVE = contract.MAX_RUNTIME + 3 * contract.MAX_INVENTORY
MAX_HEADER = 2 * contract.MAX_INVENTORY

def binding(profile):
    require(profile in ('selected-fork', 'selected-child-exec'), 'invalid handoff profile')
    require(os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and os.getuid() != 0,
            "ordinary hosted runner required")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    source = git("rev-parse", "HEAD")
    require(source == os.environ["GITHUB_SHA"], "checkout differs")
    links = {}
    for name in ("darlingserver", "xnu"):
        fields = git("ls-tree", "HEAD", "src/external/" + name).split()
        require(len(fields) == 4 and fields[:2] == ["160000", "commit"], "missing exact gitlink")
        links[name] = fields[2]
    return {"root_commit": source, "server_commit": links["darlingserver"], "xnu_commit": links["xnu"],
            "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
            "profile": profile}

def entries(core, manifest, bound):
    require(bound["profile"] in ("selected-fork", "selected-child-exec") and
            all(core.get(key) == bound[key] for key in ("root_commit", "server_commit", "xnu_commit"))
            and core.get("format") == 1 and core.get("kind") == "darling-initial-macho-core-build"
            and core.get("status") == "completed" and core.get("stubs") is False
            and core.get("macho_guest_executed") is False and core.get("selected_fork") is True
            and ((core.get("selected_child_exec") is True) == (bound["profile"] == "selected-child-exec"))
            and not any(key in core for key in ("sudo_version", "visudo_parser", "disk_image_generation",
                                                "ordinary_replacement")),
            "not an exact fresh selected core receipt")
    contract.validate_manifest(manifest)
    require(contract.reference(contract.encoded(manifest)) == core["runtime_manifest"],
            "runtime manifest differs from core receipt")
    require(core["mldr"] == {key: manifest["entries"][contract.MLDR][key] for key in ("bytes", "sha256")},
            "packaged guest loader differs")
    stages = core["mldr_stages"]
    require(stages["built"] == stages["installed"] and stages["packaged"] == core["mldr"],
            "unmatched host and guest loader stages")
    for key in ("core_inventory", "native_runtime", "runtime_manifest"):
        contract.validate_reference(core[key], contract.MAX_INVENTORY)
    rows = {"runtime": {"kind": "directory", "mode": 0o755},
            "images": {"kind": "directory", "mode": 0o755}}
    for name, row in manifest["entries"].items():
        rows["runtime/" + name] = row
    require(set(core["images"]) == set(contract.image_names(core)), "image set differs")
    files = {"core-build-receipt.json": (0o644, contract.reference(contract.encoded(core))),
             "core-build-inventory.json": (0o644, core["core_inventory"]),
             "runtime-manifest.json": (0o644, core["runtime_manifest"]),
             "native-runtime.json": (0o644, core["native_runtime"]),
             "mldr-native-build": (0o555, stages["built"])}
    for name, row in core["images"].items():
        files["images/" + name] = (0o444, row)
    for name, (mode, row) in files.items():
        contract.validate_reference(row, contract.MAX_INVENTORY)
        rows[name] = {"kind": "file", "mode": mode, **row}
    require(sum(row.get("bytes", 0) for row in rows.values()) <= MAX_ARCHIVE, "core exceeds budget")
    return rows

def verify(root, rows, core, manifest):
    require(root.is_dir() and not root.is_symlink(), "invalid core root")
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*")}
    require(actual == set(rows), "unexpected/missing core payload")
    for name, row in rows.items():
        path = root / name
        state = path.lstat()
        if row["kind"] == "symlink":
            require(stat.S_ISLNK(state.st_mode) and os.readlink(path) == row["target"], "link differs")
        else:
            require(stat.S_IMODE(state.st_mode) == row["mode"], "mode differs: " + name)
            if row["kind"] == "directory":
                require(stat.S_ISDIR(state.st_mode), "directory differs")
            elif not name.startswith("runtime/"):
                require(contract.reference(contract.read_regular(path, contract.MAX_INVENTORY)) ==
                        {key: row[key] for key in ("bytes", "sha256")}, "file bytes differ: " + name)
    require(contract.tree_manifest(root / "runtime") == manifest, "production runtime tree differs")
    inventory = contract.read_core_inventory(root / "core-build-inventory.json")
    require(inventory.get("selected_fork") is True and
            (inventory.get("selected_child_exec") is True) == (core.get("selected_child_exec") is True) and
            all(inventory["sources"]["repositories"][path]["commit"] == core[key]
                for path, key in ((".", "root_commit"), ("src/external/darlingserver", "server_commit"),
                                  ("src/external/xnu", "xnu_commit"))) and inventory["mldr_stages"] == core["mldr_stages"],
            "source or loader inventory differs")

def package(root, archive, bound):
    core = json.loads(contract.read_regular(root / "core-build-receipt.json", contract.MAX_RECEIPT))
    manifest = json.loads(contract.read_regular(root / "runtime-manifest.json", contract.MAX_INVENTORY))
    rows = entries(core, manifest, bound)
    verify(root, rows, core, manifest)
    header = contract.encoded({"format": 1, "kind": "selected-core-inputs-only",
                               "binding": bound, "core": core, "runtime": manifest})
    require(len(header) <= MAX_HEADER, "header too large")
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        info = tarfile.TarInfo("handoff.json"); info.mode = 0o444; info.size = len(header)
        tar.addfile(info, io.BytesIO(header))
        for name in sorted(rows):
            tar.add(root / name, arcname=name, recursive=False)
    print(f"CI_CORE_HANDOFF archive_bytes={archive.stat().st_size} entries={len(rows)}", flush=True)

def restore(archive, root, bound):
    require(archive.stat().st_size <= MAX_ARCHIVE, "archive too large")
    root.mkdir(mode=0o755)
    with tarfile.open(archive, "r:gz") as tar:
        first = tar.next()
        require(first is not None and first.name == "handoff.json" and first.isfile()
                and first.size <= MAX_HEADER, "missing bounded header")
        header = json.loads(tar.extractfile(first).read())
        require(set(header) == {"format", "kind", "binding", "core", "runtime"} and
                header["format"] == 1 and header["kind"] == "selected-core-inputs-only"
                and header["binding"] == bound, "run/source binding differs")
        core, manifest = header["core"], header["runtime"]
        rows = entries(core, manifest, bound)
        # Parents validated by production manifest; never materialize archive links
        # until every ordinary file and directory has been written.
        for name, row in sorted(rows.items(), key=lambda item: (item[0].count("/"), item[0])):
            if row["kind"] == "directory":
                (root / name).mkdir(mode=0o755)
        seen = set()
        while (member := tar.next()) is not None:
            name = member.name
            require(name in rows and name not in seen, "unexpected or duplicate archive entry")
            row = rows[name]
            if row["kind"] == "directory":
                require(member.isdir() and member.mode == row["mode"] and member.size == 0, "unsafe directory")
            elif row["kind"] == "symlink":
                require(member.issym() and member.linkname == row["target"] and member.size == 0, "unsafe link")
            else:
                require(member.isfile() and not member.islnk() and member.mode == row["mode"]
                        and member.size == row["bytes"], "unsafe file entry")
                with tar.extractfile(member) as source, (root / name).open("xb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
                (root / name).chmod(row["mode"])
            seen.add(name)
        require(seen == set(rows), "missing archive entries")
        for name, row in rows.items():
            if row["kind"] == "symlink":
                (root / name).symlink_to(row["target"])
        for name, row in sorted(rows.items(), key=lambda item: -item[0].count("/")):
            if row["kind"] == "directory":
                (root / name).chmod(row["mode"])
    verify(root, rows, core, manifest)
    print(f"CI_CORE_HANDOFF verified_entries={len(rows)}", flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("package", "restore"))
    p.add_argument("--profile", choices=("selected-fork", "selected-child-exec"), default="selected-fork")
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--archive", type=Path, required=True)
    a = p.parse_args()
    start = time.monotonic()
    (package if a.mode == "package" else restore)(a.root if a.mode == "package" else a.archive,
             a.archive if a.mode == "package" else a.root, binding(a.profile))
    print(f"CI_CORE_HANDOFF {a.mode}_seconds={time.monotonic()-start:.3f}", flush=True)

if __name__ == "__main__":
    main()
