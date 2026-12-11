# Supervisor standard-slot observation — 2026-12-10

This increment adds an optional, independent supervisor observation of native
standard slots 0, 1 and 2 during selected loader Admit. The observation is bound
to the current Process, native child, image and exec attempt, retained by the
existing transaction, and compared with the existing Process table snapshot.
Ordinary execution remains the admitted policy. Restricted startup, executable
privileges and selected native fork remain inactive. Unchanged upstream sudo
remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**; production stays off.

## Source cohort

This root checkpoint descends from
`50e16521e97c5c5f72a0c2a5a96178cb1e8c895d` and uses the user forks' existing
`work/sudo-managed-exec` branches.

| Component | Published dependency commit |
| --- | --- |
| darlingserver | `190830bca9c9a03bd14e9dbbbe2a004f7af13ec0` |
| darling-xnu, unchanged | `88f5f634e3cef71205f17a7313cd0538e4063538` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

The published Server tree matches the locally tested candidate. XNU, dyld and
Libc remain pinned to their preceding commits.

Private exec protocol **5**, startup contract **2**, sealed environment **ENV1**
and memory capture formats **1/2** are unchanged. There is no new public Darwin
API or guest RPC schema. The private native supervisor channel gains the
explicitly enabled format-3 observation: a fixed **40-byte request** and
**160-byte response**, containing its exact binding and three numeric rows.

## Independent observation on the existing channel

The trusted startup producer enables this capability on the existing replacement
memory supervisor channel. The default remains memory-only; a guest flag does
not configure the capability. The supervisor selects its already-retained
child's fixed standard slots and returns bounded metadata without passing
additional descriptors or retaining pipe endpoints.

The format-3 request is admitted only after a successful format-2 memory capture
for that same Process and image. Its binding includes the native child, Process,
image, attempt and Admit phase. The memory request framing, capture count and
image sequence remain separate and unchanged. The common authenticated channel
retains its credential, native-lifetime, framing and bounded-wait checks.
Uncertain exchange failures retire the channel and prevent later reuse.

Completed memory-capture results and terminal channel errors have separate
state. An observation-channel failure does not rewrite an already accepted
format-2 binding or retained memory owner. Further exchanges remain refused;
an exact cached memory result keeps its existing ownership semantics.

The accepted receipt is immutable and keeps the exact capture and retained-memory
owners alive. Only a successfully accepted Admit is idempotent: it reuses the
first accepted receipt. A negative Admit result is terminal for the current
loader; an unpublished or expired observation is not resampled. The capture's
receipt cache is weak, so retiring the exec phase can release those owners
without a cache cycle.

## Join to the existing exec transaction

`Process::execStartup` retains the channel, current memory owner, native lifetime
owner and expected receipt in its existing heap work before entering the
blocking lane. Source and environment checks run before the supervisor query.
After the wait, publication repeats the existing Process, Thread, session,
source, phase and credential checks and verifies all retained owner identities.

The independent numeric rows pass through the same standard-descriptor
classifier as the received kernel objects. Both snapshots must agree through
the existing `sameObservation` comparison. No second descriptor registry or
extra endpoint owner is introduced. Closed slots and unsupported native objects
remain ordinary observations; their classification does not grant privileges.

The exact `PreparedExec` retains the accepted receipt and native lifetime owner.
When this trusted option is enabled, completion requires that same receipt,
capture capability and current memory binding. Bind and memory-only defaults
keep their existing behavior. Ordinary credential, taint and observer semantics
are unchanged, and `ExecAdmission` continues to refuse restricted requirements.

This is a sample taken during Admit, after the replacement has checked in. It
does not establish native descriptor-table quiescence, authorize fixed-slot
installation, or provide authority for the earlier Bind/native-exec boundary.
The checked null resource and installer from the preceding increment remain
separate prerequisites for a later complete disposition plan.

## Fixture and validation

The optional ordinary-replacement fixture enables the capability through trusted
startup configuration and its existing exact source inventory. Its separate
standard-slot receipt joins the completed ordinary native receipt by Process,
child, image, attempt and Admit phase. The existing format-2 memory proof remains
unchanged. Default initial cases and the qualification boundaries are preserved.

| Scope | Result |
| --- | --- |
| Process admission policy and phase ownership | 55 controls passed |
| Existing exec-attempt lifecycle regression | 165 checks, 0 failures |
| Python native observation and new-channel controls | 5 controls passed |
| Existing memory-owner channel compatibility | 4 controls passed |
| Optional ordinary receipt contract | 3 controls passed |
| Dedicated native C++ transport controls | 29 controls passed |
| Production Server build | Passed |
| Initial Mach-O harness translation-unit compile | Passed with production compile flags |

The Process phase controls obtain a receipt through the real native channel and
kernel message credentials. Their validated local self-memory owner models an
already-completed capture; these controls do not perform a native replacement.
They cover missing and partial receipts, identity and owner substitution,
unchanged accepted state on refusal, repeat reuse and final retirement. The
existing lifecycle runner retains its controlled native-task boundaries.

The dedicated C++ transport controls passed on attempt 2. Attempt 1 stopped at
a test-source indentation warning promoted to an error; that compiler log is
retained. The final Process phase rerun also passed all 55 controls, and the
production Server target was rebuilt successfully after the transport refinement.

The Python checks cover the supervisor observation and existing memory-channel
compatibility. Receipt checks exercise validation and profile propagation; they
do not execute the ordinary guest case. The production Server build is a target
build, not a full guest-core build or a completed guest run.

The actual initial Mach-O harness translation unit compiled successfully with
CMake-generated production flags. The harness target was not linked or run.
The receipt records source SHA-256
`80c10693d0ebf4a0a17466c2cf46b9ee1cab600a620c1546a33db1e41328b4ec`
and confirms compilation did not change that source.

Evidence is retained under `validation/supervisor-standard-observation/`:
`process-receipt.md`, `process-phase-final.log`, `exec-attempts-first.log`,
`python-first.log`, `python-compatibility-first.log`,
`fixture-contract-first.log`, `native-transport-attempt2.log`,
`native-server-final.log`, `initial-harness-final.log` and
`initial-harness-final-receipt.json`. The earlier logs, including
`native-transport-attempt1.log`, remain preserved. Component receipts record
exact commands, source hashes and scope. No hosted CI or VM run was dispatched
for this increment.

## Qualification and next gates

The prior bounded ordinary replacement passed in
[run 48684239372](https://github.com/burdettadam/darling/actions/runs/48684239372),
job 149642713258, at root
`2f610fba0ca9b76748e15c4b5ef58c8e211bcd75`. That remains an exact old-source
result. This increment does not inherit a new guest-execution qualification.

Next work remains:

1. Establish the native serialization and authoritative disposition needed to
   apply a complete standard-slot plan at the correct execution boundary.
2. Complete the observer transition required before executable privilege
   changes while preserving ordinary behavior.
3. Validate the exact matched cohort in the guest; restricted startup requires
   separate acceptance evidence.
4. Join selected native birth to child-owned memory and replacement-channel
   lifetime, then finish unchanged sudo/plugin and delivery acceptance.

Installation-authored guest UID/GID/mode remains authoritative. Neither a
supervisor sample nor matching metadata supplies executable privilege.

The preceding LATEST is preserved exactly in
[native standard resources history](CHECKPOINT-HISTORY-THROUGH-NATIVE-STANDARD-RESOURCES.md).
The [current checkpoint](LATEST-CHECKPOINT.md) retains the separate qualification
scopes. No upstream PR, production activation or sudo-ledger change follows.
