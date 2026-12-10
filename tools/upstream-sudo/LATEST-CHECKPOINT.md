# Latest sudo development checkpoint

10 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED:
9 passed / 10 failed / 5 not run.** Production switches remain OFF.

Active development is on **`work/sudo-managed-exec`** in the user's darling,
darlingserver, darling-xnu, darling-dyld and darling-Libc forks. Inspect the live branch head, working tree
and root submodule gitlinks before continuing. Do not restart from the older
protected-runtime branch. The [December 6 checkpoint](CHECKPOINT-HISTORY-THROUGH-2026-12-06.md)
is retained verbatim as historical evidence; its next-step and hosted-run
instructions are superseded by this checkpoint and the user's current direction.

## Current source and completed increments

The root commit containing this checkpoint pins the following component heads.
Use this root branch's HEAD and gitlinks rather than resuming the earlier
executable-authority cohort `b75e8a5f`.

| Component | Commit |
| --- | --- |
| Server | `814755e7323361f9f98480845603ddc1d7dd56fa` |
| XNU | `181f806ed80e40b83495a7ff011a9b6dd9eea93e` |
| dyld | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| Libc | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

These dependency commits are published on the user's forks. The dyld tree
matches the previously prepared source; this root cohort uses its actual
published commit rather than the earlier local-only object.

### Current validation authorization

The user approved local and hosted CI validation for this run on 10 December
2026, superseding the earlier implementation-only instruction for this cohort.
Focused host checks passed for exec lifecycle, generated RPC162/ENV1 transport,
dormant fork completion, Process filesystem behavior and existing mldr/exec
fixtures. The actual XNU environment helper needed two missing native
declarations; both compilation errors were fixed and the same compiler command
then passed. Narrow selected-loader and producer controls use controlled RPC
and memory seams; they are not guest replacement evidence.

The local native counted-memory suite retains its failed result because this
execution environment denies positive self process-memory transfers. All four hosted
attempts passed all 12 focused commands, including all 39 native counted-memory
checks. Their complete provider logs and original failures are retained.

| Hosted attempt | Source | Production-core result |
| --- | --- | --- |
| [48638341261](https://github.com/burdettadam/darling/actions/runs/48638341261) | `fbc6dcd66804ad0adee4d67f9a056f5cf700cf47` | Account test omitted the existing readable-object implementation. |
| [48641289204](https://github.com/burdettadam/darling/actions/runs/48641289204) | `20b75f67655d7cf4bf69ad1a9a2a043d9326a54b` | Corrected account target built; isolated open-description and immutable-authority test linkage needed the fork-credential helper and an explicit fixture boundary for inherited leases. |

The first two VM baselines were skipped when their core builds stopped. The
account target now links readable-object; isolated filesystem fixtures link the
real credential installer and explicitly refuse monitor inheritance outside
their scope. The full Process filesystem suite still exercises real inheritance.

The [third hosted run](https://github.com/burdettadam/darling/actions/runs/48644171477)
on root `50c7f6327b6cef6edef3285b7008dd51a04df862` completed the full production
core in 599.048 seconds. VM boot, coordinator and actual Server startup completed.
The signed guest reached directory enumeration, then its compound path-query
credential/group assertion failed with reported errno 1. This did not identify
which operation failed, and a later mismatch could retain a stale errno. The
unsigned-image case passed. The tampered-case subobject crosses the provider's
bounded native-report excerpt and has no separately recovered conclusion. QEMU
and VM-level cleanup completed, while aggregate guest qualification failed.

The [fourth diagnostic run](https://github.com/burdettadam/darling/actions/runs/48651244800)
on root `9d23ea74fc5f9710ef83ccd6a310dbce0fe8bcfb` completed the full core in
618.517 seconds. It proves that `setgroups` succeeded, then the exported
`setregid(504,505)` failed with errno 1. Later UID calls were not reached. The
unsigned case passed; signed-case namespace retirement was false, while its
children were reaped. The existing Server diagnostic was absent from the intact
signed case. Per-operation labels and bounded failed-case diagnostics are retained.

The exact pinned Libc compatibility wrappers supplied the public calls and
rejected a new real ID before invoking the paired kernel implementation. The
matching UID wrapper had the same limitation. The current Libc fix forwards both
original operands once through the existing private `__setregid`/`__setreuid`
entries. Server still owns permissions, saved IDs, taint and atomic publication.
The userfork URL is explicit so clean CI obtains this matching dependency.

Original wrapper failures are preserved. Corrected forwarding passes 22 bounded
host cases / 154 assertions, covering full-width operands, unchanged sentinels,
exactly one private call and errno propagation; no native credentials were changed
by those controls. Export mapping and supported architecture stubs received
independent source review. The new cohort still requires full hosted linking and
guest validation. No group-transport or retained-memory authority change was made.
Selected replacement and sudo qualification remain unchanged.

The preparation increment prepared a selected immutable executable through the
existing authority and shared sealing machinery, connected a bounded preparation
RPC and XNU adapter, and separated native image identity from issued checkout
IDs. The loader already consumes an owned read-only regular image descriptor
and needs no duplicate handoff mechanism. Server commit `76f5b59d` contains the
image-identity change; `2827b1bf` contains preparation. These are completed
source prerequisites. Preparation alone grants no replacement completion.

The ownership increment implements replacement memory ownership and selected descriptor
inheritance. A separately configured supervisor channel uses format 2 of the
existing native capture envelope. The initial format-1 exchange remains one-shot.
Initial Process attachment binds the optional replacement channel to its accepted
memory owner; `beginExecReplacement` obtains a fresh owner for the exact selected
image on the blocking lane. Publication rechecks the Process, image, session and
lifetime. Selected completion requires that matching owner. Exchange failure
retires the channel, and Process death releases it outside the native lock.

Selected completion preserves shared descriptor leases, file positions,
directory cursors, native pipe identities, namespace and process cwd. Native
`FD_CLOEXEC` remains per alias; the existing last-writer monitor retires closed
managed leases. Thread cwd overrides clear at completion. The bounded native
pipe identity table retains entries across exec until Process retirement; its
O_PATH pins hold no pipe endpoint. This keeps the existing 256-entry lifetime
bound rather than inventing another descriptor registry.

The root supervisor, Actor and native startup join support the optional separate
channel. Its source and original child are retained before launch, each request
uses a fresh memory descriptor, and only increasing replacement image sequences
are accepted after the initial Process binding. Current profiles remain unchanged;
the optional `run_case(..., replacement_memory=True)` path provisions this channel
without claiming replacement execution.

The public-exec increment connects selected public `execve` to that prepared source and
the existing owned-image loader handoff. A separate capability admits the
ordinary main-thread replacement route only when its selected startup prerequisites
are present. Preparation retains one bounded pending source admission per Process;
checkout matches and consumes it against the current image, filesystem session
and credentials before issuing the existing attempt identity. Native, script,
pre-attachment and unprepared selected checkout remain refused.

The selected public wrapper resolves through preparation before any native
pathname expansion or source open. It reuses the existing descriptor carrier,
listener, cancellation, loader check-in and completion. Loader-path delivery
uses the admitted current image owner. The optional startup profile configures
the packaged native loader independently of other installation resources. The
startup contract below now delivers its runtime root through an internal loader
interface. This public connection uses the existing
`DARLING_TEST_PUBLIC_PATH_QUERIES && !VARIANT_DYLD` candidate; production defaults
remain unchanged.

The loader preserves captured guest executable-path metadata without applying
host-root translation. Private listener failure notifications use native pipe
writes, while existing cancellation preserves the original exec error.
Preparation, capability selection and selected loader-path delivery return
`EAGAIN` on credential contention before their owners move to blocking-work
state; no new waiting stack owns those resources. Credential changes remain
blocked while a selected checkout is pending or replacement is active.

### Executable authority and credential completion

This increment retains a typed executable owner containing the same sealed
image and its installation-authored guest metadata, record identity/revision
and admitted payload size/digest. The authority produces those values in one
immutable preparation operation. Native backing ownership never supplies the
guest executable owner or group.

Selected checkout retains an exact credential plan beside that owner. The plan
captures all six predecessor IDs and taint, and completion validates the same
source, session and attempt before applying it. The internal application step
preserves real IDs and Process-owned supplementary groups, saves the resulting
effective IDs and reports any token publication for after native locks release.
Ordinary policy rejects set-ID bits explicitly. The internal trusted-set-ID
policy is reserved for the later complete startup contract; the selected public
route continues to use ordinary policy only. Sticky taint remains conservative;
no clean-exec reset is inferred.

Selected completion returns `EAGAIN` without changing the active attempt when
the credential lock is busy. It does not suspend while retaining replacement
resources on the caller's stack; legacy completion keeps its existing behavior.

Selected signing registration now joins the same retained executable object and
the signing generation observed before verification. Completion requires the
current accepted source under observed signing enforcement before applying the
plan. The selected loader validates and reuses its already sealed image for
registration and mapping, avoiding a second anonymous copy. Initial and legacy
launches retain their existing snapshot and descriptor ownership behavior.

The credential semantics use Apple's public [execve](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html)
and [issetugid](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/issetugid.2.html)
contracts. No new credential RPC, guest-supplied ownership field or native
credential change is introduced.

### Selected loader startup and dormant fork installation

Matched exec protocol 4 adds startup RPC 162 without changing the first 161
RPC schemas. Bind retains the bounded sealed guest environment beside the
pending executable owner. Admit rechecks that same environment, source and
attempt after loader check-in, before restoring the guest environment or
loading the interpreter. Completion requires the admitted startup disposition
as well as the existing signing, memory and credential conditions. Only
ordinary restoration is issued; restricted startup remains reserved.

XNU captures the guest strings into a bounded anonymous source and passes only
generated bootstrap fields through native exec. mldr restores a separate guest
vector; native environ remains separate. The admitted runtime root travels
through an appended, size-checked native loader callback. The matching dyld
dependency consumes this internal value and preserves its existing loader
restriction handling. Shared ENV1 framing accounts for both strings and pointer
storage within 1 MiB. Existing check-in, cancellation and descriptor ownership
remain the lifecycle boundaries.

The existing dormant fork reservation now installs its exact captured six-ID,
taint, supplementary-group and filesystem snapshot into an unpublished child.
The one-time installation right is consumed only after preparation and locking
succeed. Each child receives its own monitor for inherited leases while
sharing the existing open descriptions and cursors. Fork preserves per-alias
CLOEXEC state; exec closure remains separate. Selected public fork returns
before native child creation until its distinct native-birth and child-memory
contracts are connected. This development installer does not activate it.

These increments received independent source review. The subsequent authorized
validation adds direct framing and generated startup-transport controls to the
existing fixture, retaining earlier contracts and failed attempts. Host
component results are separate from guest execution and sudo qualification.

**The initial implementation checkpoint had source review only.** The current
authorized host validation is recorded above. The selected preparation RPC,
replacement capture and guest replacement have not run. No new guest runtime
or sudo result is claimed.

Preparation supports a direct thin x86_64 Mach-O executable up to 64 MiB.
It uses effective traversal and read/execute permissions and an admitted
payload digest. Execute-only, set-ID, script and other executable forms remain
outside this bounded preparation interface. The connected replacement route
currently admits the original main thread; non-main-thread exec and selected
fork remain unavailable. The existing loader retains full load-command and
signing responsibility.

For the previous preparation/image-identity cohort only, focused local targets
passed: 15 preparation/sealing controls, 10 generated
handler/FD controls, one append-only schema test, 11 lifecycle controls,
six owner/admission controls with five cleanup invariants, and 19 XNU adapter
controls. The original 160 RPC definitions are unchanged; preparation is RPC 161.
Changed metadata/generation and final Process preparation translation units
passed syntax checks. The small startup image-binding change is source-reviewed
only. The actual selected Composefs preparation RPC and guest replacement have
not run. No CI/CD or unchanged sudo rerun occurred; local component checks do
not promote the runtime ledger.

## Capability map: reuse the implementation already present

| Area | Existing implementation and evidence | Remaining connection or limit |
| --- | --- | --- |
| Filesystem authority, resolver and development Process operations | Retained readlink/access arrived in Server `46ca29cc` and `c5f028e7`; Process pathname operations and tests in `b29c2f45`, all December 3. | These are shared foundations. Do not implement another pathname or permission engine. |
| Public native access flags | XNU `e39b5e10`, December 2, already handles native effective-ID/no-follow access. | The native path remains distinct from selected retained-authority routing. |
| Initial selected guest stat, streams, regular reads and directory descriptions | Later bounded guest milestones exercised these public routes; directory-description cohort root `860cf891`, Server `b4a3c840`, XNU `9af7c60a`. | Preserve exact-source receipts. These results do not establish later exec, fork or the full sudo gate. |
| Directory enumeration/statfs | Public route and caller are implemented. Run `48456795760` passed its three guest cases, then failed outer fixture cleanup. Root `03ce02c0` fixes that bound with focused local checks. | The corrected complete runtime was not rerun; retain the failed run and separate local correction. |
| Public readlink/readlinkat/access/faccessat | Root `e67b3f26`, Server `4688962b`, XNU `8136bf29` added the selected RPC/public connection, effective/no-follow access options and readlinkat count-width correction. Existing readlink bodies were reused. | Focused local component checks passed. The new guest caller has not run. Its expected marker is not a receipt. |
| Exec transition lifecycle | Process checkout, begin/complete/cancel, attempt identity, XNU owned-image handoff and mldr pre-entry completion already exist. | Reuse them and the completed immutable-source preparation adapter. |
| Native image identity | Server `76f5b59d` separates current-image identity from issued checkout IDs. Replacement selection advances image identity; pre-selection cancellation preserves it. | Admitted operations still check both their issued-attempt epoch and image sequence. |
| Replacement memory ownership | Ownership cohort `e33129b3` adds an optional separately authenticated capture channel and connects exact-image capture/publication to replacement begin/complete. | Implemented and source-reviewed; no replacement capture or guest replacement has executed. |
| Selected descriptor inheritance | Ownership cohort `e33129b3` preserves transport identities and shared descriptions, uses native per-alias CLOEXEC, retains process cwd/namespace, and clears thread overrides. | Implemented and source-reviewed; native pipe records keep the existing Process-lifetime capacity bound. |
| Selected public exec | Public-exec cohort `ab72d0b0` connects the existing preparation adapter, bounded source admission, ordinary checkout and owned-image loader handoff in the opted-in candidate. | Source implementation only. Requires selected attachment, retained current memory, replacement channel and configured native loader; production defaults and unsupported forms remain gated. |
| Executable authority and credential completion | This increment carries trusted guest executable metadata with the exact sealed source, plans the current credential transition and requires source-bound enforced signing at selected completion. | The selected public route remains ordinary-only. Trusted set-ID policy has no activated guest route; unchanged sudo remains unqualified. |
| Selected loader startup | Protocol 4 binds and admits the same sealed guest environment and internal runtime root, using the existing exec lifecycle and an appended loader callback. | Published dyld is pinned with the matching root source. Only ordinary restoration is issued. Full linkage and guest behavior require the approved hosted run; no selected replacement has executed. |
| Dormant fork installation | Existing reservation completion installs captured credentials/groups/filesystem and child-owned lease monitors before child publication. | Selected public fork remains closed pending native-birth and child-memory ownership; no child execution evidence is claimed. |

The duplication audit inspected all 50 current Server and 47 current XNU branch
tips. It found the previous lower layers and native access behavior, but no
earlier completed selected public path-query connection. Small path-capture
helper overlap and repeated compatibility controls should not be described as
new filesystem capabilities or expanded into another milestone.

## Remaining work

1. Complete the approved hosted core build and initial-MachO regression for this
   matched cohort, preserving exact sources and failed attempts.
2. Continue the standard-descriptor disposition and existing tracing/task-observer
   policy before activating restricted startup and the executable privilege policy.
   Reuse the typed source, atomic credential plan and ordinary startup contract.
3. Connect selected fork only after its exact native-birth, authenticated
   forking-Thread and separate child-memory/replacement-channel contracts exist.
   Keep non-main-thread exec and unsupported executable forms outside this route.
4. Actual selected preparation, replacement memory capture, guest exec,
   descriptor inheritance and unchanged sudo/plugins still need runtime
   qualification. The source connection and optional transport setup are not
   executed-handoff evidence. The currently approved CI run must report its
   actual scope and cannot promote unexecuted selected replacement paths.

## Current working rules

- The user authorized validation for this run. Use the public user fork,
  GitHub-hosted runners and `ci-approval`; no paid infrastructure, caches or
  artifact uploads. Do not move old test branches. Future runs still require
  the applicable user authorization; this is not permission for recurring CI.
- Preserve failed evidence and distinguish implementation, focused component
  checks, actual guest execution and sudo qualification. Do not turn predicted
  output or assertion totals into runtime completion claims.
- Work only on the user's forks. Do not open upstream PRs or disclose private
  findings. Keep `integration/sudo-replacement`, PR #2831's branch and the
  protected-runtime branch unchanged.
- Reuse libarchive, Composefs, authority/resolver, descriptor and exec lifecycle
  mechanisms. Installation supplies explicit guest UID/GID/mode; native backing
  ownership does not supply guest ownership.
- Keep recovery messages and uploads bounded. Inspect the capability map and
  exact source before scheduling work; do not replay finished publication or
  reimplement a lower layer because its public adapter is still missing.
