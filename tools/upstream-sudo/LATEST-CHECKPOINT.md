# Latest sudo development checkpoint

Updated 3 December 2026. Read this first, then verify the live fork heads.
**Unchanged upstream sudo replacement remains NOT_QUALIFIED.**

Current work preference: group related implementation, focused local tests and
compact evidence into somewhat larger commits. Build the changed native target;
do not run broad historical log or acceptance-ledger validation as a routine
gate. Keep uploads bounded and resumable, with payloads outside conversation.

## Active source

- Root fork: `burdettadam/darling`, branch `work/sudo-metadata-exec-batch`.
  Recover current source from this checkpoint's published root tree.
  The local normal-build scope was `5658f64c8a107b379f1a7426ffc3e418883270e2`;
  the final checkpoint changes only reports and normal-target evidence from
  that tested implementation. Read the live fork head for the published commit.
- Server fork: `burdettadam/darlingserver`, branch `work/sudo-runtime-foundations`,
  commit `9b4815e1d9508415a6ea0ae09f876661cb4a3915`, tree
  `2942ba0561f657a5783cbcc5a3398bfb0cc58486`.
- XNU fork: `burdettadam/darling-xnu`, branch `work/sudo-owner-denial`,
  commit `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`.
- PCRE provider remains `6f67e33869a2b08da9465034c41e64e16fc7faf9`.

The old interrupted root upload completed at `a7eac2af`. Do not replay its
72 MB plan or the separate 61 MB preparation proof. Its tree was verified.
Subsequent reviewed work includes bounded publication,
actual normal-stage census, filesystem lifecycle, PCRE manuals, reusable upload
orchestration and the normal-Clang fixture alignments. This continuation adds a
coherent protected reader/startup component and 305 system resource declarations.

## Completed observations

The new `ProtectedGeneration` reader binds an explicit ID and manifest digest,
implements independent native-protection checks and retains private read-only objects.
The typed startup handoff checks intended native IDs and reader confinement
before Server workers begin. The production slot remains empty; activation is
still `EOPNOTSUPP`. Confinement observations do not prove uninterrupted protection
across a native credential transition. The helper refuses a dumpable populated
state without repairing it. See the
[current component report](PROTECTED-GENERATION-RESOURCES-2026-12-03.md).

Six focused metadata tests, 20 reader controls, 17 startup ownership controls,
57 existing generation tests and normal-Clang source checks passed. The new
metadata family adds 292 files and 13 directories, including explicit restrictive
DefaultLocalDB modes. Native resource bytes and permissions remain unchanged.
Successful protected native-root capture and actual guest execution are not
claimed by these ordinary-host controls.

The current `5658f64c` / `9b4815e1` composition also passed its actual normal
native server build and the two newly registered focused CTests (2/2, 0.66s).
The first combined build command completed the server but encountered an old
outer Make target table after CMake regeneration; rebuilding only the new test
target in a fresh invocation resolved that issue without a source change.
Both original failure and successful continuation are recorded. The normal
checkouts remain clean at this tested composition. No full CLI install or broad
validation was repeated.

The earlier exact `e65a6e6` / `784117e3` composition passed normal configuration, the
complete incremental native CLI build, a fresh private installation and all
nine affected CTests through the actual normal build registration. All 147
selected repositories were exact and clean. See the
[final integration report](NORMAL-CLI-INTEGRATION-RESULTS-2026-12-03.md).

That last full installation measured **9,691 authored of 11,847 paths**, with
**2,156 undeclared** and zero duplicate, absent or type/link-mismatched
declarations. PCRE's 51 manual declarations are included; the newer 305-path
resource family is separately tested and no projected total replaces this
measured census.
The staged native server matches its built output and was not executed. Two
guest payload hashes differ from `a7eac2af`; the path set is unchanged.

The lifecycle's focused 280 ordinary and 280 ASan/UBSan Process controls,
predecessor failures and four production translation units remain recorded
with their original source scopes. The enclosing build exposed two older
fixture integration failures; small commits `851ce5df` and `784117e3` corrected
them without changing production behavior, warning policy or existing
assertions. Both complete failed normal lanes remain preserved. See
[lifecycle results](PROCESS-LIFECYCLE-RESULTS-2026-12-03.md) and
[PCRE results](PCRE-METADATA-RESULTS-2026-12-03.md).

The synthetic acceptance-ledger suite passed 76/76 at its recorded seven-file
scope. Those checks are separate from the actual guest acceptance ledger.
The prior `a7eac2af` census and both older successful stage directories remain
preserved. The clean, already committed PCRE feature checkout was removed to
meet the unchanged installation disk preflight; its branch and evidence remain.
No AWS instance or hosted workflow was needed.

## Resume without conversation payloads

Use [CHECKPOINT-PUBLICATION.md](CHECKPOINT-PUBLICATION.md), the Python preparer,
and the committed `publish-checkpoint.js` factory. Read payloads in 8,192-byte
slices inside orchestration, not conversation output. Verify each payload digest,
intermediate tree, final tree and expected-parent ref update. Each successful
transfer has an atomic journal; remote commits have saved readback receipts.
Use the exact repository and branch recorded in new receipts. Old unbound
receipts retain their documented original manual workflow.

This continuation groups work into two substantive repository commits. Use a
128 KiB soft transfer target and a 256 KiB hard cap where whole blobs fit;
explicit hard caps refuse before output. Local reads remain 8 KiB. Print counts
and hashes during transfer, keeping full payloads in files and orchestration
variables. Read the live fork heads before preparing a new plan; do not replay
completed historical plans. Commit size and transfer batch size are separate.

Local working source is `/workspace/scratch/8c7f57c41726/darling`; isolated normal
source/build are `/workspace/scratch/77906fa79d60/normal-cli-source` and its
`normal-cli-build` sibling. Current transfer plans and native evidence are under
`/workspace/scratch/79e0bb195ad2`. Full logs and large inventories stay there with
hash-bound compact repository receipts. Use Git commit pins for source recovery
instead of duplicating complete source trees into evidence.

## Next implementation gates and boundaries

Finish installation authoring (the last full census left 2,156 paths, before
this separately verified 305-path addition), trusted protected image selection,
continuous native privilege-drop protection, authenticated public filesystem/
descriptor routes and native fork/exec delivery,
then independent saved-ID guest controls, unchanged sudo/PAM/policy/PTY behavior,
and real delivery/package lifecycle. Last full guest ledger remains candidate18:
9 passed / 10 failed / 5 not run.

Keep development on the user's forks. Preserve `integration/sudo-replacement`
at `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
`e90c7efd507719a14f83a31f6870991bb04a01ad`. The separately held libkqueue receipt
and native StackPool failure-handling drafts remain excluded. Existing approved
architecture, explicit installation-supplied metadata and privilege boundaries
continue to apply. Use short local gates; any justified hosted execution remains
on the approved public GitHub runner/environment, without paid expansion.
