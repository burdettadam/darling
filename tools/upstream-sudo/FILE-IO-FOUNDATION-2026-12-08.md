# File I/O foundation

8 December 2026. General public file I/O and unchanged sudo remain unqualified.
Exact source versions and final execution results belong in
[LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md).

## Completed implementation

The Server now joins a counted delivery operation to the existing prepared
sequential-read transaction. One accepted worker owns the prepared source,
destination owner and shared description through completion. The cursor advances
by the actual delivered count, including a short transfer. The fixture supplies
its own bounded anonymous destinations; this is not a general public read path.
The existing private vector readers retain their original behavior.

Two appended operations add cwd-aware open and namespace-aware descriptor
classification. The existing open implementation, directory context, lease and
metadata tuple are reused. All 139 previous wire schemas remain unchanged.
A nonmutating namespace query extends the existing cwd operation. Capability
32768 identifies this addition; the complete and Legacy masks are 65535 and
57344 respectively. Older operations keep their prior contracts.

The XNU public-open candidate reuses those operations for a bounded read-only,
close-on-exec regular-file path, both fstat layouts, descriptor flags, shared
status and position, and supported aliases. Its new option defaults OFF and
excludes dyld. Data delivery and unsupported operations remain separate work.
The combined guest run keeps this option OFF while native wrapper controls
exercise the candidate independently. Native namespace callbacks retain their
original descriptor behavior. The Managed candidate covers the selected recorded
file operations; inherited and general subsystem descriptors remain separate work.

## Validation scope

Focused native controls cover the shared offset, short completion, error and
zero-length behavior, existing operations, and the new transport/wrappers.
The optional actual-Server fixture is intended to measure complete and partial
transfers into its own child and check the corresponding cursor. In hosted run
48226987222, all native controls, the full core build and the actual native fixture
source build passed. The actual Server fixture failed during memory-target setup,
before counted delivery. The established signed cwd/stat case did not run.

The independent retained-memory experiment completed separately; it does not
establish the missing actual-Server completion. The positive composed profile
remains unqualified. Its original failure and exact sources are preserved in
the [functional receipt](local-evidence/file-io-foundation-2026-12-08/second-workflow-failure.json).

Root `25b23df` subsequently corrects failure reporting. Its affected suite passed
40 tests with one existing skip; the seven-scenario regression and replay of the
saved failed receipts passed. The original runtime failure is retained, and all
positive completion requirements remain unchanged. This correction was reviewed
independently and does not claim a new runtime result.

## Remaining implementation

First complete the runtime memory owner needed by actual Server data delivery
and pass the existing positive fixture. Complete startup descriptor handling and
the general delivery contract before activating the public file path. Then
extend the supported public operations, including required directory behavior,
and continue the existing [managed-exec sequence](MANAGED-EXEC-NEXT-2026-12-08.md).

The subsequent bounded guest milestone is Server-owned startup streams for the
initial selected child, reusing the existing pipe and Process lifecycle mechanisms.
Its acceptance must exercise actual guest stream data, metadata and EOF.
Later descriptor inheritance and general public reads retain their own gates.

This component work does not rerun unchanged sudo. Its full acceptance ledger
remains 9 passed / 10 failed / 5 not run. Production activation remains gated.
