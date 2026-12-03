# Latest sudo development checkpoint

Updated 3 December 2026. Read this first, then verify the live fork heads.
**Unchanged upstream sudo replacement remains NOT_QUALIFIED.**

## Active source

- Root fork: `burdettadam/darling`, branch `work/sudo-metadata-exec-batch`.
  Tested implementation: `e65a6e6dc961880e1a5a0b1b9bc9481cc1138df5`.
  This later checkpoint adds only reports and compact evidence above that source.
- Server fork: `burdettadam/darlingserver`, branch `work/sudo-runtime-foundations`,
  commit `784117e35ef90fc66fadfd5258495ccf94efb86e`.
- XNU fork: `burdettadam/darling-xnu`, branch `work/sudo-owner-denial`,
  commit `59c72a5cbc6a9e666aa321ad0177ed15878c06eb`.
- PCRE provider remains `6f67e33869a2b08da9465034c41e64e16fc7faf9`.

The old interrupted root upload completed at `a7eac2af`. Do not replay its
72 MB plan or the separate 61 MB preparation proof. Its tree was verified.
Subsequent reviewed work is committed in small components: bounded publication,
actual normal-stage census, filesystem lifecycle, PCRE manuals, reusable upload
orchestration and the normal-Clang fixture alignments.

## Completed observations

The exact `e65a6e6` / `784117e3` composition passed normal configuration, the
complete incremental native CLI build, a fresh private installation and all
nine affected CTests through the actual normal build registration. All 147
selected repositories were exact and clean. See the
[final integration report](NORMAL-CLI-INTEGRATION-RESULTS-2026-12-03.md).

The installed namespace now measures **9,691 authored of 11,847 paths**, with
**2,156 undeclared** and zero duplicate, absent or type/link-mismatched
declarations. PCRE's 51 manual declarations are included in this measurement.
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

Before this final report commit, the continuation published 10 component
commits in 25 verified batches totaling 866,943 serialized bytes; the largest
was 74,579 bytes. Keep future reviewed components in separate small commits.
The 64 KiB target is soft for indivisible blobs; explicit hard caps fail before
output. Print counts and hashes during transfer, keeping full payloads in files
and orchestration variables. Read the live fork heads before preparing a new
plan; do not replay completed historical plans.

Local working source is `/workspace/scratch/8c7f57c41726/darling`; isolated normal
source/build are `/workspace/scratch/77906fa79d60/normal-cli-source` and its
`normal-cli-build` sibling. Current transfer plans and native evidence are under
`/workspace/scratch/79e0bb195ad2`. Full logs and large inventories stay there with
hash-bound compact repository receipts. Use Git commit pins for source recovery
instead of duplicating complete source trees into evidence.

## Next implementation gates and boundaries

Finish the remaining 2,156 authored installation paths, coherent protected image admission,
authenticated public filesystem/descriptor routes and native fork/exec delivery,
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
