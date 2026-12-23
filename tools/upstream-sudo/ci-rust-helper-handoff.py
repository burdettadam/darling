#!/usr/bin/env python3
"""Same-run Rust native helper build proof experiment; no guest or acceptance state."""
import argparse
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("helper_vm", HERE / "composefs-backing/vm-run.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)
require = api.require
NAMES = ("composefs-probe", api.MOUNT_HELPER)
HEADER_MAX = 2 * 1024 * 1024

def identity(work, *, vm_work=False):
    require(os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and os.getuid() != 0 and
            os.environ.get("GITHUB_REPOSITORY") == api.REPOSITORY, "ordinary hosted runner required")
    sha = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    require(sha == os.environ["GITHUB_SHA"] and re.fullmatch("[0-9]+", run) and
            re.fullmatch("[0-9]+", attempt), "source/attempt differs")
    if vm_work:
        require((os.environ.get("GITHUB_REF"), os.environ.get("GITHUB_WORKFLOW")) in
                ((api.COMBINED_HANDOFF_REF, api.COMBINED_HANDOFF_WORKFLOW),
                 (api.MANAGED_EXEC_REF, api.MANAGED_EXEC_WORKFLOW)), "invalid selected helper cohort")
    prefix = "composefs-vm" if vm_work else "rust-helpers"
    require(work == Path(os.environ["RUNNER_TEMP"]) / f"{prefix}-{run}-{attempt}" and
            work.resolve() == work, "invalid helper work root")
    return {"sha": sha, "run": run, "attempt": attempt, "work": str(work)}

def sources():
    return api.source_inventory(ROOT, authority=True, server_startup=True, initial_macho=True, retained_memory=True)

def tools():
    cargo, rustc = (Path(subprocess.check_output(
        [str(Path.home() / ".cargo/bin/rustup"), "which", "--toolchain", api.RUST_VERSION, name],
        text=True).strip()).resolve(strict=True) for name in ("cargo", "rustc"))
    inventory = api.tool_inventory(cargo, rustc, authority=True)
    # A native compile receipt is not a host VM receipt. In particular uname
    # includes the ephemeral runner hostname; QEMU and guest utilities are
    # independently qualified where they are used, not by Rust artifact reuse.
    result = {name: inventory[name] for name in
              ("rust", "gcc", "cc", "ar", "pkg-config", "ldd", "authority_compilers")}
    for name in ("ld", "as"):
        path = Path("/usr/bin/" + name).resolve(strict=True)
        result[name] = {"path": str(path), "sha256": api.file_digest(path)}
    # Capture installed compiler, linker, headers and native-library versions;
    # static OpenSSL archive bytes are additionally checked by link_inputs.
    result["build_packages"] = subprocess.check_output(
        ["/usr/bin/dpkg-query", "-W", "-f=${binary:Package}\\t${Version}\\n",
         "gcc", "g++", "binutils", "libc6", "libc6-dev", "linux-libc-dev",
         "libssl-dev", "libjitterentropy3-dev", "pkg-config"],
        text=True, timeout=15)
    sysroot = Path(subprocess.check_output([str(rustc), "--print", "sysroot"], text=True).strip())
    result["rust_libraries"] = {str(path.relative_to(sysroot)): api.file_digest(path)
        for path in sorted((sysroot / "lib").rglob("*"))
        if path.is_file() and path.suffix in (".rlib", ".rmeta", ".so", ".a")}
    require(bool(result["rust_libraries"]), "missing Rust sysroot libraries")
    return result

def different_fields(expected, actual):
    return sorted(key for key in set(expected) | set(actual)
                  if expected.get(key) != actual.get(key))

def link_inputs(commands):
    link = api.openssl_static_link(commands)
    rows = {}
    for token in link["rustc_args"]:
        if not token.startswith("static:+verbatim="):
            continue
        name = token.removeprefix("static:+verbatim=")
        path = Path(subprocess.check_output(["/usr/bin/gcc", "-print-file-name=" + name],
                                           text=True, timeout=15).strip()).resolve(strict=True)
        require(path.is_file() and path.name == name, "static archive identity differs")
        rows[name] = {"path": str(path), "sha256": api.file_digest(path)}
    require(len(rows) > 0, "missing OpenSSL link inputs")
    return link, rows

def reference(raw):
    return {"bytes": len(raw), "sha256": api.sha256(raw)}

def pack(work, archive, header, raw):
    require(set(raw) == set(NAMES), "helper membership differs")
    encoded = api.encoded(header)
    require(len(encoded) <= HEADER_MAX, "helper receipt exceeds bound")
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        for name, data, mode in (("handoff.json", encoded, 0o444), *((n, raw[n], 0o555) for n in NAMES)):
            member = tarfile.TarInfo(name)
            member.mode, member.size = mode, len(data)
            tar.addfile(member, io.BytesIO(data))

def unpack(archive, bound):
    require(archive.stat().st_size <= HEADER_MAX + 2 * api.MAX_PROBE, "helper archive exceeds bound")
    with tarfile.open(archive, "r:gz") as tar:
        first = tar.next()
        require(first is not None and first.name == "handoff.json" and first.isfile() and
                not first.islnk() and first.mode == 0o444 and first.size <= HEADER_MAX, "invalid helper header")
        header = json.loads(tar.extractfile(first).read())
        require(set(header) == {"format", "identity", "sources", "tools", "build", "static_inputs", "binaries"} and
                header["format"] == 1 and header["identity"] == bound and set(header["binaries"]) == set(NAMES),
                "helper source/attempt binding differs")
        raw = {}
        while (member := tar.next()) is not None:
            require(member.name in NAMES and member.name not in raw and member.isfile() and not member.islnk() and
                    member.mode == 0o555 and 0 < member.size <= api.MAX_PROBE, "invalid helper member")
            data = tar.extractfile(member).read()
            require(reference(data) == header["binaries"][member.name] and data.startswith(b"\x7fELF"),
                    "helper bytes or ELF identity differs")
            raw[member.name] = data
        require(set(raw) == set(NAMES), "missing helper files")
    return header, raw

def produce(work, archive, bound):
    before, toolset = sources(), tools()
    commands = api.shared.Commands(work)
    link, static = link_inputs(commands)
    start = time.monotonic()
    # Non-null consumer selects the same static mount helper used by production.
    build, digest = api.compile_probe(ROOT, work, commands, toolset, work / "authority-consumer")
    print(f"CI_RUST_HELPER build_seconds={time.monotonic()-start:.3f}", flush=True)
    raw = {name: api.read_file(work / name, api.MAX_PROBE) for name in NAMES}
    require(api.sha256(raw[NAMES[0]]) == digest and
            build["mount_helper"]["openssl_link"] == link and
            api.static_helper_elf(raw[NAMES[1]]) == build["mount_helper"]["elf"] and
            sources() == before and tools() == toolset and link_inputs(commands) == (link, static),
            "native helper inputs changed")
    header = {"format": 1, "identity": bound, "sources": before, "tools": toolset, "build": build,
              "static_inputs": static, "binaries": {name: reference(data) for name, data in raw.items()}}
    pack(work, archive, header, raw)
    print(f"CI_RUST_HELPER archive_bytes={archive.stat().st_size}", flush=True)

def restore(work, archive, bound, *, commands=None, crate_origin=None, expected_compilers=None):
    start_restore = time.monotonic()
    header, raw = unpack(archive, bound)
    before, toolset = sources(), tools()
    require(header["sources"] == before,
            "helper source fields differ: " + ", ".join(different_fields(header["sources"], before)))
    require(expected_compilers is None or expected_compilers == toolset["rust"], "VM compiler identity differs")
    commands = commands if commands is not None else api.shared.Commands(work)
    mismatch = different_fields(header["tools"], toolset)
    if mismatch:
        # Never use bytes compiled with a different relevant toolchain. Build
        # locally, report this separately from a successful reuse benchmark.
        print("CI_RUST_HELPER fresh_fallback=tool_mismatch fields=" + ",".join(mismatch), flush=True)
        start = time.monotonic()
        build, digest = api.compile_probe(ROOT, work, commands, toolset, work / "authority-consumer",
                                         crate_origin=crate_origin)
        require(sources() == before and tools() == toolset, "fallback inputs changed")
        print(f"CI_RUST_HELPER fallback_build_seconds={time.monotonic()-start:.3f}", flush=True)
        return build, digest, False
    link, static = link_inputs(commands)
    if header["static_inputs"] != static:
        print("CI_RUST_HELPER fresh_fallback=static_mismatch fields=" +
              ",".join(different_fields(header["static_inputs"], static)), flush=True)
        build, digest = api.compile_probe(ROOT, work, commands, toolset, work / "authority-consumer",
                                         crate_origin=crate_origin)
        require(sources() == before and tools() == toolset, "fallback inputs changed")
        return build, digest, False
    build = header["build"]
    manifest = ROOT / api.MODULE / "probe/Cargo.toml"
    directory, patch, receipt = api.dependency.stage(HERE / "composefs-backing", work, commands)
    config = api.dependency.cargo_config(directory, work)
    cargo, rustc = (toolset["rust"][name]["path"] for name in ("cargo", "rustc"))
    environment = ["/usr/bin/env", "CARGO_HOME=" + str(work / "cargo-home"),
                   "CARGO_TARGET_DIR=" + str(work / "cargo-target"), "RUSTC=" + rustc]
    if crate_origin is not None:
        api.seed_locked_crates(manifest.parent / "Cargo.lock", crate_origin, work / "cargo-home")
    _, metadata, _ = commands.run("independently resolve locked Rust dependency graph", environment +
        [cargo, "metadata", "--locked", "--format-version", "1", "--manifest-path", str(manifest),
         "--config", str(config)], 180)
    expected = {"rust_version": api.RUST_VERSION, "upstream_rev": api.UPSTREAM_REV,
        "lockfile_sha256": api.file_digest(manifest.parent / "Cargo.lock"), "default_features": False, "features": [],
        "resolved_composefs": api.dependency.resolved_packages(json.loads(metadata), directory),
        "erofs_source_fd_required": True, "proc_source_fallback": False, "dependency_patch": receipt,
        "dependency_graph_sha256": api.sha256(metadata), "compilers": toolset["rust"],
        "mount_helper": {**api.HELPER_BUILD, "elf": api.static_helper_elf(raw[NAMES[1]]), "openssl_link": link}}
    api.dependency.validate_receipt(receipt, HERE / "composefs-backing", before, api.MODULE)
    require(build == expected and sources() == before and tools() == toolset and
            api.dependency.inspect(directory, patch, patched=True) ==
            {key: receipt[key] for key in ("source_digest", "tracked_files", "source_bytes")},
            "independent locked build proof differs")
    for name, data in raw.items():
        with (work / name).open("xb") as output:
            output.write(data)
        (work / name).chmod(0o555)
    print("CI_RUST_HELPER source/tool/lock/static-link/ELF proof passed", flush=True)
    print(f"CI_RUST_HELPER verified_restore_seconds={time.monotonic()-start_restore:.3f}", flush=True)
    return build, api.sha256(raw[NAMES[0]]), True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("produce", "restore"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--vm-work", action="store_true")
    a = parser.parse_args()
    bound = identity(a.work, vm_work=a.vm_work)
    if a.vm_work:
        require(a.mode == "produce" and a.work.is_dir() and
                a.work.stat().st_uid == os.getuid(), "VM work must be the existing ordinary producer root")
    else:
        a.work.mkdir(mode=0o700)
    start = time.monotonic()
    (produce if a.mode == "produce" else restore)(a.work, a.archive, bound)
    print(f"CI_RUST_HELPER {a.mode}_seconds={time.monotonic()-start:.3f}", flush=True)

if __name__ == "__main__":
    main()
