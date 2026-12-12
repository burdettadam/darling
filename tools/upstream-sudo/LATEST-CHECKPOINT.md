# Latest sudo development checkpoint

**Retained refused submission is implemented, and both read-delivery helpers now preserve their selected owners through refusal handling. Hosted validation passed: 32 shared focused groups, two production builds, both native message tests in each profile, and all five ordinary plus four inverse cases. Production activation and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read the [refused-submission record](REFUSED-SUBMISSION-2026-12-12.md) for the ownership contract, validation and evidence limits. The preceding [stable image callback accounting record](IMAGE-LIFETIME-2026-12-12.md) remains available with the earlier [inverse lifetime foundation](INVERSE-LIFETIME-2026-12-12.md), [native deallocation](NATIVE-DEALLOCATION-2026-12-11.md) and [upstream synchronization](UPSTREAM-SYNC-2026-12-11.md) records.

## Runtime source

Use `work/sudo-managed-exec` on `burdettadam/darling`. The implementation runtime is [8257ea356f4495576533bcf7a2bb7e33222b69c3](https://github.com/burdettadam/darling/commit/8257ea356f4495576533bcf7a2bb7e33222b69c3), tree `688d371c9149ec541f435d3f4bf5c402a7c689e0`, extending reporting checkpoint `68ce4f81455f5f9e1b1bfbfc67b33a75438542f1`. It changes only the Server gitlink. This documentation-only checkpoint is separate from the tested runtime.

| Component | Commit |
| --- | --- |
| Server | `31997fa83b3affad1b56df99690f68e8d026bbd7` |
| XNU | `cbe353c67b2b6bb9f2829d68db0a7984a917bc3f` |
| dyld | `64b0df92d6844e12d9a59480d2315052098454db` |
| Libc | `17773d855960ebfc35169fadb7060c89c46037fa` |
| Libinfo | `754c0b57b1b9c06a037478efa8fb15a8e51499e4` |
| Libutil | `423b1cc3da30228714511ba1deca8d228401a697` |
| Certificates | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| liblzma | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

Server branch `work/sudo-refused-submission-20261212` contains the implementation. Earlier development branches remain preserved. PR #2831's `fix/sudo-command-listing-path-iteration` branch remains at `e90c7efd507719a14f83a31f6870991bb04a01ad`. This increment opens no upstream PR.

## Delivered behavior

`BlockingSubmission` distinguishes completed callbacks from pre-invocation domain refusal and retains the callable/control/captures in either outcome. Refusal registers, queues and suspends nothing. Ancestor reservations roll back; unsubmitted queue/wake owners release after unlocking. The returned owner must be released before another suspension.

Both read helpers share their exact authoritative publication checks between accepted callbacks and refused callers. On refusal, invalid selections preserve existing status precedence, bytes, transfer count and cursor. Current or cancellation-only selections preserve the compatibility exception; no guest errno is invented. Accepted partial delivery and cancellation observation are unchanged. Allocation, origin/stack, identifier and callback failures remain exceptions. No production seal caller or wait/drain was added.

## Completed validation

Local blocking-offload controls passed 18 groups, compared with 15 on the original baseline. The immutable open-description baseline passed 640/640. New controls with the candidate outcome/adapter but old read bodies produced **34 expected failures: 652/686 passed**. Candidate read bodies passed **686/686**, preserving all original controls. Actual Thread and read-delivery source passed syntax checks before and after against project headers, with stable inputs.

These are plain GCC controls. The read fixture's native-worker seam does not establish actual scheduler behavior; the blocking fixture uses real extracted Thread bodies with documented stand-ins. Exhausted-outcome conversion does not test the domain's activity limit. Initial setup/compiler failures and their corrections remain retained.

[Run 48994725759, attempt 1](https://github.com/burdettadam/darling/actions/runs/48994725759) completed successfully at this exact runtime. All 32 shared focused groups passed. Both profiles independently built the production core with `stubs: false`, executed both native message CTests, and completed their expected VM cases with cleanup: five ordinary and four inverse.

Ordinary replacement retained predecessor native frees before guest resume and current-context survival. Inverse retained predecessor references through successor exit, observed current then predecessor paired frees, and separately observed C++ weak expiration. All required inverse controls passed; broader retirement/reset qualification flags remain false. Combined phase observations do not establish individual free timestamps or order within a pair.

Nine complete printed report/result groups per profile, all case projections and the complete available decoded logs are retained. Native-report middles remain omitted. The detailed record separates declared source-map verification and source-bound live validation from unavailable full inventories and binary evidence. Existing bounds and cases are unchanged.

The previous image-accounting runtime `fcb6135934c6607299b65d66fadddeb598567341` passed [run 48987124843](https://github.com/burdettadam/darling/actions/runs/48987124843). Earlier failures and canceled attempts remain preserved.

## Qualification and next work

Production activation and restricted startup remain **OFF**; the full-sudo ledger remains **9 passed / 10 failed / 5 not run**. Ten typed consumers still use the compatibility wrapper. Directory and loader-path delivery are next. Before production sealing, define the still-current refusal contract and prove failed-handoff recovery with exact image/attempt/recipient joins. Cancellation acknowledgement does not prove callback completion or predecessor resumption. Broader native retirement, selected-fork and application/privilege qualification remain separate.

Provenance: AI-assisted work using project-owned source and existing contracts; no restricted implementation material was used.
