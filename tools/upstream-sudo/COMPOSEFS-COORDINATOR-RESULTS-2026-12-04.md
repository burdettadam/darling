# Protected Composefs startup coordinator — 4 December 2026

Status: the protected coordinator and dedicated static helper pass their complete
Linux 7.3 component profile, with exact source and transport verification. Both
earlier failed attempts are preserved. **Unchanged upstream sudo remains
NOT_QUALIFIED.** The live production selection remains empty.

This continues the verified [source-FD helper checkpoint](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md)
at root `a99de46ab93222e2fa2916b59a33e99d5f652930` and server
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`. The previous component run used a
test-owned launcher. This increment moves the protected helper/capture handoff
into a reusable server coordinator and makes the native fixture invoke that
same implementation.

The server implementation is published at
`6d1fc484d19184afdd87e8ececa3ca3bdf460002`, tree
`f0da9c3b2cc43e69b6ecb0dde05730de8f74047c`, on the authorized server work branch.

## Verified native checkpoint

[Run 47448337650](https://github.com/burdettadam/darling/actions/runs/47448337650),
workflow attempt 1, job `145443420826`, passed on observed Linux
`7.3.7-070307-generic`. The root source is
`fa2260ddbcc55441c7781faa43981c7432ae8d05`, tree
`34d35a679bbc63ad7245d0ba2f4e102b79544e76`; its server gitlink is
`5e95d19dac4b1ca26f1ad5a79169e048d6d853ef`, tree
`4ab74d24b9172bde12d3cea75846ca6c4bf614a4`.

All five component outcomes are true through namespace, native, guest and host
receipts: authority, capture/drop, startup owner, strict source-FD refusals and
protected coordinator. All eleven lifecycle cases completed as required:

| Case | Observed parent outcome and required behavior |
| --- | --- |
| Normal | Exit 0; 270 assertions, successful readiness and child exit 0 |
| Helper failure | Exit 71; real helper failure produces coordinator errno 22; child retired |
| Capture failure | Exit 71 with stale-file-handle diagnostic; observer adopts and reaps the waiting child with SIGKILL; readiness is not published |
| Parent kill | Parent and waiting child observed with SIGKILL after ready/live-GC checks |
| Namespace pin | Exit 0; 270 assertions and child exit 0; selected image remains locked and retained after all processes exit until the namespace descriptor closes |
| Unprotected helper | Exit 72; factory returns `-EPERM` before helper launch |
| Unprotected ancestry | Exit 72; factory returns `-EPERM` before helper launch |
| Runtime mismatch | Exit 72; dynamic executable refused with `-ENOEXEC` before helper launch |
| Selection mismatch | Exit 72; invalid independent selection refused with `-EINVAL` before helper launch |
| Helper timeout | Exit 71 with `ETIMEDOUT` (110); the actual blocked helper and child are retired/reaped |
| Helper parent kill | Parent, waiting child and actual blocked helper observed with SIGKILL; the outer observer adopts and reaps the child and helper |

An observer wait status of `null` means that the parent had already reaped that
process; it is not reported as an observed exit zero or signal. In particular,
terminal capture exits without C++ guard unwinding. The observed SIGKILL and
external reaping establish the waiting child's retirement in that case.

The normal, parent-kill and namespace-pin cases preserve the selected image and
its unique payload during live GC. Namespace-pin repeats that observation after
all processes exit. Final GC collects the selected image and its unique object
only after the required lifetime retires, preserving the other generation and
shared objects. The capture-failure case selects image B against policy A,
collects B and preserves A; the other ten cases collect A and preserve B. Every
case binds its collection subject and lock observation to its independently
selected digest.

The original two-generation, confinement-loss and capture/drop actors record
466, 205 and 273 assertions. All 32 recorded same-UID sibling probes return
`EACCES`. The ready owners run with ordinary native UID/GID 1001 and zero
effective, permitted, inheritable and ambient capabilities. The two blocked
helper controls independently verify the exact root helper, fixed arguments and
descriptor ABI, repository-lock wait, unchanged namespace, and absence of
inherited legacy/control descriptors. The privileged helper retains the native
capabilities needed for mounting; its inheritable and ambient sets are zero.

The actual dedicated-helper source-FD controls preserve `EINVAL` 22,
`EOPNOTSUPP` 95 and `EIO` 5, each with the exact `DSCM1 ERR` response and exit 2.
They verify no proc-path fallback, mount creation or attachment, unchanged empty
targets, descriptor retirement and released image locks. CI prerequisite checks
also pass with zero skips: 23 VM, 33 startup, 11 dependency and 19 source-FD
tests, plus 71 coordinator process/protocol assertions.

The [verification receipt](local-evidence/composefs-coordinator-2026-12-04/attempt-3/verification.json)
checks all 49 root and 86 server source inputs against exact Git objects, the
root/server gitlink and all seven transported guest outputs. Every required
source, executable, runtime, tool, kernel and boot-artifact stability check
passes. Every required process, namespace, mount, private-proc and fixture
cleanup check passes; outer and host mount tables are unchanged. Final inventories
are complete. The receipt has SHA-256
`97065998215f5e37d1aee16c4f01bce1459cfa29018a2b260273d9d49aa659f0`.

This run's dedicated helper SHA-256 is
`2a2ca3f17bf3b8f1e9342dd2f14c74fe87ebca8e1b07fbaf52c41a335920f3df`.
Its build binds the static PIE/no-interpreter/no-`DT_NEEDED` properties and the
recorded final OpenSSL native-library arguments. Each run binds its own binary;
earlier local or CI hashes are not substituted.

All eleven cases record `real_startup_directories: true` and
`slave_transition_in_existing_instance: true`, with
`shared_master_topology_reproduced: false`. The fixture validates the recursive
slave operation in its existing test namespace and real startup-directory
ownership, without reproducing a live shared-master propagation topology.
All ten wider qualification flags remain false.

## Implemented boundary

`StartupComposefsRequest` is a move-only, process-bound request. Its factory
accepts one absolute installation root and an independently selected generation
ID, manifest digest, fs-verity image digest, volume and final native identity.
The root must contain the fixed helper, repository, authored guest policy and
mount target. The request cannot carry a shell command, alternate runtime,
callback or arbitrary borrowed backing descriptor. Root protection is a
supported-backing requirement; it does not itself authorize an installation.

The factory checks native root identity, nondumpability, the single-threaded
parent state, full native ID maps, namespaces, protected ancestry and the
selected inputs. Every traversed native path is root-owned, non-writable by
others and on supported unmapped ext-family backing. The installation root is
private. The target is empty, the executable has no set-ID bits or file
capabilities, and its bounded ELF headers identify a static x86-64 program.

The regular image object is derived from the selected digest at
`repo/objects/<first2>/<remaining62>`. The upstream registration at
`repo/images/<digest>` remains a symlink, with its exact expected target bound
to that object. This preserves the relationship between the helper's selected
source and the object later used for capture, including their native inode and
image-lock lifetime.

`StartupComposefsCoordinator::prepare` executes the pinned helper using
`execveat`. It supplies only repository FD 3, target FD 4, fixed standard
streams, one digest argument and a fixed environment. Parent startup directory
references and the waiting-child protocol are closed on helper exec. A
15-second deadline, bounded stdout/stderr, a strict acknowledgment and process
retirement all precede capture. The helper's parent-death signal is armed before
execution and checked against a raced parent exit.

The waiting child is a live direct child with the selected native UID/GID in
all identity slots, the selected groups, no active or inheritable/ambient
capabilities, and the matching user and mount namespaces. Its owner remains
armed through preparation and Server construction, transferring ownership only
after the exact final readiness byte is sent. Coordinator-owned terminal paths
explicitly retire this guard before exiting, with bounded retirement. A terminal
failure inside the nested capture transaction exits directly without guard
unwinding. The fixture arms the waiting child's parent-death signal after its ID
drop and independently verifies bounded retirement and reaping from its outer
supervisor; the readiness socket also has an EOF failure path.

After the helper is reaped, the coordinator rechecks held objects and ancestry,
then retires its temporary root-granted descriptors. The existing
`StartupComposefsGeneration::captureAndDrop` performs the native transition and
returns the typed owner. Every failure after helper launch is terminal, since
the instance's mounted state may already have changed. The coordinator never
falls back to legacy startup after that point. It uses the existing instance
mount namespace and adds no second namespace transition.

The actual parent-only startup point calls this coordinator for a populated
request, compares its intended native IDs with the launcher identity, and keeps
the child guard through Server construction and readiness. The request is still
empty in ordinary production startup. No command-line option, environment
switch, guest RPC or selector enables it.

## Dedicated helper and maintained responsibilities

The new `darling-composefs-mount` executable supports one operation. It accepts
only the canonical selected digest and the two directory descriptors. There
are no build, ref, GC, compatibility or integrity-disable operations. It opens
the repository through the maintained Composefs API, requires explicit
integrity and the selected image format, verifies fs-verity and image metadata,
requires the original EROFS source descriptor, hardens the detached view, and
attaches it to the held target.

Both the dedicated helper and the investigation CLI call the shared Rust mount
adapter. Composefs continues to own the repository format, object store, image
format, mount composition, locks and GC. The existing small attributed upstream
patch, exact revision, full checked source tree and Cargo dependency lock remain
unchanged. The new helper adds no Rust dependency or alternate target toolchain.

The dedicated GNU helper builds with `+crt-static` and static OpenSSL archives.
Its exact binary hash is bound independently of the dynamic investigation CLI
and C++ fixture. Build, VM preparation, guest validation and the coordinator
check the applicable static ELF contract. These checks establish the absence of
a program interpreter and declared dynamic dependencies; they do not claim that
all GNU libc or OpenSSL runtime file access has been eliminated. The helper
receives only `LC_ALL=C` and `OPENSSL_CONF=/dev/null`.

The acknowledgment is `DSCM1 OK <digest>` plus LF on success, after the supplied
and temporary handles have closed. Failures preserve a native errno in an exact
`DSCM1 ERR <errno>` record and exit 2; structural failures without a native
errno use `EINVAL`. The coordinator also requires successful process retirement.
See the [fixed helper contract](composefs-backing/probe/MOUNT-HELPER.md).

## Verification scope

The [local evidence index](local-evidence/composefs-coordinator-2026-12-04/README.md)
contains source-bound receipts and compact logs:

| Check | Local result |
| --- | --- |
| Coordinator process/protocol/child controls | 71 passed |
| Existing modeled startup owner | 25 passed |
| Startup fixture/contracts | 33 passed |
| VM contracts after static-link correction | 22 passed; 1 existing runtime-loader prerequisite skip |
| Dedicated-helper source-FD contracts | 18 passed; 1 local ptrace prerequisite skip |
| Rust helper contracts | 2 passed |
| Actual helper ordinary refusals | 13 passed |
| Integrated consumer build and ordinary refusal | Passed |
| Full production translation-unit syntax | Main, Server, coordinator and owner passed |
| Actual Ubuntu archive through Cargo | Dependency-local link failure reproduced; final-target static link and execution passed |

The initial helper and transport receipts retain their original source hashes
and results. The [static-link correction receipt](local-evidence/composefs-coordinator-2026-12-04/local/static-link/receipt.json)
binds the changed build inputs, 23-test VM suite and focused actual archive
regression. These local records do not substitute for the corrected full native
run.

The local coordinator tests execute real process, descriptor, ELF, environment,
deadline, readiness and child-identity operations with an explicitly modeled
capture refusal. Their static protocol fixture does not mount Composefs or
represent the production helper. Separate ordinary checks execute the actual
Rust helper's bounded refusals. Positive mounting/capture is established
separately by the verified native checkpoint above.

The native fixture retains the actual `StartupDirectories` pair across the
parent/child split using a small real kernel OverlayFS assembly. The child
retires its copy before readiness. The existing instance namespace performs the
same `MS_SLAVE | MS_REC` operation as main. Its outer supervisor has already
made the test mounts recursively private, so this does not qualify a live
shared-master/slave propagation topology. The fixture then invokes the real
coordinator and dedicated helper without a production callback or tracer in
the coordinator path.

The original normal retirement, helper failure, terminal capture failure,
abrupt parent death and externally pinned namespace cases remain required.
Additional controls cover unprotected code/ancestry, a dynamic executable,
invalid independent selection, helper timeout and parent death while the real
helper is blocked on the repository lock. The source-FD fault controls execute
the dedicated helper separately under test-only tracing and inject `EINVAL`,
`EOPNOTSUPP` and `EIO` at the actual source-descriptor operation.

The capture-failure case mounts image B against policy A. Its GC observation
removes ref b and checks collection of B's image and unique payload while
preserving A and shared objects. The selected digest and collection-subject
digest must match. An initial observer bookkeeping error checked A instead;
that was corrected before native execution, with the earlier local receipt and
the new focused regression checks preserved.

Authority VM input format 3 binds the helper bytes and build contract. The new
`startup_coordinator_joined` outcome is required through the namespace, native,
guest and host receipts, alongside the preceding four component outcomes.
Complete cleanup and unchanged sources, binaries, runtime and host mounts remain
mandatory. All broader qualification flags remain false.

## Native attempt 1: static link prerequisite

Root source `94c4cb1aa6da03b068c53ffaf4d32dcb3bb45c1c`, tree
`bc09abd0de2426aa7d08a2d6470d2b5aa864874f`, used server `6d1fc484d19184afdd87e8ececa3ca3bdf460002`
in [run 47443062762](https://github.com/burdettadam/darling/actions/runs/47443062762),
attempt 1, job `145425514544`. The contract checks and production-linked C++
consumer build passed. Building the dedicated static helper then failed with
undefined `jent_*` symbols from the runner's static OpenSSL archive. The VM was
not launched and none of the native component outcomes was obtained. The failed
attempt's exact compiler diagnostics and source provenance are preserved in the
[attempt evidence](local-evidence/composefs-coordinator-2026-12-04/attempt-1/).

The correction installs the declared jitterentropy development prerequisite and
queries `pkg-config --static --libs openssl`. The pinned Rust pkg-config adapter
emits the named archive as a dependency-local link argument; that argument did
not reach the final helper executable. The builder now converts the bounded
declared closure to ordered static native-library arguments on the final
`cargo rustc` target. Its receipt records the command, exact output/hash and
argument vector. Dependency pins, strict mounting policy and final ELF checks
remain unchanged. The [jitterentropy notice](COMPOSEFS-JITTERENTROPY-NOTICE.txt)
preserves the package's copyright and offered BSD license terms.

A minimal real Cargo dependency using Ubuntu's actual jitterentropy archive
reproduces the unresolved `jent_version` failure, then links and executes with
the final-target native argument. The resulting test binary passes the same
static ELF validator. This is a focused unprivileged link regression. The next
native attempt below verifies the complete Ubuntu helper build separately.

## Native attempt 2: legacy fixture construction

Root source `53c5450c31052f3cb77cd412feef9d71ead1f046`, tree
`428e67cb32b658406c80467b2cd44e4ac1468f6c`, retains server
`6d1fc484d19184afdd87e8ececa3ca3bdf460002` and ran in
[run 47446513232](https://github.com/burdettadam/darling/actions/runs/47446513232),
attempt 1, job `145437237973`. All CI prerequisite suites passed with no skips:
23 VM, 33 startup, 11 dependency and 19 source-FD tests, plus 71 coordinator
assertions. The complete static helper built, passed its ELF checks and ran in
the VM with SHA-256
`5406a60d9c3a89b8c3d86f30b335cca309c7d2700a6451352f656ae3249635fb`.
Its three actual source-FD controls preserved `EINVAL` (22), `EOPNOTSUPP` (95)
and `EIO` (5), with the exact refusal protocol and required descriptor/lock
retirement.

The existing authority, confinement-loss and capture/drop actors recorded
466, 205 and 273 assertions. Startup then stopped in its first `normal` case:
the minimal real legacy OverlayFS mount returned `EINVAL` (22), before the first
instance record, launchd-like clone, child adoption or coordinator preparation.
No later startup cases ran. The failed case's process and root fixture were
retired; the outer native/namespace and host cleanup checks are all true.
The startup aggregate's unobserved lifecycle and GC assertions remain false,
and all five top-level joins remain false.

The [attempt-2 verification](local-evidence/composefs-coordinator-2026-12-04/attempt-2/verification.json)
binds all 49 root and 86 server inputs, the exact gitlink, all seven guest
transport outputs and complete before/after inventories. Its SHA-256 is
`412d7832a98be14641568c599b76688d58c7f6682574079a4cdecdae482b09f5`.
Successful recovery of this evidence does not change its failed runtime outcome.

The fixture correction is published at server
`5e95d19dac4b1ca26f1ad5a79169e048d6d853ef`, tree
`4ab74d24b9172bde12d3cea75846ca6c4bf614a4`. It adds a fresh private empty lower
beneath the authored lower, with no upper or work directory, then verifies the
actual OverlayFS type and readonly/nosuid/nodev flags. Temporary descriptors
close before clone; the existing two startup directory references and Python
observer/cleanup limits stay the same. The
[focused correction evidence](local-evidence/composefs-coordinator-2026-12-04/local/legacy-overlay/README.md)
records a successful real consumer build and ordinary refusal check. The third
native attempt above then passes the corrected mounting and coordinator lifecycle.

## Remaining qualification

This component does not provide trusted installation selection, production
deployment, full Darling Server/launchd startup, authenticated guest routing,
writable-upper qualification or unchanged sudo execution. The native consumer
uses the real coordinator and capture/authority code, but its launchd-like
process is a Linux fixture. The latest complete Darling guest ledger remains
candidate18: 9 passed, 10 failed and 5 not run.

The next end-to-end work must bind a trusted selection to the protected
installation and current launcher identity, then exercise the complete startup
and authenticated guest authority path before admitting it. Mutable persistence
and database/native-file recovery remain separate design work. No production
activation or protected integration branch is changed by this component.
