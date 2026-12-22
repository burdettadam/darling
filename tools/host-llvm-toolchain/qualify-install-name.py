#!/usr/bin/env python3
"""Opt-in qualification of an LLVM install-name editor; never select it here.

Build synthetic inputs with the retained linker and use the retained cctools
editor as a positive control. A candidate edits independent copies, so a
failure cannot be retried on the same object or affect the control. A passing
result is host evidence only (not full CLI, packaging or sudo acceptance).

Contract: https://llvm.org/docs/CommandGuide/llvm-install-name-tool.html
"""
import argparse
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

import qualify

OLD_ID = "@rpath/libfixture.dylib"
OLD_DEP = "@rpath/libdependency.dylib"
NEW_ID = "/usr/lib/libfixture.dylib"
NEW_DEP = "/usr/lib/libdependency.dylib"
FIRST_RPATH = "/usr/lib"
SECOND_RPATH = "/opt/fixture/lib"


def command_failure(editor, path, *options):
    """Require a clean diagnostic refusal and byte-for-byte unchanged input."""
    original = path.read_bytes()
    result = subprocess.run(
        [str(editor), *options, str(path)], cwd=path.parent,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
    )
    if path.read_bytes() != original:
        raise AssertionError("failed editor invocation modified its input")
    if result.returncode <= 0:
        raise AssertionError(
            f"expected a normal nonzero error, got {result.returncode}: "
            f"{result.stderr!r}"
        )


def command_edit(editor, path, *options):
    """Never retry an edit that failed, and distinguish refusal from mutation."""
    original = path.read_bytes()
    result = subprocess.run([str(editor), *options, str(path)], cwd=path.parent,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if result.returncode == 0:
        return
    if path.read_bytes() != original:
        raise AssertionError(f"failed edit changed the input (exit {result.returncode})")
    if result.returncode < 0:
        raise AssertionError(f"editor terminated by signal {-result.returncode}; input retained")
    raise AssertionError(f"edit refused (exit {result.returncode}, input unchanged): {result.stderr!r}")


def fixture(q, arch, split):
    """Generate a dylib with data fixups, a dependency and sufficient padding."""
    target = f"{arch}-apple-macos10.15"
    common = ("-dylib", "-arch", arch,
              "-platform_version", "macos", "10.15", "10.15")
    dep_source = q.file(f"{arch}-dep.c", b"int shared_value = 42;\n")
    dep_obj = q.root / f"{arch}-dep.o"
    dependency = q.root / f"{arch}-dependency.dylib"
    q.call(qualify.ARGS.clang, "-target", target, "-c", dep_source, "-o", dep_obj)
    q.call(qualify.ARGS.linker, *common, "-install_name", OLD_DEP,
           dep_obj, "-o", dependency)
    source = q.file(f"{arch}-fixture.c",
                    b"extern int shared_value; int *external = &shared_value;\n"
                    b"int local_value = 17; int *local = &local_value;\n")
    obj = q.root / f"{arch}-fixture.o"
    result = q.root / f"{arch}-fixture.dylib"
    q.call(qualify.ARGS.clang, "-target", target, "-c", source, "-o", obj)
    options = ("-add_split_seg_info",) if split else ()
    q.call(qualify.ARGS.linker, *common, *options, "-headerpad_max_install_names",
           "-install_name", OLD_ID, obj, dependency, "-o", result)
    return result


def inspect_slices(q, path, arches, split_arches, expected_id, expected_dep,
                   expected_rpath, absent_rpath):
    """Inspect each architecture through qualified LLVM tools.

    Reuse the existing test-only Mach-O split-info observation helper rather
    than introducing another binary parser or modifying load commands.
    """
    metadata = {}
    actual_arches = q.call(q.tool("lipo"), "-archs", path).decode().split()
    q.assertEqual(sorted(actual_arches), sorted(arches))
    for arch in arches:
        thin = path
        if len(arches) > 1:
            thin = q.root / f"inspect-{arch}.dylib"
            thin.unlink(missing_ok=True)
            q.call(q.tool("lipo"), "-thin", arch, path, "-output", thin)
        q.call(q.tool("lipo"), thin, "-verify_arch", arch)
        inspect = q.tool("otool")
        q.assertIn(expected_id.encode(), q.call(inspect, "-D", thin))
        deps = q.call(inspect, "-L", thin)
        q.assertIn(expected_dep.encode(), deps)
        if expected_dep == NEW_DEP:
            q.assertNotIn(OLD_DEP.encode(), deps)
        if expected_id == NEW_ID:
            q.assertNotIn(OLD_ID.encode(), q.call(inspect, "-D", thin))
        commands = q.call(inspect, "-l", thin)
        if expected_rpath is not None:
            q.assertIn(f"path {expected_rpath} ".encode(), commands)
        if absent_rpath is not None:
            q.assertNotIn(f"path {absent_rpath} ".encode(), commands)
        uuid = q.call(qualify.ARGS.build / "getuuid", thin)
        q.assertTrue(uuid, f"fixture {arch} has no UUID")
        payload = q.split_info_payload(thin) if arch in split_arches else None
        # Segment-split records describe positions in the existing image.
        # Equal payload bytes alone are insufficient if an edit moves sections.
        # Compare addresses, section ordering and sizes through llvm-otool;
        # allow linkedit file offsets/sizes to change as names grow.
        layout_keys = {b"segname", b"sectname", b"vmaddr", b"addr", b"size"}
        layout = tuple(line.strip().split(None, 1)
                       for line in commands.splitlines()
                       if line.strip().split() and
                       line.strip().split()[0] in layout_keys)
        q.assertTrue(any(field[0] == b"sectname" for field in layout),
                     f"fixture {arch} has no inspected section layout")
        metadata[arch] = (uuid, payload, layout)
    return metadata


def exercise_edits(q, editor, path, arches, split_arches, expected):
    """Apply documented combined and individual operations, checking every edit."""
    command_edit(editor, path, "-id", NEW_ID, "-change", OLD_DEP, NEW_DEP,
                 "-add_rpath", FIRST_RPATH)
    q.assertEqual(inspect_slices(q, path, arches, split_arches, NEW_ID, NEW_DEP,
                                 FIRST_RPATH, SECOND_RPATH), expected)
    command_edit(editor, path, "-rpath", FIRST_RPATH, SECOND_RPATH)
    q.assertEqual(inspect_slices(q, path, arches, split_arches, NEW_ID, NEW_DEP,
                                 SECOND_RPATH, FIRST_RPATH), expected)
    command_edit(editor, path, "-delete_rpath", SECOND_RPATH)
    q.assertEqual(inspect_slices(q, path, arches, split_arches, NEW_ID, NEW_DEP,
                                 None, SECOND_RPATH), expected)


def qualify_editor(q, candidate):
    x86 = fixture(q, "x86_64", split=True)
    arm = fixture(q, "arm64", split=False)
    fat = q.root / "universal-fixture.dylib"
    q.call(q.tool("lipo"), "-create", x86, arm, "-output", fat)
    q.call(q.tool("lipo"), fat, "-verify_arch", "x86_64", "arm64")
    retained = q.tool("install_name_tool")
    if candidate.samefile(retained):
        raise AssertionError("candidate resolves to the retained editor, not LLVM")
    cases = (
        ("plain", arm, ("arm64",), ()),
        ("split", x86, ("x86_64",), ("x86_64",)),
        ("universal", fat, ("x86_64", "arm64"), ("x86_64",)),
    )
    failures = []
    for label, original, arches, split_arches in cases:
        reference = inspect_slices(q, original, arches, split_arches, OLD_ID, OLD_DEP,
                                   None, FIRST_RPATH)
        for role, editor in (("retained-control", retained), ("llvm-candidate", candidate)):
            copy = q.root / f"{label}-{role}.dylib"
            shutil.copy2(original, copy)
            try:
                exercise_edits(q, editor, copy, arches, split_arches, reference)
                if role == "llvm-candidate":
                    # These error cases are documented for the LLVM editor.
                    # Check failure atomicity; never fall back on a modified file.
                    command_failure(candidate, copy, "-delete_rpath", FIRST_RPATH)
                    q.call(candidate, "-add_rpath", FIRST_RPATH, copy)
                    command_failure(candidate, copy, "-add_rpath", FIRST_RPATH)
                    q.assertEqual(inspect_slices(q, copy, arches, split_arches,
                                                 NEW_ID, NEW_DEP, FIRST_RPATH, SECOND_RPATH),
                                  reference)
            except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
                failures.append(f"{label}/{role}: {exc}")
                print(f"{label}/{role}: NOT qualified: {exc}", file=sys.stderr)
            else:
                print(f"{label}/{role}: passed")
    invalid = q.file("invalid-macho", b"not a Mach-O object\n")
    try:
        command_failure(candidate, invalid, "-id", NEW_ID)
    except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
        failures.append(f"invalid/llvm-candidate: {exc}")
    if failures:
        raise AssertionError(f"{len(failures)} independent case(s) failed: " + "; ".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=pathlib.Path, required=True)
    parser.add_argument("--clang", type=pathlib.Path, required=True)
    parser.add_argument("--linker", type=pathlib.Path, required=True)
    parser.add_argument("--editor", type=pathlib.Path, required=True,
                        help="explicit llvm-install-name-tool executable")
    args = parser.parse_args()
    args.build = args.build.absolute()
    args.clang = args.clang.absolute()
    args.linker = args.linker.absolute()
    # Preserve executable basename for the llvm-objcopy multicall dispatch.
    args.editor = args.editor.absolute()
    qualify.ARGS = args
    q = qualify.Qualification()
    q.setUp()
    try:
        if not args.editor.is_file() or not os.access(args.editor, os.X_OK):
            raise AssertionError(f"LLVM candidate is not executable: {args.editor}")
        # Read the tool identity without canonicalizing the invocation path.
        digest = hashlib.sha256(args.editor.read_bytes()).hexdigest()
        version = q.call(args.editor, "--version").decode(errors="replace").strip()
        print(f"LLVM candidate: {args.editor}\nsha256: {digest}\n{version}")
        qualify_editor(q, args.editor)
    except (AssertionError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"LLVM install-name replacement NOT qualified: {exc}", file=sys.stderr)
        return 1
    finally:
        q.doCleanups()
    print("LLVM install-name replacement host qualification passed; "
          "production selection and sudo acceptance are unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
