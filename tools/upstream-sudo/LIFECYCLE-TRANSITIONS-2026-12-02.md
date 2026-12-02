# Managed exec and fork completion — 2 December 2026

This is the **protocol-1 implementation record** for candidate
`9bddae118f8ec2d9c0a688dcd55ff19117bd591a`. Its complete execution is recorded in
[the fourteenth-candidate report](FOURTEENTH-CANDIDATE-RESULTS.md). The subsequent
[protocol-2 source-object handoff](EXEC-IMAGE-HANDOFF-2026-12-02.md) extends the
checkout/check-in layouts and connects ReadableObject to direct-image loading.
The protocol-1 descriptions and local comparison counts below remain historical.

## Agreed implementation scope

The user accepted the lifecycle proposal after discussing remaining work item 2.
The first qualification target remains the existing x86_64 Root launcher mode
with an ordinary guest caller and managed Mach-O images. Credentials stay under
`Process`: task credential fields and Process supplementary groups form one
logical state. Account lookup remains Libinfo → OpenDirectory → PAM. Filesystem
behavior belongs in the existing shared object and path layers.

This increment requires matched server, XNU emulation and loader sources. Restart
a prefix when changing those components; mixed-version operation is not a
supported upgrade path. No host UID/GID changes, new privileged launch mode,
root-only substitute caller, alternate backend or production overlay option is
introduced. Rootless and NonRoot remain independently unqualified.

The implementation separates early registration needed by loader RPCs from
successful ordinary exec completion. The selected operation has an exact Process
identity and attempt number. This is operation correlation, not proof of image
origin, executable immutability, native exec occurrence or set-ID authority.
Trusted shared filesystem ownership and executable provenance remain required
before any new privilege activation.

## Connected managed exec path

1. XNU emulation uses the existing `mldr_path` RPC to obtain the loader path and
   negotiate protocol version 1. The request layout and call number remain
   unchanged. An old or malformed reply is rejected by the actual generated
   transport before output fields are published. A version mismatch returns an
   error before checkout or native exec. New call numbers are appended.
2. Managed checkout returns both the server's Process lifetime identity and its
   non-reused attempt number. The request's monitor pipe still identifies native
   failure. A returned error sends cancellation on that invocation's pipe and
   closes its descriptors. Classification read failures also close the image
   descriptor before returning.
3. The wrapper removes caller-supplied `__mldr_exec` carriers and installs exactly
   one canonical `1:process_identity:attempt` value for managed images/scripts.
   Both numeric identity fields must be nonzero and fit in `uint64_t`; duplicate,
   malformed, unknown-version or noncanonical carriers are rejected. The value
   does not carry credentials or grant authority.
4. The loader parses its original environment, retaining the tuple across the
   existing layout and architecture retries. Initial launch registers the
   process lifetime reader before version lookup. Managed launch negotiates
   through the known call before issuing `exec_checkin`, with no fallback to
   ordinary initial registration. Kernels using the existing pidfd lifetime
   path need no inherited pipe; older kernels require the existing writer.
5. Early exec check-in requires the authenticated main Thread, exact Process
   lifetime, pending attempt and a supported architecture. Selection retires
   the old image's pending cohort before any suspending work. A delayed failure
   callback from that cohort cannot cancel the selected replacement or a later
   image's attempt. Legacy initial/fork registration cannot consume an attempt.
6. `Process` prepares the new task, main duct-tape thread and all five semaphores
   outside its native lock. Null native allocation results return `ENOMEM`.
   Publication rechecks death, operation identity, current task and main Thread;
   all required objects exist before their owning references are exchanged.
   Retired resources are released outside both Process and Thread locks.
   Thread-context disposal checks the exact duct-tape object, so discarding an
   unpublished candidate or releasing an old thread cannot retire its successor.
7. During this selected replacement, credential reads observe committed state;
   credential mutations, supplementary-group publication and another checkout
   return `EBUSY`. Existing committed IDs, groups and sticky taint are preserved
   at early registration. The current code-signing registration flow runs on the
   new task. No ordinary saved-ID effect occurs at that early step.
8. After image loading, the existing code-signing gate, stack construction and
   image metadata calls succeed, the loader issues `exec_complete` for the same
   tuple immediately before starting guest code. Completion revalidates the
   current task after a contended credential wait and applies the existing
   ordinary exec saved-ID operation exactly once. It then retires the operation
   and reports `NOTE_EXEC`. Unknown, retired and replayed tuples cannot commit.
9. The private carrier is removed from native and guest environments. Cleanup
   keeps all surviving string addresses stable even if `setenv` during retry
   separated the native pointer array from the original environment. Rejected
   check-in/completion or a loader failure exits without starting guest code.

The two failure boundaries remain distinct. If native `execve` returns an error,
its attempt is canceled and the old committed state remains. After native exec
has replaced the address space, loader failure cannot resume the old image.
Preparation failure leaves the previous committed credential state, with an
incomplete selected operation until death. If event notification fails after
credential completion, the RPC returns a bounded error; the committed operation
stays retired and cannot be applied again. Neither case is reported as successful
guest image activation.

This protocol does not yet connect a coherent preparation snapshot to the exact
native exec boundary or authenticate a pinned executable's guest ownership.
Those runtime gates remain independent. The existing documented ordinary exec
saved-ID operation is distinct from the unresolved `setreuid`/`setregid` saved-ID
rule in remaining work item 3.

## Shared readable executable object foundation

`Filesystem::ReadableObject` builds on the existing `Object` and FD ownership
abstractions. It duplicates a borrowed readable regular-file descriptor as
close-on-exec, never reopens a pathname or upgrades access, and preserves outputs
on error. Positioned reads preserve the shared file offset. Fresh native
metadata and held-reference comparisons work after rename/unlink and descriptor
number reuse.

The object preserves an opened file reference, not immutable contents. Its
mount/device/inode observations are not a persistent ownership key; native
mode/UID/GID observations do not establish guest ownership or set-ID authority.
It is compiled production infrastructure but is not yet wired into checkout,
loader mapping or a guest ownership database. See the component's
[scope and controls](../../src/external/darlingserver/tests/readable-object.md).

## Fork installation completion foundation

A `ForkReservation` now records an exact issuer ownership identity independently
of the captured snapshot. Consumption transfers the snapshot and a move-only
server-private completion handle. The handle reports complete installation or
failure once; dropping an unfinished handle records cancellation. Each operation
has its own nonblocking close-on-exec eventfd. Installation and notification
outcomes remain separate, including notification failure and out-of-order
completion. Pending reservation abandonment releases the snapshot outside its
native mutex.

This foundation does not activate a fork RPC or replace the existing fork wait.
The current native bridge surrounds libc `fork`; it does not expose a boundary
inside libc after every prepare callback and before native creation. A logical
credential admission interval must preserve callback/reentrancy obligations and
release parent mutations before waiting for child installation. A late PPid
lookup or a transferable descriptor does not prove historical parentage after
parent death. Those ordering and child-binding contracts must be established
before activation; no guessed lineage fallback or raw-fork replacement is added.
See the [component protocol and tests](../../src/external/darlingserver/tests/fork-reservation.md).

## Validation and acceptance

The source composition adds five mandatory host CTest names to the existing
137: `darlingserver_fork_completion`, `darlingserver_readable_object`,
`darlingserver_exec_protocol_transport`, `mldr_exec_transition`, and
`mldr_xnu_exec_transition`. All original 128 baseline cases and the nine earlier
recovery component cases remain required. A count cannot substitute for their
exact names; the acceptance controls reject any missing new case as well.

The server controls execute the actual Process, RPC and Thread disposal bodies
with controlled task/runtime adapters, native pipes, allocation failures and
contention schedules. Wire controls execute actual generated clients over native
datagram transport and the production carrier parser. Loader controls execute
actual loader startup, environment, retry and stack code with controlled mapping,
image validation and RPC endpoints. The XNU caller controls execute actual
wrapper/helpers with native files/pipes and controlled server/native-exec
boundaries. These scopes establish component behavior, not independent successful
privileged guest entry, native-boundary atomicity or full sudo qualification.

Focused local results before composition are:

| Control | Current source | Published-source comparison |
|---|---|---|
| Server Process/RPC/Thread disposal | 79 checks pass; ASan/UBSan pass | Server `4c6c93b3`: 51 checks execute with 21 failed assertions. |
| Generated wire and carrier parser | 46 checks pass; ASan/UBSan pass | Server `4c6c93b3`: 37 checks execute with 7 failed assertions. |
| Loader startup/environment/retry | 43 checks pass; ASan/UBSan pass | Root `a7d32c74`: 36 checks execute with 20 failed assertions; seven new-helper controls are unavailable. |
| XNU exec caller | 54 checks pass; ASan/UBSan pass | XNU `c22807a0`: 54 checks execute with 17 failed assertions. |
| Fork completion | 37 checks pass; UBSan and ASan/UBSan pass | The new completion API is absent on the baseline; the separate existing factory missing-issuer check fails there and passes here. |
| Readable object | 58 checks pass; ASan/UBSan pass | The component is absent on the baseline; missing-source compilation is not counted as a behavioral reproduction. |
| Adjacent registered server regressions | 24/24 CTest cases pass | Existing credential/group, construction, fork snapshot, Process-info, Call-factory and generated transport assertions retained. |
| Acceptance ledger | 71 tests pass | Includes each new name being required independently. |

The historical function-body comparisons retain the old implementation bodies;
only fixture signatures adapt where the private RPC/API differs. Sanitizers run
with leak detection disabled in this executor. Component test documents preserve
reproduction commands and exact scope.

Complete matched-source build, installation and guest execution must be recorded
on the exact candidate. Existing failure/not-run classifications remain intact;
host controls cannot replace a guest gate. The workflow continues to use only
the user's public forks, existing `ci-approval`, and standard free
`ubuntu-26.04`, with no Actions cache or artifact upload.

## Provenance

The internal protocol and ownership code are independently implemented from this
repository's existing contracts and the agreed design. The ordinary exec effect
is described by Apple's public [execve manual][execve]; callback placement and
native lifetime limits follow the public Linux [fork][fork],
[pthread_atfork][atfork] and [getppid][getppid] interfaces. Component documents
identify the open/read/descriptor/eventfd contracts used by their native tests.
No restricted source, Apple binary inspection, external implementation copying,
application-specific exception or new dependency was used. No undocumented
saved-ID quirk was introduced.

[execve]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
[fork]: https://man7.org/linux/man-pages/man2/fork.2.html
[atfork]: https://man7.org/linux/man-pages/man3/pthread_atfork.3.html
[getppid]: https://man7.org/linux/man-pages/man2/getppid.2.html
