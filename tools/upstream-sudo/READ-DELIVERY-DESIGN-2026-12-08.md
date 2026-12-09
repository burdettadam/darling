# Read-delivery milestone status

8 December 2026. General public open/read remains unqualified.

The next file-data milestone must join a supported public descriptor path to
counted delivery, sequential offset accounting and the existing image lifecycle.
Reuse the current prepared-read transaction and existing runtime mechanisms.
Keep the implementation general so unchanged command-line applications can use it.

## Completed implementation and validation scope

The retained-memory fixture uses its own child process. Its source and executable
are bound to the optional VM input profile. It is separate from the public guest
implementation.

The native fixture completed successfully in corrected combined run 48213779726,
alongside the signed cwd guest profile. Its bounded result and the completed
build/runtime stages are recorded in the
[functional receipt](local-evidence/authenticated-cwd-2026-12-08/corrected-workflow.json).
The first combined run's source-manifest handoff failure remains preserved.
Exact source bindings are in LATEST-CHECKPOINT.md.

The [file I/O foundation](FILE-IO-FOUNDATION-2026-12-08.md) adds the next bounded
implementation: the existing Server worker joins actual counted delivery to the
prepared sequential-read transaction. The shared cursor advances by the returned
count, including a short transfer. The optional actual-Server fixture is intended
to check this join while the established signed cwd/stat profile remains enabled.
Run 48226987222 passed native controls and full builds, then failed during the
actual Server fixture's memory-target setup. Counted delivery did not complete
and the signed guest case did not run. Completing the runtime memory owner is
the immediate prerequisite to qualifying this positive fixture.

Cwd-aware open and descriptor classification are implemented, and a dormant XNU
candidate covers read-only open and selected descriptor operations. The new
public-open option remains OFF in the runtime build. Exact completed execution
results belong in [LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md); this work does not
confer general runtime or production qualification.

## Next implementation order

1. Complete the runtime memory owner and pass actual Server counted delivery.
2. Complete startup descriptor handling and the general delivery contract.
3. Connect the supported public open/read/close operations to counted completion.
4. Verify ordinary file and directory consumers through actual guest calls.
5. Reuse those operations in the managed-exec and unchanged-sudo acceptance work.

The current experiment does not establish general destination support, public
file delivery, managed exec or unchanged sudo. Keep these separate acceptance
results. See [managed exec](MANAGED-EXEC-NEXT-2026-12-08.md) for the next execution
milestone and [cwd integration](AUTHENTICATED-CWD-2026-12-08.md) for current
pathname work.
