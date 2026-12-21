# PrepareExec refused submissions — 2026-12-12

**PrepareExec now uses the retained refusal outcome established by the [preceding v43 milestone](https://github.com/burdettadam/darling/blob/6c29ae62905a700b809e3c4b01209342f49c6643/tools/upstream-sudo/DIRECTORY-LOADER-REFUSAL-2026-12-12.md).** The new component controls pass 43/43. Production activation and restricted startup remain off; full unmodified sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

## Exact source and behavior

The tested [root runtime `77c521f9b3a1018fda63bc90bd23eb0c28c4159d`](https://github.com/burdettadam/darling/commit/77c521f9b3a1018fda63bc90bd23eb0c28c4159d), tree `ed404672b2b2794bfc7abd700efabf6cf9e542a9`, extends reporting parent `6c29ae62905a700b809e3c4b01209342f49c6643` and changes only the Server gitlink. [Server `9f114dfeb086bceba970937e0ae04de1de71a6f6`](https://github.com/burdettadam/darlingserver/commit/9f114dfeb086bceba970937e0ae04de1de71a6f6), tree `04ab5afdaf791bdbd816ae25a62dfd2d4bad2334`, extends `c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f`. This reporting revision changes Markdown only. Other pins and workflow profiles, bounds and cases remain unchanged.

The sole production change is [`readonlyFilesystemPrepareExec`](https://github.com/burdettadam/darlingserver/blob/9f114dfeb086bceba970937e0ae04de1de71a6f6/src/process-readonly-filesystem.cpp). It factors the existing publication status into a stateless checker and calls `submitBlocking`. On an actual refused outcome, the retained submission keeps the Process, preparation, moved path, selected operation and control owners alive through the check. Locks release before those captures retire. The refused checker receives no cancellation token: authoritative invalidation returns its established status; a current or cancellation-only selection retains the existing compatibility exception.

No callback output is consumed before actual completion. Earlier submission-preparation exceptions keep their existing path. Accepted work still observes cancellation after authoritative status checks even when status is already invalid, preserves resolver/preparation checkpoints and native-error precedence, and recovers the completed owner before reading error or image. The 1,812-byte result/publication tail is unchanged, including descriptor capture/swap and old-owner release. All bytes outside this method are unchanged in the production file. No seal, guest errno, core API or authority constructor was added.

## Local controls and build checks

| Check | Before | Candidate |
| --- | ---: | ---: |
| Extracted PrepareExec with identical controls | 28/43; 15 expected failures | 43/43 |
| Complete Process runner | Existing suites retained | 625/625 + 71/71 + 43/43 |
| Actual production TU syntax | Passed | Passed |
| New CMake target and exact-name CTest | New wiring | 1/1; 43/43 |

The before composition uses the exact immutable `c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f` method, mask and helper with the candidate controls. Its 104 common inputs are identical to the candidate comparison. Ordered labels and pre/post hashes are retained. The complete runner preserves 2,669 inputs; the CMake check preserves 215 inputs and builds only `dserver_process_prepare_exec_test`, then runs only `darlingserver_process_prepare_exec`.

Actual-TU GCC 14.2 syntax checks use project headers and the six generated inputs whose hashes match the retained v42 manifest. Baseline and candidate both pass; compiler identity, exact arguments, source/header/generated hashes and logs are retained. Syntax success establishes neither linking nor runtime behavior. The isolated CMake check uses a byte-verified layout snapshot with the existing native libsimple dependency at its expected path.

The first component attempt failed compilation because GCC rejected an unchecked weak-owner dereference in the observer. Explicit retained-owner guards corrected it before the matched comparisons. The first CMake configuration failed on the isolated checkout's missing expected libsimple layout. Both failures remain recorded, as do all 15 old-body behavioral failures. No failing assertion was removed.

## What the controls reach

The [companion](https://github.com/burdettadam/darlingserver/blob/9f114dfeb086bceba970937e0ae04de1de71a6f6/tests/host/process_prepare_exec_test.cpp) extracts the complete production method and native status helper. It executes the real resolver and development-authority refusal with explicit selection/publication models and the existing synchronous Thread adapter. It checks current and cancellation-only refusal, invalid-status precedence, retained moved inputs, absent callback/default-image publication, accepted errors and cancellation, exception propagation, and owner release after unlocking.

**UNREACHED: immutable valid-image preparation and successful final publication; no selected startup authority in this fixture.** Positive post-completion success, descriptor replacement and final publication are not dynamically covered. Their preserved behavior is supported by byte equality and source review. Unconditional accepted cancellation observation is likewise source-proven; the shared adapter exposes no independent token-observation assertion. Weak-owner expiry is observed after return and selected close/lock boundaries are probed; not every owner destructor has separate instrumentation. There is no real microthread-origin, suspension, scheduler or activity-counter-exhaustion qualification. No private authority seam was introduced to manufacture a positive result.

## Hosted integration and retained evidence

[Run 49009622303, attempt 1](https://github.com/burdettadam/darling/actions/runs/49009622303) completed successfully at the exact runtime.

| Gate | Ordinary | Inverse |
| --- | --- | --- |
| Job | [150745350642](https://github.com/burdettadam/darling/actions/runs/49009622303/job/150745350642) | [150745350896](https://github.com/burdettadam/darling/actions/runs/49009622303/job/150745350896) |
| Shared focused groups | 32 passed | Shared ordinary gate |
| Production core | Built, `stubs: false` | Independently built, `stubs: false` |
| Native message CTests | 2/2 | 2/2 |
| Expected VM cases and cleanup | 5/5 | 4/4 |

The native tests are `darlingserver_message_recv_reuse` and `darlingserver_message_send_stall`: four executions of two tests. The unchanged signed, unsigned, tampered and replacement cases retain their expected outcomes. Expected execution refusal is a successful validation case. These integration cases do not establish a positive PrepareExec operation.

The ordinary Process group retains all 43 ordered new assertions, the UNREACHED line and all three suite summaries. Each profile retains nine byte-complete printed report/result groups and complete case projections. Decoded logs contain 1,496,391 ordinary and 1,170,041 inverse bytes. The profile audits perform 119 and 74 evidence comparisons; the declared maps bind 87 root and 122 Server files to immutable Git blobs.

Native-report middles, full initial aggregate objects and full inventories/binary bytes remain unavailable and are not reconstructed. Producer route identities are retained; deeper live inventory joins cannot be replayed from absent raw binaries. Lifetime phases describe first combined pair observations, without individual allocator-return timestamps or within-pair ordering. Broad retirement, reset, selected-fork, application and privilege qualification remain separate.

The accepted cohort summary is `ci-v44/summary.json`, SHA-256 `33d6e88f988884c9e5a6767d5876fcdfb8513699fd5ca38dc0b4392e7ffb579f`. Its hashes bind both profile audits, the PrepareExec supplement and terminal provider metadata; the supplement binds all six reviewed/published Server files and frozen local evidence. Report generation requires these gates plus an exact, clean runtime worktree and the prior checkpoint hash.

## Next bounded consumer

The retained plan `review/next-consumer-milestone.md`, SHA-256 `6489838e3fb54601d6d4992723f2c7b5c835d804894b4c3e373fd4a96c7e1789`, targets only [initial-image capture](https://github.com/burdettadam/darlingserver/blob/9f114dfeb086bceba970937e0ae04de1de71a6f6/src/process-startup-filesystem.cpp), unchanged from the immutable baseline. Five Process sites use `submitBlocking`; seven typed compatibility sites remain. Preserve initial capture's pre-lock cancellation snapshot, native-error/invalid-status precedence, ownership through refusal and completion-only result recovery. Mark unavailable legitimate success paths UNREACHED. Replacement capture, ExecStartup and the four memory consumers require separate work; the plan grants no new startup authority or production sealing permission.

Provenance: AI-assisted changes using project-owned source and existing contracts; no restricted implementation material was used. The historical sudo ledger is unchanged.
