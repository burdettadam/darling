# Latest sudo development checkpoint

**All twelve inventoried typed Process blocking consumers now retain their work through refused-submission checks. This batch completes replacement capture, ExecStartup and four memory consumers. Production activation and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.** The historical candidate-18 result comprises 24 qualification gates, not component assertions.

Read the [combined consumer record](RETAINED-PROCESS-CONSUMERS-2026-12-12.md) for implementation, comparisons and limits. The [initial-capture record](https://github.com/burdettadam/darling/blob/44010df10df9f53578a2ebff83618626aef5b159/tools/upstream-sudo/INITIAL-CAPTURE-REFUSAL-2026-12-12.md) is the preceding checkpoint.

## Runtime and behavior

[Root runtime `5bfe5e89a7e0db250c84f5085767afdb4cb1da26`](https://github.com/burdettadam/darling/commit/5bfe5e89a7e0db250c84f5085767afdb4cb1da26) changes only the Server gitlink from `44010df10df9f53578a2ebff83618626aef5b159`, selecting [Server `0db4912566b86118bade02121c5dad9b09b509bb`](https://github.com/burdettadam/darlingserver/commit/0db4912566b86118bade02121c5dad9b09b509bb). Other pins and the workflow are unchanged. This report is separate from the tested runtime.

Refusal retains selected owners through existing checks. Invalid selections return established results; current selections preserve the compatibility exception. Completion is required for callback results and owner recovery. Replacement cleanup, ExecStartup phase/supervisor owners, Bind independence and distinct memory results are preserved. Accepted ordering, exceptions and publication are unchanged; no production seal or new refusal errno is introduced.

## Validation and scope

| Same-control comparison | Before → after |
| --- | ---: |
| Replacement capture | 45/55 → 55/55 |
| ExecStartup | 18/31 → 31/31 |
| Four memory consumers, UBSan | 62/94 → 94/94 |

The 55 expected old-body failures remain retained. Identical controls compare frozen bodies with stable inputs.

Combined validation passes: **797/797** Process controls (625 + 71 + 43 + 27 +
31), **289/289** exec controls, **94/94** memory controls, baseline/candidate
production syntax and **2/2** registered CMake tests. All three suites retain
2,677 stable source inputs.

[Run 49023933018](https://github.com/burdettadam/darling/actions/runs/49023933018), attempt 1, passed both profiles; audits accepted 119/74 checks and 38 supplemental checks. Hosted logs retain all 289 exec, 94 memory and 55/31/94 component labels, plus 382/797 Process labels and all suite summaries; 415 earlier labels were truncated. `process.cpp` is absent from retained source maps; its native build link relies on exact build references and executed source-bound validators. Full native inventories/report bodies remain unavailable. Detailed job links and evidence limits are in the combined record.

Capture/startup controls combine actual owners and descriptor work with explicit admission/capture/task models; final credential publication refuses. Memory controls query native mappings, with modeled outgoing protection. Production admission, replacement transport, scheduling and final publication remain **UNREACHED locally** where modeled. Component sealed-refusal controls do not qualify native service refusal.

## Next work

Next, join one current replacement refusal through actual RPC dispatch and terminal loader failure, verifying exact-attempt cleanup and no partial completion. Production sealing stays off. This addresses the post-native-exec handoff gap; predecessor recovery and any production current-selection refusal policy remain separate.

Provenance: AI-assisted work using existing project contracts and source; no restricted material was used.
