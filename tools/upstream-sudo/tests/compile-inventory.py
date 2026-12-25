#!/usr/bin/env python3
"""Check compile inventory against a fresh synthetic graph, without building."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

path = Path(__file__).resolve().parent.parent / "ci-compile-inventory.py"
spec = importlib.util.spec_from_file_location("compile_inventory", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    source = root / "source"
    build = root / "build"
    source.mkdir()
    build.mkdir()
    rows = []

    def row(target, flags=(), *, filename="src/external/demo/test.cpp", complete=True,
            response=False, forwarded=False, output_override=None, symlink=False):
        output = f"CMakeFiles/{target}.dir/test.cpp.o"
        obj = build / output
        if complete:
            obj.parent.mkdir(parents=True, exist_ok=True)
            if symlink:
                obj.symlink_to(source / "real.o")
            else:
                obj.touch()
        args = ["clang++", *flags, "-o", output, "-MF", output + ".d", "-MT", output]
        if response:
            args.append("@opaque.flags")
        if forwarded:
            args.extend(["-Xclang", "-o"])
        args.extend(["-c", str(source / filename)])
        item = {"directory": str(build), "file": str(source / filename), "arguments": args}
        if output_override is not None:
            item["output"] = output_override
        rows.append(item)
        return item

    first = row("first", ["-O2"])
    row("second", ["-O2"])
    rows.append(dict(first))
    row("different", ["-O0"])
    row("missing", ["-O2"], complete=False)
    row("response", ["-O2"], response=True)
    row("forwarded", ["-O2"], forwarded=True)
    row("mismatch", ["-O2"], output_override="other.o")
    (source / "real.o").touch()
    row("symlink", ["-O2"], symlink=True)
    stats, components, candidates = module.inventory(rows, str(source), str(build))
    assert stats["entries"] == 9
    assert stats["completed_outputs"] == 4, stats
    assert stats["duplicate_database_rows"] == 1, stats
    assert stats["unparsed"] == 2, stats
    assert stats["unparsed_opaque_response"] == 1
    assert stats["unparsed_output_mismatch"] == 1
    assert stats["not_completed_build_output"] == 2, stats
    assert stats["distinct_sources"] == 1
    assert stats["different_signatures_same_source"] == 1
    assert stats["cross_target_candidate_groups"] == 1
    assert stats["potential_duplicate_outputs"] == 1
    assert components == [("src/external/demo", 4)]
    assert candidates[0]["targets"] == ["CMakeFiles/first.dir", "CMakeFiles/second.dir"]
    # CMake Makefile records can use top-build-relative output fields.
    subdir = build / "subdir"
    subdir.mkdir()
    rsp = subdir / "flags.rsp"
    rsp.write_text("-I/usr/include -DTEST=1")
    rel = {"directory": str(subdir), "file": str(source / "one.c"),
           "command": "clang @flags.rsp -o CMakeFiles/one.dir/one.o -c " + str(source / "one.c"),
           "output": "subdir/CMakeFiles/one.dir/one.o"}
    parsed, reason = module.normalize(rel, str(build))
    assert reason is None and parsed[-1] == str(subdir / "CMakeFiles/one.dir/one.o")
    assert parsed[2][1].startswith("@sha256:")
    # The public CLI uses the same tested classification.
    (build / "compile_commands.json").write_text(json.dumps(rows))
    result = subprocess.run([sys.executable, "-I", "-B", str(path), "--build", str(build),
                             "--source", str(source)], capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    header = next(line for line in result.stdout.splitlines() if line.startswith("CI_FULL_COMPILE_INVENTORY "))
    assert json.loads(header.split(" ", 1)[1]) == stats
print("Compile inventory: distinct flags, outputs, forwarded arguments and incomplete/opaque rows verified")
