# Native pathname work: full validation and fixture correction

## Status

The user explicitly authorized tests and CI after the v38 feature batch. The
[implementation and local validation report](NATIVE-PATH-WORK-2026-12-11.md)
describes the new behavior and the two preceding accumulated feature batches.
The first full CI run passed its focused controls and production compilation,
then found an outdated execution context in the native Server test fixture.
The fixture correction is published; a new full run is required at this checkpoint.

Unmodified sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.
Restricted startup and production activation remain **OFF**.

## First full CI result, retained

[Run 48893499737](https://github.com/burdettadam/darling/actions/runs/48893499737),
attempt 1, tested root `37787b8b5a1f044e8b15f93e15e9b702f9efa7bf` and Server
`1c6647912fa64a82baa906473628a1242d72cab9`. Its terminal conclusion was failure.

| Stage | Actual result |
| --- | --- |
| Dependencies and exact recursive source | passed |
| Focused Server, XNU and loader controls | all 26 commands exited 0 |
| Actual production core and replacement fixture | built successfully |
| Linux 7.3 VM | failed during the Server startup fixture, before initial Mach-O cases |
| Bounded diagnostics and cleanup job steps | completed |

The unchanged native-observer controls passed 10/10, XNU user-memory controls
passed 39/39, and VM contracts passed 57/57 with no prerequisite skip. These
resolve the corresponding execution restrictions observed on the local host;
the original local EPERM failures and loader-owner skip remain preserved.

The VM actor reached `server-ready`. Its internal counted-read observation then
submitted a client operation through a separate kernel microthread, conflicting
with the originating-thread contract introduced by accepted-work tracking. The
production check refused before native callback admission. The protocol later
reported EOF while waiting for the final observation. No initial Mach-O result
was produced, and this failed run does not qualify guest execution.

## Narrow correction and checks

Server `54900977c63ea58450a88b7c497735f05289cbb6`, tree
`527c8f4a05a222ce8aba275c51c6384266dcf9aa`, descends from the first tested Server.
Only two test files change in that Server correction; production code is unchanged.

The counted-read fixture now uses an internal Call on the exact registered
client Thread through the existing scheduler. It retains inputs and results in
heap state, verifies an empty Call slot while its native child is held, checks
exact active-Call ownership, and fences scheduler return before releasing owners.
Each read must advance actual accepted and completed work counts by one. All
existing memory-byte, cursor, error and output-preservation assertions remain.
No wire operation or production hook was added.

A focused actual-microthread regression verifies that a different nonzero
origin is refused before callback invocation or accepted-work accounting, and
that matching provenance still completes normally. The blocking suite passed
all 10 reporting groups. The corrected full fixture passed syntax compilation
using its existing real LLVM 19 recipe and generated production headers, with
no compiler diagnostics. Actual runtime behavior still requires the next VM run.

The VM failure summary now includes the already-captured actor stderr, with a
2,048-byte UTF-8 preview, original full-stream byte count/digest and truthful
truncation. Its existing failure-preservation control passed with exact-error,
multibyte, truncated, missing and malformed diagnostic cases. Deadlines, verdict
rules, qualification checks and production provenance checks are unchanged.

## Required follow-up

Run the same full managed-exec lane against the corrected source. Record the
new exact root and Server identities and inspect all five ordered case receipts:
signed, unsigned, tampered, ordinary replacement, and replacement with closed
stderr. Negative controls must retain their expected refusals. The two ordinary
cases must retain their owned Task/Thread reference-release observations and
cleanup joins. A green host suite or successful build alone is insufficient.

Final predecessor destruction, all-old-work completion, observer retirement,
restricted activation, selected native fork and full sudo/plugin execution
remain separate unfinished milestones. The preserved first failure is never
converted into a pass by a later successful run.
