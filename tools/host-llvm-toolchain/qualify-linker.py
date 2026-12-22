#!/usr/bin/env python3
"""Compare Mach-O LLD with Darling's pinned ld64 on synthetic inputs.

Exit 0 only if every baseline and candidate case passes; exit 1 if the
baseline is unqualified and 2 if LLD fails at least one baseline-proven case.
This standalone gate does not select LLD for production or certify guest ABI.
"""
import argparse
import json
import pathlib
import re
import subprocess
import tempfile
import time


ARCHES = ("x86_64", "arm64", "i386")
CASES = ("archive_dylib", "relocatable", "reexport_remap", "unresolved_symbol")


class QualificationFailure(Exception):
    pass


class Fixture:
    def __init__(self, args, root, arch, linker):
        self.args = args
        self.root = root
        self.arch = arch
        self.linker = linker
        self.os_version = "11.0" if arch == "arm64" else "10.15"
        self.root.mkdir(parents=True)

    def command(self, *argv, fails=False, error_pattern=None):
        argv = [str(arg) for arg in argv]
        try:
            process = subprocess.run(argv, cwd=self.root, capture_output=True,
                                     text=True, errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise QualificationFailure(f"{argv!r}: {error}") from error
        # A signal or timeout is never an expected rejection.
        good = process.returncode > 0 if fails else process.returncode == 0
        if fails and error_pattern:
            good = good and re.search(error_pattern, process.stdout + "\n" + process.stderr) is not None
        if not good:
            raise QualificationFailure(
                f"{argv!r}: exit {process.returncode}; expected "
                f"{'positive error status' if fails else 'success'}; "
                f"required diagnostic={error_pattern!r}; stdout={process.stdout[-4000:]!r}; stderr={process.stderr[-4000:]!r}")
        return process.stdout

    def require(self, condition, diagnostic):
        if not condition:
            raise QualificationFailure(diagnostic)

    def compile(self, name, source):
        path = self.root / f"{name}.c"
        path.write_text(source)
        output = path.with_suffix(".o")
        self.command(self.args.clang, "-target", f"{self.arch}-apple-macos{self.os_version}",
                     "-fno-stack-protector", "-c", path, "-o", output)
        return output

    def link(self, *flags, output, fails=False, error_pattern=None):
        self.command(self.linker, "-arch", self.arch, "-platform_version",
                     "macos", self.os_version, self.os_version,
                     *flags, "-o", output, fails=fails, error_pattern=error_pattern)
        if not fails:
            self.require(output.is_file() and output.stat().st_size,
                         f"linker returned success without output: {output}")
            self.command(self.args.lipo, output, "-verify_arch", self.arch)

    def inspect(self, *flags, image):
        return self.command(self.args.otool, *flags, image)

    def defined(self, image, symbol):
        symbols = self.command(self.args.nm, "--defined-only", "--extern-only", image)
        self.require(any(line.split() and line.split()[-1] == symbol
                         for line in symbols.splitlines()),
                     f"missing exported definition {symbol!r}")

    def archive_dylib(self):
        # Test the linker against the retained production cctools archiver,
        # rather than making the result depend on a new archive backend.
        obj = self.compile("value", "int fixture_value(void) { return 42; }\n")
        archive = self.root / "source.a"
        self.command(self.args.ar, "qc", archive, obj)
        self.command(self.args.ranlib, archive)
        image = self.root / "libfixture.dylib"
        self.link("-dylib", "-Z", "-install_name", "@rpath/libfixture.dylib",
                  "-compatibility_version", "1.2", "-current_version", "3.4.5",
                  "-headerpad_max_install_names", "-rpath", "/usr/lib/darling",
                  "-u", "_fixture_value", archive, output=image)
        ids = self.inspect("-D", image=image)
        self.require("@rpath/libfixture.dylib" in ids.splitlines(), "wrong dylib ID")
        loads = self.inspect("-l", image=image)
        for fragment in ("LC_ID_DYLIB", "LC_RPATH", "/usr/lib/darling",
                         "compatibility version 1.2.0", "current version 3.4.5"):
            self.require(fragment in loads, f"missing metadata: {fragment}")
        self.defined(image, "_fixture_value")

    def relocatable(self):
        # The retained linker is also used to join relocatable startup files.
        obj = self.compile("startup", "int fixture_startup = 7;\n")
        image = self.root / "combined.o"
        self.link("-r", "-keep_private_externs", obj, output=image)
        header = self.inspect("-hv", image=image)
        self.require("OBJECT" in header, f"expected relocatable Mach-O, got {header}")
        self.defined(image, "_fixture_startup")

    def reexport_remap(self):
        # Exercise the first-pass library routing used by cmake/use_ld64.cmake.
        # The dependency's install name deliberately does not exist on the host.
        install = "/__darling_linker_fixture__/libdependency.dylib"
        leaf = self.root / "leaf-original.dylib"
        leaf_obj = self.compile("leaf", "int leaf_value = 7;\n")
        self.link("-dylib", "-Z", "-install_name", install, leaf_obj, output=leaf)
        umbrella = self.root / "libumbrella.dylib"
        umbrella_obj = self.compile("umbrella", "int umbrella_value = 11;\n")
        self.link("-dylib", "-Z", "-install_name", "@rpath/libumbrella.dylib",
                  "-reexport_library", leaf, umbrella_obj, output=umbrella)
        loads = self.inspect("-l", image=umbrella)
        self.require("LC_REEXPORT_DYLIB" in loads and install in loads,
                     "umbrella is missing its reexport")
        hidden_dir = self.root / "firstpass"
        hidden_dir.mkdir()
        mapped = hidden_dir / "leaf-firstpass.dylib"
        leaf.rename(mapped)
        # A data relocation needs no dyld_stub_binder or external SDK.
        use_obj = self.compile("use", "extern int leaf_value; int *fixture_ref = &leaf_value;\n")
        # Baseline and LLD must both demonstrate that the remap is meaningful.
        # A linker silently ignoring -dylib_file cannot pass this negative control.
        self.link("-dylib", "-Z", use_obj, umbrella,
                  output=self.root / "unmapped.dylib", fails=True)
        consumer = self.root / "libconsumer.dylib"
        self.link("-dylib", "-Z", "-dylib_file", f"{install}:{mapped}", use_obj,
                  umbrella, output=consumer)
        self.require("@rpath/libumbrella.dylib" in self.inspect("-L", image=consumer),
                     "consumer did not record umbrella dependency")
        self.defined(consumer, "_fixture_ref")

    def unresolved_symbol(self):
        obj = self.compile("unresolved", "extern int missing_value; int *fixture_ref = &missing_value;\n")
        # LLVM 21.1.8 rejects i386 before reading symbols. That is not a
        # successful undefined-symbol refusal: require the intended diagnostic.
        self.link("-dylib", "-Z", "-undefined", "error", obj,
                  output=self.root / "unresolved.dylib", fails=True,
                  error_pattern=r"(?is)undefined symbols?.*?\b_missing_value\b")


def run_case(args, root, backend, arch, case, linker):
    started = time.monotonic()
    try:
        fixture = Fixture(args, root / backend / arch / case, arch, linker)
        getattr(fixture, case)()
    except QualificationFailure as error:
        result = {"passed": False, "diagnostic": str(error)}
    else:
        result = {"passed": True}
    return dict(result, backend=backend, arch=arch, case=case,
                seconds=round(time.monotonic() - started, 3))


def summarize(results):
    baseline_ok = all(item["passed"] for item in results if item["backend"] == "ld64")
    candidate_ok = all(item["passed"] for item in results if item["backend"] == "lld")
    # Requiring completeness prevents a missing test or backend being interpreted
    # as a pass (including all([])).
    expected = {(backend, arch, case) for backend in ("ld64", "lld")
                for arch in ARCHES for case in CASES}
    observed = {(r["backend"], r["arch"], r["case"]) for r in results}
    if expected != observed or len(results) != len(expected):
        return 1
    return 0 if baseline_ok and candidate_ok else 1 if not baseline_ok else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=pathlib.Path, required=True)
    parser.add_argument("--clang", type=pathlib.Path, required=True)
    parser.add_argument("--linker", type=pathlib.Path, required=True)
    parser.add_argument("--lld", type=pathlib.Path, required=True)
    parser.add_argument("--nm", type=pathlib.Path, required=True)
    parser.add_argument("--report", type=pathlib.Path)
    args = parser.parse_args()
    # Do not resolve executable symlinks: ld64.lld dispatches via argv[0].
    for name in ("build", "clang", "linker", "lld", "nm"):
        setattr(args, name, getattr(args, name).absolute())
    args.lipo = args.build / "misc/lipo"
    args.otool = args.build / "misc/x86_64-apple-darwin-otool"
    args.ar = args.build / "ar/x86_64-apple-darwin-ar"
    args.ranlib = args.build / "ar/x86_64-apple-darwin-ranlib"
    for name in ("clang", "linker", "lld", "nm", "lipo", "otool", "ar", "ranlib"):
        if not getattr(args, name).is_file():
            parser.error(f"missing executable {name}: {getattr(args, name)}")
    with tempfile.TemporaryDirectory(prefix="darling-linker-") as tmp:
        root = pathlib.Path(tmp)
        results = [run_case(args, root, backend, arch, case, linker)
                   for backend, linker in (("ld64", args.linker), ("lld", args.lld))
                   for arch in ARCHES for case in CASES]
    status = summarize(results)
    report = {"status": ("qualified" if status == 0 else
                         "baseline-unqualified" if status == 1 else "candidate-unqualified"),
              "results": results}
    output = json.dumps(report, indent=2)
    print(output)
    if args.report:
        args.report.write_text(output + "\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
