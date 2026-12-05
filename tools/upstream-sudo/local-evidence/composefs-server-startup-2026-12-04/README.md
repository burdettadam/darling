# Selected filesystem and actual native Server continuation

This continuation introduces the single Server startup filesystem owner and the
original-child Process attachment, plus a source-bound full native Server build
and Linux 7.3 runtime proof. The native run is pending at this source checkpoint.

The server implementation is published at
`6cea720693d667e5ec55ab7be7a8c2b06beb0db1`, tree
`a8b77f1362f13c749ff49525288369cd84f871d1`.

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
