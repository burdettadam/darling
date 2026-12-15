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
| Server | `24a347f9f87de5b502e6ca65b24349b227de03f1` |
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
execution environment denies positive self process-memory transfers. The first six hosted
attempts passed all 12 original focused commands, including all 39 native counted-memory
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
independent source review. No group-transport or retained-memory authority change
was made.

The [fifth hosted run](https://github.com/burdettadam/darling/actions/runs/48658158027)
on root `4acd88bb83f3208e1c591d8e2e564424673a1b94`, with Server
`814755e7323361f9f98480845603ddc1d7dd56fa` and the XNU, dyld and Libc heads
listed above, **passed all stages**. The full production core completed in
474.864 seconds, including the matching Libc wrappers, mldr and dyld. The fixed
Linux `7.3.7-070307-generic` VM then completed the composed initial stat, stream,
regular-file, directory, enumeration and path-query baseline. Complete host and
guest reports agree on the exact root source, all five profile flags and the
core receipt reference, and report `macho_initial_execution_qualified=true`.

The complete signed-case receipt contains the full `MACH_PATH_QUERIES` success
marker, including `credentials=1` and `groups=1`. Its memory owner retired,
stdout/stderr reached EOF, children were reaped, and its namespace and fixtures
were retired. The complete unsigned-case receipt passed its refusal control
with zero guest stdout and the same cleanup observations. Aggregate validation
also includes the tampered case, but that individual case crosses the provider's
bounded native-report excerpt and was not independently reconstructed. Do not
infer its missing per-case details from the truncated tail. QEMU exited 0 and
was reaped; host mounts were unchanged.

This fifth run completes hosted linkage and the **initial** path-query baseline
for that exact cohort. It did not execute selected preparation, replacement
capture, guest exec or selected fork. Selected replacement and unchanged sudo
qualification remain unchanged, and production defaults remain OFF. Preserve
the four failed runs and the fifth run's complete aggregate reports, intact
signed/unsigned receipts and explicit truncation limits.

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
authorized host and initial-guest validation are recorded above. The selected
preparation RPC, replacement capture and guest replacement have not run. The
successful initial baseline does not advance selected replacement or the sudo
ledger.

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
not run. That earlier preparation increment had no CI/CD or unchanged sudo
rerun; the later hosted initial-baseline result is recorded above. Local
component checks do not promote the runtime ledger.

## Opt-in ordinary replacement fixture

The next source cohort adds `--ordinary-replacement` to the composed build
profile. Its bound payload keeps the three initial-image cases and adds one
separately built and signed target at `/bin/replacement`, with explicit guest
ownership `501:502` and mode `0755`. The ordinary caller starts before any
path-query credential mutation. The target checks its PID, arguments, captured
environment and inherited standard streams.

The existing streams provide before/after barriers. A read-only test-friend
snapshot observes the same registered Process and main Thread, six IDs,
supplementary groups, taint, signing and memory owner without changing them.
The receipt joins exactly one independently captured format-2 memory owner to
attempt/image sequence one, completed idle state and accepted signing; both
owners, streams and fixture lifetimes must retire. Existing initial-only checks
remain intact. No production API, RPC or replacement capture mechanism is added.

Only this explicit four-case profile uses a 32 KiB result cap and one additional
240-second case budget. The default three-case formats, 24 KiB cap and timeout
ceilings remain, as does the global 250 KiB namespace cap. Shared namespace
isolation accepts an explicit bounded observation limit without knowing the
Mach-O profile. CI projects bounded individual case receipts before its raw
report excerpt, preserving owner/stream cleanup and failed-case diagnostics.

Independent source review, 46 focused Python controls, two host C syntax checks
and the existing 567 Process filesystem controls passed. Actual hosted
replacement has not yet run for this cohort. A successful future receipt can
establish only `ordinary_replacement_qualified`; broad managed exec, restricted
startup, native fork and sudo remain separate gates. The exact fifth source
above remains the last verified initial baseline; the sixth result is recorded below.

## Sixth validation result and next repair

The [sixth run](https://github.com/burdettadam/darling/actions/runs/48664076234)
validated source `2614c669222fe7d30232a792c6c57a6c1654e356`. All 12 focused
commands passed, and the full core plus replacement target built in 485.258
seconds. The VM stage then stopped at the existing startup lifecycle receipt
limit: **168,621 bytes > 163,840 bytes**, an excess of 4,781 bytes.

This gate is in `composefs-backing/startup.py::run_cases`, after
`compact_details`. It raised before `authority.py` could retain the startup
aggregate. Actual Server, initial-image and ordinary replacement cases were
not reached. Individual startup-case results and exact per-field overflow
attribution are unavailable. Native namespace, mounts, children, private proc
and root-fixture cleanup completed; QEMU exited zero and was reaped, and host
mounts stayed unchanged. The failed run is retained rather than promoted.

The optional target is included in the shared authored generation used by all
16 startup lifecycle cases. The retained build has five external objects per
generation and 119 declared entries. Its additional provenance must fit the
existing lossless report representation; this does not establish which fields
caused the exact observed excess.

The source correction preserves the complete existing greedy packing pass,
then considers newly exposed reference choices with a bounded worklist. Each
choice is evaluated at most once; a removal is accepted only when the complete
encoded result becomes strictly smaller. Starting from the old pass's final
result prevents an increase relative to its output. The flat table, exact
restored observations, digests and decoder remain unchanged, together with the
160 KiB wire, 1 MiB expansion, depth-64 and 4,096-entry limits.

Independent immutable-source review found no remaining blocker. A missing
import in the first review's regression was corrected before publication.
The existing `ExactDetailCompaction` controls now cover newly exposed child
choices, exact restoration, deterministic packing and bounded overflow context.
They are added to the focused hosted stage. No local test or numerical saving
is claimed while the execution workspace is unavailable; the actual aggregate
must still fit its unchanged limit in the authorized rerun.

The correction retains bounded overflow diagnostics for the original status/
error prefix and fixed case/detail-table byte counts before the same refusal,
so a size error cannot hide an earlier case error. Rerun the authorized validation and require
actual replacement/capture/cleanup evidence. The fifth run remains the last
verified initial baseline; selected replacement and sudo remain unqualified.

## Seventh validation result and table transport repair

The [seventh run](https://github.com/burdettadam/darling/actions/runs/48671890008)
validated root `5c518d536c0c9370019dcc5208933b1a93f77ae7`. All **13 focused
commands passed**, including the added `ExactDetailCompaction` controls. The
full production core and ordinary replacement target built in **600.996 seconds**.
The VM again stopped before actual Server, initial-image or replacement cases:
the startup lifecycle receipt was **168,606 bytes against 163,840 allowed**,
an excess of **4,766 bytes**.

The new bounded diagnostic reports `cases_bytes=124655` and
`detail_table_bytes=43210`, with prior status `completed` and no prior error.
That status is assigned after the lifecycle case checks and validation in
`run_cases`; the aggregate itself was still refused and not returned. Individual
startup observations cannot be reconstructed from the byte counts. No selected
preparation, replacement capture or guest replacement evidence is established.
The complete 64,783-byte native report has no initial-image aggregate; its
absence is not an excerpt truncation.

Native children, namespaces, mounts, private proc and the root fixture retired.
QEMU exited zero and was reaped, and host mounts were unchanged. Core, host and
guest receipts agree on the exact root, format-7 binding and opted-in ordinary
replacement profile. The provider retains the complete 1,231,427-byte job log;
no new local log digest was computed while workspace execution was unavailable.

The additional compaction pass passed its regression but did not resolve this
real report's size. This correction adds a bounded, versioned lossless transport
for the existing flat provenance table after the established compaction still
leaves an oversized receipt. Reports already within the wire limit keep their
existing flat representation; a compressed candidate is selected only when
the complete encoded receipt becomes smaller. Lifecycle and qualification
fields remain inline.

The table decoder bounds the outer wire representation and decompressed table
before parsing, then restores the existing flat table for its original digest,
reference-location, 4,096-entry, depth-64 and 1 MiB restored-result checks. The
160 KiB wire limit is unchanged. Focused controls cover exact restoration,
legacy fitting receipts, canonical representation, malformed streams and the
allocation boundaries. A synthetic 16-case/five-object provenance shape models
the observed case/table budget; it is not a replay of the unavailable seventh
aggregate. Independent immutable-source review found no remaining blocker.
All 17 `ExactDetailCompaction` methods, including eight new table-transport
controls, remain selected by the existing focused hosted command before the
full build. No local test or actual runtime saving is claimed while workspace
execution remains unavailable.

### Recovery continuity while workspace execution is unavailable

Source publication and hosted validation continue through GitHub. Physical
working trees last aligned to root `2614c669222fe7d30232a792c6c57a6c1654e356`
before the outage; inspect them before any later fast-forward and preserve
unrelated work. The durable recovery ZIP is version 27 and includes the fifth
success, sixth source and initial sixth run metadata. Its update after the
sixth/seventh terminal results could not be completed. The hosted run links and
this exact-source checkpoint retain the current conclusions; do not describe
the older ZIP as containing the later full logs or source repairs.

## Capability map: reuse the implementation already present

| Area | Existing implementation and evidence | Remaining connection or limit |
| --- | --- | --- |
| Filesystem authority, resolver and development Process operations | Retained readlink/access arrived in Server `46ca29cc` and `c5f028e7`; Process pathname operations and tests in `b29c2f45`, all December 3. | These are shared foundations. Do not implement another pathname or permission engine. |
| Public native access flags | XNU `e39b5e10`, December 2, already handles native effective-ID/no-follow access. | The native path remains distinct from selected retained-authority routing. |
| Initial selected guest stat, streams, regular reads and directory descriptions | Earlier bounded milestones exercised these public routes. Fifth run `48658158027`, root `4acd88bb83f3208e1c591d8e2e564424673a1b94` with the component table above, passed the complete composed initial baseline. | Preserve exact-source receipts. These results do not establish later exec, fork or the full sudo gate. |
| Directory enumeration/statfs | Earlier run `48456795760` failed outer cleanup after its guest cases; root `03ce02c0` corrected that bound. The fifth exact cohort passed the composed initial baseline, with a complete signed enumeration/cleanup receipt and successful aggregate validation. | Retain the historical failed run. Fifth-run tampered per-case details remain subject to the explicit excerpt limit; later process transitions remain separate. |
| Public readlink/readlinkat/access/faccessat | Root `e67b3f26`, Server `4688962b`, XNU `8136bf29` added the selected connection using existing lower layers. Fifth run `48658158027` executed the signed guest's full path-query marker, including credential/group, traversal, no-follow and cleanup checks. | Qualified for the exact fifth initial profile. General public file-I/O, later exec/fork and unchanged sudo remain separate gates. |
| Exec transition lifecycle | Process checkout, begin/complete/cancel, attempt identity, XNU owned-image handoff and mldr pre-entry completion already exist. | Reuse them and the completed immutable-source preparation adapter. |
| Native image identity | Server `76f5b59d` separates current-image identity from issued checkout IDs. Replacement selection advances image identity; pre-selection cancellation preserves it. | Admitted operations still check both their issued-attempt epoch and image sequence. |
| Replacement memory ownership | Ownership cohort `e33129b3` adds an optional separately authenticated capture channel and connects exact-image capture/publication to replacement begin/complete. | Implemented and source-reviewed; no replacement capture or guest replacement has executed. |
| Selected descriptor inheritance | Ownership cohort `e33129b3` preserves transport identities and shared descriptions, uses native per-alias CLOEXEC, retains process cwd/namespace, and clears thread overrides. | Implemented and source-reviewed; native pipe records keep the existing Process-lifetime capacity bound. |
| Selected public exec | Public-exec cohort `ab72d0b0` connects the existing preparation adapter, bounded source admission, ordinary checkout and owned-image loader handoff; the fifth full candidate build compiled this route. | Guest replacement remains unexecuted. Requires selected attachment, retained current memory, replacement channel and configured native loader; production defaults and unsupported forms remain gated. |
| Executable authority and credential completion | This increment carries trusted guest executable metadata with the exact sealed source, plans the current credential transition and requires source-bound enforced signing at selected completion. | The selected public route remains ordinary-only. Trusted set-ID policy has no activated guest route; unchanged sudo remains unqualified. |
| Selected loader startup | Protocol 4 binds and admits the same sealed guest environment and internal runtime root, using the existing exec lifecycle and an appended loader callback. The fifth matching root/dyld cohort passed full linkage and the initial baseline. | Only ordinary restoration is issued. Replacement Bind/Admit and guest replacement still need the explicitly opted-in fixture; initial execution does not exercise that handoff. |
| Dormant fork installation | Existing reservation completion installs captured credentials/groups/filesystem and child-owned lease monitors before child publication. | Selected public fork remains closed pending native-birth and child-memory ownership; no child execution evidence is claimed. |

The duplication audit inspected all 50 current Server and 47 current XNU branch
tips. It found the previous lower layers and native access behavior, but no
earlier completed selected public path-query connection. Small path-capture
helper overlap and repeated compatibility controls should not be described as
new filesystem capabilities or expanded into another milestone.

## Remaining work

1. Validate the bounded table-transport correction, then complete the already
   implemented ordinary replacement fixture. Its source is published at
   `2614c669222fe7d30232a792c6c57a6c1654e356`; do not recreate its build, binding,
   observer or memory channel. Preserve the fifth successful initial baseline
   and require executed-handoff and cleanup receipts before qualification.
2. Continue the standard-descriptor disposition and existing tracing/task-observer
   policy before activating restricted startup and the executable privilege policy.
   Reuse the typed source, atomic credential plan and ordinary startup contract.
3. Connect selected fork only after its exact native-birth, authenticated
   forking-Thread and separate child-memory/replacement-channel contracts exist.
   Keep non-main-thread exec and unsupported executable forms outside this route.
4. Actual selected preparation, replacement memory capture, guest exec,
   descriptor inheritance and unchanged sudo/plugins still need runtime
   qualification. The source connection and optional transport setup are not
   executed-handoff evidence. The fifth hosted success qualifies its initial
   baseline only and cannot promote unexecuted selected replacement paths.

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
