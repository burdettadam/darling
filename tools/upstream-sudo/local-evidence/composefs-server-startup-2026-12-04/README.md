# Selected filesystem and actual native Server continuation

This continuation introduces the single Server startup filesystem owner and the
original-child Process attachment, plus a source-bound full native Server build
and Linux 7.3 runtime proof. The native run is pending at this source checkpoint.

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
filesystem syscall or unchanged sudo. Runtime qualification requires the new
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
logs. The actual Server execution gate remains pending.
