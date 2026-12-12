# Latest sudo development checkpoint

**Initial-image capture now retains selected owners through refused-submission status checks. Its focused comparison improves from 15/27 to 27/27; hosted integration passed at the exact runtime below. Production activation and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.** Those historical candidate-18 results are 24 qualification gates, not component assertion totals.

Read the [initial-capture record](INITIAL-CAPTURE-REFUSAL-2026-12-12.md) for implementation, validation and limits. The [v44 PrepareExec report](https://github.com/burdettadam/darling/blob/ca13fe38f0f942990884b219f59021882a68e157/tools/upstream-sudo/PREPARE-EXEC-REFUSAL-2026-12-12.md) remains the preceding checkpoint.

## Runtime and behavior

[Root runtime `ffa691e78cd5a116c2f00c914b8c8904e7d7cfa7`](https://github.com/burdettadam/darling/commit/ffa691e78cd5a116c2f00c914b8c8904e7d7cfa7) changes only the Server gitlink from parent `ca13fe38f0f942990884b219f59021882a68e157`. [Server `a40f668eb191ab48e357b85016f9eabe9e14aa91`](https://github.com/burdettadam/darlingserver/commit/a40f668eb191ab48e357b85016f9eabe9e14aa91) changes one production method plus five test/documentation files. Other pins and the workflow remain unchanged; this report is separate from the tested source.

Initial capture in `_attachStartupFilesystem` shares its existing status checker between accepted work and refused submission. Refusal retains moved owners through the locked check, returns an established invalid-selection status, or preserves the current-selection exception. Completion remains required before result reads and owner recovery. Accepted cancellation ordering, native-error precedence and the complete publication suffix are unchanged. No startup authority or production sealing was added.

## Validation

| Check | Result |
| --- | --- |
| Immutable old block / candidate, same controls | 15/27 → 27/27 |
| Full local Process runner | 625/625 + 71/71 + 43/43 + 27/27 |
| Actual production syntax | Baseline and candidate passed |
| Exact new CMake target/CTest | 1/1; 27/27 assertions |

The 12 expected old-body failures remain retained. Focused inputs match; the full runner's 2,673 source inputs stayed unchanged. The exact extracted block uses explicit admission, thread and capture-outcome models with the shared synchronous Thread adapter. Real initial transport and complete attachment remain **UNREACHED locally**; modeled completion is not successful image publication.

[Run 49018416252, attempt 1](https://github.com/burdettadam/darling/actions/runs/49018416252) passed: 5/5 ordinary and 4/4 inverse expected VM cases, including expected refusals; both production builds used `stubs: false` and passed 2/2 native message CTests. Nine initial-owner observations support actual initial capture, completed recovery and attachment publication through reviewed **source/dataflow inference**, not a callback count. Hosted refused submission remains unexercised. Complete aggregate/binary inventories remain unavailable; deeper joins rely on executed source-bound validators.

## Next work

Six Process consumers now use `submitBlocking`; six remain. The next reviewed increment is replacement capture in `beginExecReplacement`, preserving its distinct checker ordering, completed-owner recovery and prepared kernel cleanup. Native replacement has already occurred there; retention supplies no predecessor-resumption authority. ExecStartup and four memory consumers retain separate contracts.

Provenance: AI-assisted work using project-owned source and existing contracts; no restricted implementation material was used.
