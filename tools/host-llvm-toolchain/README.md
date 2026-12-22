# Host LLVM consolidation

## Selection and boundaries

- `getuuid` and `elfdep` share LLVM Object's Mach-O parser, including universal
  slices. Their command names, UUID formatting, exit status for absent UUIDs,
  first matching ELF dependency and optional/required output remain the same.
  Malformed, truncated and unterminated inputs now fail without partial output.
- Host `lipo` selects LLVM by default; `llvm-otool` is exposed for inspection.
  The pinned cctools-port fork skips building the superseded host lipo, keeping
  `stuff` for `ranlib` and the retained install-name editor. The full CLI build
  in [sudo integration run #160](https://github.com/burdettadam/darling/actions/runs/50883906047)
  showed that LLVM 22 rejects `LC_SEGMENT_SPLIT_INFO` (`0x1e`) when rewriting
  prebuilt Swift dylibs. Keep `install_name_tool_host` on cctools until an LLVM
  editor can preserve that command and its payload. Do not strip the command
  or retry failed edits on possibly modified inputs. No guest executable or
  linker is switched.
- **Archive migration is not ready for production.** LLVM 19.1.7 correctly
  creates and indexes thin Darwin archives; lipo can assemble them into a fat
  archive. In contrast, feeding a fat object to `llvm-ar qc` followed by
  `llvm-ranlib` gives an ordinary archive containing a fat object member. The
  retained ld64 rejects this input. Legacy ranlib partitions the archive into
  separate indexed slices, and the same retained linker reads it. This is a
  behavior required by existing multi-architecture static-library build rules.
  Keep the cctools archive tools until those rules and their external submodule
  consumers are qualified. A separate upstream tool, `llvm-libtool-darwin`,
  already partitions universal input objects into indexed Darwin archives;
  it is a better candidate for complete-object-list rules than trying to
  teach `llvm-ar` to emulate the retained incremental archive interface.
  Do not add a new custom Mach-O/archive parser to compensate.
- PowerPC-specific toolchain remains independent (`DARLING_PPC_LIPO`);
  LLVM 19's lipo does not support cctools `-remove`. LLD is not selected for
  production linking. The adapters preserve argv[0] for LLVM multicall tools.
- Cross-built host tools are configured by the separate host compiler and use
  its LLVM package; a prebuilt-tools directory must match the selected backend
  and the host's installed LLVM tool paths. The exact backend marker rejects
  older artifacts with the incompatible LLVM install-name adapter. Reconfigure
  in a fresh build dir when changing the backend.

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

The harness builds the same pinned ld64, archive tools, retained install-name
editor, and LLVM misc adapters used by the production build. Test-only thin LLVM archive adapters are isolated
from the cctools archive paths. The generated fixtures cover x86_64, i386,
arm64, fat32/fat64 and synthetic big-endian Mach-O inputs. They use locally
compiled objects and synthetic load commands, not Apple binaries. The tests
also exercise the retained linker, multiarch Clang driver, and edits to a
synthetic dylib carrying real segment-split metadata emitted by the pinned
linker. The optional `--baseline` path is a directory containing the old inspectors compiled at the
base commit; it checks exact legacy outputs for valid old-format fixtures.

Host tests are not a substitute for a complete Darwin CLI build, packaging and
sudo acceptance. Do not integrate the selection until the build and its
acceptance evidence are reviewed. The branch runs only on standard public
GitHub-hosted runners. No paid runners.

## Remaining consolidation qualification

The four candidate checks run on the active sudo development branch only for
an explicit `[ci llvm-consolidation]` push or manual host workflow dispatch.
They run after the retained host configuration, Debian metadata and cache
checks pass. Each candidate has a separate step; a failed candidate remains
failed but does not skip the other candidates. The existing integration
workflow and its guest acceptance gates are unchanged.

- **Static archives:** `archive-qualification.py` tests the released
  `llvm-libtool-darwin -static` command against real synthetic fat/thin,
  architecture-specific and nested inputs. It checks member ordering,
  symbol indices, determinism, retained ld64 extraction and the directory-local
  CMake complete-static-library rule (including incremental rebuild).
  `cmake/darling_llvm_static_archives.cmake` is an opt-in function; no production
  directory selects it yet. Qualify representative full targets, large input
  lists and external consumers before removing the incremental backend.
- **Install-name editing:** `qualify-install-name.py` compares the retained
  editor and an explicit LLVM editor on independent thin and universal copies.
  It checks install names and rpaths, UUIDs, section layout, link-edit split-info
  payload, and clean error handling without retrying a mutated input. The
  retained editor remains required until all cases and the full CLI build pass.
- **Mach-O LLD:** `qualify-linker.py` compares three architectures against the
  retained ld64 for archive linking, relocatable output, dependency remapping,
  re-exports and unresolved-symbol refusal. Its complete per-case report is
  required; a baseline failure is not evidence for LLD compatibility.
- **PowerPC:** `qualify-ppc-lipo.py` qualifies adding/replacing a PPC slice with
  LLVM lipo's documented `-replace` option, including byte-for-byte preservation
  of other slices and invalid-input refusal. `DARLING_PPC_LIPO_REPLACE` remains
  off by default; the independent `DARLING_PPC_LIPO_REBUILD` candidate uses
  `-thin` for retained slices and `-create` with the replacement, not automatic
  retry of `-replace`. It is also off by default. A successful synthetic test still needs full PPC cross-build
  and slice qualification before default selection.

See [linker and PPC qualification](LINKER-PPC-QUALIFICATION.md) for focused
invocations. [LLVM libtool documentation](https://releases.llvm.org/19.1.0/docs/CommandGuide/llvm-libtool-darwin.html)
and [released implementation](https://github.com/llvm/llvm-project/blob/llvmorg-19.1.7/llvm/tools/llvm-libtool-darwin/llvm-libtool-darwin.cpp)
establish the available universal-archive mechanism. The install-name and
lipo candidate contracts are established by their public LLVM command guides.
No private Apple code or binaries were used. The candidate checks do not
change the guest execution policy, promote authentication or establish sudo
acceptance.

### First remaining-track run

[Host run #8](https://github.com/burdettadam/darling/actions/runs/50961274063)
on `5e648472a48c50b8c69c87f5164b8f28bf71fe5a` passed the retained host
toolchain, Debian/cache checks and nine observer controls. The complete
candidate job failed; do not use it as a selection receipt. In particular:

- The complete CMake fat archive and incremental-removal fixture passed.
  Mixed fat/thin file-list member order differed from the expected order,
  and LLVM lipo crashed on thin archive introspection. Use independent
  retained-linker observations and an actual legacy archive comparison
  rather than interpreting either observation as host archive qualification.
- LLVM 21.1.8 edited the plain control successfully, but both split-info
  and mixed universal cases refused load command `0x1e`. Keep cctools for
  the actual full build; do not strip metadata or retry editing a failed input.
- All twelve pinned ld64 linker cases passed. LLD lacks the required
  relocatable-link and first-pass library remapping behavior, and rejects
  i386. Neither partial 64-bit support nor an unsupported-architecture error
  constitutes full linker compatibility.
- Four of five PPC tests passed. LLVM lipo accepted the initial PPC slice
  but rejected direct replacement of that slice, even reporting the selected
  and incoming architecture as PPC. Keep legacy selection until an explicit
  candidate alternative preserves all slices and qualifies. The independent
  reconstruction route has its own step and runs even if direct replacement
  fails.

### Second remaining-track run

[Host run #9](https://github.com/burdettadam/darling/actions/runs/50961943061)
on `ddc0b2a1e4d81b9b33eb2bdcfc5c2318686c0483` passed the retained host
baseline, all 13 observer controls and all five independent PPC reconstruction
cases. Direct PPC replacement remained unqualified, so retain both opt-in
modes and do not default either without the complete PPC cross-build.

Complete universal archives matched retained ar/ranlib and linked through
their symbol indices. Thin and nested archives, i386, malformed input refusal,
and the complete CMake archive plus incremental rebuild also passed. The fifth
mixed-input test could not establish an equivalence comparison because retained
ranlib rejected the different thin-member CPU types. The mixed-input extension
now has an explicit per-architecture ordered-input contract; if the retained
backend refuses it, report that scope separately and still require candidate
membership, symbol resolution, rejection of other-architecture symbols and
deterministic output. Compatibility with the supported complete-universal
domain remains independently required. No default archive backend change.

The split-info editor and full LLD candidate remain unqualified; the retained
production tools are still required. None of these host checks promotes the
remaining guest acceptance gates.

### Qualified archive and PPC fixture lanes

[Host run #10](https://github.com/burdettadam/darling/actions/runs/50962398681)
at `33c083ce719f89a02a7e56cdea91d63a319994fa` passed the retained host baseline,
Debian/cache controls and all 13 candidate observer controls. The archive
candidate passed all five real-tool tests, including the explicit mixed-input
extension (retained ranlib refused the mixed thin architecture case). The
independently selected PPC reconstruction also passed all five tests.
They are ready for representative actual archive targets and the full PPC
cross-build respectively, not default selection. Direct PPC replacement,
split-info editing and the complete LLD matrix still failed, so the aggregate
candidate workflow remains failed. Preserve the individual step results;
do not treat a partially successful workflow as a release receipt. No new full
guest build is requested by this documentation-only receipt.

### Representative real-object lane

For the normal x86_64 CLI build, an explicit `[ci llvm-archive-target]` push
with `[ci full-acceptance]` compares two actual core static libraries in the
same existing hosted integration run (`darling_dbus_loader` and
`darling_texturecodec`). The comparison reads the generated Unix Makefiles
archive commands and response files as data, accepts only the retained
ar/ranlib sequence, and builds two independent candidates from the identical
ordered objects with LLVM libtool. It compares membership, member bytes,
the LLVM nm defined-symbol/index observation, and candidate determinism,
without changing the retained archives, original objects or installed CLI.
Inputs with unsupported command forms or duplicate member names are explicitly
unqualified by this real-object lane, not silently omitted. The separate
universal fixture lane retains its existing duplicate-member coverage.

The candidate comparison is an independent workflow step, not a guest or
package status. A failure does not prevent the existing integrated steps
with their unchanged prerequisites. A successful comparison qualifies only
these x86_64 real object lists, not complete-target CMake rule replacement,
large unrelated archives, other architectures, or production defaults.

## Provenance

Existing public Darling build-tool contracts and CMake build graph, released
LLVM Object headers and tool help, and reproducible tests against the pinned
public cctools-port sources. No private Apple code or binaries were used.
