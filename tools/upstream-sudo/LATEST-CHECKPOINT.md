# Latest sudo development checkpoint

10 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED:
9 passed / 10 failed / 5 not run.** Production switches remain OFF.

Active development is on **`work/sudo-managed-exec`** in the user's darling,
darlingserver and darling-xnu forks. Inspect the live branch head, working tree
and root submodule gitlinks before continuing. Do not restart from the older
protected-runtime branch. The [December 6 checkpoint](CHECKPOINT-HISTORY-THROUGH-2026-12-06.md)
is retained verbatim as historical evidence; its next-step and hosted-run
instructions are superseded by this checkpoint and the user's current direction.

## Current source and completed increments

The root commit containing this checkpoint pins the following component heads.
Its parent is the selected-public-exec cohort `ab72d0b0`; use this root branch's
HEAD and gitlinks rather than resuming that predecessor.

| Component | Commit |
| --- | --- |
| Server | `9f7b766c1dc97bda3a095b2f9c7f04c8f8ee964e` |
| XNU | `3478ac1085bdd53578376708c8f58a9770e77baf` |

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
the packaged native loader independently of other installation resources, and
the replacement carries its corresponding runtime root through the existing
private loader environment. This public connection uses the existing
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

**This increment has source review only. No builds, syntax execution, tests,
guest runs or CI/CD were performed.** The selected preparation RPC, replacement
capture and guest replacement have not run. No new runtime or sudo result is
claimed.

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

The duplication audit inspected all 50 current Server and 47 current XNU branch
tips. It found the previous lower layers and native access behavior, but no
earlier completed selected public path-query connection. Small path-capture
helper overlap and repeated compatibility controls should not be described as
new filesystem capabilities or expanded into another milestone.

## Remaining work

1. Connect the separate trusted loader startup contract before activating the
   executable privilege policy. Reuse the typed source and atomic credential
   plan completed here. The ordinary-only connection does not admit set-ID
   execution. Keep selected fork, non-main-thread exec and unsupported forms
   outside this route until their separate lifecycle contracts are implemented.
2. Actual selected preparation, replacement memory capture, guest exec,
   descriptor inheritance and unchanged sudo/plugins still need runtime
   qualification. The source connection and optional transport setup are not
   executed-handoff evidence. Preserve the current no-execution instruction
   until the user changes it.

## Current working rules

- Implement and review source without running builds, tests or CI/CD. Do not
  move test branches. Earlier focused-check or hosted-run instructions do not
  override the user's implementation-only direction.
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
