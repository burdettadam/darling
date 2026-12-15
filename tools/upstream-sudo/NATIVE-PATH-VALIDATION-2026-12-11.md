# Native pathname work: full validation and fixture correction

## Status

The user explicitly authorized tests and CI after the v38 feature batch. The
[implementation and local validation report](NATIVE-PATH-WORK-2026-12-11.md)
describes the new behavior and the two preceding accumulated feature batches.
The first full CI run passed its focused controls and production compilation,
then found an outdated execution context in the native Server test fixture.
The fixture correction and its full follow-up run are complete. The exact-source
result below supersedes the pending state recorded when the correction was
published; the first failed run remains a separate failure.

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

## Completed follow-up

[Run 48898823353](https://github.com/burdettadam/darling/actions/runs/48898823353),
job `150384260746`, attempt 1, succeeded at root
`77d9e17b63f5c8a4cda299a6782270b7173a0808`, tree
`424ad1c99eeb2c9790e5f948fbeef615acde2773`, and Server
`54900977c63ea58450a88b7c497735f05289cbb6`. XNU remains
`96b5c80398cfea7bf3055ef350c2bbe5cfdf0393`.

All 26 focused commands, the actual production core build, and all five ordered
guest cases passed on Linux `7.3.7-070307-generic`. Signed execution completed;
unsigned and tampered inputs retained their expected refusals. Both ordinary
replacement cases preserved credentials, observed distinct owned contexts,
released their two Task and two Thread retains, and preserved the replacement
after those releases. The closed-stderr case retained `[1,1,0]` at Admit and
Confirm. All five cases completed their child, registry, namespace and fixture
cleanup contracts.

The corrected counted-read fixture completed in both joined host and guest
reports: its full read delivered six bytes, its short read delivered eight and
advanced the cursor only to fourteen, fault and zero-length operations preserved
fourteen, and EOF remained at source size forty-two. This is the existing
anonymous fixture observation, not a general public-read qualification.

The complete terminal log and source/receipt audit are retained in the private
recovery record. Eight smaller printed reports were recovered byte-for-byte;
all five bounded guest projections were inspected. The large native report was
printed only as head/tail excerpts, so its omitted body is not reconstructed.
The namespace producer used 253,053 of 256,000 bytes; transport limits and
qualification boundaries remain unchanged.

Final predecessor destruction, all-old-work completion, observer retirement,
restricted activation, selected native fork and full sudo/plugin execution
remain separate unfinished milestones. The preserved first failure is never
converted into a pass by a later successful run.
