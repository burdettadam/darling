#!/usr/bin/env python3
"""Compare complete catalog bytes for the original and grouped finalizers."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[3]
module = root / "cmake/darling_guest_metadata.cmake"

def literal(value):
    value = str(value)
    equals = ""
    # Match the canonical declaration helper: a closing delimiter can
    # straddle the value and the first bytes of its terminator.
    while "]" + equals + "]" in value + "]" + equals:
        equals += "="
    return "[" + equals + "[" + value + "]" + equals + "]"

# Refuse an accidentally early closing delimiter before invoking CMake.
# Include both complete delimiters and every possible boundary overlap.
for specimen in ("", "]", "]]", "]=]", "]==]", "]==", "]]==]", "raw;quote\"\\]===]",
                 *("]" + "=" * count for count in range(12)),
                 *("]" + "=" * count + "]" for count in range(12))):
    quoted = literal(specimen)
    opening_end = quoted.index("[", 1)
    delimiter = "]" + quoted[1:opening_end] + "]"
    assert quoted.index(delimiter, opening_end + 1) == opening_end + 1 + len(specimen)


def configure(source, build, grouping):
    started = time.monotonic()
    result = subprocess.run(
        ["cmake", "-S", str(source), "-B", str(build),
         "-DDARLING_CI_METADATA_SINGLE_PASS=" + grouping],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120,
    )
    seconds = time.monotonic() - started
    print(f"CI_METADATA_GROUPING {grouping} configure_seconds={seconds:.3f}", flush=True)
    return result

def files(build):
    catalog = build / "guest-metadata"
    return {path.name: path.read_bytes() for path in catalog.iterdir() if path.is_file()}

def source_text(records):
    lines = ["cmake_minimum_required(VERSION 3.13)", "project(grouping_fixture NONE)",
             "include(" + literal(module) + ")"]
    for path, component, kind, target in records:
        command = ("darling_declare_guest_metadata(PATH " + literal(path)
                   + " COMPONENT " + literal(component) + " TYPE " + kind
                   + " UID 0 GID 0 MODE 0644")
        if target is not None:
            command += " TARGET " + literal(target)
        lines.append(command + ")")
    lines.append("darling_install_guest_metadata_declarations()")
    return "\n".join(lines) + "\n"

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    source = work / "src"
    source.mkdir()
    components = ["a", "a+", "A", "core"] + [f"component{i:02d}" for i in range(12)]
    # Reverse declaration order deliberately: output ordering is by path hash,
    # not declaration order. Include raw JSON/CMake delimiters as data.
    records = [(f"fixture/{i:05d}", components[i % len(components)], "file", None)
               for i in reversed(range(2048))]
    records += [("special/semicolon;quote\"slash\\]===]", "a+", "symlink",
                 'relative;target"\\]===]'),
                ("special/dir", "a", "directory", None)]
    (source / "CMakeLists.txt").write_text(source_text(records))
    results = {}
    for mode in ("OFF", "ON"):
        result = configure(source, work / mode, mode)
        assert result.returncode == 0, result.stdout
        results[mode] = files(work / mode)
    assert results["OFF"] == results["ON"], "catalog or manifest bytes differ"
    observed = {}
    catalogs = results["ON"]
    for component in components:
        data = json.loads(catalogs[component + ".json"])
        assert data["component"] == component
        for record in data["entries"]:
            assert record["path"] not in observed
            observed[record["path"]] = (component, record["type"], record.get("target"))
    assert observed == {path: (component, kind, target) for path, component, kind, target in records}
    manifest = catalogs["generation.manifest"].decode()
    assert manifest == "darling-guest-metadata-generation 1\n" + "".join(
        f"{hashlib.sha256(catalogs[name]).hexdigest()} {name}\n"
        for name in sorted(catalogs) if name.endswith(".json"))
    # Retain the same catalog-count refusal in both modes.
    (source / "CMakeLists.txt").write_text(source_text([
        (f"overflow/{i}", f"component{i}", "file", None) for i in range(129)]))
    for mode in ("OFF", "ON"):
        result = configure(source, work / ("overflow-" + mode), mode)
        assert result.returncode != 0
        assert "at most 128 component catalogs" in result.stdout, result.stdout
print("Exact catalog/generation parity and component-limit refusal passed")
