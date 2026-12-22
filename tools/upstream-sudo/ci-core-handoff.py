#!/usr/bin/env python3
"""Same-run selected core handoff, using the production initial-Mach-O manifest."""
import argparse
import importlib.util
import hashlib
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

# An archive carries exactly two same-run profiles. Identical rows are stored once;
# each consumer independently reconstructs and validates only its own complete tree.
PROFILES = ("selected-fork", "selected-child-exec")
PAIR_LIMIT = 2 * MAX_ARCHIVE
PAIR_HEADER = 2 * MAX_HEADER

def pair_rows(headers, bound):
    require(set(headers) == set(PROFILES), "incorrect paired profile set")
    by_profile = {}
    for profile in PROFILES:
        h = headers[profile]
        require(set(h) == {"binding", "core", "runtime"} and
                h["binding"] == {**bound, "profile": profile}, "paired run/source binding differs")
        by_profile[profile] = entries(h["core"], h["runtime"], h["binding"])
    a, b = (by_profile[p] for p in PROFILES)
    shared = {name for name in a.keys() & b.keys() if a[name] == b[name]}
    require("runtime" in shared and headers[PROFILES[0]]["runtime"] ==
            headers[PROFILES[1]]["runtime"], "paired runtime manifests differ")
    require(all(name in shared for name in a if name.startswith("runtime/")),
            "paired runtime content differs")
    members = {}
    for name in shared:
        members["common/" + name] = (name, a[name], PROFILES)
    for profile, rows in by_profile.items():
        for name in rows.keys() - shared:
            members[profile + "/" + name] = (name, rows[name], (profile,))
    require(sum(row.get("bytes", 0) for _, row, _ in members.values()) <= PAIR_LIMIT,
            "paired archive exceeds budget")
    return by_profile, members

def pair_inputs(root, child, bound):
    roots = dict(zip(PROFILES, (root, child)))
    headers = {}
    for profile, source in roots.items():
        core = json.loads(contract.read_regular(source / "core-build-receipt.json", contract.MAX_RECEIPT))
        manifest = json.loads(contract.read_regular(source / "runtime-manifest.json", contract.MAX_INVENTORY))
        identity = {**bound, "profile": profile}
        verify(source, entries(core, manifest, identity), core, manifest)
        headers[profile] = {"binding": identity, "core": core, "runtime": manifest}
    by_profile, members = pair_rows(headers, bound)
    return roots, headers, by_profile, members

def package_pair(root, child, archive, bound):
    roots, headers, by_profile, members = pair_inputs(root, child, bound)
    header = contract.encoded({"format": 2, "kind": "paired-selected-core-inputs-only", "profiles": headers})
    require(len(header) <= PAIR_HEADER, "paired header exceeds budget")
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        info = tarfile.TarInfo("handoff.json"); info.mode = 0o444; info.size = len(header)
        tar.addfile(info, io.BytesIO(header))
        for member, (name, row, profiles) in sorted(members.items()):
            # Never encode archive hardlinks; each member has an independent receipt.
            tar.inodes.clear()
            tar.add(roots[profiles[0]] / name, arcname=member, recursive=False)
    print(f"CI_CORE_PAIR archive_bytes={archive.stat().st_size} entries={len(members)} "
          f"deduplicated_entries={sum(map(len, by_profile.values())) - len(members)}", flush=True)

def restore_pair(archive, root, bound):
    require(bound["profile"] in PROFILES and archive.stat().st_size <= PAIR_LIMIT,
            "invalid paired archive or profile")
    root.mkdir(mode=0o755)
    with tarfile.open(archive, "r:gz") as tar:
        first = tar.next()
        require(first is not None and first.name == "handoff.json" and first.isfile()
                and first.size <= PAIR_HEADER, "missing bounded paired header")
        header = json.loads(tar.extractfile(first).read())
        require(set(header) == {"format", "kind", "profiles"} and header["format"] == 2
                and header["kind"] == "paired-selected-core-inputs-only", "wrong paired format")
        headers = header["profiles"]
        by_profile, members = pair_rows(headers, bound)
        profile = bound["profile"]
        rows = by_profile[profile]
        for name, row in sorted(rows.items(), key=lambda item: (item[0].count("/"), item[0])):
            if row["kind"] == "directory":
                (root / name).mkdir(mode=0o755)
        seen = set()
        while (member := tar.next()) is not None:
            require(member.name in members and member.name not in seen, "unexpected or duplicate paired member")
            name, row, profiles = members[member.name]
            selected = profile in profiles
            if row["kind"] == "directory":
                require(member.isdir() and member.mode == row["mode"] and member.size == 0, "unsafe directory")
            elif row["kind"] == "symlink":
                require(member.issym() and member.linkname == row["target"] and member.size == 0, "unsafe link")
            else:
                require(member.isfile() and not member.islnk() and member.mode == row["mode"]
                        and member.size == row["bytes"], "unsafe paired file")
                with tar.extractfile(member) as source:
                    if selected:
                        with (root / name).open("xb") as output:
                            shutil.copyfileobj(source, output, 1024 * 1024)
                        (root / name).chmod(row["mode"])
                    else:
                        digest = hashlib.sha256()
                        while block := source.read(1024 * 1024):
                            digest.update(block)
                        require(digest.hexdigest() == row["sha256"], "unselected profile bytes differ")
            seen.add(member.name)
        require(seen == set(members), "missing paired archive entries")
        for name, row in rows.items():
            if row["kind"] == "symlink":
                (root / name).symlink_to(row["target"])
        for name, row in sorted(rows.items(), key=lambda item: -item[0].count("/")):
            if row["kind"] == "directory":
                (root / name).chmod(row["mode"])
    h = headers[bound["profile"]]
    verify(root, rows, h["core"], h["runtime"])
    print(f"CI_CORE_PAIR verified_profile={bound['profile']} verified_entries={len(rows)}", flush=True)

def package_split(root, child, directory, bound):
    roots, headers, by_profile, members = pair_inputs(root, child, bound)
    directory.mkdir(mode=0o700)
    sizes = {}
    for part in ("common", *PROFILES):
        archive = directory / (part + ".tar.gz")
        header = contract.encoded({"format": 3, "kind": "split-selected-core-inputs-only",
                                   "part": part, "profiles": headers})
        require(len(header) <= PAIR_HEADER, "split header exceeds budget")
        with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
            info = tarfile.TarInfo("handoff.json"); info.mode = 0o444; info.size = len(header)
            tar.addfile(info, io.BytesIO(header))
            for member, (name, row, profiles) in sorted(members.items()):
                if member.startswith(part + "/"):
                    tar.inodes.clear()
                    tar.add(roots[profiles[0]] / name, arcname=member, recursive=False)
        sizes[part] = archive.stat().st_size
        print(f"CI_CORE_SPLIT part={part} archive_bytes={sizes[part]}", flush=True)
    print(f"CI_CORE_SPLIT upload_bytes={sum(sizes.values())} "
          f"deduplicated_entries={sum(map(len, by_profile.values()))-len(members)}", flush=True)

def split_header(tar, part):
    first = tar.next()
    require(first is not None and first.name == "handoff.json" and first.isfile()
            and first.size <= PAIR_HEADER, "missing bounded split header")
    header = json.loads(tar.extractfile(first).read())
    require(set(header) == {"format", "kind", "part", "profiles"} and header["format"] == 3
            and header["kind"] == "split-selected-core-inputs-only" and header["part"] == part,
            "wrong split format or part")
    return header["profiles"]

def restore_split(common, overlay, root, bound):
    profile = bound["profile"]
    require(profile in PROFILES and common.stat().st_size + overlay.stat().st_size <= PAIR_LIMIT,
            "invalid split archive or profile")
    root.mkdir(mode=0o755)
    with tarfile.open(common, "r:gz") as shared, tarfile.open(overlay, "r:gz") as local:
        headers = split_header(shared, "common")
        require(split_header(local, profile) == headers, "split profile receipt differs")
        by_profile, members = pair_rows(headers, bound)
        rows = by_profile[profile]
        for name, row in sorted(rows.items(), key=lambda item: (item[0].count("/"), item[0])):
            if row["kind"] == "directory":
                (root / name).mkdir(mode=0o755)
        for part, tar in (("common", shared), (profile, local)):
            expected = {key for key in members if key.startswith(part + "/")}
            seen = set()
            while (member := tar.next()) is not None:
                require(member.name in expected and member.name not in seen, "unexpected or duplicate split member")
                name, row, profiles = members[member.name]
                require(profile in profiles, "split member is not for selected profile")
                if row["kind"] == "directory":
                    require(member.isdir() and member.mode == row["mode"] and member.size == 0, "unsafe directory")
                elif row["kind"] == "symlink":
                    require(member.issym() and member.linkname == row["target"] and member.size == 0, "unsafe link")
                else:
                    require(member.isfile() and not member.islnk() and member.mode == row["mode"]
                            and member.size == row["bytes"], "unsafe split file")
                    with tar.extractfile(member) as source, (root / name).open("xb") as output:
                        shutil.copyfileobj(source, output, 1024 * 1024)
                    (root / name).chmod(row["mode"])
                seen.add(member.name)
            require(seen == expected, "missing split archive entries")
        for name, row in rows.items():
            if row["kind"] == "symlink":
                (root / name).symlink_to(row["target"])
        for name, row in sorted(rows.items(), key=lambda item: -item[0].count("/")):
            if row["kind"] == "directory":
                (root / name).chmod(row["mode"])
    h = headers[profile]
    verify(root, rows, h["core"], h["runtime"])
    print(f"CI_CORE_SPLIT verified_profile={profile} verified_entries={len(rows)} "
          f"download_bytes={common.stat().st_size + overlay.stat().st_size}", flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("package", "restore", "package-pair", "restore-pair", "package-split", "restore-split"))
    p.add_argument("--profile", choices=("selected-fork", "selected-child-exec"), default="selected-fork")
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--child-root", type=Path)
    p.add_argument("--common-archive", type=Path)
    p.add_argument("--archive", type=Path, required=True)
    a = p.parse_args()
    start = time.monotonic()
    identity = binding(a.profile)
    require((a.child_root is not None) == (a.mode in ("package-pair", "package-split")), "child root requires pair packaging")
    require((a.common_archive is not None) == (a.mode == "restore-split"), "common archive requires split restoration")
    if a.mode == "package-split":
        require(a.profile == PROFILES[0], "split producer must use selected-fork binding")
        package_split(a.root, a.child_root, a.archive, identity)
    elif a.mode == "restore-split":
        restore_split(a.common_archive, a.archive, a.root, identity)
    elif a.mode == "package-pair":
        require(a.profile == PROFILES[0], "pair producer must use selected-fork binding")
        package_pair(a.root, a.child_root, a.archive, identity)
    elif a.mode == "restore-pair":
        restore_pair(a.archive, a.root, identity)
    elif a.mode == "package":
        package(a.root, a.archive, identity)
    else:
        restore(a.archive, a.root, identity)
    print(f"CI_CORE_HANDOFF {a.mode}_seconds={time.monotonic()-start:.3f}", flush=True)

if __name__ == "__main__":
    main()
