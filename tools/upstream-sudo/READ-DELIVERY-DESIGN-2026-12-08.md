# Read-delivery milestone status

8 December 2026. General public open/read remains unqualified.

The next file-data milestone must join a supported public descriptor path to
counted delivery, sequential offset accounting and the existing image lifecycle.
Reuse the current prepared-read transaction and existing runtime mechanisms.
Keep the implementation general so unchanged command-line applications can use it.

## Current experiment

The retained-memory fixture is a bounded native feasibility test using its own
child process. Its source and executable are bound to the optional VM input
profile. It is separate from the public guest implementation.

In combined run 48207540968, the native fixture completed successfully. The
combined run failed an earlier source-manifest handoff before guest qualification.
The corrected combined profile is still required. Exact source and outcome
bindings belong in LATEST-CHECKPOINT.md; this note does not confer runtime or
production qualification.

## Next implementation order

1. Complete the native delivery contract and its runtime owner.
2. Join counted completion to the existing prepared sequential-read transaction.
3. Connect the supported public open/read/close operations.
4. Verify ordinary file and directory consumers through actual guest calls.
5. Reuse those operations in the managed-exec and unchanged-sudo acceptance work.

The current experiment does not establish general destination support, public
file delivery, managed exec or unchanged sudo. Keep these separate acceptance
results. The recovery checkpoint tracks the next execution and pathname milestones.
