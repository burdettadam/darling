# Source-bound initial Mach-O bootstrap

This is a bounded first-launch investigation for the selected Composefs startup
path. It builds the production core and executes the
[`policy/command.c`](../policy/command.c) caller through the original selected
startup child. Its optional `caller-memory` mode checks guest identity and
named-entry shared memory. The signed Mach-O invocation succeeds; unsigned and
modified copies are refused by the existing signing gate.

The native `server-startup` adapter has an optional
`DARLING_INITIAL_MACHO_PAIRED_MEMORY=ON` configuration, defaulting to `OFF`.
It requires `DARLING_INITIAL_MACHO_FIXTURE=ON` and changes only the fixture
entry point. Its trusted Python initial and replacement owners must also
select `paired_memory=True`. They acquire separate write-only and read-only
descriptors during the existing source-bound native image hold. Process uses
the complete bundle under its existing image cancellation seal. Missing or
stale owners are refused. The legacy producer remains the default, and paired
fork capture requires its own held-generation implementation and validation.
This configuration does not enable production capture or credential activation.

## Ordinary sudo version request

On the managed integration branch the push marker `[ci sudo-version]` runs
one Linux 7.3 job with the same CLI, installed parents, public defaults,
ordinary account and signing controls as the parser. The isolated image
uses only the inspected upstream sudo bytes at `/usr/bin/sudo`. The signed
caller checks the ordinary fixture owner 501/502 and mode 0755 after dropping
to 503/504. The CLI's shim and the staged package are left untouched.

The version request must reach the upstream ownership check and exit 1.
Binding 17 and result 18 require the exact diagnostic, no version output,
a live signed successor with unchanged nonzero IDs, and clean retirement.
A missed live snapshot fails even when the exit code matches. This does
not qualify a normal installation, version output or privilege activation.

Both upstream profiles check the normal CLI install against its CMake
declarations, generation and payload manifests before packaging the VM loader.
The installer checks every file, directory, link and declared alias. The
diagnostic matches inspected runtime dependencies to those payloads and
records the plan, generation, payload and three component catalog digests
in the build inventory. It does not publish or select the installed tree.
After dropping to 503/504 the caller opens dyld, libSystem.B.dylib and
libsystem_kernel.dylib from the core catalog, libutil1.0.dylib from cli
and libcrypto.46.dylib from system. Both profiles inspect this same set.
For each image it compares stat, fstat and both attribute-list views
of the recorded owner, mode and file identity. It reads each header through the same descriptor and requires
the x86_64 dynamic linker or library type before emitting startup_images=5.
The native mldr is packaged separately. The remaining dependencies are
checked at delivery and are outside this recorded filesystem projection.

## Check-only upstream parser

The push marker `[ci visudo-parser]` selects one Linux 7.3 job on the
managed integration branch. It uses `--ordinary-user-exec` with
`--visudo-source` pointing to the pinned, clean upstream checkout. The
full CLI keeps its shim. The system-layout recipe stages upstream separately.
The diagnostic takes the signed parser, its loader dependencies and the
checked inert configuration example from this build. Since this image skips
prefix creation, it supplies public passwd and group records for the
ordinary caller 503/504 under the existing /etc link. There is no master
database, password or supplementary membership. The parser appears at
`/usr/sbin/visudo` with the same ordinary fixture owner 501/502 and mode
0755 as the replacement control. Its parent comes from the CLI catalog.

The caller drops to 503/504, opens `/etc`, changes directory with `fchdir`
and closes the descriptor. It checks the physical cwd and relative lookup
before `execve`. The observer waits for the
new signed image and an idle Server snapshot with the same six IDs, empty
groups and sticky taint. It then sends fixed input and EOF to
`visudo -c -f -`. The valid input uses `@include /etc/parser-check` and
`@includedir /etc/parser.d` through the existing `/etc` link. It also uses
`@include parser-local` to resolve a runas alias from the inherited cwd.
The directory contains a command alias file and a malformed hidden draft
that must be ignored. All fixtures are outside
the active policy and its include directory. The observer requires
the exact success lines for stdin and all three included files, unchanged startup
stderr, exit zero, both pipe EOFs and the existing retirement checks.
The malformed input must separately exit one with the exact syntax error.
Before exec the dropped caller checks both /etc and /private/etc names for
sudo.conf, sudoers and sudoers.d. The latter two use the initial installation
modes 0440 and 0750 with owner 0/0. Only the pinned public sudoers.dist from
the same inspected fresh stage is copied into the disposable file fixture.
Opening the file and searching the directory must both fail with EACCES.

The five-case parser run keeps its own result format 21, separate from
ordinary user and returning-exec controls. No command is authorized or run.
Default policy ownership, normal installation and sudo remain unqualified.

## Ordinary user at replacement

The separate `--ordinary-user-exec` profile retains the signed, unsigned
and tampered first launches. For its fourth case the signed caller checks
its initial identity and empty supplementary groups, then follows shellspawn
by dropping the group before the user. The Server checks real, effective and
saved IDs 503/504, empty groups and sticky credential taint at both barriers.
The signed replacement still belongs to 501/502 with mode 0755. The two
identities must stay distinct. Binding 14 requires both images from this
profile. Result 16 retains the four-case 32 KiB limit.

The fork's managed workflow selects this case alone alongside the three
signing controls on a `[ci user-exec]` push. Initial startup still uses
guest ID zero. This test covers ordinary replacement only. It does not
execute sudo or qualify privilege activation.

## Optional ordinary selected replacement

Add `--ordinary-replacement` to the composed path-query build below to bind
one additional signed thin x86_64 image, binding format 7 and four-case result
format 9. The installation fixture publishes its exact bound bytes at
`/bin/replacement` with authored guest ownership 501:502 and mode 0755.
The original signed, unsigned and tampered cases remain mandatory.

The separate `caller-ordinary-replacement` mode starts with zero guest IDs and
clear taint; it does not run the path-query credential changes. It uses public
`execve` and the existing prepared-source, startup Bind/Admit and replacement
capture path. Its distinct target checks PID, argv, environment, credentials
and inherited standard streams. Two barriers on the existing input pipe let
the native observer retain exact pre-exec and completed-image observations.
Acceptance joins one fresh supervisor capture to the same Process, attempt,
image sequence, accepted enforced signing and six-ID/taint snapshots, then
requires owner retirement and all existing fixture cleanup. Only this optional
four-case receipt has a 32 KiB limit; the 24 KiB initial-only receipt and 250 KiB
namespace transport limits are unchanged. Local contract controls provide no
guest execution evidence. Restricted startup, selected fork, general managed
exec and sudo qualification remain separate.
The bound optional case adds one 240-second failure-path allowance through
the existing host, guest and namespace timeout calculation. Initial-only and
ordinary fixture ceilings are unchanged.

The ordinary fixture also selects the owned Linux native exec observer. It
attaches to the retained original child before release and requires a fresh
`PTRACE_EVENT_EXEC` generation before issuing each initial or replacement memory
owner. Loader address-layout retries remain native events within the same guest
image sequence. Admit and Confirm observations sample the matching generation
while it is stopped. Confirm retires the observer's own tracing attachment and
restores the supervisor's prior signal mask before its positive reply.

The separate `native_exec_observation` receipt joins these kernel events,
captures, samples and detach result to the original child, source and completed
ordinary attempt. Initial-only cases, memory formats 1/2, standard-slot format 3
and the Server admission contract keep their existing shapes. The instrumentation
is limited to this ordinary main-thread fixture; continuous descriptor-table
quiescence, Mach observer retirement and restricted startup remain unqualified.
Linux event, signal-stop and detach semantics follow the public
[ptrace(2) contract](https://man7.org/linux/man-pages/man2/ptrace.2.html).

### Current replacement-capture refusal

The separate `--ordinary-replacement-refusal` selection requires
`--ordinary-replacement` and the earlier composed path-query flags. Binding
format 12 and result format 14 contain exactly five cases within the existing
48 KiB bound: signed, unsigned, tampered, ordinary replacement, and
`ordinary-replacement-capture-refused`. It cannot combine with the closed-stderr,
context-lifecycle or inverse-lifetime profiles. The caller, target and production
loader use the same source and compiler profile as ordinary replacement.

At the real guest PRE barrier, the native fixture arms a one-shot observer with
the legitimate registered Process and Thread. Fixture-only linker wrappers
forward the production `Thread::submitBlocking` options and callable unchanged.
The negative case seals only the actual supplied idle attempt domain at the
`ReplacementCapture`/`CaptureMemory` boundary. Acceptance requires the real
returned `Sealed` result and current, unpublished selection observations while
that result still retains its work. The matched ordinary case must return a
completed `Accepted` result without sealing. The observer does not construct a
submission token, selected startup owner or prepared attempt.

The observation joins the actual authenticated ExecCheckin factory result to
its Process, Thread, attempt and reply address. A forwarding `sendmmsg` observer
counts only the reply actually accepted by the kernel, requiring `-EIO` for the
refusal. The unchanged loader must emit its checkin error and exit with status
1. Only the original guest PRE marker is allowed; replacement POST/DONE output,
startup Admit/Confirm and ExecComplete are forbidden. Pre-exec Bind remains
required. These observations do not authorize resuming the previous image.

The refused case retains its real native exec observer until terminal exit.
Its separate format-2 receipt requires a fresh kernel exec generation after
the initial capture, one initial capture, zero replacement captures or phase
samples, the exact parent/tracer terminal status, restored signal ownership,
and no abort cleanup. It does not invent a Confirm detach. Layout retries retain
the existing 18-event limit. The supervisor's actual replacement channel must
reach EOF with zero captures and no standard-slot observations before actor
termination. The exact actor pidfd must still be live after that drain; a quiet
interval or EOF caused by actor death is insufficient.

After child reap, the fixture drops its strong context owners, waits for
registry retirement, and requires the exact Process, Thread, attempt and domain
weak owners to expire. This covers retained cleanup ownership without asserting an
individual native-free timestamp or an order relative to the reply. The
`submission_observation` record is required in both matched cases. Local
synthetic receipt controls only test these joins. Production sealing remains
off, existing error translation is unchanged, and full managed-exec or sudo
qualification remains outside this bounded case.

### Returning native exec cancellation and retry

The signed path-query case also reads the upstream [sudo configuration
example](examples/sudo.conf) after the profile has switched to real UID 501
and effective UID 502. Its bytes match both the shipped example and the
initial system-layout configuration at sudo commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. See the
[third-party notice](../../../THIRD-PARTY-NOTICES.md). The build checks the
installed core directory and symlink records and pins the public sample by
digest. The fixture declares the file as 0/0 mode 0644, matching the package
producer. Both paths and the descriptor must identify the same object. The
test reads through EOF without loading plugins, selecting a package or
changing credentials beyond the existing path-query controls.

The CLI package and the returning VM use the same record reader to match
the installed library and inert configuration to the runtime manifest.
The VM still requires its own source-bound core and pinned example. It
does not import a CLI bundle or select a sudo provider.

Before PRE the caller checks the existing `/private/config` fixture and the
installed `/usr/lib/libSystem.B.dylib` on the selected read-only device. The
core install catalog supplies exactly three records for the library and its
parents. The build receipt binds those records, and the runtime manifest
binds the library bytes. The test uses the existing publication and projection
path. Native backing permissions stay 0444. The guest must report the
declared 0/0 and 0755 through stat, fstat, getattrlist and fgetattrlist,
with a distinct file ID from the 999/888 control and the configuration.
After the expected E2BIG, the caller reopens the library and the physical
configuration path before RETURN. Both must retain device, inode, mode,
owner, group, link count and size across cancellation. These checks confer
no authority on user copies or production startup.

The separate `--ordinary-returning-exec` profile requires ordinary replacement
and all earlier composed path-query flags. It uses binding format 13 and result
format 15, retaining the existing 48 KiB/five-case bound: signed, unsigned,
tampered, the unchanged ordinary replacement control, and
`ordinary-replacement-returning-exec`. Closed-stderr, context-lifecycle,
predecessor-destruction, inverse-lifetime and capture-refusal selections are
incompatible with this profile.

Build the separate caller with the usual pinned checkout and fresh directories:

```sh
python3 -I -B tools/upstream-sudo/initial-macho/build.py \
  --checkout /absolute/pinned-checkout \
  --work /absolute/fresh-core-build --output /absolute/fresh-core --jobs 4 \
  --startup-pipe-streams --regular-file-read --directory-descriptions \
  --directory-enumeration --path-queries --ordinary-replacement \
  --ordinary-returning-exec
```

The caller alone gains `DARLING_POLICY_RETURNING_EXEC=1`; the replacement target
keeps its existing build. The VM controller selects this profile from the bound
core build supplied with `--initial-macho-build`; the native fixture also accepts
`--ordinary-returning-exec`. The existing preparation path verifies and stages
the same bound `/bin/replacement` image. No new selected-startup authority is
created by this selection.

Before writing the returning build receipt, the builder checks that both
executables request `/usr/lib/dyld` exactly once. It matches the packaged
loader to the runtime manifest and checks its Mach-O type and linker ID.
It follows required absolute imports from the caller, replacement and loader
through the packaged libraries, including private libraries under `/usr/libexec`
and framework binaries. Only paths in the bound runtime manifest can satisfy
these imports. It reports the
importing image and missing path when a library is absent. The check
follows re-exports, upward dependencies
and manifest aliases. It skips optional weak imports and leaves dynamic
path resolution and actual image loading to the guest.

The new guest mode, `caller-ordinary-replacement-returning-exec`, attempts a real
exec of that valid image with bounded oversized arguments. Acceptance requires
the exact native execve entry and E2BIG return, authenticated Checkout/Bind for
attempt A, and a successful exact Cancel reply before retry B. At the held
post-error marker, the original Process and Thread must remain alive with their
original published image and committed identity state, no pending prepared
attempt, and expired A attempt/domain owners. The retry must use a distinct
later attempt and complete the normal replacement handshake. Both selections
must retain the same installation-bound payload digest and size; their freshly
prepared native carriers are observed independently. A guest error marker alone
cannot establish these joins.

**Returning exec passed on Linux 7.3.7 KVM.**
[Run 49654907682](https://github.com/burdettadam/darling/actions/runs/49654907682)
at `f32953f7e84d2f9e6cce99c923822534ca3bbc8f` returned the complete
44,313-byte report. The controlled guest saw E2BIG, cancelled once and
retried successfully in the same process. All children were reaped and the
namespace retired.

The earlier [failed run 49116889495](https://github.com/burdettadam/darling/actions/runs/49116889495)
retained the complete result and first observer exception, while the preceding
ordinary replacement control completed. The
[reply-boundary correction](../RETURNING-REPLY-BOUNDARY-2026-12-13.md) moves
observation outside sender locks.
Native-only syscall controls do not qualify guest Checkout/Bind/Cancel or retry.
Equal guest IDs do not establish saved-ID timing.
Production sealing and restricted-startup activation remain off. General
managed exec, selected fork and unchanged upstream sudo remain separate gates.

### Native lifetime profiles

The managed-exec workflow preserves two independently bound lifetime profiles.
The `ordinary` profile selects `--ordinary-replacement-closed-stderr
--ordinary-context-lifecycle`: binding format 10 and result format 12 retain
five ordered cases within 48 KiB. Both ordinary cases observe exact native
predecessor Task/Thread frees through the fixture's forwarding allocator
observer, separately from the release of its owned references.

The `inverse` profile selects `--ordinary-inverse-lifetime` with
`--ordinary-replacement` and all earlier composed path-query flags. Binding
format 11 and result format 13 contain four ordered cases within 32 KiB:
signed, unsigned, tampered and `ordinary-replacement-inverse-lifetime`.
The original initial controls execute in this profile too. It cannot combine
with closed-stderr or the original context-lifecycle selection, and its core
receipts cannot be relabeled as another profile.

The inverse case retains the exact predecessor native Task and Thread across
normal successor exit. At the replacement barrier it releases its current
native references, drops its strong C++ Process/Thread owners and prevents
later reacquisition. After exit it requires current native frees, retired
registries, still-retained predecessor allocations and live weak C++ contexts.
It then releases the predecessor references on the existing unborrowed kernel
lane and requires both old native frees and separate C++ weak-owner expiration.
Post-exit observation does not impersonate the exited guest. The existing
retirement deadline bounds these observations; no new work drain is introduced.

The strict nested inverse receipt records the first paired current-free
observation as `after-guest-exit` and the paired predecessor observation as
`after-current-free`. It does not impose an ordering between Task and Thread
within either pair. Full outstanding-work retirement, Mach observers, selected
fork, restricted startup and unmodified sudo remain separate gates.

Each matrix job builds and validates its own exact source and native-link
inventory, executes the two registered native message contracts, and runs its
VM profile. The ordinary job runs the shared focused suite once. Per-profile
concurrency groups prevent the sibling jobs from canceling each other; the
existing time and output bounds, hosted-runner requirement and absence of
caches/artifact uploads are unchanged. Acceptance requires the completed
source-bound receipts; local controls and size estimates alone do not qualify
the inverse guest case.

## Initial path-query profile

`build.py --startup-pipe-streams --regular-file-read --directory-descriptions
--directory-enumeration --path-queries` selects `caller-path-queries`, binding
format 6 and three-case result format 7. The additional
`DARLING_TEST_PUBLIC_PATH_QUERIES` option is OFF by default and composes the
previous enumeration, directory, file, stream and memory requirements.
The native launcher accepts `--path-queries` only as the last composed argument.

The signed caller must emit exactly:

```text
MACH_PATH_QUERIES readlink=1 readlinkat=1 counts=1 faults=1 anchors=1 cwd=1 access=1 credentials=1 groups=1 traversal=1 nofollow=1 readonly=1 cleanup=1
```

The marker follows the enumeration marker and is included in the exact stdout
byte count and digest. Each case has a `path_query_output` field; refused images
must leave it null. `path_queries_qualified` requires the complete bound result,
all earlier outputs, memory-owner retirement and fixture cleanup. A modeled
receipt or focused local component test does not qualify guest execution.
The original path-query increment used local tests only. Subsequent authorized
managed-exec validation runs this baseline inside its bounded hosted profiles.

## Initial directory-enumeration profile

`build.py --startup-pipe-streams --regular-file-read --directory-descriptions
--directory-enumeration` selects `caller-enumeration`, binding format 5 and
three-case result format 6. It adds the default-OFF
`DARLING_TEST_PUBLIC_ENUMERATION` switch and requires the preceding directory,
file and stream profiles. Older profiles retain their exact schemas and output.

The selected directory view comes from the immutable recorded graph. Directory
aliases share an enumeration position through their existing open description;
independent opens keep separate positions. Entries use recorded file identity
and type, with dot entries rooted in that graph. Position cookies are opaque
within the retained generation. The public interfaces do not promise backing
filesystem order or regular-file byte arithmetic.

The signed guest exercises the existing libc `opendir`, `readdir`, `fdopendir`,
`closedir`, `telldir`, `seekdir` and `rewinddir`, plus both raw directory layouts.
An explicit fixture adds 96 maximum-length filenames, an empty directory, a
nested directory and two symlinks: 102 immediate entries including dot entries.
It requires multiple refills, recorded metadata agreement, alias and independent
positions, and hardlink identity using the earlier fixture. Selected `statfs`
metadata supports libc's existing mount checks without exposing the native
lease filesystem or inventing unavailable capacity metrics.

Counted delivery writes one complete-record batch, then its starting cookie,
before committing the shared cursor. A short or failed write returns `EFAULT`
without advancing it. Bytes already copied may remain in guest memory; no
memory rollback is claimed. A zero-byte directory result supplies EOF; the
optional wide EOF footer remains untouched.

Only an exact-source hosted result qualifies this profile. The compact summary
has a 3 KiB bound for enumeration and retains all three image cases, output
hashes and preceding markers. Earlier profiles retain their 2 KiB bound. The
full receipts remain in the job log. Writable namespace changes, arbitrary
descriptor imports, later process transitions, full public file I/O and unchanged
sudo remain separate gates.

Provenance: the pinned open-source libc and public target headers, and Apple's
documented [getdirentries](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getdirentries.2.html),
[directory stream](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/readdir.3.html)
and [statfs](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/statfs.2.html)
contracts. The implementation and fixture are project-authored; no native
directory listing or application-specific fallback defines the selected view.

## Initial directory-description profile

`build.py --startup-pipe-streams --regular-file-read --directory-descriptions`
selects `caller-directories` with binding format 4 and three-case result format 5.
It adds the default-OFF `DARLING_TEST_PUBLIC_DIRECTORY` switch to the existing
file/stream profile. Earlier profiles retain their exact bindings, result schemas
and guest output markers.

Directory handles use the existing retained-object table and lease lifetime.
Their shared status flags have no fabricated regular-file cursor. Relative
`openat` and `fstatat` capture a directory handle; absolute paths do not consult
the caller's directory descriptor. `fchdir` publishes the captured directory
through the same process/thread cwd machinery. A bounded `F_GETPATH` result is
reconstructed from the authority's recorded root and parent/name graph, and the
existing libc `getcwd` verifies it against descriptor and pathname metadata.

The guest preserves all preceding file, stream, cwd/stat and memory checks,
then requires directory metadata, aliases and slot flags; shared nonblocking
status; relative and absolute operations; process/thread cwd; and a direct
directory pathname matching a **nested** exported `getcwd` result. Short
`getcwd` storage, refused descriptor kinds, symlink policy and cleanup have
explicit controls. The guest uses its existing root identity; effective versus
real credential admission and search-denial transitions are separate Server
component controls. No new installed fixture content is required.

Only the exact-source hosted result can qualify this profile. Enumeration,
writable namespace changes, arbitrary descriptor imports, later process
transitions, full public file I/O and unchanged sudo remain separate gates.
The native owner and channel observations remain mandatory for all three image
cases, and refused images cannot emit directory success output.

Provenance: the existing public source and Apple's documented
[fcntl](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fcntl.2.html),
[fchdir](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fchdir.2.html),
and [getcwd](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getcwd.3.html)
interfaces. `F_GETPATH` expects storage of at least `MAXPATHLEN`; it has no
length argument. `getcwd` retains the existing libc implementation and its
own size/error behavior. The target headers supply the ABI constants.

## Initial regular-file read profile

`build.py --startup-pipe-streams --regular-file-read` selects the separate
`caller-files` profile. Its binding is format 3 and its three-case result is
format 4; the earlier bindings and results keep their exact historical schemas.
The profile enables `DARLING_TEST_PUBLIC_FILE_READ` together with public open,
cwd and the initial owned pipes. Those production build switches default OFF.

The public calls reuse the existing selected file descriptions and cursor.
Plain `O_RDONLY` and `O_CLOEXEC` preserve the requested descriptor flags;
aliases share the description and offset. Scalar, positional and vector reads
deliver into the original registered guest image. A public read holds one
description operation across bounded source chunks and all captured vectors.
Only actual delivered bytes advance a sequential cursor; positional reads
leave it unchanged. Vector metadata is captured once, with 1 through 1,024
vectors and a total bounded by the guest's `ssize_t`. Zero vectors return
`EINVAL`; one valid zero-length vector permits a zero-byte request.

The native startup owns one initial-image capture channel. It is consumed at
the first Process attachment after the original child executes the bound
loader. The supervisor independently checks that loader and the held child;
the Process publishes a retained memory owner for its exact image sequence.
The channel is retired and the guest never inherits it. A later selected
fork/exec remains outside this profile. The existing anonymous-memory native
fixture retains its separate scope and does not substitute for these guest
observations.

The signed caller preserves the prior policy, shared-memory, pathname/cwd and
pipe-stream checks. It then verifies regular metadata, ordinary and CLOEXEC
opens, shared aliases, positional reads, zero-byte requests, invalid zero-vector
counts, EOF, and actual partial
delivery. Destinations include stack, heap, anonymous and shared named-entry
mappings. Read-only, inaccessible and unmapped destinations and inaccessible
vector metadata have explicit checks. An additional authored immutable file
contains 131,089 bytes; it is read once as a scalar operation and again through
1,024 vectors plus the final 17-byte tail. The existing 42-byte private config
and all earlier fixture files retain their contents.

The result joins exact ordered guest output with independent native owner and
supervisor observations, including image identity, channel closure and owner
retirement. Unsigned and modified initial images must still fail the original
signing gate without any guest read-success marker. A successful component
test or build alone cannot set `regular_file_read_qualified`; the hosted
source-bound result must pass its strict validator. Complete public file I/O,
directory descriptions, writable files, general process inheritance, sudo and
production activation retain their separate unqualified gates.
Accepted reads retain their operation and destination ownership until the
worker completes. This initial gate does not establish signal or cancellation
interruption parity for an already blocked public read.

Provenance: behavior is derived from the public
[read and pread](https://pubs.opengroup.org/onlinepubs/9699919799/functions/read.html),
[readv](https://pubs.opengroup.org/onlinepubs/9699919799/functions/readv.html),
[dup](https://pubs.opengroup.org/onlinepubs/9699919799/functions/dup.html) and
[fcntl](https://pubs.opengroup.org/onlinepubs/9699919799/functions/fcntl.html)
contracts and the project's existing source. The vector count lower bound
follows Apple's archived
[read manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/read.2.html);
the target public header supplies the current 1,024-vector upper bound.
The host memory provider follows
the Linux kernel's documented
[nonforcing memory policy](https://docs.kernel.org/admin-guide/kernel-parameters.html).
The fixture pattern
and controls are authored here; no restricted implementation material is used.

## Verified initial execution and shared memory

[Run 47501638776](https://github.com/burdettadam/darling/actions/runs/47501638776),
attempt 1, job `145616771581`, passes the actual hosted gate and offline recovery
against the executed source. Its root is
`1b4c9af3c257840072ab0eaf3c92b25ddd612860`, selecting Server
`64388d5dbba57438e75cb25397245da0fefca998` and XNU
`2c536a0321dc5a6cbb997212bccdaee1666d585c`.
The [verification receipt](local-evidence/native-attempt-5/verification.json)
has SHA-256
`b8f5f70ec4f1497f6f155566202e98673f454347eb8b85289e28f0bad69db7dc`.

All three signed/unsigned/tampered cases complete. The signed guest reports
the expected identity and verifies zero-filled shared views, requested
alignment, writes visible through both views, and successful mapping and port
release. Neither refused image emits those guest results. Recovery checks the
native Server source and compiled inputs, the actual guest output, signing
state, selected startup, lifetime and cleanup using the frozen validators.
This qualifies the bounded initial Mach-O execution only. Public guest file
routing, managed exec, fork/exec inheritance, launchd, sudo and production
selection remain unqualified.

The separate core source/compiler/output inventory is bound by its recorded
hashes; recovery does not independently rehash every core dependency blob or
reproduce or preserve the built binaries. The full, roughly 40 MB core
inventory remains in the original GitHub job log and separate recovery archive.
The committed evidence contains the bounded verification receipt, not all raw
inventories. Local controls remain separate from this hosted execution result.

## Earlier build failures

The first hosted attempt failed during the core build before guest execution.
The missing scoped-wake implementations in its kernel-async fixture are now
included from the production Server source. The focused test and actual CMake
target pass. The second hosted attempt passed that target, mldr and
system_kernel, then exposed a missing core D-Bus wrapper producer at the
mDNSResponder link. That component selection and its explicit installation
metadata are now corrected. The third hosted attempt completed all six core
preparation commands, then failed because the final source/compiler inventory
exceeded its 64 MiB serialized-file bound. The complete inventory now uses a
bounded lossless text envelope, used by the verified hosted execution above.
Local contract controls do **not** qualify a Mach-O launch. A successful hosted
receipt must separately bind the built core, native Server fixture, selected
startup observations, actual policy output, signing state and final cleanup.

## Recovered first attempt and build correction

[Run 47488141176](https://github.com/burdettadam/darling/actions/runs/47488141176)
at root `a3e3b41f7c14ff997f0fe85ac79b6857bcb5f501` failed linking
`dserver_kernel_async_test`. Its fixture extracts the production
`Thread::runBlocking()` but omitted the two production scheduler methods that
the scoped wake path calls. Server
`79cd8ba14bc11d181373a4c2c13a68074908a17c` includes those method bodies through
the existing extractor. No runtime implementation or test selection changes.

The [original hosted failure](local-evidence/native-attempt-1/README.md) is
preserved with source/workflow bindings. The
[local correction evidence](local-evidence/kernel-async-repair/README.md)
reproduces that link failure before the change, passes all 16 existing async
checks after it, and builds the actual CMake target with its CTest passing.
These controls qualify the fixture repair, not Mach-O guest execution.

[Run 47491650747](https://github.com/burdettadam/darling/actions/runs/47491650747)
at root `c821a3eafb2951322096f9d6fedee3bcbda4f176` reached 84% and failed
linking core-selected mDNSResponder with `ld: library not found for -ldbus`.
The [original second failure](local-evidence/native-attempt-2/README.md) is
preserved as lossless bounded build-log chunks and original workflow metadata.
Its guest step was skipped. The
[component repair](local-evidence/core-component-repair/README.md) makes the
existing optional wrapper and shared native library directory core-owned.
The strengthened baseline regression fails as expected; all 18 installed
library metadata tests pass after the correction. Their native fixture does
not replace the full core build or guest gate.

[Run 47493627306](https://github.com/burdettadam/darling/actions/runs/47493627306)
at root `a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c` completed configure,
compile, install, policy-caller compilation, signing and loader packaging with
exit status 0. The failure came afterward while serializing
`core-build-inventory.json`. Its
[original evidence](local-evidence/native-attempt-3/README.md) preserves the
successful command results, full build/install output and final size refusal.
The inventory was not written, so its exact oversized byte count is unknown;
the evidence establishes only that it exceeded 67,108,864 bytes. No guest ran.

## Bounded lossless core inventory

`core-build-inventory.json` carries a canonical JSON envelope with kind
`darling-initial-macho-core-inventory-envelope`, format 1 and encoding
`gzip+base64`. The original canonical inner inventory is retained unchanged,
including every recorded source member, Git blob identity, materialized byte
hash, compiler input, tool, command and output binding. The envelope records
the decoded byte count and SHA-256. The enclosing build receipt and payload
binding continue to hash the exact transported envelope bytes.

The file's existing **64 MiB** transport limit stays in place. Compressed gzip
bytes have a separate **48 MiB** limit; decoded canonical JSON has an explicit
**256 MiB** limit. The shared decoder enforces the declared decoded size during
decompression, checks its hash, and requires one complete gzip stream without
unused or unconsumed input. It rejects truncated streams, concatenated
members, trailing bytes, noncanonical base64, duplicate JSON members and
unsupported envelope fields or versions. Historical plain canonical format-1
inventories remain readable under their original bound.

The builder and binding/recovery readers share this codec. Copying, VM
staging and log transport retain their existing exact-byte bindings. Recovery
uses the decoder from the executed source snapshot. Size diagnostics and
section counts are recorded in `build-result.json` even when a packing limit
refuses, so a later failure identifies its actual sizes without dumping an
unbounded inventory. These representation changes do not remove source
records or qualify guest execution.

The implementation uses Python's standard
[gzip-compatible zlib stream interface](https://docs.python.org/3/library/zlib.html)
and [base64 codec](https://docs.python.org/3/library/base64.html). Its
decompression limit uses `Decompress.decompress(max_length=...)`; the decoder
does not use an unbounded decompression flush.

## Ownership and signing boundary

`__mldr_initial_image=1:<fd>` is a distinct internal first-launch carrier. It
does not create an exec transition or grant a filesystem handle. The source is
a read-only native regular descriptor, nonempty and at most 64 MiB, with
`F_SEAL_WRITE`, `F_SEAL_GROW`, `F_SEAL_SHRINK` and `F_SEAL_SEAL`. Duplicate or
noncanonical carriers, descriptors below 3, writable descriptors, unsealed
files and a carrier combined with managed exec state are refused.

The loader retains this descriptor through its existing address-layout retries,
sets close-on-exec after retries and before first check-in, consumes the same
object without reopening its diagnostic pathname, and closes ownership after
loading. The carrier is removed from guest environment. A first-launch image
requires an observed **enforce** policy before image registration/mapping; an
unavailable/off/warn policy is refused. The existing image registration,
signature validation and sealed mapping machinery remain the implementation.

The native fixture creates the image only after the coordinator's real readiness
release. The independently observed startup descriptor roles therefore remain
unchanged: the ordinary child initially holds only its three streams and one
control socket. It never receives the selected private root. The fixture installs
enforcement through the existing `SystemConfig` before constructing the Server;
the first registered Process acquires its normal guest credential state.

The observer records that Process's nonzero signing generation and requires it
to remain unchanged. This is distinct from the configuration generation. The
original child is namespace PID 1: Linux filters its self-directed `SIGKILL`, so
the loader's existing `_exit(1)` is the expected negative-case termination. The
unsigned/invalid Server state, exact refusal text and absence of policy output
are also required. No production signal behavior is changed.

## Production core and separate runtime payload

`build.py` uses the existing root CMake graph with `COMPONENTS=core`, x86_64,
Mach-O enabled, ad-hoc signing enabled, Release, and test credential-token
activation disabled. It requires fresh out-of-source directories and clean
materialized recursive gitlinks before and after compilation. A `DESTDIR`
installation never replaces a host Darling installation.

The payload copies the installed guest root's `usr/lib` and installed mldr.
Archives and libtool descriptions are omitted from this runtime profile. The
normal installation's host-root aliases, developer SDK and mutable temporary
directories are absent. Relative symlinks must close inside the bounded runtime
manifest; absolute, dangling and cyclic links are refused. Each regular image
is bounded at 64 MiB and the total runtime at 512 MiB.

The original built and installed ELF mldr must match. Only the packaged copy is
changed with the source-inventoried host `patchelf` tool: its interpreter is
`/opt/composefs-runtime/ld-linux-x86-64.so.2`, and its forced RPATH is
`/opt/composefs-runtime`. The builder verifies those values and unchanged
`DT_NEEDED`, recording the command, tool and all three byte references. Direct
execution then preserves `/proc/self/exe` as mldr for the unchanged layout retry
implementation. Invoking the ELF interpreter as the executable would lose that
identity; the preserved local probe documents this integration constraint.

The fixed `mldr-native-build` file is the exact unchanged built stage, used only
for host `ldd` inventory. `contract.runtime_loader` verifies it against the bound
core receipt before the existing VM runtime packer reads it. It is not staged as
the guest executable. The final runtime manifest binds the packaged ELF bytes.

The policy caller is compiled from its C source with the same SDK, DarlingCLT
linker and syslibroot recipe used by the sudo integration build. This profile
adds `-DDARLING_POLICY_MACH_VM=1` and invokes `caller-memory`; the existing
`caller`, `allowed` and `denied` modes retain their identity-only behavior.
The core inventory and recovery bind that source, define and execution mode.
`adhoc-sign` signs a copy. The tampered control changes one byte in that owned
image's `__TEXT,__text` section after signing; it does not inspect or alter an
Apple binary. The unsigned control has no signature load command.

## Guest shared-memory source trace

The caller creates a one-page named entry with `mach_make_memory_entry_64`, then
uses `mach_vm_map` to map two shared views of it. Named-entry mapping exercises
the Server path; self-task anonymous allocation alone can use Darling's native
fast path. The Server's `Process::mapFile` delegates to `Thread::mapFile`, whose
existing S2C request is consumed by the actual guest
`dserver_rpc_receive_message_with_flags` provider. The two-page alignment request
also exercises the existing reservation trimming through S2C `munmap`.

The provider shares the generated client's descriptor collector. Before a
memory operation it validates the complete typed message, truncation flags and
exact received-rights count. It releases owned rights before another receive
or a send failure. The caller checks both views and their cleanup through
public Mach APIs; the signed case must emit its identity line followed by the
exact `MACH_VM_SHARED_MAP` result. The two refused images must emit neither.
These observations cover this first-launch shared-memory path, not public
Darwin file routing or concurrent fork/exec descriptor inheritance.

## Native and VM integration

The root native builder's optional `--initial-macho` target compiles
`initial_macho_test.cpp` against the same production Server translation units
and settings as the production native executable. The actual
`src/startup/mldr/initial_image.c` validator is a separate C target. The fixture
has no substitute RPC provider: the production mldr performs check-in and
subsequent guest RPC.

The VM uses an explicit optional format-5 `initial_macho` binding. Formats
1/3/4 retain their historical schemas and defaults. Existing preparer, copied
native runtime, startup coordinator, Server, instance observer, selector and GC
helpers are reused. `copy_payload` pins source directories without following
symlinks, checks ownership, validates bounded bytes before writing, and verifies
the copied manifest. No global monkey-patching or second VM pipeline is used.

The first-launch format-2 result keeps actual policy and shared-memory output
and native signing/status observations inline. Larger startup, selector,
command and GC observations are
validated by the existing observer functions and reduced to bounded summaries
and hashes. Those hashes identify observations; recovery does not pretend they
contain the full original observations. The three-case result is capped at
24 KiB and still uses the existing 250 KiB namespace receipt cap.

The optional investigation has explicit failure ceilings: namespace 815 s,
native 900 s, controller 910 s, QEMU 1080 s and VM watch 1090 s. Historical
95/180/190/360/370 s defaults are unchanged. The workflow allows 3000 s around
VM preparation/build/execution, 7200 s for the core compile, and 180 minutes for
the whole free hosted job. These are experiment failure bounds, not production
timing changes.

## Commands and evidence

The public-fork workflow is
[`initial-macho-vm.yaml`](../../../.github/workflows/initial-macho-vm.yaml),
branch `test/sudo-initial-macho-linux73`, environment `ci-approval`, on the free
GitHub-hosted Ubuntu 26.04 runner. It uses no cache, artifact upload, paid runner,
guest network or shared host directory. Disposable-runner space preparation is
the existing project's removal of unused dotnet/Android SDK directories, guarded
by `RUNNER_ENVIRONMENT=github-hosted`.

```sh
python3 -I -B tools/upstream-sudo/initial-macho/build.py \
  --checkout "$GITHUB_WORKSPACE" \
  --work "$RUNNER_TEMP/initial-macho-core-build" \
  --output "$RUNNER_TEMP/initial-macho-core" --jobs 4

python3 -I -B tools/upstream-sudo/composefs-backing/vm-run.py \
  --authority --server-startup \
  --initial-macho-build "$RUNNER_TEMP/initial-macho-core" \
  --cargo "$COMPOSEFS_CARGO" --rustc "$COMPOSEFS_RUSTC" \
  --work "$RUNNER_TEMP/composefs-vm-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
```

`recover.py` operates offline on one already fetched decoded job log and exact
workflow metadata. It preserves transported guest bytes through the existing
extractor, then uses the executed Git sources for format-5 VM validation and
the shared native compiler/source closure checker. It binds the separate core
source/compiler/output manifests as recorded build observations. It explicitly
does **not** claim an independent local rehash of every core dependency blob,
a reproduced binary, or preserved binary bytes. A pre-VM core failure can be
captured without inventing an execution result.

```sh
python3 -I -B tools/upstream-sudo/initial-macho/recover.py \
  --raw-log /absolute/full-job.log --workflow /absolute/workflow.json \
  --checkout /absolute/darling --root-commit FULL_ROOT_SHA \
  --server-commit FULL_SERVER_SHA --work /absolute/fresh-recovery-work \
  --evidence /absolute/fresh-evidence
```

Original host controls are preserved under `local-evidence/`: 33 descriptor/helper
checks, 61 existing loader-transition checks, 32 loader-image checks and 22
Python payload/receipt tests. The separate optional VM contract suite reports
36 tests, with its existing local root-owned-runtime skip. These counts are
host evidence, not a successful native guest run.

The [inventory-envelope controls](local-evidence/inventory-envelope/README.md)
record a complete 31-test pass, including 180,000 distinct source rows whose
decoded inventory exceeds the old 64 MiB limit. Final review added a base64
padding regression and bounded duplicate-key diagnostics; the two affected
tests pass against the final source. The exact tested/final source hashes and
adjustment patch are preserved. These controls validate the codec and its
binding/copy paths; the separately recovered hosted result above establishes
the initial guest gate for its exact source.

## Qualification limit and provenance

A completed positive and two negative cases qualify this source-bound initial
Mach-O bootstrap only. Public Darwin file routing, general application
installation, managed exec, fork/exec descriptor inheritance, launchd, sudo and
production selection remain unqualified. The selected-startup exec guard and
the paused read acknowledgment path are unchanged. This is a next prerequisite
for real guest activation, not an installed application or a switched sudo.

The new descriptor contract follows the public Linux
[memfd_create](https://man7.org/linux/man-pages/man2/memfd_create.2.html) and
[file-sealing](https://man7.org/linux/man-pages/man2/F_GET_SEALS.2const.html)
contracts. It uses existing project-owned startup, loader, signing and policy
caller code and ordinary CMake/ELF packaging mechanisms. No restricted Apple
source, Apple binary inspection, application-specific behavior or external
implementation code informed this change.

## Isolated selected regular-stat investigation (candidate)

The test-only branch `test/sudo-initial-macho-stat-linux73` selects XNU `88ea03905dee0eb81198a16c82c27bf8b213a17e`.
The core builder explicitly opts into `DARLING_TEST_READONLY_STAT_PROBE`;
normal builds and dyld's static emulation exclude the probe. It opens only the
existing authored private/config fixture through the existing authenticated
read-only adapter, invokes the production wide stat delivery helper, and
retires the owned transport descriptor. The signed Mach-O caller resolves the
probe, verifies the guest owner/mode/identity/size/flags/generation and missing
birth time, and exercises an inaccessible result and actual partial guard-page
copy. The observer requires its exact bounded stat line after the shared-memory
line; unsigned and tampered images may emit neither. The original qualified
bootstrap source and evidence are unchanged. The first candidate run
[47681238149](https://github.com/burdettadam/darling/actions/runs/47681238149)
passed native controls and the complete source-built core, but VM admission
was blocked by the unchanged historical branch/workflow profile. No VM or
Mach-O guest ran. The follow-up binds the new exact branch and workflow in
both the controller and recovery validator, preserving the other restrictions;
public file syscall routing, managed exec and sudo remain unqualified.

## Follow-up retained-alias and legacy stat investigation (candidate)

The exact earlier private stat profile at root `d11178244d36672cd393ee7f1d06dd0d5fb30a70` and XNU
`88ea03905dee0eb81198a16c82c27bf8b213a17e` completed successfully in
[run 47696899442](https://github.com/burdettadam/darling/actions/runs/47696899442).
That branch and its earlier failed attempt remain unchanged. The new isolated
profile selects XNU `5eb4f9a79084e545c6f240879ff6f91aee0d34fe` and uses the existing opt-in probe.
It obtains an independently retained, classified alias of the same lease,
projects legacy stat, retires the first alias, compares wide stat identity and
shared fields on the remaining alias, and uses the existing counted wide
copyout for the actual guest output and guard-page cases. The observer requires
both additional exact success fields and retains signing and ordered-output
refusals. No public filesystem routing, new authority, managed exec, set-ID,
installation, or sudo qualification is asserted before acceptance. This
candidate has not run.

## Follow-up managed descriptor dispatch (candidate)

Preserve the completed retained-alias profile at root `d7548aa305f7b0133c9902909c5664cec234e63c` (run [47762854140](https://github.com/burdettadam/darling/actions/runs/47762854140)) and the native dispatch profile (run [47822428967](https://github.com/burdettadam/darling/actions/runs/47822428967)). This isolated test profile joins both XNU histories at `b9cca598a0564d0490b8593e573d65595f3edeef`. It invokes the typed dormant dispatcher for managed legacy/wide stat, checks invalid descriptor capture, preserves retained alias closure, and exercises actual guest copyout including inaccessible and partial guard pages. No native callback is supplied; real native dispatch, public stat routing, managed exec, installation and sudo remain unqualified. The signed observer requires `dispatch=1 invalid_fd=1` as well as all earlier exact success fields. No successful run is claimed before the completed receipt.

## Authenticated native pipe fstat investigation (candidate)

This separate profile builds on the managed dispatch candidate, which is not yet qualified, and pins XNU `62f6dadcc279c6ef8af88f6ed702fb03349bfbeb`. A test-only fixed-path signed caller exercises actual native pipe creation and classifier provenance, both typed dispatchers and retained read alias closure, matching reader/writer device and inode, native counted copyout and refusal of missing callback and an unregistered FIFO. Native callbacks reuse existing native converters with zeroed trusted storage and deliberately accept only the fixture's FIFO type. The observer requires all existing fields plus `native_pipe=1 native_alias=1 native_refusals=1`. This does not qualify generic native errno mapping, BPF aliases, older peers, startup selection or public routing. BPF uses a per-process numeric-fd table; the private raw capture does not preserve that table, so do not generalize this callback to BPF. No production changes or successful run claimed.

## Selected pathname stat candidate (sudo critical path)

Server `d71bf8b3f0a833938b1f9c2b2667002ad5764d2c`, XNU `aff1d54f730cfa5965e94e76c1edf4d8bf648c36`. The descriptor-free capability 2048 appends regular-file pathname metadata using the existing effective-credential resolver, shared recorded stat projection and publication checks. No file read grant or lease allocation is made by path stat. The Server fixture verifies matching path/descriptor identity and mode-zero metadata after dropping read permission. The signed Mach-O probe checks both Darwin layouts, path/descriptor identity, malformed/missing input and output faults. The observer requires `path_stat=1`. The previous BPF investigation stays separate. Public stat routing, relative/directory/symlink status, sequential guest delivery, fork/exec/set-ID, and sudo are unqualified.

## Typed pathname stat candidate

Server `8bfdde42c3af01c09c3ddb1ea20f6f71f4f8726c`, XNU `df5a92c5997dcb1f53d28afdbeb50dfddffa9d50`. Append capability 4096 without changing earlier schemas. The actual selected Server and signed guest tests require directory metadata, literal symlink identity, final-follow target parity, and shared guest device identity. Both guest stat layouts reuse the recorded conversion; unsupported kinds and policies refuse. Exact signed observer adds `typed_path_stat=1`. All earlier pathname and descriptor checks remain. Public stat/lstat, path routing, directory descriptor APIs, writable ownership, sequential delivery, exec and sudo remain unqualified. Preserve the prior failed generator-mode run and the separately pinned corrected profile.

## Authenticated pathname dispatch candidate

The isolated `test/sudo-initial-macho-stat-dispatch-linux73` profile follows the
completed typed-path profile at root
`7c1f89518cb243c6e1fae1af35cacd27108c3cc7`. Its core builder explicitly enables
`DARLING_TEST_PATH_STAT_DISPATCH` alongside the existing stat probe. The option
is disabled in normal builds and does not select dyld's static emulation.
The candidate adds capability 8192 (total 16383): one authenticated Server
operation either reports the immutable native namespace or returns managed
typed metadata. Selected managed failures remain terminal.

The signed command keeps all previous metadata, alias, native-pipe, memory and
signing checks. It additionally calls the exported libc `stat` and `lstat`
entry points for a mode-zero regular file, directory and literal/followed
symlink. These results must agree with the private selected metadata and
share the guest device identity. Missing and unsupported relative paths must
return their selected error without changing the result object. A test-only
hook also exercises the actual legacy/wide syscall wrappers and output faults.
The strict observer requires `path_stat_dispatch=1` after all these checks;
a missing or false field refuses the result. Unsigned and tampered images
remain prohibited from producing any stat success output.

The workflow, VM admission and recovery validators all require this exact
profile name and branch. A successful run qualifies only the bounded opt-in
managed stat/lstat path. Legacy Native dispatch has separate native controls;
this selected-image profile does not execute a Legacy Mach-O guest.
It does not admit default public routing, managed open/read,
relative or directory-descriptor anchors, ownership mutation, fork/exec,
set-ID, installation or sudo. The existing broad public-file qualification
field remains false. Preserve all earlier successful and failed profiles at
their executed source revisions.

This fixture extends project-owned test code and documented `stat`/`lstat`
file-type and final-symlink semantics. It uses no external implementation
code, restricted Apple material or application-specific behavior.

## Authenticated cwd candidate

The `test/sudo-initial-macho-cwd-linux73` profile builds on the qualified
pathname dispatcher at root `ed09a18670996e77ee57934cb3e6caee02bfbee0`. It adds
`DARLING_TEST_CWD_DISPATCH`, still disabled by default and excluded from dyld.
The signed caller now requires `cwd_path_stat=1`: real libc chdir and relative
stat/lstat must share retained Server cwd, failed changes must preserve it,
and Thread cwd/reset are independently exercised by both syscall layouts.
The previous absolute-only RPC remains unchanged and independently tested.

Other managed native pathname consumers refuse before using Linux cwd. The
caller explicitly checks unsupported public getcwd/open refusal. This profile
does not qualify managed file data, directory descriptors, later exec, set-ID
entry, production activation or sudo. It does not execute a Legacy guest.

The same workflow requests the independent `--retained-memory-probe` VM profile.
That profile binds the no-override boot parameter and a source-built owned-child
probe. Its result concerns ordinary anonymous-memory counts, protections and
image lifetime only; public read delivery and special mappings remain
unqualified. A native provider result cannot replace the signed cwd result.
