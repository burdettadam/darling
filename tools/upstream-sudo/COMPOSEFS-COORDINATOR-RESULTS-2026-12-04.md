# Protected Composefs startup coordinator — 4 December 2026

Status: implementation and local verification are complete; the combined native
run has not yet been recorded in this checkpoint. **Unchanged upstream sudo
remains NOT_QUALIFIED.** The live production selection remains empty.

This continues the verified [source-FD helper checkpoint](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md)
at root `a99de46ab93222e2fa2916b59a33e99d5f652930` and server
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`. The previous component run used a
test-owned launcher. This increment moves the protected helper/capture handoff
into a reusable server coordinator and makes the native fixture invoke that
same implementation.

The server implementation is published at
`6d1fc484d19184afdd87e8ececa3ca3bdf460002`, tree
`f0da9c3b2cc43e69b6ecb0dde05730de8f74047c`, on the authorized server work branch.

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
after the exact final readiness byte is sent. Failure cleanup is explicit on
paths that call `exit`, and retirement is bounded.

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
| VM contracts | 19 passed; 1 existing runtime-loader prerequisite skip |
| Dedicated-helper source-FD contracts | 18 passed; 1 local ptrace prerequisite skip |
| Rust helper contracts | 2 passed |
| Actual helper ordinary refusals | 13 passed |
| Integrated consumer build and ordinary refusal | Passed |
| Full production translation-unit syntax | Main, Server, coordinator and owner passed |

The local coordinator tests execute real process, descriptor, ELF, environment,
deadline, readiness and child-identity operations with an explicitly modeled
capture refusal. Their static protocol fixture does not mount Composefs or
represent the production helper. Separate ordinary checks execute the actual
Rust helper's bounded refusals. Positive mounting/capture remains a mandatory
native VM gate.

The native fixture retains the actual `StartupDirectories` pair across the
parent/child split using a small real kernel OverlayFS assembly. The child
retires its copy before readiness. The existing instance namespace uses the
same recursive slave propagation as main. The fixture then invokes the real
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
