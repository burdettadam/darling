# Initial-image capture retained refusal

**Initial-image capture now retains its selected owners through a refused blocking submission. The focused comparison improves from 15/27 to 27/27; both hosted profiles passed at the exact runtime below. Production activation and restricted startup remain OFF; full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.** That historical candidate-18 ledger contains 24 qualification gates; these component assertions do not rescore it.

## Source and change

The published [root runtime `ffa691e78cd5a116c2f00c914b8c8904e7d7cfa7`](https://github.com/burdettadam/darling/commit/ffa691e78cd5a116c2f00c914b8c8904e7d7cfa7), tree `77d41a804e7225bf75b0683d011543793eef1cc5`, changes only the Server gitlink relative to [v44 reporting parent `ca13fe38f0f942990884b219f59021882a68e157`](https://github.com/burdettadam/darling/commit/ca13fe38f0f942990884b219f59021882a68e157). It selects [Server `a40f668eb191ab48e357b85016f9eabe9e14aa91`](https://github.com/burdettadam/darlingserver/commit/a40f668eb191ab48e357b85016f9eabe9e14aa91), tree `6372bb561334e278c841e10c49a1b72365749082`, based on `9f114dfeb086bceba970937e0ae04de1de71a6f6`. Other component pins and the hosted workflow remain unchanged. This report is separate from that runtime.

The production change is confined to initial capture inside [`Process::_attachStartupFilesystem`](https://github.com/burdettadam/darlingserver/blob/a40f668eb191ab48e357b85016f9eabe9e14aa91/src/process-startup-filesystem.cpp). Five accompanying files add the focused companion, extractor, runner/CMake wiring and documentation.

The existing submission owner retains the Process, Thread, filesystem candidate, capture and native lifetime while a refused caller rechecks selection. It returns an established invalid-selection status or preserves the compatibility exception for a current selection. Cancellation alone creates no refusal errno. Uninvoked default fields cannot become callback results.

Accepted work still snapshots cancellation before acquiring Process/Thread locks, then checks admission, Thread identity, exec/image sequences and lifetime-owner equality before applying its existing cancellation mask. Both checkpoints, native-error precedence and narrow allocation/system-error translations remain unchanged. Only completion permits result reads and owner recovery. The entire suffix beginning at `if (result->error)` remains byte-identical, including later child checks, replacement binding, attachment publication and startup-reference clearing. No core API, capture protocol, startup authority or production sealing changed.

## Local evidence

| Check | Recorded result |
| --- | --- |
| Immutable old block with the final new controls | 15/27; 12 expected refusal failures |
| Candidate with identical ordered controls | 27/27 |
| Actual production translation-unit syntax | Baseline and candidate passed |
| Added CMake target and exact CTest | 1/1 test; 27/27 assertions |
| Full Process runner, once | 625/625 + 71/71 + 43/43 + 27/27 |

Both focused attempts preserve identical ordered labels, stable pre/post inputs and 99 matching common input hashes. The old run is an **old-body/new-controls composition**, not an unchanged historical suite. Its failures remain retained. CMake used a byte-identical snapshot with the existing normal source layout; configure, target build and exact CTest passed on their first attempt. The complete runner retained 2,673 stable source inputs. Independent production and companion review found no concrete blocker within scope.

The [companion](https://github.com/burdettadam/darlingserver/blob/a40f668eb191ab48e357b85016f9eabe9e14aa91/tests/host/process_initial_capture_test.cpp) compiles the exact work/checker/submission/exception block and actual native-status helper. Process/Thread, admission, thread matching, capture outcomes and the candidate-to-channel ownership edge are explicit models. Empty ProcessState, cancellation domains, native pipe identity and descriptors are actual retained objects; the shared Thread adapter executes synchronously.

Controls cover combined status precedence, ownership through the locked refusal check, release after unlocking, cancellation arriving at native lock acquisition, native-error precedence and exception behavior. Modeled completion recovers Thread/candidate owners while leaving the image absent. **Real capture transport and complete attachment are UNREACHED locally.** These controls neither saturate activity counters nor exercise native microthread scheduling.

## Hosted evidence

[Run 49018416252, attempt 1](https://github.com/burdettadam/darling/actions/runs/49018416252) passed. [Ordinary job 150773956857](https://github.com/burdettadam/darling/actions/runs/49018416252/job/150773956857) ran 32 shared focused groups; [inverse job 150773956771](https://github.com/burdettadam/darling/actions/runs/49018416252/job/150773956771) reused that gate. Both independently built the production core with `stubs: false`, passed 2/2 native message CTests and completed their expected VM cases and cleanup: 5/5 ordinary and 4/4 inverse, including expected signing refusals. The hosted Process group retains all 27 new assertions and the local UNREACHED statement. Profile audits accepted 119 and 74 checks; the initial-capture supplement accepted 47, with no issues.

The nine cases retain nine initial-owner observations at image sequence zero. The [observer](https://github.com/burdettadam/darlingserver/blob/a40f668eb191ab48e357b85016f9eabe9e14aa91/tests/host/retained-image-memory-fixture.hpp) reads the actual published Process owner and inspects its native descriptor; the [native fixture](https://github.com/burdettadam/darling/blob/ffa691e78cd5a116c2f00c914b8c8904e7d7cfa7/tools/upstream-sudo/initial-macho/initial_macho_test.cpp) does not inject it. Joined with the reviewed initial publisher and executed source-bound validators, these observations support actual initial capture, completed recovery and attachment publication by **source/dataflow inference**. They are not a callback-invocation count or direct proof of startup-reference clearing or destruction timing. Hosted refused submission remains unexercised.

Full available decoded logs and nine complete printed groups per profile are retained. Native-report middles, complete handoff aggregates and full binary inventories remain unavailable; deeper joins rely on executed source-bound validators rather than offline replay.

## Next bounded work

Six Process consumers now use `submitBlocking`; six typed compatibility sites remain. The next reviewed candidate is replacement capture in [`Process::beginExecReplacement`](https://github.com/burdettadam/darlingserver/blob/a40f668eb191ab48e357b85016f9eabe9e14aa91/src/process.cpp). Preserve its separately ordered checker, already-selected native image, moved owners and prepared kernel cleanup lane. Retention grants no predecessor resumption or retry authority. ExecStartup and four memory consumers remain separate; this next step is planned, not implemented here.

Provenance: AI-assisted implementation and review using project-owned source and existing contracts. No restricted implementation material was used.
