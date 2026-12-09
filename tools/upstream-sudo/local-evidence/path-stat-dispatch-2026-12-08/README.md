# Local pathname-dispatch evidence

These are focused local component results, not guest qualification. The source
commit/tree bindings, counts and log digests are in `local-results.json`.

Server fixtures passed through their actual production operation bodies and
generated RPC implementation. The complete native Server target could not
build locally because the host lacks CMake, Clang, bison and flex; the signed
GitHub profile supplies those dependencies and builds the actual target.

XNU native adapter baseline and candidate have the same 41 failed labels.
Self `process_vm_readv`/`process_vm_writev` return EPERM in this environment.
The seven added pure transport cases pass; the affected memory-delivery suites
remain failures here. The recorded-stat candidate compiled but has 34 failed
checks under that restriction. Do not reinterpret these as successful guest
or memory-delivery tests.

The initial added probe syntax check failed because the local generated
fixture misspelled the FIFO mode macro. The corrected fixture compiles; its
original failed log is retained. Default and dyld wrappers, as well as 335
existing vchroot/error-precedence controls, passed independently.

Commands (executed from the respective component checkout):

- `sh tests/run-readonly-filesystem-protocol.sh`
- `DSERVER_IMAGE_PUBLISHER_ROOT=/workspace/scratch/fd40dd131be2/darling sh tests/run-process-filesystem.sh`
- `DSERVER_IMAGE_PUBLISHER_ROOT=/workspace/scratch/fd40dd131be2/darling sh tests/run-open-file-description.sh`
- `sh darling/tests/readonly-descriptor/run-host.sh ../darlingserver cc`
- `python3 darling/tests/recorded-stat/run-host.py cc ../darlingserver`

The exact pinned GitHub workflow outcomes are tracked in `LATEST-CHECKPOINT.md`.
No tests were deleted or changed to accept the local EPERM failures.

The complete GitHub native profile subsequently passed. Corrected signed run
48195772265 also passed full source build and actual selected guest execution.
See `native-workflow.json`, `signed-first-failure.json`, and
`signed-workflow.json` for exact source and outcome bindings. The only Server
change after native qualification was the two-line CMake dependency correction.
