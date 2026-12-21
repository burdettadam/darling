#!/usr/bin/env python3
"""Qualify the actual darling-dmg raw constructors with the native adapter."""
import argparse
import errno
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
f = runpy.run_path(str(HERE / "qualify-partitions.py"))
gpt, apm, check = f["gpt"], f["apm"], f["check"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dmg-source", type=Path)
    p.add_argument("--snapshot", action="store_true", help="compile and test the guest snapshot bridge with the Linux ABI")
    p.add_argument("--guest-binary", type=Path, help="run the actual linked Mach-O qualification executable")
    p.add_argument("--cflags")
    p.add_argument("--libs")
    args = p.parse_args()
    if not args.guest_binary and not args.dmg_source:
        p.error("--dmg-source or --guest-binary is required")
    src = args.dmg_source.resolve() / "src" if args.dmg_source else None

    def flags(value, kind):
        return shlex.split(value if value is not None else subprocess.check_output(
            ["pkg-config", kind, "blkid"], text=True))

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if args.guest_binary:
            binary = args.guest_binary.resolve()
            prefix = ["timeout", "-s", "KILL", "120", "darling", "shell"]
        else:
            binary = work / "integrated"
            bridge = ("GuestPartitionMap", "PartitionSnapshot") if args.snapshot else ("NativePartitionMap",)
            macro = "DARLING_DMG_GUEST_BLKID" if args.snapshot else "DARLING_DMG_NATIVE_BLKID"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O2",
                            "-D_FILE_OFFSET_BITS=64", "-D" + macro,
                            "-I", src, *flags(args.cflags, "--cflags"),
                            HERE / "test-integrated-partitions.cpp",
                            *[src / (name + ".cpp") for name in
                              (*bridge, "native-partitions", "GPTDisk",
                               "AppleDisk", "FileReader", "Reader", "SubReader")],
                            "-o", binary, *flags(args.libs, "--libs")], check=True)
            prefix = [binary]

        if not args.guest_binary:
            # Missing-source errors must be distinguishable from malformed
            # partition rejection and must never emit partition rows.
            missing = work / "missing-source.img"
            failure = subprocess.run([binary, missing], capture_output=True)
            check(failure.returncode == 2 and not failure.stdout and
                  failure.stderr == f"open image read-only (errno={errno.ENOENT})\n".encode(),
                  f"missing image diagnostic differs: {failure}")
            print("PASS integrated missing image transport diagnostic")

        def read(path, expected=None, reject=False):
            image = "/Volumes/SystemRoot" + str(path) if args.guest_binary else str(path)
            routes = (("host-path", "guest-copy", "guest-readonly") if args.guest_binary else
                      ("local", "local-readonly") if args.snapshot else ("local",))
            for route in routes:
                if args.guest_binary:
                    guest = "/Volumes/SystemRoot" + str(binary)
                    status, output = work / "guest.status", work / "guest.out"
                    status.unlink(missing_ok=True)
                    output.unlink(missing_ok=True)
                    q = shlex.quote
                    setup = ""
                    argument = q(image)
                    if route in ("guest-copy", "guest-readonly"):
                        setup = ("d=$(mktemp -d) || exit 90; trap 'rm -rf \"$d\"' EXIT; "
                                 f'cp {q(image)} "$d/image" || exit 91; ')
                        argument = '"$d/image"'
                        if route == "guest-readonly":
                            setup += 'chmod 444 "$d/image" || exit 92; '
                            argument += ' --read-only'
                    script = (setup + f"{q(guest)} {argument} >{q('/Volumes/SystemRoot' + str(output))}; "
                              f"echo $? >{q('/Volumes/SystemRoot' + str(status))}")
                    run = subprocess.run([*prefix, "/bin/sh", "-c", script], capture_output=True,
                                         text=True, stdin=subprocess.DEVNULL)
                    check(run.returncode == 0 and status.exists() and output.exists(),
                          f"guest transport failed: {run}")
                    result = subprocess.CompletedProcess(run.args, int(status.read_text()), output.read_text(), run.stderr)
                else:
                    command = [*prefix, image]
                    if route == "local-readonly":
                        path.chmod(0o444)
                        command.append("--read-only")
                    try:
                        result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL)
                    finally:
                        if route == "local-readonly":
                            path.chmod(0o600)
                if reject:
                    check(result.returncode == 1, f"expected rejection: {result}")
                else:
                    check(result.returncode == 0, f"constructor failed: {result}")
                    rows = []
                    for line in result.stdout.splitlines():
                        offset, size, typ, name = line.split("\t")
                        rows.append((int(offset), int(size), bytes.fromhex(typ).decode(),
                                     bytes.fromhex(name).decode()))
                    check(rows == expected, f"unexpected partitions: {rows}")
                print(f"PASS integrated {path.name} ({route})")

        entries = [(0, 64, 256, f["HFS"], "Café"), (4, 512, 512, f["APFS"], "Data")]
        for label, options in [("gpt", {}), ("relocated", {"primary_table": 4}),
                               ("backup", {"corrupt": True, "primary_only": True}),
                               ("4k", {"sector_size": 4096})]:
            path = work / label
            gpt(path, entries, **options)
            sector = options.get("sector_size", 512)
            read(path, [(64*sector, 256*sector, "Apple_HFS", "Café"),
                        (512*sector, 512*sector, "Apple_APFS", "Data")])
        path = work / "invalid"
        gpt(path, entries, corrupt=True)
        read(path, reject=True)
        path = work / "out-of-range"
        gpt(path, [(0, 64, 4096, f["HFS"], "Invalid")])
        read(path, [])
        for block in (512, 2048):
            path = work / f"apm-{block}"
            apm(path, block_size=block)
            read(path, [(block, 63*block, "Apple_partition_map", "Apple"),
                        (64*block, 1024*block, "Apple_HFS", "Classic"),
                        (1088*block, (4096-1088)*block, "Apple_Free", "Free")])
        if args.snapshot or args.guest_binary:
            # Qualify the exact generation-distinct bytes planned for selected
            # authority, first through the existing ordinary guest routes.
            selected = runpy.run_path(str(HERE / "selected-corpus.py"))
            for generation in ("a", "b"):
                for name, (raw, expected) in selected["cases"](generation).items():
                    path = work / (generation + "-" + Path(name).name)
                    path.write_bytes(raw)
                    read(path, expected, reject=expected is None)

                # Run all three parsers in one process, using the same entry
                # point and byte-exact transcript planned for selected authority.
                directory = work / ("selected-" + generation)
                directory.mkdir()
                for name, (raw, _) in selected["cases"](generation).items():
                    path = directory / Path(name).name
                    path.write_bytes(raw)
                    path.chmod(0o444)
                if args.guest_binary:
                    q = shlex.quote
                    status, output = work / "selected.status", work / "selected.out"
                    status.unlink(missing_ok=True)
                    output.unlink(missing_ok=True)
                    setup = "d=$(mktemp -d) || exit 90; trap 'rm -rf \"$d\"' EXIT; "
                    for path in sorted(directory.iterdir()):
                        setup += f'cp {q("/Volumes/SystemRoot" + str(path))} "$d/{path.name}" || exit 91; '
                    script = (setup + 'chmod 444 "$d"/*.img || exit 92; ' +
                              f'{q("/Volumes/SystemRoot" + str(binary))} --selected-corpus-root "$d" '
                              f'>{q("/Volumes/SystemRoot" + str(output))}; '
                              f'echo $? >{q("/Volumes/SystemRoot" + str(status))}')
                    run = subprocess.run([*prefix, "/bin/sh", "-c", script], capture_output=True,
                                         stdin=subprocess.DEVNULL)
                    check(run.returncode == 0 and status.exists() and output.exists(),
                          f"selected corpus guest transport failed: {run}")
                    code, transcript, diagnostic = int(status.read_text()), output.read_bytes(), run.stderr
                else:
                    run = subprocess.run([*prefix, "--selected-corpus-root", directory],
                                         capture_output=True, stdin=subprocess.DEVNULL)
                    code, transcript, diagnostic = run.returncode, run.stdout, run.stderr
                check(code == 0 and not diagnostic, f"selected corpus failed: {code}, {diagnostic!r}")
                check(transcript.endswith(b"\n"), "incomplete selected corpus transcript")
                selected["validate_transcript"](generation, transcript[:-1].split(b"\n"))
                print(f"PASS in-process selected corpus {generation} (read-only; no authority claim)")
                if not args.guest_binary:
                    # A caller must not qualify a writable object as selected
                    # read-only. Prove the denial gate is still enforced and
                    # that the unexpected writable open leaves bytes untouched.
                    writable = directory / "selected-disk-gpt.img"
                    before = writable.read_bytes()
                    writable.chmod(0o600)
                    failure = subprocess.run([binary, writable, "--read-only"], capture_output=True)
                    check(failure.returncode == 6 and not failure.stdout and
                          failure.stderr == b"write-only open unexpectedly succeeded (errno=0)\n" and
                          writable.read_bytes() == before,
                          f"selected writable control did not fail without mutation: {failure}")
                    print(f"PASS in-process selected corpus {generation} writable refusal control")

                    # A controlled missing path fails the in-process selected
                    # corpus without changing the successful or malformed
                    # transcript of the remaining independent images.
                    missing = directory / "selected-disk-gpt.img"
                    missing.unlink()
                    failure = subprocess.run([binary, "--selected-corpus-root", directory],
                                             capture_output=True)
                    lines = failure.stdout.splitlines()
                    diagnostic = f"open image read-only (errno={errno.ENOENT})\n".encode()
                    expected_first = (b"MACH_DISK_PARSER_CASE\tdata/selected-disk-gpt.img\t2\t\t" +
                                      diagnostic.hex().encode())
                    check(failure.returncode == 9 and len(lines) == 3 and lines[0] == expected_first and
                          failure.stderr == (b"FAIL selected disk selected-disk-gpt.img: expected status 0, got 2: " +
                                             diagnostic), f"selected corpus fault diagnostic differs: {failure}")
                    valid = selected["declarations"](generation)
                    for line, (name, wanted) in zip(lines[1:], list(valid.items())[1:]):
                        expected_line = (b"MACH_DISK_PARSER_CASE\t" + name.encode() + b"\t" +
                            str(wanted["returncode"]).encode() + b"\t" + wanted["stdout"].hex().encode() +
                            b"\t" + wanted["stderr"].hex().encode())
                        check(line == expected_line, "independent parser result changed after source failure")
                    print(f"PASS in-process selected corpus {generation} source failure control")



if __name__ == "__main__":
    main()
