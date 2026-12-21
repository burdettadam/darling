# Selected filesystem and actual native Server continuation

This continuation introduces the single Server startup filesystem owner and the
original-child Process attachment, plus a source-bound full native Server build
and Linux 7.3 runtime proof. The fifth run and frozen-source recovery now pass;
the earlier failed attempts and local preparation checks remain below.

The server implementation is published at
`6cea720693d667e5ec55ab7be7a8c2b06beb0db1`, tree
`a8b77f1362f13c749ff49525288369cd84f871d1`.

## First CI attempt

[Run 47462635861](https://github.com/burdettadam/darling/actions/runs/47462635861),
workflow attempt 1, job `145491642071`, executed root
`83db7962b26b2e1dd93ef97f93c6edd7f27f5dab`, tree
`9d42610a39eeb9272f05691b1f64ab8664874430`. It failed during submodule
initialization, before build tools, local CI gates or VM execution. The relative
bootstrap and pthread URLs resolved to unavailable public fork repositories.
The [failure receipt](attempt-1/failure.json), [workflow metadata](attempt-1/workflow.json)
and [complete decoded log](attempt-1/job.log) are preserved.

The correction sets only the workflow-local clone URLs to the public
`darlinghq/darling-bootstrap_cmds` and `darlinghq/darling-libpthread` repositories.
Both upstream repositories contain the exact already-recorded commits,
`85ad4719da80171d0850e983430a214f073fb523` and
`a19a89daeb2dcc26bf98287830bbae15cf5d1277`, respectively. Neither gitlinks nor
tracked `.gitmodules` change. Server/XNU still use the existing fork URLs.
This failure is not a native runtime result and is not treated as a passed test.

## Second CI attempt

[Run 47463646466](https://github.com/burdettadam/darling/actions/runs/47463646466),
workflow attempt 1, job `145494981245`, executed root
`1f767d92f792d30324a44c1cec70c79886b68338`, tree
`46ffe1906884ddfb4ef799a72453d75aa589f3ee`. Checkout and tool preparation passed.
All six Python suites passed with zero skips: 27 VM, 48 startup, 11 Server,
9 build, 11 dependency and 19 source-FD tests. The coordinator and owner phases
passed 71 and 18 checks respectively.

The production `darlingserver` target built. The fixture then failed to compile
because target-only CMake property copying omitted directory definitions,
including `DSERVER_SINGLE_THREADED`. No final binary receipt was produced and no
VM launched. The [failure record](attempt-2/failure.json),
[host report](attempt-2/report.json), [workflow metadata](attempt-2/workflow.json)
and [complete decoded log](attempt-2/job.log) preserve that exact outcome.

The correction derives effective production directory definitions without
hardcoding their values. Before compilation, a new gate compares every shared
Server translation unit's effective compiler settings, allowing only output
destinations to differ. It repeats the comparison after compilation and uses the
existing command inventory digest. The [local validation](local/server-startup-build-controls-cmake-scope.json)
passes **16 controls**, including real CMake/G++ scope models for both threading
settings and rejection of the previous target-only configuration. This remains
build-adapter validation, not native Server execution.

## Third CI attempt

[Run 47465188900](https://github.com/burdettadam/darling/actions/runs/47465188900),
workflow attempt 1, job `145500110309`, executed root
`a011a8be3233fed8adafe04d31753118573a9448`, tree
`fabb27bfd3f53618f19d7c81a2e0d25f8f3201e6`. All six Python suites passed with
zero skips: 27 VM, 48 startup, 11 Server, 16 build, 11 dependency and 19 source-FD
tests. Coordinator and owner checks again passed 71 and 18 assertions.

Both `darlingserver` and `server-startup-test` built. The pre-build command gate
verified 38 shared translation units with identical settings and 39 sources
per target. Post-build inventory then refused `/lib/x86_64-linux-gnu/Scrt1.o:`:
the old parser treated an empty linker Make rule as a dependency filename.
A [local GNU-ld reproduction](local/server-gnu-link-depfile-observation.json) also confirmed that relative linker prerequisites
must use the target's invocation directory, not the top-level build directory.

The [failure record](attempt-3/failure.json), [host report](attempt-3/report.json),
[workflow metadata](attempt-3/workflow.json),
[runtime-library manifest](attempt-3/server-startup/runtime.json) and
[complete decoded log](attempt-3/job.log) preserve the outcome. The final binary
hashes and build receipt were not emitted; no VM or native Server executed.
The correction must retain all real compiler/linker prerequisites while parsing
empty rules and target-relative filenames correctly.

The corrected [dependency controls](local/server-startup-build-controls-depfiles.json)
pass **24 tests**. Real GCC/GNU-ld output verifies nested target working
directories, empty rules and actual object/library prerequisites. Dependency
records and consumed object/archive bytes are now included in the existing
generated-input map; no linker input is dropped to pass the gate.

Read-only review also found six valid XNU `@2x` artwork filenames that the
offline Git-source path grammar rejected. The scoped correction permits `@`
only for Git source enumeration, preserving every generated/frozen path and
traversal guard. [Seventeen recovery controls](local/server-recovery-xnu-names.json)
pass with exact synthetic Git-blob binding and refusal cases. The
[exact-tree scan](local/native-source-path-grammar.json) covers all 9,208 source
entries, and the [blob-bound check](local/native-source-blob-bounds.json) confirms
the existing size limits. The documented recovery command's build count was
updated from 16 to 24 after these controls; all executed Python files still
match their recorded validation hashes. These are preparation checks, with
actual native execution still pending.

## Fourth CI attempt

[Run 47466736424](https://github.com/burdettadam/darling/actions/runs/47466736424),
workflow attempt 1, job `145505293758`, executed root
`5cb64d81630a136e3b977768013c412c3e43cc2a`, tree
`51bf71f31ba67daa0c5bb09913705e65a789a93b`. All six Python suites passed with
zero skips: 27 VM, 48 startup, 11 Server, 24 build, 11 dependency and 19 source-FD
tests, followed by 71 coordinator and 18 owner assertions. Both executables
built with 38 shared translation units and 39 sources per target.

The dependency inventory then reached native MIG's `UNDReplyUser.c.d`, emitted
by an explicit custom command outside `CMakeFiles/<target>.dir`, and refused
an unknown working directory. `cmake/mig.cmake` specifies absolute preprocessor
source/include/output/depfile paths. Absolute prerequisites do not require a
working directory; the correction will retain that requirement for relative
prerequisites. The [failure record](attempt-4/failure.json),
[host report](attempt-4/report.json), [workflow metadata](attempt-4/workflow.json),
[runtime manifest](attempt-4/server-startup/runtime.json) and
[complete decoded log](attempt-4/job.log) remain preserved. The VM did not start.

The final [custom-command controls](local/server-startup-build-controls-custom-deps.json)
pass **27 tests**, with unchanged adapter sources. A real CMake/GCC `-M/-MT/-MF`
model writes its dependency record outside a target directory. Absolute source,
header and record hashes remain bound. Missing absolute inputs still fail, and
unknown relative inputs fail even when matching files exist at plausible guessed
locations. Working-directory lookup now occurs only for relative prerequisites.
The runtime and evidence schemas remain unchanged.

During this run, the separate [actual source closure observation](local/source-closure-ci4-5cb64d8.json)
used the real builder and recovery functions to match all **9,208** source
files/symlinks to exact Git objects, then re-read the inventory unchanged. Its
1,548,276-byte source-only inventory has SHA-256
`aef51252ddcbff1b68154f3e2c983d76997d1aaeba562d9396b294534892d188`.
The [procedure](local/source-closure-ci4-5cb64d8.py) and
[stage log](local/source-closure-ci4-5cb64d8.log) are retained. This is source
verification only, not a native build receipt or execution result.

## Fifth CI attempt: verified actual native Server

[Run 47467560941](https://github.com/burdettadam/darling/actions/runs/47467560941),
workflow attempt 1, job `145508034391`, executed root
`af0820ee6b8c23e14b4151053bc3fafdf51e6c95`, tree
`bb218deb2f6b5b77421f0e8dd302f6ce94160690`, with server `6cea720693d667e5ec55ab7be7a8c2b06beb0db1`.
Both targets built with equivalent settings for all 38 shared translation units.
All preliminary gates pass with zero skips: 27 VM, 48 startup, 11 Server,
27 build, 11 dependency, 19 source-FD tests, 71 coordinator and 18 owner assertions.

The actual Server passes **249 assertions**. All seven component joins are true
through the host, guest-controller, native supervisor and namespace reports.
The sixteen earlier startup lifecycle cases, source-FD refusal controls, 32
same-UID access denials and required cleanup remain passing. The real client
uses generated credential/check-in RPCs; the native observer checks filesystem
behavior on actual registered Process/Thread objects. The production main is
compiled only; no launchd, Mach-O client or public Darwin filesystem call runs.

[The complete attempt index](attempt-5/README.md) links original recovered
reports, source/runtime inventories, workflow metadata and the
[verification receipt](attempt-5/verification.json). Its SHA-256 is
`f0eedcf602396e2a8d6136b189f579af07218be44ce2b6699aa71ec73f5a8047`.
The original 1,938,096-byte build inventory is represented by lossless bounded
chunks, verified and reassembled against the independent original digest
`737e146533ce42e6d06ccbc925864e45c8af916dc3493020e03f7586ae4ce918`.

The first offline recovery refused an Actions BOM/timestamp on a blank host
separator. That refusal remains preserved. The format-4 parser now removes
exactly one anchored transport prefix and verifies all three host groups before
promotion; historical work bytes and the original raw log remain unchanged.
All 21 focused recovery controls pass, as does fresh recovery of this same run.
A source-bound receipt confirms all 316 earlier raw/workflow/failed-recovery
artifacts are byte- and mtime-identical. No CI or native rerun was needed.

## Real-tree build inventory review

After the exact header repositories were materialized, the first local full
inventory refused XNU because it incorrectly required every repository to have
a `CMakeLists.txt`. XNU is a Makefile/header provider. The
[original refusal](local/server-source-inventory-real-tree-60f64dfd8de7.log.json)
is preserved. CMake markers are now required only for actual CMake participants;
every header provider still requires its own repository, exact gitlink and clean
tracked state. No source check was overridden to run the inventory.

Generated and system dependency paths are also canonicalized, so Clang's
legitimate `..` spellings cannot create a build receipt that the offline path
verifier must reject. The separate
[final focused receipt](local/server-startup-build-controls-system-path.json)
records **9 passing controls** with stable before/after adapter source hashes.
The intermediate eight-control receipt and log remain beside it. These controls
do not execute or qualify the Server.

The [real-tree source preflight](local/server-source-inventory-real-tree-8764877ba895.log.json)
then passed against clean, exact header repositories: 9,207 source entries,
including 8,763 regular files and 444 symlinks. It read 106,724,564 regular source
bytes and emitted a 1,548,113-byte inventory. This observation is source inventory
only, before native compilation.

The separate [publication helper controls](local/server-inventory-packing-controls-final.json)
pass seven checks for lossless bounded inventory chunks, including a 16 MiB round
trip and rejection of a coherently substituted bundle against the independent
original digest. This helper will preserve a recovered inventory too large for
one Git API payload. It changes no runtime or recovery qualification.

## Preserved local evidence

[The local receipt](local/checks.json) records the logs, counts and binary hash.
The initial self-move test compilation failure is retained beside its corrected
18-check run. The test was changed to move through an alias; this correction did
not change the production owner.

| Check | Local result |
| --- | --- |
| Startup filesystem owner | 18 checks passed |
| Startup lifecycle evidence | 48 tests passed |
| VM contract | 27 tests passed, with one existing copied-loader ownership skip |
| Actual Server evidence contract | 10 modeled-record controls passed |
| Build source/dependency contract | 7 controls passed |
| Offline Server recovery | 15 controls passed |
| Exec/check-in ordering | 150 checks, no failures |
| Process filesystem component | 280 checks passed |
| Linked Composefs consumer | Build passed; ordinary capture/transition/startup refused |

These are distinct local checks. The exec, Process and owner runs did not record
before-run source hashes; the recording commit must not be reported as their
exact tested commit. The separate VM and builder receipts retain their explicit
before/after source bindings. A generated-path canonicalization correction came
after the VM contract receipt and has its own seven-control builder receipt.

The fixture also passed syntax checks against actual production/generated RPC
headers. Those tool outputs were not saved as log files; the builder receipt
records that limitation rather than inventing a persisted syntax log.

No local check executes a full native Server, launchd, Mach-O guest, public Darwin
filesystem syscall or unchanged sudo. Runtime qualification comes from the separate fifth
source-bound Linux 7.3 run and frozen-source recovery described in
[the native build contract](../../server-startup/README.md) and
[the recovery contract](../../composefs-backing/recover-server.md).

## Pre-run fixture correction

Read-only review found that reusing image A's native projection as the writable
legacy prefix lower would expose a second copy of the private payload through
that prefix. This was corrected before the new VM run: only the actual-Server
case now uses a fresh empty root-owned lower. The independent observation requires
its exact descriptor identity, an `ENOENT` result for the potential private copy,
and an unchanged empty lower after execution. The selected image and all sixteen
existing coordinator cases are unchanged. The separate
[empty-lower receipt](local/server-empty-lower-contract.json) records **11 passed
controls**, including ten negative substitutions within the new test. It binds
the exact before/after controller and test bytes and does not supersede earlier
logs. This pre-run control is distinct from the subsequently verified fifth
actual Server execution above.
