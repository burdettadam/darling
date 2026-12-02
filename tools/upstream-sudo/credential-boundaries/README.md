# Actual native-fork boundary: partial producer

This directory supplies a **fork-only experiment**, not a passing result and not
the complete credential-transition gate. The separate
[transition-boundary contract](../credential-completion/TRANSITION-BOUNDARIES.md)
still requires both actual fork capture and managed-exec transaction evidence.
This producer never writes `credential-transition-boundaries.status` or its
two-case JUnit file. It implements no exec observer and adopts no paired-setter
saved-ID rule.

## Discriminating order

1. The ordinary caller executes the signed, independently staged root-owned
   mode-6755 guest image. Public getters must report ordinary real UID/GID and
   effective UID/GID zero; public file metadata must confirm the fixture. No
   tracing begins before these checks. The fixture installs the group list
   `{0, ordinary_gid}` and creates a separate waiting changer thread.
2. The native controller binds three nonce-bearing Unix socket connections to
   the same fixture process. It verifies the exact main thread, native process
   identity, native credentials, loader, mapped fixture and command arguments.
3. `PTRACE_SEIZE` with `PTRACE_O_TRACEFORK` observes the actual Linux fork event.
   `PTRACE_GETEVENTMSG` identifies its newborn. Both the parent fork stop and the
   newborn's initial `PTRACE_EVENT_STOP` must be observed. The child remains
   stopped before any userspace execution or Darling child check-in.
4. The controller resumes the native parent and requests the already-existing
   changer thread to call `setgroups`, `setegid` and finally `seteuid`. Their
   completed public observations must be the ordinary effective IDs and group
   list `{ordinary_gid}` **while the newborn remains held**.
5. Only then may the child resume. Its first credential observations must still
   be the pre-fork IDs and installed groups. It writes one fixed record and
   exits. The controller observes its actual native exit; the guest parent must
   also reap that exact child, retain the changed parent state and exit zero.
   Both native trace exits and the existing guest wrapper must complete.

The selected [XNU fork path][fork-source] calls native libc fork, performs native
parent cleanup, then waits for child check-in before returning through the guest
fork wrapper. Resuming the parent permits native atfork cleanup; it does not
assert that every guest parent handler has already completed. The independent
changer is necessary because the forking thread may still be waiting.

A setter blocked while the child is held yields **`inconclusive` with a failed
JUnit case**, followed by cleanup. A deadline or a marker before an API call
does not prove valid serialization. This experiment can qualify the specified
discriminating interleaving when it completes; it cannot classify an unavailable
interleaving as a platform contract violation. It does not forbid a correct
implementation from serializing operations. Such an implementation needs
independent bounded ordering evidence before this partial result can pass.

## Exact native identity and permissions

`SO_PEERCRED` identifies the native thread group, not an arbitrary connecting
thread. The fixture therefore requires `pthread_main_np() == 1` and equality of
`getpid()` with `pthread_threadid_np((pthread_t)0, ...)`. Selected
[libpthread][pthread-source] initializes that ID from `__thread_selfid`; selected
XNU [`thread_selfid`][tid-source] and [`getpid`][pid-source] execute Linux
`gettid` and `getpid`, respectively. These are namespace-local native values.

The controller uses the peer's host TGID as the only candidate main TID and
checks `/proc/TGID/task/TGID/status`: native PID/TGID, both namespace PID vectors,
their depth and final values, PID/mount/user namespace identities and starttime.
The worker's distinct public TID must have one matching task entry in that exact
thread group before fork. It is never attached. The child must come from the
kernel event, name the bound parent, and retain its namespace identities/depth.
The child's observation is checked against that newborn's namespace PID. Its
preconnected socket still has the parent's peer credentials and is never used
as independent proof of the child's identity.

Complete nonce-bearing argv, the native `/proc/PID/exe` file hash, and the actual
mapped fixture file hash are required. The selected [loader][loader-source]
rewrites native cmdline storage to the guest argv. Mapped file access uses the
public `map_files` file reference, including a sealed image copy when present.
An alternative absolute path through the process's root is usable only when its
device/inode match the map entry. The complete file hash must match the staged
fixture. Overlay device/inode equality with the staged lower is deliberately
not required; a matching basename is insufficient. Unreadable or ambiguous image
identity fails closed. No process memory, registers, instructions, saved task
ports, or private RPC payloads are read.

The native root controller uses existing sudo authorization. It launches only
the test command as the exact original ordinary native UID, GID and supplementary
groups, with that user's home and the explicit disposable prefix. The fixture
must retain all four native UID/GID fields, its native supplementary-group list,
and no effective/permitted/ambient native capabilities. The mldr image must have
no native set-ID bits. Native credentials are rechecked at the held-child
boundary. Guest root is not inferred from native root, and the controller does
not attach to a launcher, server or unrelated process.

Host ptrace/Yama settings are unchanged. If existing policy denies attachment,
the case fails. `PTRACE_O_EXITKILL` applies only to the verified fixture and its
kernel-observed child. Cleanup normally sends real fatal signals through pinned
pidfds and consumes the owned trace exits. If opening the newborn pidfd fails,
the unconsumed kernel-authorized tracee identity permits its exact PID to receive
the fatal signal. A restart signal argument is not treated as a delivery
guarantee. Unvalidated endpoint peers are never attached or signalled. Cleanup
has a separate short bound; it preserves EXITKILL and records failure if an exit
cannot be consumed. A controller crash is not successful cleanup or acceptance.

## Child safety and observation scope

The public [fork manual][fork-manual] restricts child operations after a
multithreaded fork. Apple's [signal-safety list][signal-manual] explicitly
includes `getuid`, `geteuid`, `getgid`, `getegid`, `getgroups`, `getpid`, `write`,
`close` and `_exit`. The guest child calls only those APIs and local arithmetic.
It uses fixed preallocated storage, with no stdio, allocation, pthread calls,
frameworks, library sorting or credential mutation after fork.

`installed-groups.c` is a separate POSIX-only translation unit, preventing the
Darwin directory-discovery alias from replacing the installed-group syscall.
Do not compile it with `_DARWIN_C_SOURCE` or `_DARWIN_UNLIMITED_GETGROUPS`.
The observation covers public real/effective IDs and installed groups; it is
not an independent six-ID token observer or a saved-ID permission specification.

## Build and integration interface

Build `fork-boundary.c` and `installed-groups.c` with the source-tree Darling SDK
and the existing Darwin compiler wrapper, then sign the linked Mach-O using the
source-built signer. Darwin libSystem supplies pthread. While the prefix is
stopped, independently install it as root-owned mode6755 at:

```
/opt/darling-credential-boundaries/fork-boundary
```

The ordinary primitive runner invokes the following native controller through
its existing sudo authorization. Output parent directories must already exist;
all three output files must be absent.

```sh
sudo -n python3 tools/upstream-sudo/credential-boundaries/run.py \
  --work "$SUDO_DARLING_EXPERIMENT" --prefix "$DPREFIX" \
  --runtime-prefix "$DARLING_PREFIX" \
  --image "$DARLING_ROOT/opt/darling-credential-boundaries/fork-boundary" \
  --guest-image /opt/darling-credential-boundaries/fork-boundary \
  --uid "$host_uid" --gid "$host_gid" --groups "$host_groups" \
  --source-sha "$GITHUB_SHA" --input-manifest "$INPUT_MANIFEST" \
  --report "$work/results/credential-fork-boundary.json" \
  --junit "$work/results/credential-fork-boundary.xml" \
  --log "$work/logs/credential-fork-boundary.log"
```

`host_groups` is the exact native `getgroups()` list, comma-separated, or `none`.
The default event deadline is 40 seconds and the held-child change deadline is
5 seconds. The existing `run-contract.sh` supplies its independent `timeout -s
KILL`, closed stdin, guest status receipt and host-only cleanup. A guest entry
failure or early wrapper exit is collected promptly instead of waiting for an
absent endpoint for the full deadline. The controller writes newly created
output files through open descriptors with the original native UID/GID and mode
0600 so the ordinary phase collector can read them.

The JSON includes exact source and runtime receipt hashes, fixture and loader
hashes, public/native identities, event order, observations, exits and cleanup.
`full_transition_qualified` and `exec_boundary_qualified` remain false. The sole
JUnit name is `guest-credentials.fork-boundary-snapshot`; failures and
inconclusive results are never skipped cases. Root orchestration separately
records and seals `results/credential-fork-boundary.status` and the partial
JSON/XML/log before primitive sealing. It retains the complete two-case gate's
missing evidence. Prefix shutdown/no-survivor qualification remains the
independent lifecycle interface.

## Host controls and current validation limit

Run `python3 tests.py` as an ordinary native Linux user. It includes 19 real
native fork/ptrace/socket controls plus nine protocol, output and source-syntax
controls. `CC_FOR_BUILD` selects their native compiler, defaulting to `cc`.
The ELF fixture explicitly models packet credential values; it never changes
native credentials and cannot supply guest acceptance. Native controls exercise
the actual controller and include held-child ordering, mismatched identities,
unvalidated-peer survival, wrong inheritance, blocked/failed setters, fork
deadlines, image binding across differing inodes, and newborn pidfd failure.

The nine pure/source controls passed locally, including a declaration-only
native C syntax check and rejection of unsafe feature flags on the strict group
translation unit. This is not the real source-SDK compile. The local executor
rejected Unix socket creation with `EPERM`, and its approval policy rejected
escalation; no native control was skipped or replaced with a passing mock.

The first public-fork run,
[46903186921](https://github.com/burdettadam/darling/actions/runs/46903186921),
tested exact candidate `e3639412ad64d1e7284df5f435a0fda636462b43` on Ubuntu 26.04.
**All 19 actual native fork/ptrace/socket controls passed.** Eight other controls
passed, but the native syntax control failed: its forced pthread header selected
the host's POSIX 2024 features before the strict group TU selected POSIX 2008.
The workflow stopped before source preparation or guest execution. The control
now compiles the group TU independently, allowing its own feature selection;
only the main TU receives the declaration-only Darwin header. All warnings and
strict-group rejection assertions remain enabled. The corrected nine pure
controls pass locally. The corrected
[candidate `9aa282f`](https://github.com/burdettadam/darling/commit/9aa282ff908d92fd0134ac85f9d697834c6ee7fe)
then passed all **28 controls** before the full build in
[run 46903583888](https://github.com/burdettadam/darling/actions/runs/46903583888).
Both complete 29-test sudo recipes passed as well.

The real source-SDK image compiled, was signed and independently installed with
native ownership/mode `0:0:6755`. Its actual guest invocation rejected entry:
real/effective UID and GID were all 1001, while effective UID/GID zero were
required. The partial report returned `not_reached` at `connect`, with runtime
status 1, an empty event list and completed entry-failure cleanup. No native
attachment, controlled fork, parent transition or child observation was reached.
This is a failed prerequisite, not a skipped or passing boundary case. Its
error packet does not supply an installed-group observation. The complete
two-case gate's status/XML remain absent. See the
[eighth-candidate report](../EIGHTH-CANDIDATE-RESULTS.md) for exact hashes and
the distinction between packet assertion error and syscall errno.

## Provenance

Implementation was written for this fixture from public API documentation and
the selected, permitted Darling source paths below. Source inspection establishes
where the test must observe the existing fork/check-in path; it is not used to
infer undocumented Darwin acceptance. No restricted Apple source, cryptographic
implementation, disassembly or private-memory oracle was used. Linux [ptrace]
and [Unix socket] manuals describe the native controller mechanics; they do not
define the guest credential contract.

[fork-manual]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/bsd/man/man2/fork.2
[signal-manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/sigaction.2.html
[fork-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/fork.c
[tid-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/misc/thread_selfid.c
[pid-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/unistd/getpid.c
[pthread-source]: https://github.com/darlinghq/darling-libpthread/blob/f0ec3a35342741bfb32d308ebc3e943ba9af0c52/src/pthread.c
[loader-source]: https://github.com/burdettadam/darling/blob/1f286a9334cbed00cbb6ec5bab843e17b821fe59/src/startup/mldr/mldr.c
[ptrace]: https://man7.org/linux/man-pages/man2/ptrace.2.html
[Unix socket]: https://man7.org/linux/man-pages/man7/unix.7.html
