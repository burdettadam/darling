# Composed open-description and image-capacity validation

The composed source passed all five actual CMake test targets under Clang 19,
and all seven actual production translation-unit compiles. Every execution
retained stable source inputs. No native binaries or object files are stored.

## Exact source identity

The executed source was server parent
`e71d4d8961414a502c8034f5d9ea3185465753c5` plus the 27 changed/new files preserved
under `executed-candidate/server`. The original execution receipts retain that
identity. The complete pre-execution overlay, modes and hashes are in
`executed-candidate/manifest.json`; the other server inputs are bound to the Git
parent and the captured source manifests.

The subsequently published server commit
`769103c4834a25f42d2e36be0c8b385f57f9b923` has tree
`a5b70cea02377ec0be36319d38b3737e163cad20` and the same parent. A separate
post-execution comparison verified all 2512 captured server file hashes against
that published Git tree, and its changed paths exactly match the 27-file overlay.
This proves byte equivalence; it does not rewrite the original run as an
execution on a commit that did not yet exist.

## Results

| Check | Result | Scope |
|---|---:|---|
| Actual CMake configure and build | Passed | Five real server test targets, Clang 19, at most two compile jobs |
| Actual CTest gate | 5/5 | Records 83 controls, account 2, image generation/authority 57 Python cases, Process 146 controls, OFD 218 controls |
| Actual production translation units | 7/7 | Description, authority, Process state, Process filesystem, Process, Thread and image generation |
| Production non-system dependency coverage | 51/51 | Every reported dependency was captured before compilation; no uncovered input |
| Source stability | 4/4 executions | Configure, build, CTest and production compilation all have identical before/after source manifests |

The CMake fixture adds the actual server test directory. It supplies the normal
parent definitions, warning/optimization options and inherited generated-header
include path, and exercises the normal generated-header target guard. It uses
the real unchanged normal RPC headers. Exact compile/link commands and five
target flags files are retained. This is a focused target build, not a complete
Darling build. One inherited phrase in the unedited fixture construction receipt
still says two targets; the explicit composed scope, exact build argv, target
files and CTest log establish the five targets actually built and run.

The production compilation uses real Process and Thread headers and normal
Clang 19 flags, with dependency files. It establishes translation-unit/header
compatibility and records no production link or guest runtime claim.

## Evidence layout and limits

`receipt.json` indexes every result. Each `executions/<name>/execution.json`
contains the exact command, working directory, selected environment, toolchain
version/hash, timeout and outcome recorded at execution time. The adjacent
source links point to deduplicated before/after manifests. Native test binaries
and production objects appear only as hashes in receipts; none is copied here.

Files larger than 160,000 bytes are retained as UTF-8 parts under `segments`.
`large-file-reassembly.json` maps their logical paths to ordered parts, byte
offsets, part hashes and the exact reassembled hash. Concatenating part bytes
without separators reproduces each original receipt/source file unchanged.

The source overlay comes from the immutable pre-run content-addressed snapshots,
not from a later live checkout. Exact enclosing publisher/metadata/authority-test
inputs are retained as text. CMake fixture/cache/commands/flags/logs, the seven
production dependency files/logs and the recorder/helper scripts are included.

There was no failed execution in this composed gate. The first curation script
had a mistaken 339-file count assumption from a narrower root scope; it had
already compared all 2512 server input hashes successfully before that assertion
failed. Its exact source is preserved under `curation-failure-1`. Fixing the
curation count did not alter server source or any execution receipt.

 Earlier failed or
nonqualifying pre-composition checks, the qualified 218-control ASan/UBSan run,
and the demonstrated LeakSanitizer runtime limitation remain in the separate
`open-description-2026-12-03` evidence package. No composed sanitizer run is
claimed here.

The root agent separately reports and curates 56/56 combined ordinary drivers
with 3977 stable scoped inputs and 76/76 acceptance checks. Those are separate
executions, not additional results produced by this gate.

The implementation remains a development-only internal filesystem layer.
Production activation stays unavailable; this gate does not activate native
startup, public RPC, native FD export, guest descriptor numbering or fork/exec,
and does not modify held StackPool or libkqueue work.
