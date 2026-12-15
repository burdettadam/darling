# Bounded checkpoint publication

Keep related implementation, focused tests and compact evidence in one coherent
Git commit. Prefer somewhat larger reviewed components to a chain of tiny source,
test and report commits; keep independent repositories separately reviewable.
Preserve source and evidence in files; print only progress counts and hashes during transfer. This helper
prepares and verifies payloads. It does not contact GitHub, create a remote
commit, or move a branch.

## Prepare a new plan

```sh
python3 tools/upstream-sudo/prepare-checkpoint-publication.py prepare \
  /path/to/repository CANDIDATE_COMMIT PARENT_COMMIT /path/to/new-plan
```

`PARENT_COMMIT` must be the candidate's **first parent**, which is also the
expected destination branch head. Merge candidates retain every additional
parent in the original order. Preparation uses a private Git index, records
every intermediate tree, and verifies the final candidate tree.
The completed plan directory appears only after all payloads and receipts have
been written. Existing directories are never replaced. The old positional
preparation command also works.

New version 3 plans bind an ordered `parents` array of `{sha, tree}` records
into the plan fingerprint. The existing `parent` and `base_tree` fields must
match its first record. Missing, duplicated or malformed parent bindings refuse;
the preparation argument cannot select a different merge parent as the lease.
Payload replay starts at that first parent's tree and preserves the candidate's
exact final tree. A merge with no tree changes has zero payload batches and
still requires a new commit with its complete parent list.

Preparation reuses blob IDs from **all** bound parent trees, regardless of the
blob's path, size or encoding. Upstream binary and large blobs therefore need
no body transfer. Only genuinely new blobs are decoded as UTF-8 and included as
content; a new binary blob still needs a different transport. The orchestrator
must verify those parent commits and trees in the destination before using the
prepared references. A local parent alone does not establish remote availability.

Partial checkouts do not need to fetch unchanged promised blobs just to prepare
a checkpoint. Tree enumeration reads modes, kinds and object IDs without asking
for every blob's size. Size and content reads are limited to changed entries;
private-index replay permits absent unchanged blobs already named by the parent.
New content still has its blob ID verified, and the final replayed tree must
equal the candidate tree exactly. Destination parent/tree verification remains
mandatory before transfer.

The default JSON batch target is 65,536 bytes. A Git blob stays whole and may
exceed this **soft** target. Use `--max-payload-bytes 65536` for a hard JSON
payload cap: an oversized entry refuses before a plan is written. GitHub's tree
and blob APIs cannot append fragments to a blob; a hard cap may therefore need
an authenticated native Git transfer. The limit covers the tree-entry JSON,
not the connector's surrounding request fields.

A larger component need not become one large transfer. For the current work,
use a 131,072-byte soft batch target and a 262,144-byte hard payload cap when
each indivisible blob fits. This accommodates the source-bound system-resource
inventory without printing it into conversation. Keep the same 8,192-byte local
reads and per-transfer resume journal. If preparation refuses an oversized blob,
inspect its size and choose a bounded transfer deliberately; do not truncate it.

## Transfer and resume

Use `status PLAN` to verify the fingerprint and journal and obtain the next
payload's byte count, digest, input tree and expected output tree. Then read
that payload through bounded slices:

```sh
python3 tools/upstream-sudo/prepare-checkpoint-publication.py read PLAN \
  --batch 0 --offset 0 --length 8192
```

Each response carries base64 bytes plus offset and plan/tree identities. Retain
these responses inside tool orchestration; do not print them into conversation.
Decode base64, concatenate bytes in offset order, and decode UTF-8/parse JSON
only after the entire payload is assembled. Verify the final byte count and
SHA-256 against the status receipt. Each read also checks the complete payload
against its prepared digest before returning any slice.

Raw reads are limited to 65,536 bytes; base64 adds about one third plus a small
JSON receipt. The recommended 8,192-byte reads remain well below the observed
command-output ceiling. These read limits do not split the remote API request.

Create the GitHub tree with the exact planned input tree and assembled entries.
Only after its returned tree matches the plan, acknowledge it:

```sh
python3 tools/upstream-sudo/prepare-checkpoint-publication.py advance PLAN \
  --batch 0 --plan-sha256 PLAN_FINGERPRINT --tree RETURNED_TREE
```

Advance verifies the current payload, plan, batch number and returned tree,
then replaces the journal atomically under an exclusive lock. Wrong or stale
acknowledgments leave the journal unchanged. If the remote response was lost,
repeat the same tree request against the same planned input tree; do not guess
that it completed. If local acknowledgment was uncertain, inspect `status`
before sending anything again.

After every batch, retain its small receipt. Before and after transfer, verify
the branch still has the planned first parent. At completion, require the
expected final tree, create the commit with its complete ordered parent list,
verify that commit, update the branch with the first-parent lease, and read the
branch back. None of these remote steps is performed by the Python helper.

## Reuse the committed orchestrator

`publish-checkpoint.js` contains the orchestration factory used for these fork
checkpoints. Load its source into a code-mode variable without printing it,
then instantiate it with `new Function("tools", "store", "notify", source)`.
The returned async function accepts `repository`, `branch`, `directory` and
`helper`; the last two are absolute paths to a prepared v2/v3 plan and this Python
helper. Supply the exact authorized fork and branch.

The function uses the connected GitHub tools, retains verified payloads outside
conversation output, saves each completed tree position, and records the remote
commit SHA before attempting its ref update. A subsequent invocation verifies
that receipt and can finish an interrupted publication. It does not reupload
completed journal batches. Treat an error as a request to inspect the preserved
state; do not force a branch past a changed expected parent.

Before any tree transfer, commit creation or ref update, the factory reads
every bound parent commit at the destination and verifies its SHA and tree.
It also verifies that each bound tree exists there. This preflight repeats on
resume, including a zero-batch merge. An unavailable or mismatched parent/tree
stops publication before mutation. It does not fetch upstream contents into the
destination or silently drop a missing parent.

Commit creation supplies `parent_sha` for the first parent and the ordered
`additional_parent_shas` for a merge. The saved receipt records the complete
ordered commit/tree bindings. Both receipt validation and remote commit readback
must match the plan exactly; a missing, reordered or different parent prevents
the ref update. The branch lease remains the first parent, regardless of how
many additional parents the merge contains.

The saved commit receipt must name the same repository and branch. Older manual
receipts without a repository field are not silently adopted by this factory;
inspect their recorded commit and branch readback through the original workflow.

The factory is intended for bounded component plans. Each Git tree/blob remains
whole; the Python helper's explicit hard-cap option still applies. Tool names
must be available in the current session. Direct authenticated Git remains an
alternative when the API transfer is unsuitable.

## Existing plans

Existing version 2 plans and their single-parent receipts remain readable and
resumable without rewriting the prepared plan. Their `parent` and `base_tree`
are interpreted as one binding. A version 2 plan cannot declare merge-parent
fields, and its legacy receipt may omit `parents` only for that single-parent
case. New version 3 receipts require the complete binding array.

Do not rewrite a partially uploaded v1 plan. Its original manual workflow still
applies: read existing immutable payloads in bounded segments, preserve the
returned tree and next batch after each successful call, and verify the final
tree before the leased ref update. The new read/status/advance commands refuse
v1 plans without changing them. New preparations use version 3.

## Focused verification

```sh
python3 tools/upstream-sudo/tests/test_checkpoint_publication.py
```

The tests reconstruct actual Git trees in a second repository, exercise bounded
UTF-8 transport and resume, preserve failed acknowledgments, reject altered
plans/payloads/journals, and distinguish oversized single blobs from hard caps.
They also create real merge graphs, reuse binary and large upstream blobs from
all parents, preserve ordered parents in actual local commits, and cover
zero-tree-change merges and legacy v2 receipt resume. The Node.js driver invokes
the actual factory with fake GitHub tools backed by a local bare Git repository.
Injected missing parents/trees, changed leases and reordered commit readback
must stop before the relevant transfer or ref update. Python, Git and Node.js
are required; no remote service or guest runtime is exercised by these tests.

A real partial-clone control makes the promisor remote unavailable and verifies
that a bounded new-text change produces the same plan, payloads and initial
journal as a full checkout. The missing parent blobs must remain missing, with
no fetch trace or diagnostic output. This covers the restored-checkout case
without weakening the destination checks or materializing unrelated contents.

During implementation, run focused local behavioral tests for the changed code.
Do not replay historical logs or the broad acceptance ledger as a routine gate.
A changed native server component should also compile through its actual local
build target. Record the command, source scope and outcome compactly, and keep
any failure relevant to the correction. A local test result does not replace
the eventual same-candidate guest qualification.
