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
Its parent is the preparation/image-identity cohort `b251e5d5`; use this root branch's
HEAD and gitlinks rather than resuming that predecessor.

| Component | Commit |
| --- | --- |
| Server | `daf2f4f17b28a06ffa9cd175226022245b9ba8dd` |
| XNU | `bd03fd035a1565f575de84662327411ee031917e` |

The previous increment prepared a selected immutable executable through the
existing authority and shared sealing machinery, connected a bounded preparation
RPC and XNU adapter, and separated native image identity from issued checkout
IDs. The loader already consumes an owned read-only regular image descriptor
and needs no duplicate handoff mechanism. Server commit `76f5b59d` contains the
image-identity change; `2827b1bf` contains preparation. These are completed
source prerequisites. Preparation alone grants no replacement completion.

This increment implements replacement memory ownership and selected descriptor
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
without enabling selected public exec or claiming replacement execution.

**This increment has source review only. No builds, syntax execution, tests,
guest runs or CI/CD were performed.** Selected public exec refusal remains in
both checkout layers. No new runtime or sudo result is claimed.

Preparation supports a direct thin x86_64 Mach-O executable up to 64 MiB.
It uses effective traversal and read/execute permissions and an admitted
payload digest. Execute-only, set-ID, script and other executable forms remain
outside this bounded preparation interface. The existing loader retains full
load-command and signing responsibility.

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
| Replacement memory ownership | This increment adds an optional separately authenticated capture channel and connects exact-image capture/publication to replacement begin/complete. | Implemented and source-reviewed; no replacement capture or guest replacement has executed. |
| Selected descriptor inheritance | This increment preserves transport identities and shared descriptions, uses native per-alias CLOEXEC, retains process cwd/namespace, and clears thread overrides. | Implemented and source-reviewed; native pipe records keep the existing Process-lifetime capacity bound. |
| Selected public exec | Both existing selected checkout refusals remain active. | Connect preparation and validate the complete ordinary replacement route before changing these gates. |
| Executable privilege transition and unchanged sudo | Existing credential storage and ordinary saved-ID effects are prerequisites. | Trusted executable identity changes and unchanged sudo still need their own complete runtime connection and evidence. |

The duplication audit inspected all 50 current Server and 47 current XNU branch
tips. It found the previous lower layers and native access behavior, but no
earlier completed selected public path-query connection. Small path-capture
helper overlap and repeated compatibility controls should not be described as
new filesystem capabilities or expanded into another milestone.

## Remaining ordinary exec work

1. Connect the implemented preparation adapter to XNU's direct Mach-O exec path.
   It currently still uses pathname expansion/open/read. Reuse the existing
   owned-image carrier, checkout and mldr check-in/completion sequence.
2. Replace the two broad selected checkout refusals only with admission that
   requires the completed ordinary source, memory channel and inheritance
   contracts. Keep unsupported executable forms and selected fork refused.
   The optional source-only channel setup is not evidence of an executed handoff.
3. Implement the separate executable privilege contract. Actual guest exec,
   unchanged sudo/plugins and policy qualification remain outstanding; preserve
   the current no-execution instruction until the user changes it.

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
