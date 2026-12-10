# Latest sudo development checkpoint

9 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED:
9 passed / 10 failed / 5 not run.** Production switches remain OFF.

Active development is on **`work/sudo-managed-exec`** in the user's darling,
darlingserver and darling-xnu forks. Inspect the live branch head, working tree
and root submodule gitlinks before continuing. Do not restart from the older
protected-runtime branch. The [December 6 checkpoint](CHECKPOINT-HISTORY-THROUGH-2026-12-06.md)
is retained verbatim as historical evidence; its next-step and hosted-run
instructions are superseded by this checkpoint and the user's current direction.

## Current source and completed increments

The root commit containing this checkpoint pins the following component heads.
Its parent is the completed path-query cohort `e67b3f26`; use this root branch's
HEAD and gitlinks rather than resuming that predecessor.

| Component | Commit |
| --- | --- |
| Server | `2827b1bf80c89c11b888c33aaf0ee8101067d306` |
| XNU | `bd03fd035a1565f575de84662327411ee031917e` |

This increment prepares a selected immutable executable through the
existing authority and shared sealing machinery, connects a bounded preparation
RPC and XNU adapter, and separates native image identity from issued checkout
IDs. The loader already consumes an owned read-only regular image descriptor
and needs no duplicate handoff mechanism. Server commit `76f5b59d` contains the
image-identity change; `2827b1bf` contains preparation. These are completed
source prerequisites. The selected public exec refusal remains in place;
preparation grants no new identity, replacement completion or descriptor inheritance.

Preparation supports a direct thin x86_64 Mach-O executable up to 64 MiB.
It uses effective traversal and read/execute permissions and an admitted
payload digest. Execute-only, set-ID, script and other executable forms remain
outside this bounded preparation interface. The existing loader retains full
load-command and signing responsibility.

Focused local targets passed: 15 preparation/sealing controls, 10 generated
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
| Exec transition lifecycle | Process checkout, begin/complete/cancel, attempt identity, XNU owned-image handoff and mldr pre-entry completion already exist. | Reuse them. Selected immutable-source preparation is the current increment. |
| Native image identity | This increment adds a current-image sequence separate from issued checkout IDs. Replacement selection advances it; failure/cancellation before selection leaves it unchanged. | Admitted operations still check their issued-attempt epoch. This does not provide a replacement memory capture channel. |
| Selected exec replacement | Existing selected refusal prevents an incomplete transition. | Replacement memory-owner capture/publication and selected descriptor inheritance are incomplete; keep refusal. |
| Executable privilege transition and unchanged sudo | Existing credential storage and ordinary saved-ID effects are prerequisites. | Trusted executable identity changes and unchanged sudo still need their own complete runtime connection and evidence. |

The duplication audit inspected all 50 current Server and 47 current XNU branch
tips. It found the previous lower layers and native access behavior, but no
earlier completed selected public path-query connection. Small path-capture
helper overlap and repeated compatibility controls should not be described as
new filesystem capabilities or expanded into another milestone.

## Remaining ordinary exec work

1. Retain and rebind memory delivery to the exact replacement image. Current
   startup capture is one-shot and sequence zero. Reuse the current-image and
   issued-attempt sequence separation added in this increment; do not relabel
   a retained owner when a checkout merely returns failure.
2. Preserve the selected namespace and process cwd; clear obsolete thread cwd
   overrides. Native CLOEXEC is per descriptor alias. Preserve surviving shared
   leases and stdio rather than applying the current blanket transport retirement.
3. Connect the implemented preparation adapter to the existing public exec
   checkout and loader completion
   only after those contracts are present. Then proceed to the separate executable
   privilege contract and the unchanged sudo policy witness.

## Current working rules

- Use local checks limited to new code. Do not trigger CI/CD or move test
  branches. Earlier instructions requiring hosted runs do not override this.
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
