# Latest sudo development checkpoint

Updated 4 December 2026. Read this first, then verify the live fork heads.
**Unchanged upstream sudo remains NOT_QUALIFIED.**

Current work preference: group related implementation, focused local tests and
compact evidence into coherent, somewhat larger commits. Use bounded resumable
transfers, keep payloads outside conversation, and avoid broad historical log or
acceptance-ledger validation as a routine gate.

## Current continuation

The protected startup coordinator and dedicated static helper continuation is
implemented and locally verified. The server source is published at
`6d1fc484d19184afdd87e8ececa3ca3bdf460002`. Read the
[coordinator checkpoint](COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md) for the exact
scope and current status. The native fixture now targets the same production
coordinator, with the actual startup directory pair and fixed helper ABI. The
first source is root `94c4cb1aa6da03b068c53ffaf4d32dcb3bb45c1c`. Its
[run 47443062762](https://github.com/burdettadam/darling/actions/runs/47443062762)
passed contract checks and the C++ fixture build, then stopped while linking the
dedicated helper against the runner's static OpenSSL archive (`jent_*` symbols).
No VM or native component cases ran. The failed attempt is preserved and the
combined native result remains pending. Production selection remains empty;
all wider qualifications remain disabled.

The corrected builder now installs the declared archive prerequisite and passes
the static OpenSSL closure to the final `cargo rustc` helper target. A real
Ubuntu-archive Cargo regression reproduces the original unresolved symbol and
passes with the corrected final-target argument. The revised VM suite has 23
tests (22 local passes, one existing loader-ownership prerequisite skip). The
failed CI attempt, focused correction receipts and offline recovery tools are
preserved in the coordinator evidence directory. The next native run must use
the corrected committed source and retain the same 33/11/19 other suite counts
and 71 coordinator checks.

The corrected root `53c5450c31052f3cb77cd412feef9d71ead1f046` then ran in
[run 47446513232](https://github.com/burdettadam/darling/actions/runs/47446513232),
job `145437237973`. All prerequisite suites passed with no skips; the complete
helper build and three native source-FD refusals passed. The first startup case
stopped before coordinator preparation because its minimal legacy overlay mount
returned `EINVAL`. Attempt 2 is recovered with all 135 source inputs, seven guest
outputs, final inventories and outer cleanup verified. Its runtime failure and
all false top-level joins are retained. The readonly legacy fixture correction is
published at server `5e95d19dac4b1ca26f1ad5a79169e048d6d853ef`: authored lower
above a fresh empty lower, with no upper/work directory. The real consumer build
and ordinary refusal pass; repeat the same native gate on this corrected gitlink.
No production selector is enabled.

### Prior verified source-FD checkpoint

The strict helper component is implemented and passes its native profile: a small attributed patch against
Composefs `9e20e108876790b34500e24607a76ff2e5377fc5` adds an opt-in requirement
for the original EROFS source descriptor. The fixed helper always selects it;
`EINVAL` and `EOPNOTSUPP` preserve their original errno before a proc-path retry
or mount creation. The default upstream API remains compatible. The exact
upstream tree, patch, resulting tree, all 295 tracked inputs and both Cargo path
packages are checked before compilation. Features remain empty. See the
[source-FD evidence index](local-evidence/composefs-source-fd-2026-12-04/README.md).

Local locked release builds, eight upstream mount unit tests, the pristine
dependency compile refusal, eleven actual Git/dependency controls, seventeen
VM contract checks (one further existing runtime-loader prerequisite skip),
twenty-eight startup controls and fifteen source-FD controls (one further local
ptrace prerequisite skip) pass. The staged local build reaches the unchanged
host-runtime ownership refusal; native runtime packaging remains a CI gate.
The exact published source `5b3aa9f98295c49d72217915aa030b249ac6a569`, tree
`a36b7e9d3151984a06c9d6b0a064957034a485d5`, passes
[run 47433821856](https://github.com/burdettadam/darling/actions/runs/47433821856),
attempt 1, job `145393762332`, on observed Linux `7.3.7-070307-generic`.
The three actual injected source-FD errors preserve `EINVAL` (22),
`EOPNOTSUPP` (95) and `EIO` (5), each returning helper exit 2 before fallback,
mount creation or attachment. Both descriptors close, the image lock releases,
and the exact target/mount table remains unchanged. All five existing lifetime
cases and required per-case/shared cleanup pass with the strict helper. The
original actors pass 466/205/273 assertions, normal/namespace-pin actors each
pass 263, and all 32 same-UID sibling attempts receive `EACCES`.

All four component outcomes, including `source_fd_contract_joined`, are true
through all four receipt layers; all ten broader flags stay false. Recovery
verified all 124 executed source inputs, the exact dependency patch/tree and
seven guest transport outputs, with complete final inventories and stability.
All four CI suites pass with zero skips: 18 VM, 28 startup, 11 dependency,
16 source-FD controls. The [verification receipt](local-evidence/composefs-source-fd-2026-12-04/attempt-1/verification.json)
has SHA-256 `49952d40436ef542ac53eebafaf92e1d729443bb74967a346db1b79fd2fa190e`.
See the [complete source-FD report](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md).
No installed production helper, trusted selector or real guest startup is enabled.
The server gitlink remains `dba11441cdbdeced260b75237bc22e10b6c6ecbc`.
That checkpoint's next implementation was the protected installed helper
coordinator at the real parent-only startup point; the continuation above
retains its tested typed capture/drop owner.

The source publication journal is complete at
`/workspace/scratch/4008a53b65c5/publish-composefs-source-fd-complete`; do not
replay it. The results publication journal is
`/workspace/scratch/4008a53b65c5/publish-composefs-source-fd-results`. The older
unpublished `publish-composefs-source-fd` plan predates adding the preserved logs;
do not publish it. The native test branch remains on exact executed source
`5b3aa9f98295c49d72217915aa030b249ac6a569`; the work branch additionally holds
these results-only documentation/evidence updates.

### Prior native startup checkpoint

The dormant fixed-instance Composefs startup owner is implemented at server
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`. It retains the independently selected
generation through the complete capture/drop transaction and validates the
handoff before Server workers or sockets. The live selection remains empty.
The same native executable now reproduces the parent/launchd-like handshake,
fixed helper retirement, source-FD observation gate and typed handoff in one
existing instance mount namespace. Five fresh-repository cases cover normal,
helper-failure, capture-failure, parent-kill and retained-namespace-FD lifetimes
against upstream GC. See the [startup evidence index](local-evidence/composefs-startup-2026-12-04/README.md).

Local strict consumer compilation, ordinary refusals, 25 explicit-model startup
ownership checks and direct syntax checks of all three affected production
translation units pass. The VM/receipt contracts pass 15 tests with one existing
local loader-precondition skip. The staged protocol/lifecycle suite now passes
27 tests, including six exact authored-size partition controls and eight
cleanup ownership, refusal and descriptor-inheritance controls.

The first native attempt at root `e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`,
[run 47423135236](https://github.com/burdettadam/darling/actions/runs/47423135236),
failed before starting the first lifecycle actor: the reused comparison helper
required a 4 MiB shared object, while the authority fixture authors 64 KiB.
This checkpoint binds that check to the equal, positive, explicitly authored
sizes for both generations. The new regression reproduces the failure against
the frozen original source and passes after correction. The server source is
unchanged. The corrected root `342b978449a3ccea4266199e63c9d934fd4f0274`
reached all five lifecycle cases in
[run 47424502956](https://github.com/burdettadam/darling/actions/runs/47424502956).
Normal and namespace-pin cases each passed 263 assertions, and every case
demonstrated the required GC lifetime. Final outer fixture cleanup then exceeded
the existing 256-object inventory bound, so the combined run correctly failed.
This correction gives each case its own identity-pinned fixture and retires
it through the same bounded cleanup, retaining all original limits. The corrected
root `c24abe5546157d51e299fd9c3477e0ad0435f026` now passes
[run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590),
including all five individually pinned case roots, the shared outer fixture,
process/mount/VM retirement and final host/guest stability. All three component
joins are true through the receipt layers; all ten wider fields remain false.
Normal and namespace-pin actors each pass 263 assertions; the original
466/205/273 controls pass again and all 32 same-UID sibling attempts are denied.
All 116 source inputs and seven guest transport outputs match their exact
bindings. See the [complete startup results](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md).
The original authority/capture controls remain in the same workflow, and a
completed run now additionally requires `startup_owner_joined` at every receipt
layer. The installed-helper/source-FD-only production contract, trusted selector,
real guest startup and unchanged sudo remain unqualified.

## Earlier component evidence

The interrupted Composefs authority increment has been recovered and qualified
at root `0dc0008b74d218d5476725d2720e41408b5b8252`, server
`d74277ce65b9cc3c8006c635261476c00e4127e3`, in
[run 47415431728](https://github.com/burdettadam/darling/actions/runs/47415431728).
It passed 466 normal authority assertions and 205 confinement-loss assertions
on actual Linux `7.3.7-070307-generic`. Explicit guest policy, actual repeated
native-FID isolation, alternate policy on the same image, retained-description
lifetime and complete cleanup passed. The original failed run is preserved;
its flat/nested helper-response mismatch was corrected with a focused regression.
See [authority results](COMPOSEFS-AUTHORITY-RESULTS-2026-12-04.md) and
[both native receipts](local-evidence/composefs-authority-native-2026-12-04/README.md).

The subsequent dormant path-based Composefs capture/drop factory is now
qualified in its fixed native component profile at root
`3530242a743154ca6315daa1212c19a1a55581bb`, server
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`, in
[run 47417239407](https://github.com/burdettadam/darling/actions/runs/47417239407).
It shares the fixed native preparation with the directory-backed transaction,
opens protected inputs after effective-ID changes and confinement, and preserves
terminal failure after mutation. The new single-generation actor passed 273
assertions, retained one root descriptor and restored its signal mask. Its
independent observer saw ordinary native IDs 1001, zero capabilities,
no-new-privileges one and dumpability zero. The wrong-image actor terminated 71
before readiness with empty stdout. The original 466/205 controls passed again;
all 20 same-UID sibling attempts were denied and cleanup/stability passed.
Both join fields are true through all receipt layers; all ten wider fields
remain false. Focused local builds, ordinary refusals and the 45/17
transition/owner controls pass. The recorded baseline GCC direct-inclusion
warning and local loader-precondition skip remain explicit. See the
[capture/drop receipts](local-evidence/composefs-capture-2026-12-04/README.md).

That capture/drop checkpoint established the next target: instance
mount/namespace/ref/GC ownership around the tested transaction. The current
continuation implements its dormant owner and adds the five native lifecycle
controls described above; their exact execution and cleanup status is recorded
in the current continuation. Production selection,
authenticated guest filesystem routing, writable identity/copy-up, Darwin exec
and unchanged sudo remain separate unqualified gates. SQLite remains the planned
mutable-record store. The last full guest ledger remains 9 passed / 10 failed /
5 not run; no fresh guest sudo result is implied.

The preceding continuation completes the
[Composefs responsibility investigation](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md).
The first native attempt at root `8a1dc9e1269e57ef82175270bcb02c698be31890`
passed [run 47369252062](https://github.com/burdettadam/darling/actions/runs/47369252062)
on actual Linux `7.3.7-070307-generic`. All five gates passed: identity,
source-FD mounting, strict integrity, attached-mount live GC and the separate
plain-EROFS control. Thirty-two source inputs are frozen at that tested commit.
The actual helper calls pinned composefs-rs v0.10.1 for import, image creation,
content sharing, mounting and GC; it implements no second CAS or collector.

Upstream GC retained A's unopened unique payload after its named reference was
removed and the mount helper exited. After normal mount/actor retirement it
collected A's image and unique data while retaining B/shared data. All five
integrity negatives refused at the required point. The two-generation fixture
used 7.29 MiB allocated with Composefs versus 11.20 MiB as separate EROFS images;
adding B used 160 KiB versus 4.16 MiB. These are bounded fixture measurements,
not general compression or performance rankings. Full evidence and independent
reviews are in the [evidence index](local-evidence/composefs-2026-12-04/README.md).

That comparison led to the distinct dormant Composefs generation binding now
qualified above. Its observed FIDs and mount IDs repeat across images; the new
join binds them to validated image selection, explicit guest policy and
volume/generation and verifies stale-key refusal. Guest mode-zero policy was
preserved but not enforced in the comparison alone. SQLite remains planned
mutable-record persistence. At that comparison's source, startup capture/drop,
production activation, guest execution,
writable copy-up, Darwin exec and unchanged sudo remain unqualified. All ten
wider fields remain false. The existing EROFS/server source and test branch
are unchanged; the results checkpoint adds reports and evidence outside the
frozen inputs.

The preceding continuation implements the dormant typed EROFS backing and joins
it to the existing filesystem authority, path resolver, Process filesystem
methods and regular open descriptions. Original explicit guest policy is bound
to fresh native identity-only FID objects. It retains one idle root descriptor,
opens temporary or granted data descriptors on demand, and preserves guest
permissions independently of the readable native projection.

Root source `c7e93bc14734533b999d3bd2baec26f1147a1db1` with server
`133749c3c826f4f7bf3ecfb66e77ad9553aa4e34` passed
[run 47347721013](https://github.com/burdettadam/darling/actions/runs/47347721013)
on actual Linux `7.3.7-070307-generic`: 307 positive-path assertions and 202
confinement-loss assertions. Both actors ran with independently observed ordinary
native identities; all eight sibling probes were denied. Source/output bindings,
descriptor retirement, normal EROFS/procfs unmount, child/VM cleanup and input
stability passed. All 94 bound inputs are frozen at that source.

The first failed attempt is preserved. Review found both the wrong EROFS UAPI
constant and an inherited procfs view inconsistent with the private PID
namespace; both were corrected without weakening product checks. The checkpoint
also fixes partial-clone publication fetching unrelated promised blobs; its
12 focused tests passed. Final checkpoint additions are reports, compact evidence
and that separately tested publication fix, outside the frozen native inputs.

See the [EROFS authority results and diagrams](EROFS-AUTHORITY-RESULTS-2026-12-04.md),
[complete receipts](local-evidence/erofs-authority-2026-12-04/README.md), and
[persistent architecture boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md).
The current startup increment adds the dormant whole-instance owner around the
Composefs capture/drop transaction qualified above. The earlier EROFS component
fixture captures before changing effective/filesystem IDs and does not qualify
that production transition. Live selection, authenticated guest routing, Darwin
exec and unchanged sudo remain unqualified; all ten wider fields remain false.

The user's Composefs question prompted a [pinned-source assessment](COMPOSEFS-FIT-2026-12-04.md).
The completed comparison above supplies that assessment's requested native
evidence. Its bounded authority prototype and native capture/drop follow-ups now
pass above; complete production startup and activation remain unqualified.

The preceding [Linux 7.3 backing comparison](EROFS-LINUX73-RESULTS-2026-12-04.md)
passed at source `042f41aaa3efb138af79e00f5f6c2186aa96f6be`, including read-only
mounting, lazy reads/mappings/inert Linux exec, FID alias/reopen behavior and
same-image remount identity. Those historical receipts and two earlier harness
failures remain in [its evidence](local-evidence/erofs-linux73-2026-12-04/README.md).
Libarchive retains archive mechanics; the earlier OverlayFS qualification does
not transfer to an EROFS lower.

The preceding [Linux 7.0 comparison](EROFS-BACKING-RESULTS-2026-12-04.md) remains
valid historical evidence: source-FD mounting returned `EINVAL` / `Non-string
source`, while a protected readable directory projection supported lazy access
through one retained root FD. The runner host itself still uses Linux 7.0; the
new experiment supplies Linux 7.3 inside a bounded KVM VM without a new host or
paid infrastructure. Kernel release alone is not a production admission rule.

The preceding continuation extends the shared resource installer to XZ/liblzma's
62 public resource entries, corrects literal names in staged install manifests,
and qualifies the actual native protected-generation capture/drop component.
The normal configure, XZ archive build and three selected CTests passed; a
separate normal archive installation verified 62 entries and five shared core
ancestors. After a compiler-driver correction, the focused native job passed at
root `7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6`: actual capture, permanent native
identity drop, retained protected reads, descriptor retirement and wrong-digest
termination all passed. The original failed build and successful rerun are
preserved. This qualifies only the fixed six-entry native component; live
selection, filesystem activation, guest execution and sudo remain unqualified.
See [continuation results](XZ-AND-NATIVE-CAPTURE-2026-12-03.md) and
[native receipt](local-evidence/native-capture-qualified-2026-12-03/README.md).

The preceding checkpoint replaces the checked-in certificate inventory with shared
native libarchive installation. Producer-selected entries generate the existing
guest catalogs and standard pax archives; the same mechanism installs the
host-certificate backup resources. The actual normal configure and both archive
targets passed, all four selected CTests passed (23 focused cases), and a private
normal installation matched 315 selected objects plus five shared ancestors.
See [libarchive installation results](LIBARCHIVE-INSTALLATION-REFACTOR-2026-12-03.md).
No runtime catalog migration or activation is included.

The preceding checkpoint pins the dormant native generation capture-and-drop
transaction and records a passing normal server build with all five selected
CTests passing. See [native transition results](NATIVE-GENERATION-TRANSITION-RESULTS-2026-12-03.md)
for the exact source scope, tests, preserved failures and native qualification
limits. Production selection and activation remain inactive.

Its parent metadata checkpoint, `6dba5be2353725c06bd8a6310c7b7d68d2636399`,
adds **456 explicit installation declarations** for certificate resources,
command manuals, the shared section-6 manual directory, and the host-certificate
importer/backup resources. See
[installation resource results](INSTALLATION-RESOURCE-RESULTS-2026-12-03.md).
The earlier main-merge build scope below remains historical to that checkpoint.

## Current source

| Repository | Branch | Current source |
| --- | --- | --- |
| `burdettadam/darling` | `work/sudo-metadata-exec-batch` | This checkpoint's published root tree; verify the live branch head. |
| `burdettadam/darlingserver` | `work/sudo-runtime-foundations` | `dba11441cdbdeced260b75237bc22e10b6c6ecbc` |
| `burdettadam/darling-xnu` | `work/sudo-owner-denial` | `70339e50e7926448f75f7591e5b5723b8c06b8e5` |
| `burdettadam/darling-Libinfo` | `fix/cold-account-initialization` | `0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8` |
| `burdettadam/darling-openssl_certificates` | `work/producer-guest-metadata` | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| `burdettadam/darling-liblzma` | `work/producer-guest-metadata` | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

The preceding root merge `d2bcdc2952c672c79e80bd7aca70e7c6eb4ce120` combined
upstream `master` at `1afb443bc60b6fdcc67ec8afbbdad891d7226462`
with first parent `db8e943651d6d0407481b6401b5c73d8870c0de5`. The server's preceding
merge, and the current XNU and Libinfo commits, preserve both ordered parents
from their respective upstream `main` merges. Libutil selects
`423b1cc3da30228714511ba1deca8d228401a697`,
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

The native transition's normal integration used frozen local root
`8796b888b383b125b1add12600174655b153940d`, tree
`c9427fe2b7243dcc3a83bcdf3585162dee550c67`, and published server `c15daa9`.
Explicit configuration passed, the actual `darlingserver` and
`dserver_protected_generation_test` targets built, and all five selected CTests
passed in the first composed attempt. All 136 initialized selected providers
remained exact and clean. The final publication differs from this tested root
only in reports and compact evidence; the built artifact's generated revision
remains `8796b888b`. See
[normal integration evidence](local-evidence/native-generation-transition-2026-12-03/normal/README.md).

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

The startup server publication is complete at
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`; its verified journal is
`publish-composefs-startup-server` under `/workspace/scratch/4008a53b65c5`.
The matching original root source is
`e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`, with completed journal
`publish-composefs-startup-root`. The authored-size correction is complete at
root `342b978449a3ccea4266199e63c9d934fd4f0274`, with journal
`publish-composefs-startup-partition-root`. The per-case cleanup continuation
is complete at root `c24abe5546157d51e299fd9c3477e0ad0435f026`, with journal
`publish-composefs-startup-cleanup-root`. Its native attempt is
[run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590).
Read the journal and live branch head before resuming publication. The result
checkpoint uses `publish-composefs-startup-results`; preserve both failed attempts
and the verified successful third attempt. The test branch remains at the exact
tested root while the work branch records these results; do not rerun a passing
native attempt merely to recover its outcome.

The preceding capture/drop source publications are complete: server
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2` and root
`3530242a743154ca6315daa1212c19a1a55581bb`. Their verified journals are
`publish-composefs-capture-server` and `publish-composefs-capture-root` under
`/workspace/scratch/4008a53b65c5`. The latter root includes the recovered failed
and successful authority receipts. Do not replay either completed source
publication. The new capture/drop native attempt passed in
[run 47417239407](https://github.com/burdettadam/darling/actions/runs/47417239407),
bound to that exact source pair. Its result-only checkpoint uses
`publish-composefs-capture-results` under the same recovery root. Read that
journal and the live work-branch head before resuming an interrupted publication;
do not rerun a passing native attempt merely to recover its outcome. The test
branch stays at the tested source, while the work branch records these results.

Current recovery root is `/workspace/scratch/4008a53b65c5/darling`, restored from
the published fork with the selected server checkout. Earlier scratch roots and
normal builds may no longer exist; use committed source and compact receipts.
The older normal source/build paths were
`/workspace/scratch/77906fa79d60/normal-cli-source` and its `normal-cli-build`
sibling. Earlier merge plans used `/workspace/scratch/79e0bb195ad2`;
compact recoverable receipts are in
[main merge evidence](local-evidence/main-merge-2026-12-03/README.md) and
[native transition evidence](local-evidence/native-generation-transition-2026-12-03/README.md).
The installation-resource and server-transition uploads are complete; do not
replay their saved plans. Read the final root publication journal before resuming
an interrupted transfer. Local implementation and publication-candidate refs
retain the pre-publication source scopes independently of canonical API commits.
Recover code from the published Git trees and source hashes, not chat payloads.

The interrupted libarchive upload is now complete at root
`54aea069b91efd5da26c3b2333dd5c8b957a4b96`, tree
`1c121b5bbc867ff7cbf1ae4ca45eb2eeb4c93a5d`. Its six-batch journal and remote
commit receipt are complete; do not replay them. New continuation work and
publication receipts are under `/workspace/scratch/38e1d250c8b3`. The normal
continuation implementation is `1a5304717fe45eeb6828f4f230e15a9037c5db5f`.
Its resource source publication is `96697e54bc9630babe12770b4e761d2d2eae98a6`;
the compiler-driver correction and successful native test use
`7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6`. Both publication journals are
complete. [Hosted run 47283509707](https://github.com/burdettadam/darling/actions/runs/47283509707)
passed `capture_transition`; the two older jobs skipped. Final checkpoint edits
add only documentation and the native receipts to that tested source.

The EROFS investigation and diagnostic publications are complete at
`7f023225c3f5a2f0c0a66202259ca3bb1eb162e6` and
`ce979c8b2045280715424b7e2c823fb409e74aff`. Their publication journals are
`publication-erofs-investigation` and `publication-erofs-diagnostics` under the
same continuation scratch directory; do not replay either completed upload.
The results publication uses `publication-erofs-results`. Recover the exact
source and both failed hosted attempts from the committed
[EROFS evidence](local-evidence/erofs-backing-2026-12-04/README.md), including the
initial log-retrieval limitation and reconciled diagnostic receipt. The later
user-authorized Linux 7.3 VM supplied the relevant capability-profile change.
The current authority implementation and correction publications are complete
in `publish-erofs-authority-server`, `publish-erofs-authority-root`,
`publish-erofs-authority-server-fix` and `publish-erofs-authority-root-fix` under
`/workspace/scratch/38e1d250c8b3`; do not replay them. The final results plan is
`publish-erofs-authority-results`. Recover the passing source and both authority
attempts from the committed evidence.

## Remaining roadmap and boundaries

The earlier directory-backed protected reader, validation-only startup handoff
and transaction are implemented. That dormant transaction completes effective/filesystem identity
changes and non-dumpability before opening a protected generation, then retains
that confinement through the permanent real/saved-ID drop and handoff. Its
failure paths after mutation retire captured input and terminate. Focused
evidence includes 45 modeled transaction controls, 28 actual reader/native
ordinary-preflight controls and 17 existing modeled-capsule ownership controls.
Its recorded normal build confirmed composition. Its separate actual native
fixture qualified that capture/drop component on its observed host and six-entry input.
All 23 captured descriptors retired, the wrong-digest child exited 71, the
private fixture was removed and both children were reaped. This does not prove
full-image descriptor capacity or arbitrary startup signal-handler discipline.

Production selection is still empty and activation remains `EOPNOTSUPP`.
The dormant EROFS and Composefs authorities now pass their fixed Linux component
profiles using one retained root per generation; do not grow the old per-entry
descriptor strategy. The new Composefs capture/drop factory reuses the fixed
native preparation and passes its 12-entry actual native profile above. The
dormant startup owner and checked parent-only transfer before Server workers are
implemented. Its fixed fixture launches/reaps the helper, closes temporary
source descriptors and completes capture/drop in the existing instance namespace
while a launchd-like child waits. The completed five-case lifecycle and bounded
cleanup of each case and the shared outer fixture are recorded in the
[startup results](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md). Full production startup
is not inferred from the fixture or direct syntax checks.

Retirement belongs to the last process and namespace reference, not merely
server exit. Keep the selected image object, registration and unique data pinned
through that attached lifetime, then allow upstream GC after retirement while
preserving other selected/shared data. A namespace descriptor deliberately extends
that lifetime. Keep per-case fixture cleanup bounded and required for acceptance.
The plain-EROFS investigation remains its own control. Capture hashes regular
payloads before readiness; later opening proves descriptor retirement and
reopening, not first-ever access or full-image startup performance.

The strict source-FD helper component now passes its own
[native profile](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md), including all three
injected refusals and fresh lifetime/cleanup evidence. The next production
admission work is the fixed protected installed helper coordinator, protected
ancestry/runtime ownership and trusted selection. Keep the independent native
trace controls alongside the helper's enforced policy. Preserve image-writer exclusion,
ordinary sibling/guest denial, and existing mount identity. The empty-generation
branch still restores dumpability one and must never handle a populated immutable
owner. The component uses private propagation; live slave propagation, retained
startup directories and actual launchd descendants remain unqualified. Compare
a maintained supervisor only if a concrete retirement requirement demands one.

Complete actual startup through the existing parent-only initialization boundary,
then implement one authenticated guest open/read
slice using the shared Process/Thread credential and lifetime checks. Development
handles do not constitute a guest FD ABI. A separate EROFS-lower OverlayFS
comparison must establish identity, alias/copy-up and upper permissions.
See the [specific backing and selector handoff](PROTECTED-AUTHORITY-NEXT-2026-12-03.md).
Complete installation authoring, trusted boot/image selection, authenticated
filesystem/descriptor routing, native fork/exec delivery and independent
saved-ID guest controls remain required. Full-image scale and trusted startup
signal/failure discipline remain explicit requirements.
Unchanged sudo/PAM/policy/PTY behavior and actual delivery/package lifecycle
remain subsequent acceptance gates.

The last full installation census is still the earlier measured **9,691 authored
of 11,847 paths, with 2,156 undeclared**. The later 305-path resource addition,
456 declarations and 62-entry XZ family have separate focused evidence. The upstream merge
also changes producers; no new global total or completion percentage is inferred
without an installation. Private service/account resources still require their
distinct ownership and path policy; no blanket root-ownership fallback was added.
The last real guest ledger remains candidate18: **9 passed / 10 failed / 5 not
run**. See the [protected reader/resource checkpoint](PROTECTED-GENERATION-RESOURCES-2026-12-03.md)
for that component's original scope.

Keep all development on the user's forks. Preserve `integration/sudo-replacement`
at `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
`e90c7efd507719a14f83a31f6870991bb04a01ad`. The separately held libkqueue receipt
and native StackPool failure-handling drafts remain excluded. Existing explicit
installation policy and privilege boundaries still apply. No AWS instance was
used. The bounded native component investigations used the existing public GitHub
runner and `ci-approval` environment, with no caches or artifact uploads. Keep
later justified hosted execution within the same approved cost constraints.
