# Latest sudo development checkpoint

Updated 3 December 2026. Read this first, then verify the live fork heads.
**Unchanged upstream sudo replacement remains NOT_QUALIFIED.**

## Active source

- Root fork: `burdettadam/darling`, branch `work/sudo-metadata-exec-batch`.
  This commit composes the source and records below.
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

## Completed and pending observations

The actual `a7eac2af` / `b29c2f45` native build and private stage passed:
9,640 authored of 11,847 paths, zero duplicate/absent/mismatched declarations.
See [the census](NORMAL-CLI-METADATA-CENSUS-2026-12-03.md).

The development lifecycle passes 280 ordinary and 280 ASan/UBSan Process
controls, six relevant registered CTests and four production-header translation
units. A subsequent full normal build at `8b6bd96` / `39f22ce6` caught a missing
member in an older host stand-in. The two-declaration fixture correction is
published at `851ce5df`; its target, CTest and nine sanitizer controls pass.
See [the lifecycle report](PROCESS-LIFECYCLE-RESULTS-2026-12-03.md).

The next normal build at `8775f60` / `851ce5df` exposed an unused intrusive
link in a second host adapter under the normal Clang warning policy. Checking
all related targets with that compiler also caught an exec adapter class-tag
mismatch. Server `784117e3` corrects those two fixtures, explicitly checking
that their individually owned cleanup nodes are detached. All seven related
host suites pass with normal Clang; the final exec-only include adjustment
was recompiled and passed all 147 controls. Production source, warning flags
and existing assertions were unchanged. Both failed normal lanes are retained.

PCRE adds 51 source-bound manual declarations. Its full resource suite passed
11/11, with the final two affected methods replayed after a test cleanup fix.
The resulting 9,691 authored paths / 2,156 missing paths remain a projection
until the next corrected-source normal stage. See
[PCRE results](PCRE-METADATA-RESULTS-2026-12-03.md).

**Next running gate:** exact-source normal configuration, incremental native
build and fresh private stage with server `784117e3`. Preserve the failed
`8b6bd96` and `8775f60` lanes and both previous successful stage directories. Run the affected
registered controls including `darlingserver_ordinary_lifetime`; do not present
any native stage as guest execution. Synthetic acceptance-ledger controls pass
76/76 at their recorded seven-file scope.

## Resume without conversation payloads

Use [CHECKPOINT-PUBLICATION.md](CHECKPOINT-PUBLICATION.md), the Python preparer,
and the committed `publish-checkpoint.js` factory. Read payloads in 8,192-byte
slices inside orchestration, not conversation output. Verify each payload digest,
intermediate tree, final tree and expected-parent ref update. Each successful
transfer has an atomic journal; remote commits have saved readback receipts.
Use the exact repository and branch recorded in new receipts. Old unbound
receipts retain their documented original manual workflow.

Local working source is `/workspace/scratch/8c7f57c41726/darling`; isolated normal
source/build are `/workspace/scratch/77906fa79d60/normal-cli-source` and its
`normal-cli-build` sibling. Current transfer plans and native evidence are under
`/workspace/scratch/79e0bb195ad2`. Full logs and large inventories stay there with
hash-bound compact repository receipts. Use Git commit pins for source recovery
instead of duplicating complete source trees into evidence.

## Remaining gates and boundaries

Finish complete authored installation input, coherent protected image admission,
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
