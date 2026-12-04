# Latest sudo development checkpoint

Updated 3 December 2026. Read this first, then verify the live fork heads.
**Unchanged upstream sudo remains NOT_QUALIFIED.**

Current work preference: group related implementation, focused local tests and
compact evidence into coherent, somewhat larger commits. Use bounded resumable
transfers, keep payloads outside conversation, and avoid broad historical log or
acceptance-ledger validation as a routine gate.

The latest root batch adds **456 explicit installation declarations** for
certificate resources, command manuals, the shared section-6 manual directory,
and the host-certificate importer/backup resources. Component pins below remain
unchanged. See [installation resource results](INSTALLATION-RESOURCE-RESULTS-2026-12-03.md)
for source scope, focused tests, preserved failures and remaining gates. The
main-merge build scope below remains historical to that preceding checkpoint.

## Current source

| Repository | Branch | Current source |
| --- | --- | --- |
| `burdettadam/darling` | `work/sudo-metadata-exec-batch` | This checkpoint's published root tree; verify the live branch head. |
| `burdettadam/darlingserver` | `work/sudo-runtime-foundations` | `04fca0b245fa390097d953e4212bb5284856433d` |
| `burdettadam/darling-xnu` | `work/sudo-owner-denial` | `70339e50e7926448f75f7591e5b5723b8c06b8e5` |
| `burdettadam/darling-Libinfo` | `fix/cold-account-initialization` | `0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8` |

The preceding root merge `d2bcdc2952c672c79e80bd7aca70e7c6eb4ce120` combined
upstream `master` at `1afb443bc60b6fdcc67ec8afbbdad891d7226462`
with first parent `db8e943651d6d0407481b6401b5c73d8870c0de5`. Server, XNU and
Libinfo each preserve both ordered parents from their respective upstream
`main` merges. Libutil now selects `423b1cc3da30228714511ba1deca8d228401a697`,
whose tree equals the prior PTY fix. PCRE remains
`6f67e33869a2b08da9465034c41e64e16fc7faf9`.

That preceding merge's final local implementation/build scope is
`784cccc30a49f49cb583a809a46abecd651bcb96`, tree
`14869ff9e975da5e83e3d042e5a1f98908b73c2a`. This is a local test scope,
not a separately published branch head. The final root publication differs
only in reports and compact evidence. See the
[main merge and roadmap report](MAIN-MERGE-RESULTS-2026-12-03.md) for exact
source scopes, failures, repairs, qualifications and normal-build receipts.

The new resource implementation was configured normally at local commit
`097779f2d829c3bd7de91643e0bcae2d5c9ef3e4`, tree
`a3543420332c50862fd1d10d89242c25985636f0`. Its 456 declarations have focused
actual-producer evidence. Publication adds configuration receipts and report
updates; it does not assert a new whole-image census or guest qualification.

## What the preceding merge completes

The merge retains authored resource policy and the loader's managed exec gate,
adopts upstream core build units and the real DNS-SD producer, and joins both
sides of the updated XNU/server interface. Blocking-work ownership now survives
cancellation and discarded microthread stacks without allowing stale completion
to detach a replacement wait. Prepared admission and wake controls, stack reuse,
and the final migration/lock handoff received focused tests and independent review.

The normal configuration and selected production targets were built locally.
All 11 selected CTests have passing results across their recorded scopes; one
fixture needed the new restartable signal constant and an exact mask-restoration
control. Only the failed and previously unstarted tests were rerun. The final
composition uses the published Libinfo merge and removes the temporary root
link bridge. Full CLI installation and guest qualification were not rerun.

Libinfo's API write was refused with HTTP 403. The user-requested browser
Sync fork action completed the exact reviewed two-parent merge; readback verified
its tree and ancestry. Its old API plan is **superseded: do not replay it**.
The unchanged journal at batch zero is historical, not a completed API receipt.

## Resume publication without conversation payloads

Use [CHECKPOINT-PUBLICATION.md](CHECKPOINT-PUBLICATION.md),
`prepare-checkpoint-publication.py`, and `publish-checkpoint.js`.
New version 3 plans bind all ordered parent commit/tree pairs, reuse blobs from
all verified parent trees, and retain the first-parent branch lease. Version 2
single-parent plans remain readable without rewriting. Parent/tree and commit
readbacks must match before the non-forced ref update.

Use the current 128 KiB soft transfer target and 256 KiB hard cap where whole
blobs fit; local reads stay at 8 KiB. Keep payloads in files and orchestration
memory, and save each acknowledged tree in the atomic journal. Commit size and
transfer batch size are independent. Do not replay completed old uploads, the
72 MB interrupted plan, or the separate 61 MB preparation proof.

Working root is `/workspace/scratch/8c7f57c41726/darling`. Normal source/build are
`/workspace/scratch/77906fa79d60/normal-cli-source` and its `normal-cli-build`
sibling. Current merge plans and complete native command output are under
`/workspace/scratch/79e0bb195ad2`; compact recoverable receipts are in
[main merge evidence](local-evidence/main-merge-2026-12-03/README.md).
Recover code from the published Git trees and source hashes, not chat payloads.

## Remaining roadmap and boundaries

The protected reader and validation-only startup handoff remain implemented.
Production selection is still empty and activation remains `EOPNOTSUPP`.
Complete installation authoring, trusted boot selection and uninterrupted native
capture-to-drop protection must precede authenticated filesystem/descriptor
routing, native fork/exec delivery and independent saved-ID guest controls.
Unchanged sudo/PAM/policy/PTY behavior and actual delivery/package lifecycle
remain subsequent acceptance gates.

The last full installation census is still the earlier measured **9,691 authored
of 11,847 paths, with 2,156 undeclared**. The later 305-path resource addition has
separate focused evidence. This upstream merge changes additional producers;
no new global total or completion percentage is inferred without an installation.
The last real guest ledger remains candidate18: **9 passed / 10 failed / 5 not
run**. See the [protected reader/resource checkpoint](PROTECTED-GENERATION-RESOURCES-2026-12-03.md)
for that component's original scope.

Keep all development on the user's forks. Preserve `integration/sudo-replacement`
at `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
`e90c7efd507719a14f83a31f6870991bb04a01ad`. The separately held libkqueue receipt
and native StackPool failure-handling drafts remain excluded. Existing explicit
installation policy and privilege boundaries still apply. No AWS instance or
hosted test job was needed; keep any later justified hosted execution within
the approved runner/environment and cost constraints.
