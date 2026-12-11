# Native work checkpoints and interruptible admission

## Status and source

This second feature batch (v37) and the preceding accepted-work batch (v36)
are **UNTESTED**. Review consisted of reading source and diffs. The user has
prohibited tests until approval; no tests, builds, compiler or syntax checks,
linters, guest runs or runtime probes were run by this continuation. No CI was
requested.

| Source boundary | Commit |
| --- | --- |
| Root baseline | `5ea9060944217961f8a3c6c6c65b622512ead327` |
| Server baseline | `4fdc70dd911a68827e2b3e7f386b6ead580b69bd` |
| Published Server | `b090e57c6c636c3db4eb58e6ac9c54ab1d3fe62a` |
| Published Server tree | `5772c5823c61f3ac0cfc607b96a973f482810e71` |

The Server increment descends from the Server baseline above. Development
remains on `work/sudo-managed-exec`.
The preceding implementation is described in
[accepted native work and cooperative retirement](ACCEPTED-WORK-LIFECYCLE-2026-12-11.md),
and its complete latest-checkpoint text is preserved in
[accepted-work history](CHECKPOINT-HISTORY-THROUGH-ACCEPTED-WORK.md).

## Selected lock admission

`NativeWorkContext` carries a retained cancellation predicate and an optional
steady-clock deadline. `NativeWorkOutcome` distinguishes an ordinary native
error from `Cancelled` and `TimedOut`; a stopped operation is not successful
merely because its native error field is zero. Legacy integer overloads remain
available through contexts without cancellation.

Controlled regular/directory description operations, filesystem-authority
reads and preparation, capture transport, and mapping/smaps worker admission
now use timed mutexes with cooperative wait slices capped at 25 milliseconds.
A failed admission does not read or alter guarded offsets, flags or directory
cursors. Existing noncontrolled callers retain their locking behavior.

The predicate reads copied cancellation-token state only. It does not acquire
Process or Thread locks while a lower resource mutex is held. Deep guest work
responds to lifecycle retirement; `ExplicitRequest` is excluded from this
predicate. Process remains responsible for deciding whether an operation may
publish against its selected owner, image, admission and attempt.

## Lower operation coverage

| Operation | Added checkpoints |
| --- | --- |
| Regular reads | Description and authority admission, each native read/EINTR retry, and candidate publication. Counted reads retain checks at chunk boundaries. |
| Directory preparation | Description/authority admission, both edge-enumeration passes, each encoded record, and final candidate publication. |
| Executable preparation | Authority admission and boundaries between immutable payload selection, native opening/pinning, sealed capture, header validation and publication. |
| Sealed payload copy | Each 16 KiB source chunk, partial destination writes and interrupted retries, followed by source observation, seal and reopen boundaries. |
| Sealed payload hashing | Each sealed-copy hash chunk and the final verified-output publication. |
| Initial/replacement memory capture | Timed admission, transport preflight, send/receive polling and retries, descriptor validation and result publication. |
| Supervisor standard observation | The same transport controls, bounded receipt decoding and exact phase-result publication. |
| Mapping and residency workers | Cancellation-aware admission to the selected maps/smaps cursor lock, retaining the existing query/scan and publication checks. |

Filesystem callers do not gain a new whole-operation deadline. These checks
extend the accepted-work lifecycle into lower operations while retaining its
actual-callback-return completion rule.

## One transport budget and response ownership

Initial capture, replacement capture and standard observation each start the
existing 15-second budget at method entry, before mutex admission. An earlier
caller deadline is retained. Admission, preflight, poll slices, retries,
validation and local publication use that same deadline. A poll slice expiring
causes another checkpoint; it does not reset the budget or itself declare a
transport timeout.

A stop before any send attempt leaves the capture tuple or phase and its
channel available. Once a send has been attempted, a failed or stopped exchange
consumes that exact attempt and retires the channel. A later operation cannot
reuse it and misattribute an old response. Cancellation remains typed for the
current Process caller; later use reports the existing unusable-channel cause.
Timeout retains the existing transport timeout result.

Successful `recvmsg` rights are owned or closed before a cancellation checkpoint
can return. Exact echoed bindings, supervisor credentials, descriptor shape,
native lifetime checks and Admit/Confirm receipt associations remain required.
Cached results also receive a stop checkpoint before local publication. No
packet, credential or supervisor protocol format changed.

## Authoritative status and partial progress

Process combines the lower outcome with a fresh publication-status check.
Concrete native errors retain their existing precedence. A stopped operation
uses the existing stale/dead/retired selection result; a still-current timeout
retains the transport timeout result. An inconsistent lifecycle stop is refused
as an internal failure, never accepted as an empty successful result. No new
guest cancellation errno is introduced.

Read delivery retains its existing positive-prefix rules. Bytes actually
delivered remain eligible for the corresponding shared-offset commit even if
a later source chunk stops; source bytes merely prepared are not delivered
progress. Lock admission is recorded separately from later checkpoints, so a
later stop does not invalidate ownership needed to commit that accepted prefix.

Directory delivery retains its exact records-plus-cookie acceptance boundary.
The acceptance/commit step has no intervening cancellation checkpoint that could
split that existing transaction. These rules do not authorize publication into
a stale image; Process still performs its authoritative checks.

## Evidence and remaining limits

The last validated runtime remains root
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).
That runtime does not validate v36 or v37. Unmodified sudo remains
**NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**. Restricted startup and
production activation switches remain **OFF**.

Cooperative slices are not a callback completion-time guarantee. Native
syscalls already executing, confinement/open/pin/header helpers, allocation and
worker scheduling are not interrupted. Legacy path resolution and bounded
record/parent searches still lack internal cancellation checkpoints. Other
unconverted lock paths and Process-lock waits before or after lower work can
remain unbounded. A local checkpoint is not an atomic Process publication.

No callback drain or blanket join was added. Final predecessor destruction,
all-old-work completion, observer retirement, restricted activation, selected
native fork and full sudo/plugin execution remain separate unfinished
milestones. Test fixtures and compile/runtime validation remain deferred until
explicit approval; source inspection supplies no new runtime evidence.
