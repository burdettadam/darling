# Composefs startup ownership and instance lifetime

4 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED.**

This continuation implements the dormant typed startup owner around the passing
Composefs capture/drop component. It also adds a native fixture that keeps the
selected image in the established instance mount namespace, reaps the fixed
mount helper before capture, and measures retirement against upstream GC.

**The combined fixed native profile passes at root `c24abe5546157d51e299fd9c3477e0ad0435f026`
and server `dba11441cdbdeced260b75237bc22e10b6c6ecbc`, in
[run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590).**
All five lifecycle cases, their individually pinned fixture roots, the shared
outer fixture, and final host/guest stability checks pass. All three component
joins are true through the accepted receipt layers; all ten wider qualification
fields remain false.

Both earlier failed attempts are preserved. The first exposed an authored-size
mismatch before actor startup; the second reached all lifecycle observations but
failed aggregate fixture cleanup. The corrections bind sizes to the supplied
authored fixture and retire each case through the original bounded cleanup.
All 27 local startup contract tests pass, including reproducing regressions.

## Source and evidence

| Scope | Exact source or run |
| --- | --- |
| Server implementation | [`dba11441cdbdeced260b75237bc22e10b6c6ecbc`](https://github.com/burdettadam/darlingserver/commit/dba11441cdbdeced260b75237bc22e10b6c6ecbc) |
| Original root implementation | [`e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`](https://github.com/burdettadam/darling/commit/e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4) |
| Authored-size correction | [`342b978449a3ccea4266199e63c9d934fd4f0274`](https://github.com/burdettadam/darling/commit/342b978449a3ccea4266199e63c9d934fd4f0274) |
| Per-case cleanup source | [`c24abe5546157d51e299fd9c3477e0ad0435f026`](https://github.com/burdettadam/darling/commit/c24abe5546157d51e299fd9c3477e0ad0435f026) |
| Failed first attempt | [Run 47423135236](https://github.com/burdettadam/darling/actions/runs/47423135236), job `145356609140` |
| Second attempt: lifecycle complete, outer cleanup failed | [Run 47424502956](https://github.com/burdettadam/darling/actions/runs/47424502956), job `145361351384` |
| Passed cleanup continuation | [Run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590), job `145376116528` |
| Compact receipts and local checks | [Startup evidence index](local-evidence/composefs-startup-2026-12-04/README.md) |

The server tree is `a437b4761ddd2baa7b4c4146b27ee0299463f97b`; the cleanup root
tree is `582016c3e561ab451738d6291c3b5756856462e7`. Both corrections change the
Python harness and focused tests, with no server-source change.

## Verified native result

The executed kernel is Linux `7.3.7-070307-generic`. This is the fixed component
profile, not a general kernel-version admission rule.

| Case | Observed result |
| --- | --- |
| Normal retirement | Exit 0, 263 assertions, 12 entries. The image stays live through GC, A-only reopens afterward, and final process/namespace retirement permits collection. |
| Helper refusal | Exit 72, waiting child canceled and reaped. No successful mount attachment, capture or owner readiness. |
| Capture failure | Exit 71 after wrong-image selection, with no owner readiness. The child retires and the selected objects become collectible. |
| Parent death | Parent receives `SIGKILL` after readiness; parent and child retire with -9. The observer reaps the adopted child and GC collects after instance retirement. |
| Retained namespace descriptor | Exit 0, 263 assertions, 12 entries. After all instance processes exit, the explicit namespace descriptor still protects the image, registration and unique payload. Closing it permits collection. |

The selected image object, registered-image symlink and A-only payload are
retained at every required live/pinned observation and absent after each final
collection. Generation B's image, registration, unique payload and shared data
remain present. The normal, parent-kill and namespace-pin owners reach ordinary
UID/GID 1001, supplementary group 1001, zero effective/permitted/inheritable/ambient
capabilities, no-new-privileges one and dumpability zero. They retain one backing
root descriptor alongside standard streams and the child-control socket, with
no retained data descriptor during GC.

The original authority, confinement-loss and capture/drop controls pass again
with 466, 205 and 273 assertions respectively. Their 20 same-UID sibling denials
and the startup actors' additional 12 denials give 32 observed `EACCES` results.
These are fixed native component assertions, not guest sudo acceptance gates.

All five case roots are independently pinned, root-owned and `0700`, and every
case records literal `root_fixture_removed: true`. The original 256-object,
64 MiB, per-file, depth, owner, mount, membership and identity protections remain
in effect. Root inode reuse after completed retirement is allowed; each pin's
identity is checked only within its own case. Shared-root removal, child and
namespace reaping, procfs and mount retirement, QEMU retirement, unchanged host
mounts and final source/tool/runtime stability all pass.

Recovery reconstructs the validators from the exact executed commits and checks
37 root inputs plus 79 server inputs against Git objects. The server gitlink,
consumer/build/runtime bindings, all seven guest transport byte counts and
hashes, and final before/after inventories match. See the
[third-attempt verification](local-evidence/composefs-startup-2026-12-04/attempt-3/verification.json)
and its [native receipt](local-evidence/composefs-startup-2026-12-04/attempt-3/guest/native.json).

## Implemented startup owner

`StartupComposefsGeneration` is a move-only owner of the independent generation
selection and the completed native capture/drop result. It allocates its
selection before changing native identity, reuses the existing private
transaction, and validates the completed policy/image identity and confinement
before returning a populated owner. A failure after native mutation retires the
captured capability and terminates; it cannot fall through to legacy startup.
A populated output is refused, and a borrowed investigation capture cannot be
promoted into this startup type.

The actual `Server` constructor checks the owner before initializing its workers
or client socket. Main has a parent-only handoff slot after the launchd clone.
An eventual populated Composefs owner takes the confined handoff path; the
existing empty-selection path remains the current live path. The type's
consuming investigation continuation reuses `FilesystemAuthority` and its
operation-time confinement checks. It does not expose a raw root descriptor.

Capability retirement and mount retirement remain distinct. Destroying the
typed owner closes its local root reference. It does not unmount the image or
promise that the namespace has disappeared. Another instance process or a
retained namespace reference can keep the attached mount and its upstream image
lock alive. The lifetime investigation explicitly measures that distinction.

See the [owner implementation](https://github.com/burdettadam/darlingserver/blob/dba11441cdbdeced260b75237bc22e10b6c6ecbc/src/startup-composefs-generation.cpp),
its [contract](https://github.com/burdettadam/darlingserver/blob/dba11441cdbdeced260b75237bc22e10b6c6ecbc/internal-include/darlingserver/startup-composefs-generation.hpp),
and the [source-bound fixture](composefs-backing/startup.py).

## Native fixture and lifetime controls

The observer creates a fresh repository and a private instance mount namespace
for each case. The native C++ parent then clones a launchd-like child into a new
PID namespace while retaining that same mount namespace. The child becomes an
ordinary native account and waits on one control socket. The parent runs and
reaps the helper as root. The fixed transaction changes effective/filesystem
IDs and establishes confinement before opening protected sources, then commits
all final ordinary IDs and clears capabilities before publishing owner readiness.

The fixed helper is traced independently, terminates, and is reaped before
capture is released. The trace must show the EROFS source-FD operation and no
proc-path fallback. Tracing applies to the helper, never the capture/drop
parent. The helper's tracing process uses `--kill-on-exit` to bind its tracees'
lifetime to the tracer. The Python observer uses bounded output, deadlines,
exact process descriptors, and a private process group for failure cleanup.

For each GC observation the independent helper checks the selected image lock,
then runs upstream collection. The observer checks the image object, registered
image symlink and unique payload, while the other generation and shared objects
must remain present. The actor retains no data descriptor during GC and reopens
A-only afterward through the shared authority. Capture-time validation has
already opened and hashed every regular payload; this proves descriptor
retirement, retention and reopening, not first-ever or cold-cache access.
Retirement includes a bounded wait for deferred kernel mount teardown. The
observer uses object metadata without opening payloads and stays outside the
tested namespace to run collection.

The namespace-pin case deliberately uses a root observer to open that namespace
descriptor before capture. It proves the consequences of an existing pin; it
does not show that an ordinary sibling can obtain such a descriptor. Linux
documents namespace file descriptors as lifetime references in
[namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html).

## Preserved failure and correction

The first attempt's upstream build succeeded with a 65,536-byte shared object,
a 4096-byte A-only object and an 8192-byte B-only object. The reused partition
helper still required the original comparison fixture's 4 MiB shared payload.
It refused with `ValueError: external fixture object sizes differ` before the
first startup actor was launched. No new startup mount, capture or lifetime
operation was reached.

The correction derives the expected common size from both authored generations,
requires equal positive integer values and compares the actual common object
with that exact size. It preserves native file-size checks and the exact
one-A-only/one-B-only partition. It does not accept either profile's size as a
fallback when the supplied fixture declares the other.

Six new focused controls cover both real authorship profiles, disagreement
between generations, the wrong profile size, invalid size types, native size
mismatch and a changed unique-object partition. The both-profile regression
passes the original comparison input and fails the authority input against the
immutable first-attempt source. All 19 startup contract tests pass against the
corrected source. The [local correction receipt](local-evidence/composefs-startup-2026-12-04/local/partition-followup.json)
preserves commands, output and source hashes.

The first attempt also completed the preceding 466 authority, 205 confinement-loss
and 273 capture/drop assertions, with 20 same-UID sibling `EACCES` denials.
Its cleanup and source stability checks passed. Because the new lifecycle
failed, all three combined join fields remained false. Those observations are
preserved in [attempt 1](local-evidence/composefs-startup-2026-12-04/attempt-1/verification.json)
and are not presented as a successful combined qualification.

The second attempt reached and completed all five lifecycle cases. The normal
and namespace-pin actors each passed 263 assertions; helper refusal exited 72,
capture refusal exited 71 and abrupt parent death returned -9. The instance
children, mounts and private procfs retired. However, the five completed
repositories accumulated under one outer fixture and exceeded the existing
256-object inventory bound during final cleanup. Native acceptance correctly
rejected `root_fixture_removed: false` and left the outer capture/drop and
startup joins false. Final host inventories and host stability were not reached.
The [second attempt's verification](local-evidence/composefs-startup-2026-12-04/attempt-2/verification.json)
preserves those partial results, exact transport hashes and their limits.

The cleanup continuation gives each case its own pinned fixture root and reuses
the existing cleanup routine before advancing to the next case. It preserves
the original 256-object, 64 MiB, depth, owner, mount and identity checks. The
combined result requires every individual fixture and the shared outer fixture
to retire, in addition to the original lifetime checks.
All 27 focused startup tests pass, including actual ordinary-process descriptor
non-inheritance and modeled cleanup ordering/refusal. The frozen previous source
accepts missing cleanup proof and fails the new 15-subcase regression. See the
[cleanup correction receipt](local-evidence/composefs-startup-2026-12-04/local/cleanup-followup.json)
for commands, exact source hashes and the modeled-versus-native scope.

## Local validation and limits

- The strict native consumer build and actual ordinary-refusal controls pass.
- The explicit-model startup owner suite passes 25 checks. These check ownership
  and refusal semantics; they are not native mounting evidence.
- The initial VM/receipt suite passes 15 tests with one existing local copied-loader
  precondition skip. The initial staged protocol suite passes 13 tests; the
  corrected suite adds six partition controls and passes all 19.
- The per-case cleanup continuation adds eight ownership/retirement controls;
  all 27 startup contract tests pass, with the existing native cleanup source
  and all its bounds unchanged.
- The second native attempt's runner passes all 16 VM tests and all 19 startup
  tests with zero skips. Its GCC 15.2 native consumer build completes with empty
  stdout/stderr, and actual ordinary capture/transition/startup refusals pass.
  These successes do not override that attempt's final cleanup failure.
- The successful third attempt passes all 16 VM tests and all 27 startup tests
  with zero skips, plus the complete native lifecycle and cleanup profile.
- Direct syntax compilation passes for the actual `darlingserver.cpp`,
  `server.cpp` and `startup-composefs-generation.cpp` translation units with
  real production headers and current generated RPC/configuration inputs.
  This uses reconstructed GCC 14.2 invocations. It is not a new full linked
  Darling build, installation or guest execution.

The native fixture exercises the exact private handoff check used by `Server`,
but does not instantiate the full Server or run actual launchd. Its mount
propagation is `MS_PRIVATE | MS_REC`, while live startup uses
`MS_SLAVE | MS_REC`. It does not qualify that live mount tree, retained
`StartupDirectories` integration or actual launchd descendants. Capture still
hashes every regular payload, so full-image startup cost and scale remain
unqualified. The production selector is still empty, and production activation
remains `EOPNOTSUPP`.
All ten wider qualification fields remain false.

## Remaining work toward the sudo switch

The fixed helper still reports that source-FD transport requires external
observation. Its [pinned upstream implementation](https://github.com/composefs/composefs-rs/blob/9e20e108876790b34500e24607a76ff2e5377fc5/crates/composefs/src/mount.rs)
can retry EROFS mounting with a proc pathname on `EINVAL` or `EOPNOTSUPP`.
A successful helper return alone is therefore insufficient for
production admission. The next narrow dependency change should make the
source-FD requirement enforceable in the maintained mount path, with explicit
refusal tests for the compatibility-triggering errors and the same lifetime
proof against the resulting binary. Composefs should continue to own repository,
image, mount composition and collection mechanics.

Production work must also establish installed helper/runtime ownership and the
trusted policy/image selection, then connect the existing parent-only handoff
to actual startup. One authenticated guest open/read route follows through the
existing Process/Thread credential and lifetime checks. Development handles do
not constitute a guest FD ABI. Writable OverlayFS identity/copy-up, Darwin exec,
saved-ID transitions, unchanged sudo/PAM/policy/PTY behavior and delivery lifecycle
remain separate gates. SQLite remains the planned mutable-record store with an
explicit recovery design for native-file/database operations.

The last complete real guest ledger remains candidate 18: **9 passed / 10 failed /
5 not run**. This native component continuation supplies no new guest sudo result.
