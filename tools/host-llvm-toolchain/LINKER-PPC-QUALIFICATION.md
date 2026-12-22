# Candidate linker and PowerPC lipo compatibility gates

Neither candidate changes normal production selection. Keep Darling's pinned
ld64 and the GCC cross-toolchain lipo unless separately qualified for the
actual guest and packaging build.

## PowerPC slice replacement

LLVM 19's published
[llvm-lipo command guide](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/docs/CommandGuide/llvm-lipo.rst)
documents `-replace` rather than the cctools `-remove` workflow. The existing
merge contract is to replace an old PPC slice, keeping every other slice
unchanged. A qualified tool can implement that operation directly.

From the normal host tool qualification build, run:

```sh
python3 tools/host-llvm-toolchain/qualify-ppc-lipo.py \
  --lipo "$PWD/build-host-llvm/misc/lipo" \
  --cmake "$(command -v cmake)" --mode replace
python3 tools/host-llvm-toolchain/qualify-ppc-lipo.py \
  --lipo "$PWD/build-host-llvm/misc/lipo" \
  --cmake "$(command -v cmake)" --mode rebuild
```

The test drives the actual CMake merge script, with synthetic PowerPC
big-endian and x86/arm64 Mach-O objects. It checks slice bytes rather than just
architecture names; errors must leave the prior output intact. This also tests
adding a slice, replacing the PPC-only input, and repeating a replacement.

Host qualification #8 (job 157324048081)
observed that LLVM 21.1.8 direct `-replace ppc` rejected the synthetic PPC
replacement even though both observed architecture names were ppc. The
direct replacement fixture remains separate and unqualified. The rebuild
candidate deliberately instead extracts each non-PPC slice using `-thin`
and joins those exact slices with the replacement using `-create`; it never
automatically retries a failed `-replace`.

To try a candidate in an actual PPC build, explicitly select
`-DDARLING_PPC_LIPO=/absolute/path/to/llvm-lipo` and exactly one of
`-DDARLING_PPC_LIPO_REPLACE=ON` or `-DDARLING_PPC_LIPO_REBUILD=ON`.
Both default to OFF. The legacy remove/create route remains available. A
full PPC guest build with its existing slice, metadata, re-export and
runtime contract tests still needs to pass before promotion.

## Mach-O LLD

Install the distribution's matching LLD package if it is not already present,
alongside the Clang, LLVM tools (including llvm-nm) and LLVM development
package used by the existing host qualification build. LLD is an optional
qualification dependency, not a new production build requirement.

```sh
python3 tools/host-llvm-toolchain/test-linker-qualification.py
python3 tools/host-llvm-toolchain/qualify-linker.py \
  --build build-host-llvm \
  --clang "$(command -v clang)" \
  --linker "$PWD/build-host-llvm/ld64/x86_64-apple-darwin-ld" \
  --lld "$(command -v ld64.lld)" \
  --nm "$(command -v llvm-nm)" \
  --report linker-qualification.json
```

The script compares both linkers on x86_64, arm64 and i386, including indexed
archive symbol extraction, dylib metadata, startup-file relocatable linking,
library re-export and first-pass `-dylib_file` path remapping (as used by
`cmake/use_ld64.cmake`), and undefined-symbol refusal. It explicitly requires
that the unmapped dependency control fail: a linker silently ignoring the
remapping flag does not qualify.

Host qualification #8 observed that LLVM 21.1.8 lacked relocatable linking
(`-r` and `-keep_private_externs`), first-pass dependency remapping
(`-dylib_file`), and i386 architecture support. Undefined-symbol rejection
now specifically requires the intended missing-symbol diagnostic: an
unsupported architecture does not qualify as an undefined-symbol refusal.

Each fixture must work with the retained linker before its candidate result
counts as evidence. Exit 1 is an unqualified baseline, exit 2 an unqualified
candidate with a valid baseline, and exit 0 qualifies only this fixture
matrix. Preserve the complete JSON result. In particular, a passing 64-bit
simple link is not evidence for i386, legacy PowerPC linking, production
first-pass dependency cycles, guest execution, or package acceptance.

Use the existing standard public GitHub-hosted runner workflow for live
qualification; no paid runner is required. Keep any exploratory candidate
failure separate from the already validated mixed host-tool gate. It must
not be treated as a pass or enable either candidate.

## Provenance

Original synthetic Mach-O headers, fixture source, and test orchestration;
published LLVM 19.1.7 lipo command guide and
[Mach-O LLD guide](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/lld/docs/MachO/index.rst);
Darling's existing PPC merge script, host qualification build, and public
linker invocation contracts. No private Apple code or binaries were used.
