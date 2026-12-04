# Composefs startup ownership and instance lifetime

4 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED.**

This continuation implements the dormant typed startup owner around the passing
Composefs capture/drop component. It also adds a native fixture that keeps the
selected image in the established instance mount namespace, reaps the fixed
mount helper before capture, and measures retirement against upstream GC.

The first native attempt exposed a fixture-size mismatch before a startup actor
was launched. Its correction has a reproducing regression and 19 passing local
contract tests. The second attempt completed all five lifecycle cases but failed
final fixture cleanup: retaining all five repositories together exceeded the
existing 256-object inventory limit. This is a failed combined result. This
continuation retires each bounded case separately and adds eight focused cleanup
controls; all 27 local startup tests pass. Complete native cleanup and host
stability remain to be verified before a successful combined qualification.

## Source and evidence

| Scope | Exact source or run |
| --- | --- |
| Server implementation | [`dba11441cdbdeced260b75237bc22e10b6c6ecbc`](https://github.com/burdettadam/darlingserver/commit/dba11441cdbdeced260b75237bc22e10b6c6ecbc) |
| Original root implementation | [`e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`](https://github.com/burdettadam/darling/commit/e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4) |
| Corrected root source | [`342b978449a3ccea4266199e63c9d934fd4f0274`](https://github.com/burdettadam/darling/commit/342b978449a3ccea4266199e63c9d934fd4f0274) |
| Failed first attempt | [Run 47423135236](https://github.com/burdettadam/darling/actions/runs/47423135236), job `145356609140` |
| Second attempt: lifecycle complete, outer cleanup failed | [Run 47424502956](https://github.com/burdettadam/darling/actions/runs/47424502956), job `145361351384` |
| Compact receipts and local checks | [Startup evidence index](local-evidence/composefs-startup-2026-12-04/README.md) |

The server tree is `a437b4761ddd2baa7b4c4146b27ee0299463f97b`; the corrected root
tree is `d2bfb1ccc3b4426b70fca5e168b3d4aad9948abd`. The correction changes the
Python partition assertion and its focused tests, with no server-source change.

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

## Native fixture and required lifetime controls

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

| Case | Required observation |
| --- | --- |
| Normal retirement | Reaped helper, confined typed handoff, live image protection after removing A's named ref, A-only payload reopen/read after GC, child and parent retirement, then collection. |
| Helper refusal | An absent selected digest is refused before capture/readiness; the waiting child is canceled and reaped, no mount is attached, and the selected unused image becomes collectible. |
| Capture failure | Wrong expected image digest causes terminal status 71 after entering capture; no ready owner is published, and process/namespace retirement releases the mount. |
| Parent death | The ready parent is killed with `SIGKILL`; its waiting child also retires, and the image becomes collectible after final namespace retirement. |
| Retained namespace descriptor | The explicit namespace descriptor outlives both instance processes; GC must retain the selected image and unique payload until that descriptor closes. |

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
the existing cleanup routine before advancing to the next case. It must keep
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
