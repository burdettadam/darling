# Ordinary managed-exec witness: proposed design

**Guest witness planned, not implemented or qualified.** This document defines
a bounded partial runtime witness. No guest controller, workflow change or
runtime result is provided by it. A separate native control now measures the
server queue/transport segment described below; the complete public event-fence
mechanism still needs validation before the guest harness is implemented.
It does not satisfy the complete
[fork/exec transition gate](TRANSITION-BOUNDARIES.md), privileged entry, or the
separate paired-setter saved-ID review.

The source assessment uses root
`3aedc87309e25b563370b1513d1cbcccee21e3b4`, server
`514e05890d8881adbbbdbfc4d29fb07c65b0513d`, XNU
`bcf98d81d4448ff867017d0b255425fbf9101a22`, and libkqueue
`472cd5020841035546d6658fb713c6dc8e30811d`. These identify inspected source,
not an execution of this proposal.

## Scope and actors

The accepted lifecycle separates early replacement registration from completion
after image, code-signing and stack preparation, immediately before guest entry.
An ordinary-account experiment can observe the actual handoff and public event
ordering while set-ID entry remains unavailable.

Use an ordinary guest target, a distinct signed replacement image, and a
separate ordinary guest observer. The target waits for control, attempts the
valid managed image with an oversized argument, reports a returning error, and
later performs a successful ordinary exec. The observer subscribes to the
target's public `EVFILT_PROC/NOTE_EXEC` events and reads current target state
through `proc_pidinfo` and `sysctl(KERN_PROC_PID)`. It does not consume retained
old task ports or private server fields.

A fixture-only native controller follows the existing
[fork controller's identity and cleanup design](../credential-boundaries/README.md):
nonce-bearing endpoints, native peer credentials, pinned process handles,
namespace/starttime binding, complete image hashes and bounded cleanup. It
attaches only to the verified target main thread. All guest roles retain the
original ordinary native IDs/groups and lack effective native capabilities.
Native controller privilege does not count as guest privilege.

## Independent transport checkpoints

Use native syscall entry/exit stops, `PTRACE_GET_SYSCALL_INFO` and native exec
events. At stopped `sendmsg`/`recvmsg` boundaries, read only bounded message
buffers belonging to the verified fixture. This extends the older controller's
observation mechanism and needs its own capability and malformed-input controls.
It neither writes tracee memory nor reads instructions, server memory or
unrelated processes.

The [RPC generator][generator] defines the actual checkout, `exec_checkin` and
`exec_complete` wire structures. Derive parser sizes and offsets from the exact
generated headers, and bind their hashes to the record. Check native ABI,
lengths, flags, ancillary indices, descriptor identities, request/reply pairing,
protocol version and the nonzero Process-incarnation/attempt tuple. Reject
truncation, ambiguous reads, unexpected replies and changed identities.

The actual [XNU `sys_execve`][execve] transfers the opened direct Mach-O source
and a listener pipe at checkout, then attempts native exec. The
[server handlers][calls] connect those calls to `Process::noteExecCheckout`,
`beginExecReplacement` and `completeExecReplacement`. Observing their existing
wire requests and replies provides externally controlled checkpoints. A reply
code alone does not attest the server's internal state; public observations
remain separate evidence. No production logging or test-only reporting hook
is proposed.

## Proposed execution order

First bind the target and observer to the intended prefix and images. Require
successful public event subscription and initial public state observations
before releasing the target. Use one controlled managed attempt at a time.

| Hold point | Required observations |
|---|---|
| Successful managed checkout reply | Record its exact tuple, listener and image identity. While the target is stopped, observe the old image and unchanged public current-Process state. |
| Native exec entry and return | For the failure lane, require actual native `E2BIG`, no replacement event, and the original guest image's returning public error/state report. |
| Native replacement event | Bind the surviving process, loader, inherited source and tuple. Record bounded pre-registration loader retries as one lineage; do not label each retry a new attempt. |
| Successful early-registration reply | Hold the loader before completion. Obtain fresh public state and a causally fenced pre-completion event observation. |
| Completion request before send | Verify the same tuple and retain a final pre-completion hold. No completion reply or public event may substitute for this earlier observation. |
| Successful completion reply | While the target remains stopped, require the correctly bound public event and state observations. Then release the replacement to its first explicit fixture observations. |

[Loader `checkin_process`/`setup_space` and `main`][loader] establish where the
selected source registers and later completes. The witness must observe those
transactions, rather than infer them from native exec or checkout-pipe EOF.

[Process `credentialSnapshot`][process] follows the current task with the
Process's installed groups. The public adapters consume that snapshot through
[process-info][proc-info] and [sysctl][sysctl]. Record complete represented
fields, errors and public group-layout rules; do not present separate getters
as an atomic snapshot or truncate a group list into a successful observation.
If an observer legitimately blocks behind the held transition, release and
record the bounded outcome; an unavailable interleaving is not a pass.

## Event-fence prerequisite

An empty nonblocking `kevent` or a delay cannot prove that no earlier event
exists. In the inspected [server event path][kqchan],
`Process::_notifyListeningKqchannels` calls `Kqchan::Process::_notify`, which
queues an event and requests notification. `Kqchan::_sendNotification` can defer
delivery; `Kqchan::setup` also retries outbox sends after backpressure. The
event can therefore precede its public delivery.

A candidate fence is a completed public `EV_ADD` modification with `EV_RECEIPT`
on the same fresh process-event channel, followed by a drain while the target
remains held. This needs a causal proof covering subscription completion, the
earlier phase reply, event/outbox ordering, modification acknowledgement,
deferred sends and the subsequent read. A receipt by itself is insufficient.

The source-based candidate argument applies only to a fresh channel with no
earlier process-event read, notification acknowledgement or outstanding
notification/read request. Under those conditions, synchronous event queueing
precedes the held target reply, and the later modification reply enters the
same FIFO after any event notification. A deferred-read state is a separate
case; it must not be folded into this fresh-channel argument or cleared by
retrying away an unexpected notification.

The pinned [libkqueue process filter][libkqueue] makes this nontrivial.
`evfilt_proc_knote_modify` sends a modification and expects its reply directly;
an already queued notification can instead produce an invalid-reply error.
`evfilt_proc_copyout` separately consumes notifications and requests event data.
Such an error must be retained conservatively, never discarded or retried into
an apparent event-free pass. The corresponding server paths are
`Kqchan::Process::_modify`, `_read` and `_checkForEventsAsync`.

Validate the proposed fence against an earlier queued event, deferred delivery,
an empty queue and endpoint failure before implementing the runtime witness.
If it cannot establish absence, retain only positively observed ordering and
leave the pre-completion absence claim unqualified. This is an engineering
prerequisite, not a request to reopen the accepted lifecycle design.

The [native server ordering control](../../../src/external/darlingserver/tests/kqchan-ordering.md)
at server revision `e4438b6346ae1fdc39b0e4a086221b8649f8de6e`
now executes the actual class defaults, selected complete Kqchan methods and
MessageQueue over real nonblocking sequence-packet sockets. Its 33 local checks
cover fresh empty/queued cases, actual native backpressure and retry, actual
process-event reading, endpoint EOF and strict observation guards. An explicitly
supplied deferred-read state demonstrates that acknowledgement alone can precede
an already-pending event. A deliberate queue-reversal control fails four checks;
a separate premature-send-callback control fails two. A monotonic scheduler
enqueue count and a native empty observation before retry keep blocked sends
distinct from partially delivered packets or checks already drained by the fixture.

Those measurements cover the queue segment, with controlled registry, monitor
and scheduler seams. They do not execute the public libkqueue client, establish
the target-RPC-to-event causal relationship or demonstrate the deferred read as
a concurrent guest schedule. The public subscription/modification/drain and
native tracee-buffer capabilities remain unvalidated, and the guest witness
remains unimplemented.

The subsequent [public receipt source assessment](PUBLIC-EVENT-RECEIPT-ASSESSMENT-2026-12-02.md)
identifies a further client prerequisite: failed modification paths can return
failure without assigning a nonzero errno while the common receipt path uses
that value as its status.
A zero-status receipt therefore cannot be accepted as the required fence on
this source assessment alone. No public-client regression or reviewed repair
has executed, and the isolated untested draft is outside the published candidate.

## Cancellation and credential limits

In the protocol-2 composition, after returning native failure XNU writes the failure byte and closes its
listener writer. The [checkout monitor][calls] later invokes
`Process::noteExecFailed`; that [method][process] removes the pending attempt.
Observing the byte proves notification, not completed retirement. A later
successful ordinary exec can retire an old cohort and therefore cannot by
itself prove that cancellation had already removed its attempt. Independent
cancellation-retirement evidence remains unresolved; this design adds no
private status query to manufacture it.

The subsequent [protocol-3 local batch](../LOCAL-BATCH-2026-12-02.md) now adds
a production `exec_cancel` operation. A successful matched-incarnation/attempt
reply establishes that the issued ID is absent from pending state, following
release of that pending owner outside the Process lock. The caller requests it
after failure notification and cleanup, retaining its original errno and the
listener fallback. This is a real lifecycle operation, not a test-only query.
An independent runtime witness still must bind the actual request/reply to the
observed attempt; the local controls do not provide that execution. The
acknowledgement cannot reverse active/completed replacement or establish
credential publication or closure of separately retained source references.

Ordinary real/effective/saved IDs can all be equal. Prematurely copying effective
IDs into saved IDs then produces the same public values as correct completion.
The event witness can discriminate public event timing, but does not establish
saved-ID publication timing, privileged recovery permissions, trusted owner/mode
provenance or every stale-candidate effect. A loader failure after native
replacement also cannot be reported as return to the old image.

## Planned integration and records

Use the existing public `ubuntu-26.04` runner and `ci-approval` environment, the
source-built SDK/signer, ordinary mode-0755 fixtures and a disposable prefix.
Integrate into the existing `primitives` phase; no additional workflow, paid
runner, cache or artifact upload is needed. The new tracing/buffer-reading and
event-fence capabilities have not been measured. Denial, timeout or incomplete
cleanup remains a failed or incomplete observation.

Proposed separate outputs are `results/credential-exec-witness-build.status`,
`results/credential-exec-witness.status`,
`privilege-contracts/results/credential-exec-witness.{json,xml}` and
`privilege-contracts/logs/credential-exec-witness.log`. They would be registered
in `PHASE_EXTRA_OUTPUTS["primitives"]` and produced before [phase sealing][phase].
Record exact source/runtime receipts, parser/controller/fixture/loader hashes,
native identity, ordered checkpoints, public observations, exits and cleanup.

Use observation-specific fields such as checkout acknowledgement, native
returning failure and fenced event order. Retain
`full_transition_qualified=false`, `exec_boundary_qualified=false`, and false
privileged/saved-ID qualification. The complete two-case gate's filenames remain
untouched. No test results or implementation approval are asserted here.

## Provenance

This design follows the linked project sources and existing public-interface
contracts. Source inspection informs scheduling, not undocumented Darwin rules.
No restricted source, binary instruction inspection or external implementation
copying was used.

[generator]: https://github.com/burdettadam/darlingserver/blob/514e05890d8881adbbbdbfc4d29fb07c65b0513d/scripts/generate-rpc-wrappers.py
[execve]: https://github.com/burdettadam/darling-xnu/blob/bcf98d81d4448ff867017d0b255425fbf9101a22/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c
[calls]: https://github.com/burdettadam/darlingserver/blob/514e05890d8881adbbbdbfc4d29fb07c65b0513d/src/call.cpp
[process]: https://github.com/burdettadam/darlingserver/blob/514e05890d8881adbbbdbfc4d29fb07c65b0513d/src/process.cpp
[loader]: https://github.com/burdettadam/darling/blob/3aedc87309e25b563370b1513d1cbcccee21e3b4/src/startup/mldr/mldr.c
[proc-info]: https://github.com/burdettadam/darling-xnu/blob/bcf98d81d4448ff867017d0b255425fbf9101a22/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/misc/proc_info.c
[sysctl]: https://github.com/burdettadam/darling-xnu/blob/bcf98d81d4448ff867017d0b255425fbf9101a22/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/sysctl_proc.c
[kqchan]: https://github.com/burdettadam/darlingserver/blob/514e05890d8881adbbbdbfc4d29fb07c65b0513d/src/kqchan.cpp
[libkqueue]: https://github.com/darlinghq/darling-libkqueue/blob/472cd5020841035546d6658fb713c6dc8e30811d/src/linux/proc.c
[phase]: ../run-phase.py
