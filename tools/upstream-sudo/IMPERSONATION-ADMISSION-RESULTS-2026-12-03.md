# Scoped Thread impersonation admission — results, 2026-12-03

**Status: published and independently reviewed within the host component scope.**
Server commit `5fe02e1f8ee25f76b2b8cd4d40672e728da06459` on
`work/sudo-runtime-foundations` contains the exact 20 frozen files. Its tree is
`80c37037b772410605085132cf8a663309d45817`. The
[publication receipt](local-evidence/impersonation-admission-2026-12-03/publication-receipt.json)
records the file hashes and byte counts. Root composition and its acceptance run
are separate checkpoints.

## Resulting behavior

`Thread::withImpersonation` now refuses fresh native borrowing after death,
primary-release submission or exact native disposal. Waiting reservations are
separate from admitted running ownership, so cancellation cannot clear another
host's running state. Nested scopes retain the previous admitted context, reuse
an already-owned target, restore context on failure and return `EAGAIN` for a
different busy nested target. Public deferral remains separately owned.

The scope prepares its wake before acquiring a reservation. Work parked by that
reservation can resume without allocating another ordinary queue item or
replacing the permanent scheduler route. A pending wake stays owned if a canceled
waiter returns while an older native host is still running.

All three server MachPort callers use the scope and enforce the same-Process
restriction. Refused modification returns a negative-errno acknowledgement;
refused read clears the event and completes its memory operation; refused inline
processing leaves the event unprocessed and arming unconsumed. These changes do
not alter guest wire layouts.

## Verification

The actual selected CTest run passed **9/9** registered tests:

| Driver | Passing checks |
| --- | ---: |
| Thread registration | 35 |
| Ordinary lifetime | 9 |
| Scheduler lifetime | 6 |
| Impersonation admission | 20 |
| MachPort admission | 27 |
| Microthread migration | 9 |
| Kernel cleanup | 6 |
| Kernel async | 16 |
| Exec attempts | 146 |

The admission driver also passed **20/20 with multiple queue workers**. Full
production-source syntax checks passed for Thread, Server, Kqchan and Call, using
only the established GCC attribute-warning exception. The changed Thread source
was checked again after review corrections.

The comparison sources remain distinct:

| Source | Final admission controls | Interpretation |
| --- | ---: | --- |
| Published corrected commit | 20 passed, 0 failed | Both queue configurations pass. |
| Exact unpublished pre-review candidate | 18 passed, 2 failed | Missing running notification fails with child exit 1; disposed-wake recreation reaches the explicit terminate handler, exit 73. |
| Exact published baseline `24af312792548551006c1666fb56f2e4a1174b6a` | 2 passed, 18 failed | Existing running notification and dead active-call completion pass. Its older terminal-admission failure is not the new candidate's disposed-slot termination. |

Independent review found and required both unpublished-candidate corrections.
Successful admission now notifies existing running-state observers after
unlocking the target. A late queued `doWork` is discarded only after release
submission or native absence; death alone still permits an active call to finish.
The controls use actual production bodies, a real condition variable with a
controlled delay before external-lock reacquisition, and an already-owned real
WorkQueue item. The production predicate is unchanged by the fixture.

The MachPort caller driver passes **27/27**. The exact published baseline passes
12 of its 26 applicable controls and fails 14; the new helper's callable-conversion
control is explicitly not applicable there. Preserved registration, ordinary
lifetime and exec assertions pass on both source versions. The scheduler fixture
retains the historical paired-API wake-error row and explicitly migrates that
row to externally owned public-deferral preservation for the scoped API.

The three newly introduced preparation-allocation points are component coverage,
not a reproduction of an old allocation defect. Injected caller admission errors
are integration controls. Initial 15- and 17-control runs remain preserved along
with the final 20-control comparisons.

## Evidence and independent review

The [evidence bundle](local-evidence/impersonation-admission-2026-12-03/README.md)
contains all 35 raw logs and 29 command/run records, the complete exact 20-file
unpublished snapshot, the final frozen files and declared support, selected
baseline sources verified against Git, generated text support, publication
receipt and [final independent review result](local-evidence/impersonation-admission-2026-12-03/independent-review.json).
The [SHA256/bytes index](local-evidence/impersonation-admission-2026-12-03/SHA256-BYTES.json)
covers every other bundle file and this report; it excludes itself.

The reviewer approved the corrected source and verified all 20 frozen files,
18 source hashes, 23 control hashes, two native dependencies, five generated
support files, all raw logs/run records and the pre-review correction patch.
No blocking finding remains. The original identities are:

- Frozen manifest SHA256:
  `8a0cb5f91fe72268746721ddfc1ce52991c535769717ae6648eedf3759748c73`.
- Component receipt SHA256:
  `015a7b9022d97a66b6363c4e1c50cf5a6f0dc8b59af1d8967ab7ce1ae4c78920`.

First failures are retained: default sanitizer attempts encountered the host's
LeakSanitizer/ptrace fatal error, and the first Server syntax command omitted its
existing generated installation-path definition. Successful standalone comparisons
use UBSan; no ASan/leak qualification is claimed. Corrected syntax commands and
the original failures remain separately recorded. Packaging performed source
copies and hash validation only; it did not rerun tests or publish anything.

## Qualification and remaining boundaries

This is **host component and source-integration evidence**. Native Thread/port
primitives, surrounding services, borrower TLS setup and some dispatch/storage
paths are declared fixture seams; the real WorkQueue, target ucontext execution
and native synchronization are exercised where stated. This does not qualify a
linked native server, guest MachPort execution, packages or native allocators,
and does not update a historical guest qualification ledger.

Ordinary active-call wake allocation, generic public undefer, reply/outbox and
later notification allocation, broad Process/channel teardown, and selected-task
birth/death/exec coordination remain separate. A callback that throws after
native side effects receives ownership/context cleanup, not transactional
rollback. Native synchronization/mapping failures and nonlocal stack escape are
outside the recoverable admission contract. Held libkqueue, native StackPool
follow-on and Process-event receipt work are unchanged and unqualified here.
