# Latest sudo development checkpoint

**PrepareExec now retains selected owners through refused-submission status checks. Its new component comparison improves from 28/43 to 43/43; hosted integration passed at the exact runtime below. Production activation and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read the [PrepareExec record](PREPARE-EXEC-REFUSAL-2026-12-12.md) for the implementation, controls and limits. The preceding [v43 directory and loader record](https://github.com/burdettadam/darling/blob/6c29ae62905a700b809e3c4b01209342f49c6643/tools/upstream-sudo/DIRECTORY-LOADER-REFUSAL-2026-12-12.md) remains the baseline.

## Runtime source

The tested [root runtime `77c521f9b3a1018fda63bc90bd23eb0c28c4159d`](https://github.com/burdettadam/darling/commit/77c521f9b3a1018fda63bc90bd23eb0c28c4159d) has tree `ed404672b2b2794bfc7abd700efabf6cf9e542a9` and parent `6c29ae62905a700b809e3c4b01209342f49c6643`. It changes only the Server gitlink. [Server `9f114dfeb086bceba970937e0ae04de1de71a6f6`](https://github.com/burdettadam/darlingserver/commit/9f114dfeb086bceba970937e0ae04de1de71a6f6), tree `04ab5afdaf791bdbd816ae25a62dfd2d4bad2334`, contains six changed files. All other component pins and the existing workflow remain unchanged. This Markdown checkpoint is separate from the tested runtime.

## Delivered behavior

[`readonlyFilesystemPrepareExec`](https://github.com/burdettadam/darlingserver/blob/9f114dfeb086bceba970937e0ae04de1de71a6f6/src/process-readonly-filesystem.cpp) now uses the existing retained `BlockingSubmission`. One stateless publication checker serves accepted work and a refused caller. Refusal retains moved inputs through the locked recheck, returns an established invalid-selection status, or preserves the compatibility exception for a current selection. It cannot read an uninvoked callback's default result.

Accepted cancellation observation, resolver and authority preparation, native-error precedence, descriptor capture, PreparedExec publication and unlocked release retain their existing order. The completed-result/publication tail is byte-identical. No core API, guest refusal errno, production seal or startup authority was added.

## Completed validation

| Evidence | Result |
| --- | --- |
| Immutable old PrepareExec body with new controls | 28/43; 15 expected failures |
| Candidate with the same ordered controls | 43/43 |
| Complete local Process runner | 625/625 + 71/71 + 43/43 |
| Actual changed production translation unit | Baseline and candidate syntax passed |
| Added CMake target and exact CTest | 1/1; 43/43 controls |

The companion executes the actual extracted consumer, real resolver and development-authority refusal. Selection/publication status are modeled, and the shared Thread adapter is synchronous. Successful immutable-image preparation and final publication remain **UNREACHED**. The unchanged success tail and unconditional accepted cancellation observation have source evidence; these controls do not dynamically establish either. The failed initial compile, initial CMake layout failure and old-body failures remain retained.

[Run 49009622303, attempt 1](https://github.com/burdettadam/darling/actions/runs/49009622303) passed. [Ordinary job 150745350642](https://github.com/burdettadam/darling/actions/runs/49009622303/job/150745350642) ran 32 shared focused groups; [inverse job 150745350896](https://github.com/burdettadam/darling/actions/runs/49009622303/job/150745350896) reused that gate. Both independently built the production core with `stubs: false`, ran both native message CTests, and passed their expected VM cases and cleanup: 5 ordinary plus 4 inverse. The existing Process group retained all 43 new assertions and their explicit UNREACHED statement, alongside the 625/625 and 71/71 suite summaries.

Nine complete printed report/result groups per profile and the full available decoded logs are retained. Native-report middles and full binary inventories remain unavailable. Unchanged VM cases provide integration regression; they do not identify positive PrepareExec execution or broaden the historical sudo ledger.

## Next work

Five Process sites now use `submitBlocking`; seven typed compatibility sites remain. The retained `review/next-consumer-milestone.md` proposes only [initial-image capture inside `_attachStartupFilesystem`](https://github.com/burdettadam/darlingserver/blob/9f114dfeb086bceba970937e0ae04de1de71a6f6/src/process-startup-filesystem.cpp). Preserve its pre-lock cancellation snapshot, invalid-status precedence, moved owners and completion-only recovery. Replacement capture, ExecStartup and memory-query/protection consumers retain separate contracts. The plan is architecture work; no next-consumer implementation or new qualification is claimed.

Provenance: AI-assisted changes using project-owned source and existing contracts; no restricted implementation material was used.
