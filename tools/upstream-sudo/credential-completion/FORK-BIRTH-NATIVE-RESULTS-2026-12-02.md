# Native fork admission experiment: five measurements completed

The separate public-fork [run 46988545934](https://github.com/burdettadam/darling/actions/runs/46988545934),
[job 143848869633](https://github.com/burdettadam/darling/actions/runs/46988545934/job/143848869633),
attempt 1, completed successfully on 2 December 2026 at 22:48:04 UTC.
It executed exact source
[`1f16b27992a003d590b58f3401876ec0ffaf8c71`](https://github.com/burdettadam/darling/commit/1f16b27992a003d590b58f3401876ec0ffaf8c71),
tree `76849c38c6a4674d5fc4916b3fcafee8f5f71f6c`, on
`test/sudo-native-fork-birth`. Its parent is the fifteenth integration candidate
`769fb7ec53f695f84de32f4bc176f64e457ff788`; this separate experiment is not that
candidate's full integration result.

**All five fixed native cases completed and cleanup was observed.** The modeled
gate spanning prepare callbacks demonstrated the specified dependency cycle.
The narrower syscall-entry interval completed this fixture. Parent death before
reading the birth event lost the usable event message: `PTRACE_GETEVENTMSG`
returned `ESRCH`. The child stop still permitted cleanup, but historical-parent
binding remained unresolved. A birth recorded before parent death survived
reparenting in the separate recorded-birth case.

The fixture's admission gate and credential generations are a model. The linked
native bridge, libc callbacks, mutex contention, kernel trace events, pidfds,
process exits and reparenting are actual observations. No Darling credential
state was installed. Guest inheritance, production admission, privileged entry,
authenticated orphan registration, production tracer selection and independent
guest-witness replacement all remain **false**.

## Exact source and environment

The [native-only sources and driver](https://github.com/burdettadam/darling/tree/1f16b27992a003d590b58f3401876ec0ffaf8c71/tools/upstream-sudo/credential-boundaries/native-admission)
link the unchanged committed `native_fork.c` and `socket_bitmap.c` with an
independently written fixture. The public job used the existing `ci-approval`
environment and standard `ubuntu-26.04` runner, with native UID/EUID/GID/EGID
**1001**, x86_64 Linux **7.0.0-1020-azure** and glibc **2.43**. No sudo, tracing
policy change, Actions cache or artifact upload was used by the experiment.

| Evidence | SHA-256 |
|---|---|
| Probe source | `e7ed795208078380f5cbeeb3b85c31a998f34b5264b7598bd4050e7b6b66c0d3` |
| Build/report driver | `f9345c3eca79352c11b1053e3cc40631c8191460cd27c7451bccbf4279aee7d3` |
| Native executable | `d7afaca4cd3807de711832cf14d5b391847b2ef98804f571357d768968852674` |
| Source/tool inventory | `847b73f4ef85cb3bfb317641bac1c3ed59fb031f45a725c2603f559841e59817` |
| Native JSONL records | `65fb8871a8bcb1b0a74224f321d4cfa26ff1a585babcddc73be4b7fad13e1d86` |
| Measurement report | `591e30c78dcb2a4a2d9d4166d21568b67a583dafbe4acc788d644b13039d6efb` |
| Complete decoded job log, 62,911 bytes | `857157cc6e692cd8c65bc0cbbef47a31f8265f2ba29f1c846e67b47744872187` |

The driver verified committed production bytes and rechecked all inputs after
execution. The probe and bridge used strict warnings; only the unchanged bitmap
translation unit's existing signed-comparison warning was nonfatal, and the
warning remains in the build log. Each case observed native creation syscall
**56 (`clone`)**, audit architecture **3221225534 (`AUDIT_ARCH_X86_64`)**, once.
This is a measured route for this libc/kernel, not coverage of every creation
syscall, retry or architecture.

## Results by case

| Fixed case | Actual observations | Interpretation |
|---|---|---|
| Prepare-spanning model | Creator callback mutation completed. The sibling remained parked by admission while owning the application mutex. The creator observed that mutex as busy. Both dependency edges were recorded before the supervisor opened the gate; the real fork then completed. | The specific owner-only broad interval has a callback dependency cycle. Recovery was an explicit experiment action, not evidence that the design makes progress on its own. |
| Syscall-entry model | Prepare callbacks and the first sibling mutation completed before syscall entry. Entry generation was 2; the sibling's next mutation parked while the gate was closed. A kernel birth and child pidfd were retained. Admission reopened and parent generation reached 3 before child userspace resumed; the child's COW generation remained 2. Parent and child callbacks and bitmap cleanup completed. | The narrower interval produced the intended ordering for this fixed model, with the parent mutation completing before child installation/return. It does not prove a production server admission or drain protocol. |
| Kill before creation | Parent was stopped at creation entry and killed through its pidfd. Native wait status was SIGKILL. No birth event, child or child callback was observed. | This invocation was canceled before an observed native birth. Cleanup found no remaining children. |
| Kill before event message | A parent fork event was observed, then the parent was killed and its pidfd became terminal before `GETEVENTMSG`. The request returned `ESRCH` (3). The automatically attached child stop was later consumed; child userspace was never resumed and it was killed and reaped. | A cleanup identity survived, but no recorded kernel parent/child message was obtained. Historical-parent binding remains unresolved; the topology or a later PPid is not substituted for it. |
| Kill after recorded birth | The parent event returned child PID 2302 and its pidfd/initial stop were retained before parent PID 2300 was killed. The child then ran with copied generation 2, reported supervisor PPid 2288, and completed its child callback, thread reset and bitmap cleanup. | A previously recorded relationship remained available after reparenting in this fixture. It does not repair the preceding lost-record case or qualify Darling orphan registration. |

All cases reported cleanup completed and `ECHILD`, with native return zero and
no outer timeout. Numeric PIDs above identify this invocation only. The
supervisor was an explicit process-local subreaper; that is not a claim about
Darling's reaper topology.

## Consequences for production work

The experiment narrows the design question. An owner-only gate around the whole
libc prepare interval cannot be assumed to preserve callback progress. Starting
after callbacks at a kernel-observed creation entry is a candidate for further
design, because this model demonstrated the required order. It is not selected
for activation by the result.

The bridge still owns its socket-bitmap mutex at that entry. The experiment's
atomic model neither calls the server nor needs the stopped creator to finish
an admitted RPC. A production proof must cover already-admitted mutations,
server task waits and any dependencies on that creator or bitmap. It also
needs exact Process/creator/operation binding, concurrent and nested forks,
creation failure/restart coverage and complete inherited state.

The pre-message death result is a concrete missing authority case. A parent
pidfd observes death but did not preserve this event message on the measured
kernel. An automatically traced child can be cleaned up without thereby
authorizing credential installation from a particular historical parent. The
implementation must resolve that contract before it claims orphan-safe birth
binding.

Production tracer ownership also remains open: the existing independent guest
controller requires an untraced creator, while a production ptrace observer
would occupy that role. This experiment neither changes that controller nor
replaces its evidence with production reports. Debugger coexistence requires its
own design.

The existing Process snapshot and per-reservation completion helpers remain
useful components once those boundaries are established. No fork RPC or new
credential installation is activated by this result. No guest acceptance row is
changed, skipped or satisfied by the native-only measurements.

## Local result retained separately

Before the public run, strict local compilation succeeded but `PTRACE_SEIZE`
returned `EPERM` before callbacks or creation. The local probe killed and reaped
its owned fixture through the retained pidfd, observed SIGKILL and `ECHILD`, and
left the remaining cases not run. The local report SHA-256 is
`ad751da868698520e6be44e6d4fb53fb32202e7bd414164dd01954d0224b96b9`.
That blocked run is not relabeled by the later successful public measurement.

## Provenance

The probe is independently written around existing Darling sources and public
[fork](https://man7.org/linux/man-pages/man2/fork.2.html),
[pthread_atfork](https://man7.org/linux/man-pages/man3/pthread_atfork.3.html) and
[ptrace](https://man7.org/linux/man-pages/man2/ptrace.2.html) interfaces. No
restricted source, Apple binary inspection or external implementation copying
was used. One measured kernel/libc combination does not establish universal
native behavior or an undocumented Darwin saved-ID rule.
