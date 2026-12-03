# Credential fork and exec transition boundaries

## Decision and acceptance interface

**This complete milestone 2 requirement remains unqualified.** The three
credential completion cases and host controls do not establish the two
boundaries below. A separate [fork-only producer](../credential-boundaries/README.md)
implements the controlled native-fork experiment, with independent partial
outputs. It supplies no exec transaction witness and cannot fill this full gate.
Actual guest entry, ordering, observations and cleanup must all be established;
native controller controls supply no guest qualification or new saved-ID rule.

| Field | Required interface |
| --- | --- |
| Gate | `Credential fork and exec transition boundaries` |
| Milestone | 2 |
| Status | `results/credential-transition-boundaries.status` |
| JUnit | `privilege-contracts/results/credential-transition-boundaries.xml` |
| Cases | `guest-credentials.fork-boundary-snapshot`, `guest-credentials.exec-transaction-boundary` |
| Owning phase | `primitives` |

The status may become `0` only after both cases actually execute and pass against
the exact candidate and runtime. Their results must be produced before the
primitives phase is sealed. Until both reviewed runtime paths exist and run,
full-gate evidence stays absent or explicitly `not-run`. An entry,
ordering, observation, cleanup, or timeout failure cannot be converted to a
successful or skipped case.

### Partial fork observations

The fork-only producer records `results/credential-fork-boundary.status` and
`privilege-contracts/results/credential-fork-boundary.{json,xml}`. Its build
status, report, JUnit and guest log are sealed by the same primitives phase as
the other contracts, while the full gate's two output filenames remain absent.
The report retains `full_transition_qualified=false`, even after a passing fork
observation. Acceptance controls reject both substituting these partial outputs
and copying a lone passing fork case into the full gate's JUnit.

The native controller identifies the fixture before attaching to its main
thread, holds the newborn at the actual Linux fork event, and requires a
completed parent credential/group transition before releasing it. A transition
that cannot complete while the newborn is held is an inconclusive ordering,
not evidence of correct serialization. The fixture uses documented effective-ID
and installed-group operations, with no bootstrap privilege path. Its first
guest set-ID entry remains an independent prerequisite.

## Contract and architecture

The public [fork manual][fork-manual] specifies a child derived from the parent's
process state, with the documented exceptions. Apple's [exec contract][exec-manual]
specifies successful image replacement, retention of real IDs and supplementary
groups, and recording the resulting effective IDs as saved IDs after set-ID
processing. These public effects justify checking inheritance and successful
exec results. They do not prescribe Darling's internal RPC or storage design.

The [working architecture](../ARCHITECTURE.md) assigns logical credential
authority to `Process` and ties fork capture to the actual native fork boundary.
For managed exec, the accepted lifecycle separates early replacement main-thread
registration from successful loader completion. Registration prepares the new
task while retaining committed credentials. The exact attempt completes after
image, code-signing and stack preparation, immediately before guest entry; that
completion applies the documented ordinary-exec saved-ID effect. Existing task
UID/GID fields and Process group storage may remain in place. The requirements
below check those chosen boundaries without selecting a new task layout or
daemon. The historical source audits later in this document predate this
[connected lifecycle](../LIFECYCLE-TRANSITIONS-2026-12-02.md) and its
[protocol-2 image handoff](../EXEC-IMAGE-HANDOFF-2026-12-02.md).

## Fork case: distinguish the boundary from later registration

`guest-credentials.fork-boundary-snapshot` must distinguish capture at the actual
native fork from an incorrect later read of the mutable parent during child
registration. The evidence must establish the ordering of the real native fork,
the parent's later credential change, and child activation. Merely delaying the
child's first explicit `getuid()` call is insufficient.

A discriminating execution must control a parent transition and child
activation. If the parent change completes after the actual fork but before the
child consumes its activation state, the child's first guest-visible credential
operation must still observe the state inherited at fork. If the implementation
serializes the parent transition across that interval, the evidence must instead
establish that bounded ordering and show that no later parent state can enter
the inherited snapshot. The requirement does not prescribe a lock or require an
otherwise valid implementation to permit a particular interleaving. Subsequent
changes in either process must remain independent. Ordering must be demonstrated,
not assumed from a sleep, scheduling luck, or the guest `fork()` wrapper's return.

The snapshot must be coherent across the credential fields and supplementary
groups governed by Process authority. For truly concurrent operations, a test
must accept the permitted complete states at the established boundary; it must
not treat separately called public getters as an atomic multi-field snapshot or
assign a fixed order to an uncontrolled race. Setup must use documented exec and
effective-only transitions and established group contracts. It must not assume
the unresolved saved-ID effects of `setreuid()` or `setregid()`.

## Exec case: distinguish preparation, failure and confirmed replacement

`guest-credentials.exec-transaction-boundary` requires both paths below. A passing
successful-exec path cannot replace the required failure path, or vice versa.

| Path | Discriminating requirement |
| --- | --- |
| Successful managed-image replacement | Establish that preparation and early replacement main-thread registration retain the old committed credentials. Then establish that completion of that exact attempt, after image/code-signing/stack preparation and before its first guest-visible operation, commits the documented exec effect. The resulting real IDs, effective/saved-ID effects and supplementary groups must satisfy the public exec contract. Native exec, checkout-pipe closure and registration alone cannot stand in for successful loader completion. |
| Failure after pending managed-image preparation | Establish that pending replacement state was actually prepared, then force a rejected exec that returns to the original image. The committed credential state and its documented recovery permissions must remain unchanged, and the cancelled candidate must not be applied by a later unrelated operation. Failure before preparation or a non-managed checkout does not reach this requirement. |

The selected source has distinct checkout and replacement paths. A missing file
can fail before checkout. The completion fixture's new unrecognised binary takes
a non-managed checkout in the selected [XNU exec implementation][exec-source].
It is a useful returning-`ENOEXEC` test, but does not establish cancellation of
pending managed-image state. A malformed image that successfully starts a loader
and then exits also does not prove that exec returned to the original image.
The completion fixture also attempts the valid ordinary image with a bounded
argument larger than `_SC_ARG_MAX`, requiring a returning `E2BIG` and preserved
IDs/recovery permissions. Without an independent preparation witness, that
returned-call evidence cannot establish the managed transaction ordering.
The exec producer must distinguish these paths from the required transaction.

These checks concern guest state and must preserve the native host credential
boundary. They cannot rely on Darling's sudo shim, a special application name,
an accepted authentication bypass, or a synthetic state model as the runtime
oracle. Any controlled ordering must exercise the selected real paths while
respecting the public restrictions on child operations after a multithreaded
fork. Choosing that test mechanism remains implementation work, not a decision
made by this document.

### Ordinary-entry witness scope

An independently controlled ordinary-account execution can advance the runtime
witness before privileged entry works. It can bind an actual managed checkout,
native exec success or returning failure, early registration and completion to
one observed attempt, and correlate those boundaries with public process-state
queries, process events and the replacement fixture's first observations. Those
partial results need their own filenames and explicit qualification limits;
they must not produce the complete two-case gate above.

When real, effective and saved IDs are equal, retaining or prematurely copying
the effective ID into the saved ID produces the same value. Unchanged ordinary
credentials therefore cannot discriminate registration-time from completion-time
credential publication. An observed public `NOTE_EXEC` can test event ordering,
but cannot substitute for that missing credential-state discriminator or for
trusted set-ID ownership.

Protocol requests and replies can identify externally controlled checkpoints;
their success codes alone do not attest the authority's internal state. Public
state observations must follow the current Process, and an event-absence claim
needs a completed subscription and a causally ordered drain or fence. An empty
nonblocking read or a sleep is insufficient when event delivery can be deferred.
These are requirements for the still-unimplemented independent witness, not a
test-only production reporting interface. Returned native failure must preserve
the old image; a loader failure after native replacement must be recorded
separately because the old image cannot resume.

The [ordinary exec witness design](EXEC-WITNESS-DESIGN-2026-12-02.md) records
the proposed fixture-only checkpoints, event-fence prerequisite and unresolved
cancellation-retirement evidence. It is planned work, with no harness or
qualification result.

## Why the existing evidence cannot fill this gate

The audit uses XNU `e61ed455cde64a992715ccc09afd2657d1eb9211` and darlingserver
`27efd2912b7300b735f766d66019c5d5d1beea86`, the same pins as the
[sixth candidate](../SIXTH-CANDIDATE-RESULTS.md).

| Existing evidence | Established scope and missing discriminator |
| --- | --- |
| `guest-credentials.fork-activation` | Changes the parent after `fork()` returns. The selected [fork path][fork-source] waits for child check-in before that return, so the case cannot reject a snapshot deferred until registration. |
| `guest-credentials.concurrent` | Observes completed effective-ID changes across existing threads. It does not cross actual fork or replacement activation. |
| `guest-credentials.exec-transitions` | Checks returned errors, later state, saved-ID recovery, and successful ordinary/set-ID exec effects. It does not show pending managed-image preparation before a rejected exec or independently establish the commit point. |
| `darlingserver_fork_snapshot` | The [host control][fork-snapshot-test] exercises the real capture/copy helper with stand-in task storage, locks and scheduling. It checks coherence of an explicit capture, not its invocation at the actual native fork boundary. |
| `darlingserver_fork_reservation` and check-in controls | The [reservation control][fork-reservation-test] checks authority consumption and lifetime; [check-in dispatch][checkin-test] checks process classification and parent naming. Neither connects credential capture to the real XNU fork and child activation sequence. |
| Complete 128-case host baseline | Retains those required component regressions, including native fork and credential helpers. Their aggregate count does not supply the missing guest-path ordering observations. |
| Milestone 1 prefix lifecycle | Fresh/existing prefix, shutdown and no-survivor cases establish their own lifecycle conditions. They do not imply credential snapshot or exec transaction coverage. |

The sixth candidate failed privileged entry before the existing completion
transition bodies ran. Nothing in this review retroactively changes that result.
A future milestone 1 implementation may supply useful lifecycle mechanisms, but
this milestone 2 gate still needs its own explicit, source-bound evidence. The
separate [saved-ID review](../credential-pairs/SAVED-ID-REVIEW.md) also remains
unresolved and cannot be filled by these boundary tests.

## Observer review: follow current process authority

The selected [Process implementation][process-source] replaces its task in
`notifyCheckin`. A task port obtained before replacement identifies that task;
reading its tokens alone cannot establish which task the Process currently uses.
An observer must follow the current authority through a permitted public lookup,
and distinguish inaccessible or retired tasks from a successful observation.
Otherwise an old-task result can hide an incorrectly early task replacement.

The [token implementation][token-source] exposes real/effective IDs, but those
tokens contain neither saved IDs nor installed supplementary groups. They are
partial observations. The selected [process-info adapter][process-info-source]
is also unsuitable as a complete observer: its BSD process-info UID/GID fields
are assigned from cached caller `sys_getuid()`/`sys_getgid()` values, including
the fields labelled effective and saved. It does not independently report the
target process's six-ID state. Fixing that general adapter is separate work; a
test must not treat it as an oracle in its current form.

Current credential readers do not wait on the pending-exec counter, but future
valid serialization must not be rejected merely because a reader blocks while
an experiment holds an exec boundary. The harness must release the controlled
transition and distinguish correct bounded serialization from failed cleanup or
deadlock. A native syscall event can establish when native exec was attempted;
it cannot by itself establish the guest credential commit. No managed-exec
tracing harness or complete successful-exec observer has been implemented or
qualified here.

### Concrete current-Process observer prerequisite

A read-only follow-up of the same selected source rules out two apparent
shortcuts. The [sysctl process adapter][sysctl-process-source] also substitutes
cached caller IDs into the requested target's credential fields, and does not
populate its installed-group fields. Switching public entry points therefore
does not repair the observation. Fresh Mach task lookup performs a new registry
lookup, but the selected [task lookup hooks][task-lookup-source] select and retain
the task without the Process lock used by replacement. This is a synchronization
concern identified in source, not a reproduced race. Even a correctly retained
current task token would still omit saved IDs and supplementary groups.

The next general component increment should obtain a target-specific,
lock-coherent snapshot through the current `Process`, preserving the existing
task credential and Process group storage. Existing public process-info adapters
can then consume that authority for the fields their public structures actually
represent. Selection, task lifetime and group/credential reads must share the
same synchronization relationship as replacement and mutation. Waiting on a
task lock must not leave the caller treating a retired task as current.

That work must also preserve the existing public interface's caller/target
authorization, guest namespace identity, exit and PID-reuse handling, and
explicit errors for denied or unavailable state. Public structure capacities
must remain respected; truncated groups cannot be reported as a complete group
observation. This review selects no new wire format, permission exception,
public symbol or test-only diagnostic path.

### State observation does not identify an exec transaction

The selected [checkout handler][checkout-source] records a managed checkout
before replying. `Process::noteExecCheckout` increments a counter, while the
pipe monitor later calls `noteExecFailed` for a returning native failure.
Replacement main-thread check-in drives task replacement and clears pending
accounting. These paths establish useful source ordering, but the counter is
not an independently observed, transaction-identified credential candidate.

A correct snapshot of unchanged committed state cannot distinguish preparation
not yet reached, correctly completed preparation, omitted preparation, or a
cancel operation still pending. Native exec completion and immutable valid-image
provenance cannot alone distinguish those histories either. The current valid-
image `E2BIG` test remains useful returned-call evidence without supplying this
missing witness.

The full case therefore also needs an externally orderable observation bound
to the particular managed attempt: preparation while the old state remains
authoritative, then that attempt's confirmed replacement commit or cancellation
after a returning failure. This belongs to the general Process/checkout/check-in
component and needs a reviewed interface consistent with its existing authority.
An implementation's event saying that it committed must still be correlated
with independent public credential observations. No such complete witness is
implemented by this source review, and no full-gate output is produced from it.

## Provenance

This contract uses public API manuals, the supplied working architecture, and
the selected Darling source and tests to identify coverage boundaries. It does
not infer Darwin acceptance from Linux behavior or the implementation under
test. No proprietary Apple implementation or restricted cryptographic source
was used.

[fork-manual]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/bsd/man/man2/fork.2
[exec-manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
[fork-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/fork.c
[exec-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c
[fork-snapshot-test]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/tests/host/fork_snapshot_test.cpp
[fork-reservation-test]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/tests/host/fork_reservation_test.cpp
[checkin-test]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/tests/host/call_fork_checkin_test.cpp
[process-source]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/src/process.cpp
[token-source]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/duct-tape/src/task-credentials.c
[process-info-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/misc/proc_info.c
[sysctl-process-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/sysctl_proc.c
[task-lookup-source]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/src/server.cpp
[checkout-source]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/src/call.cpp
