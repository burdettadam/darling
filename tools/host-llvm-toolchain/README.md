# Host LLVM consolidation

## Selection and boundaries

- `getuuid` and `elfdep` share LLVM Object's Mach-O parser, including universal
  slices. Their command names, UUID formatting, exit status for absent UUIDs,
  first matching ELF dependency and optional/required output remain the same.
  Malformed, truncated and unterminated inputs now fail without partial output.
- Host `lipo` selects LLVM by default; `llvm-otool` is exposed for inspection.
  Keep the existing cctools host install-name editor for all inputs: LLVM's
  editor passed synthetic fixtures but rejected a load command in the full
  Swift prebuilt build. The pinned cctools-port fork skips only legacy host
  lipo, retaining `stuff` for `ranlib` and the editor. Old mixed-backend tool
  caches are rejected and must be rebuilt. No guest executable or linker is
  switched.
- **Archive migration is not ready for production.** LLVM 19.1.7 correctly
  creates and indexes thin Darwin archives; lipo can assemble them into a fat
  archive. In contrast, feeding a fat object to `llvm-ar qc` followed by
  `llvm-ranlib` gives an ordinary archive containing a fat object member. The
  retained ld64 rejects this input. Legacy ranlib partitions the archive into
  separate indexed slices, and the same retained linker reads it. This is a
  behavior required by existing multi-architecture static-library build rules.
  Keep the cctools archive tools until those rules and their external submodule
  consumers create one static library per slice, then join the results with
  LLVM lipo. Do not add a new custom Mach-O/archive parser to compensate.
- PowerPC-specific toolchain remains independent (`DARLING_PPC_LIPO`);
  LLVM 19's lipo does not support cctools `-remove`. LLD is not selected for
  production linking. The adapters preserve argv[0] for LLVM multicall tools.
- Cross-built host tools are configured by the separate host compiler and use
  its LLVM package; a prebuilt-tools directory must match the selected backend
  and the host's installed LLVM tool paths. Reconfigure in a fresh build dir
  when changing the backend.

## Host qualification

From the root with the pinned `src/external/cctools-port` submodule initialized
and the distribution's matching Clang, LLVM development package and command
line tools installed:

```sh
cmake -S tools/host-llvm-toolchain -B build-host-llvm \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DDARLING_HOST_LLVM_DIR="$(llvm-config --cmakedir)" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build-host-llvm -j4
python3 tools/host-llvm-toolchain/qualify.py --build build-host-llvm \
  --clang "$(command -v clang)" \
  --linker "$PWD/build-host-llvm/ld64/x86_64-apple-darwin-ld"
```

The harness builds the same pinned ld64, archive tools, and LLVM misc adapters
used by the production build. Test-only thin LLVM archive adapters are isolated
from the cctools archive paths. The generated fixtures cover x86_64, i386,
arm64, fat32/fat64 and synthetic big-endian Mach-O inputs. They use locally
compiled objects and synthetic load commands, not Apple binaries. The tests
also exercise the retained linker and the multiarch Clang driver. The optional
`--baseline` path is a directory containing the old inspectors compiled at the
base commit; it checks exact legacy outputs for valid old-format fixtures.

Host tests are not a substitute for a complete Darwin CLI build, packaging and
sudo acceptance. Do not integrate the selection until the build and its
acceptance evidence are reviewed. The branch runs only on standard public
GitHub-hosted runners. No paid runners.

## Provenance

Existing public Darling build-tool contracts and CMake build graph, released
LLVM Object headers and tool help, and reproducible tests against the pinned
public cctools-port sources. No private Apple code or binaries were used.
