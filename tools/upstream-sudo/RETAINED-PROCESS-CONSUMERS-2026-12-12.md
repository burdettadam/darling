# Retained submissions across the Process consumers

**This batch converts the six remaining typed Process blocking consumers, completing the twelve-site retained-submission migration. The focused comparisons improve from 45/55 to 55/55 for replacement capture, 18/31 to 31/31 for ExecStartup, and 62/94 to 94/94 for memory operations. Production activation and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.** That historical candidate-18 ledger contains 24 qualification gates; component assertion totals do not rescore it.

## Source and behavior

[Root runtime `5bfe5e89a7e0db250c84f5085767afdb4cb1da26`](https://github.com/burdettadam/darling/commit/5bfe5e89a7e0db250c84f5085767afdb4cb1da26), tree `b6b870bd697bad31be4982eb3d39f953bd8b2c8d`, changes only the Server gitlink from [parent `44010df10df9f53578a2ebff83618626aef5b159`](https://github.com/burdettadam/darling/commit/44010df10df9f53578a2ebff83618626aef5b159). It selects [Server `0db4912566b86118bade02121c5dad9b09b509bb`](https://github.com/burdettadam/darlingserver/commit/0db4912566b86118bade02121c5dad9b09b509bb), tree `eb8b452ed63666ff425c9270f0cacea67b073da4`. Three separable commits contain [ExecStartup](https://github.com/burdettadam/darlingserver/commit/f8e4b19299d3ac851c337f96f6e94d9584879ad5), [memory consumers](https://github.com/burdettadam/darlingserver/commit/43982b8af8a5bfd2508026e9445819d4c359851a) and [replacement capture](https://github.com/burdettadam/darlingserver/commit/0db4912566b86118bade02121c5dad9b09b509bb). Other pins and the workflow are unchanged. This reporting update is separate from the tested runtime.

Following the [initial-capture checkpoint](https://github.com/burdettadam/darling/blob/44010df10df9f53578a2ebff83618626aef5b159/tools/upstream-sudo/INITIAL-CAPTURE-REFUSAL-2026-12-12.md), this increment covers [replacement capture, ExecStartup and four memory consumers](https://github.com/burdettadam/darlingserver/blob/0db4912566b86118bade02121c5dad9b09b509bb/src/process.cpp): residency, region information, next-region lookup and the executable-span protection scan. The twelve-site count is specific to the inventoried Process group.

Each converted caller retains its uninvoked work while rechecking the exact selected state after submission refusal. An invalid selection returns that consumer's existing result. A selection that remains current preserves the submission compatibility exception. Only completed work can supply callback results or recovered owners. Cancellation remains distinct from refusal, completion and ownership release; this batch adds no production sealing or new refusal errno.

Replacement capture keeps its Process/Thread, filesystem, image, lifetime and native-context owners through the refusal check, including prepared cleanup. Its death-before-staleness ordering and accepted cancellation mask are preserved. Native replacement has already occurred at this boundary; retention does not authorize resuming the previous image.

ExecStartup retains the selected attempt and phase, startup, descriptor sample, plan, confirmation, capture and supervisor/lifetime owners. Bind retains its separate child domain. Accepted callbacks still inspect cancellation after locked identity checks; their exception translations and final publication transaction are unchanged.

Memory consumers preserve their different unavailable results: unchanged page counts for residency, existing death/staleness errors for region information and protection, and unavailable zero for next-region lookup. Refusal performs no outgoing protection call; unavailable results do not prove an empty address space. Accepted callbacks and result/protection-call boundaries are unchanged.

## Component evidence

| Consumer group | Immutable old body, final controls | Candidate, same controls |
| --- | ---: | ---: |
| Replacement capture | 45/55 | 55/55 |
| ExecStartup | 18/31 | 31/31 |
| Four memory consumers, established UBSan lane | 62/94 | 94/94 |

The 10, 13 and 32 expected old-body failures are retained. They are failed assertions, not counts of independently diagnosed defects. Each comparison uses identical final controls against frozen [Server `a40f668eb191ab48e357b85016f9eabe9e14aa91`](https://github.com/burdettadam/darlingserver/commit/a40f668eb191ab48e357b85016f9eabe9e14aa91): an **old-body/new-controls composition**, not a complete historical build. Input hashes remained stable. Earlier development/setup attempts are also retained. The exec suite retains its 234 existing assertions alongside 55 capture controls.

The combined source passes the actual production `process.cpp` syntax check,
with the baseline also passing. A fresh CMake build passes both registered
consumer tests, including 31 ExecStartup and 94 memory assertions. The full
Process runner passes **797/797** (625 + 71 + 43 + 27 + 31); the combined
exec-attempts and UBSan memory runs pass **289/289** and **94/94**. All three
suites retain 2,677 unchanged tracked source inputs. Source review confirms the
six intended conversions and unchanged accepted-result/publication boundaries.
The integration wording clarification changes only a test comment.

The [replacement fixture](https://github.com/burdettadam/darlingserver/blob/0db4912566b86118bade02121c5dad9b09b509bb/tests/host/exec_attempts_test.cpp) executes the exact capture block with real descriptors and production submission/domain objects. Already-selected inputs, capture outcomes, native task release and the detached cleanup slot are explicit models. It observes prepared cleanup after unlocking; it does not establish native kernel scheduling or whole replacement admission.

The [ExecStartup companion](https://github.com/burdettadam/darlingserver/blob/0db4912566b86118bade02121c5dad9b09b509bb/tests/host/process_exec_startup_test.cpp) compiles the complete method and helpers unchanged. It performs actual descriptor duplication, metadata inspection, object matching and a bounded cached supervisor observation. The reused own-process memory fixture models an already-completed replacement. Initial admission is modeled; the final credential gate always refuses. A temporary plan may be created by the actual worker and retired without publication. Controlled supervisor rows are not native-slot authority.

The [memory companion](https://github.com/burdettadam/darlingserver/blob/0db4912566b86118bade02121c5dad9b09b509bb/tests/host/process_region_lookup_test.cpp) extracts all four consumers and their selection/query helpers. It reads the test process's actual procfs mappings and residency. Process state and outgoing protection operations remain models, and the fixture does not mutate its mappings through Server. The final comparison uses the established CI UBSan lane; kernel-dependent native lookup controls retain their existing skip rules.

Production selected-startup admission, actual replacement capture, native scheduling and final startup publication remain **UNREACHED locally** where modeled. Domain idle and cancellation do not establish native teardown or image-wide quiescence.

## Hosted integration

[Run 49023933018](https://github.com/burdettadam/darling/actions/runs/49023933018), attempt 1, succeeded in [ordinary job 150791862605](https://github.com/burdettadam/darling/actions/runs/49023933018/job/150791862605) and [inverse job 150791862998](https://github.com/burdettadam/darling/actions/runs/49023933018/job/150791862998). Both `stubs:false` core builds passed two native CTests each; VM outcomes were 5/5 and 4/4, including expected unsigned/tampered signing refusals. Audits accepted 119/74 checks and 38 supplemental checks. Hosted output retains all 289 exec, 94 memory and 55/31/94 component labels, plus 382/797 Process suffix labels and every suite summary; 415 earlier labels were truncated. All 2,677 local test inputs match immutable Git. `process.cpp` is absent from both retained 122-file source maps; its native build link relies on executed source-bound validators and exact build references, with full native inventories and native report bodies unavailable. Component refusals do not qualify native service refusal. The first supplemental audit failed on that assumption; correction required no CI rerun.

## Next bounded milestone

The next increment should join one otherwise-current refused replacement submission to its real RPC and loader failure outcome. The existing internal conversion preserves current-refusal exceptions; the [replacement RPC boundary](https://github.com/burdettadam/darlingserver/blob/0db4912566b86118bade02121c5dad9b09b509bb/src/call.cpp) translates failure, and the [managed replacement loader](https://github.com/burdettadam/darling/blob/5bfe5e89a7e0db250c84f5085767afdb4cb1da26/src/startup/mldr/mldr.c) must exit before guest execution. A bounded ordinary fixture should verify that exact attempt/recipient chain, terminal cleanup and absence of partial completion. Test-only refusal must not become a production seal caller. This would establish the post-native-exec failure contract; pre-exec recovery and any future policy for admitting fresh work remain separate gates. Cancellation acknowledgement alone does not demonstrate predecessor resumption.

Provenance: AI-assisted implementation and review using project-owned source and existing contracts. No restricted implementation material was used.
