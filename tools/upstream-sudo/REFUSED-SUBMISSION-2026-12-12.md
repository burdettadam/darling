# Retained refused submissions and read delivery — 2026-12-12

**The internal submission boundary now preserves ownership when a domain refuses work, and both read-delivery helpers use that outcome.** This is preparatory lifecycle work. Production sealing and activation remain off; the historical full unmodified-sudo ledger remains **NOT_QUALIFIED: 9 passed, 10 failed, 5 not run**.

The implementation is [Server `31997fa83b3affad1b56df99690f68e8d026bbd7`](https://github.com/burdettadam/darlingserver/commit/31997fa83b3affad1b56df99690f68e8d026bbd7), selected by [root runtime `8257ea356f4495576533bcf7a2bb7e33222b69c3`](https://github.com/burdettadam/darling/commit/8257ea356f4495576533bcf7a2bb7e33222b69c3). The Server baseline is [the preceding image-lifetime checkpoint `4892354`](https://github.com/burdettadam/darlingserver/commit/4892354235180329b2dcea62e228e77542724e91). The root runtime change selects the new Server gitlink. The reporting checkpoint changes Markdown only and remains distinct from this tested runtime.

## Submission contract and ownership

[`BlockingSubmission`](https://github.com/burdettadam/darlingserver/blob/31997fa83b3affad1b56df99690f68e8d026bbd7/internal-include/darlingserver/blocking-work.hpp) is a move-only owner with two outcomes: the callback completed, or domain admission refused before invocation. Sealed and exhausted domains return the latter outcome while retaining the callable, control and moved captures. A caller can therefore recheck its selected operation without dereferencing freed results or treating an untouched zero initializer as success.

`completion()` transfers ownership only after accepted completion. A consumed outcome cannot yield an empty successful completion. Refused conversion preserves the existing `logic_error` for a sealed domain and `overflow_error` for exhausted activity. Existing `runBlocking` callers keep this throwing interface. Allocation, invalid origin or stack, exhausted Thread identifiers and callback exceptions remain exceptions; the submission API is not generally `noexcept`.

The [Thread path](https://github.com/burdettadam/darlingserver/blob/31997fa83b3affad1b56df99690f68e8d026bbd7/src/thread.cpp) preserves preparation before enrollment. Refusal attaches no accepted work, queues no callback, suspends no caller and emits no callback-completion event. Child refusal rolls back temporary ancestor reservations while preserving unrelated enrolled activity. The asynchronous refusal path unlocks before releasing the unsubmitted queue entry and prepared wake, then returns the retained callable owner. That owner must be released before another microthread suspension.

Accepted callbacks still finish accounting only after return or throw. Cancellation remains independent: it neither completes a callback nor changes the counted lifetime. An idle or sealed domain still supplies no native-destruction, publication or whole-image-quiescence authority.

## Two read-delivery conversions

The [scalar and vector/positioned helpers](https://github.com/burdettadam/darlingserver/blob/31997fa83b3affad1b56df99690f68e8d026bbd7/src/process-read-delivery.cpp) now use `submitBlocking`. Each shares a stateless publication checker between its accepted callback and refused caller. The checker takes references; it leaves no additional capture owners on the discardable caller stack. The submission retains the Process, operation, image and captured descriptor throughout the refused recheck.

Already-invalid selections retain the exact [existing publication status and precedence](https://github.com/burdettadam/darlingserver/blob/31997fa83b3affad1b56df99690f68e8d026bbd7/src/process-filesystem.cpp), including Process death, pending exec, changed admission/image and retired Thread. The vector path also rechecks the selected published image owner. Refusal preserves destination bytes, output count and cursor. Captures are destroyed after the checker releases its locks.

A still-current selection takes the compatibility exception path because no guest errno has been established for domain refusal. Cancellation alone supplies no new status. Accepted callbacks preserve cancellation-observation order as well as error precedence. Their actual partial-delivery and cursor-commit rules are unchanged, including positive vector progress followed by a later fault or retirement.

## Local validation and preserved failures

| Control | Baseline or comparison | Candidate |
|---|---:|---:|
| Actual extracted blocking-offload bodies and real queue | 15 groups passed | 18 groups passed |
| Immutable original open-description suite | 640/640 | Included below |
| New read controls and outcome/adapter with old read bodies | 652/686; 34 expected failures | 686/686 |
| Actual `thread.cpp` and `process-read-delivery.cpp` syntax against project headers | Both passed | Both passed |

The blocking controls use GCC 14.2 with the single-worker queue and no sanitizer because they switch real stacks. They cover retained refusal in ordinary synchronous, interrupt-disabled and prepared asynchronous execution; absent registration, wake and suspension; capture release after unlocking; ancestor rollback; accepted result transfer; and callback exceptions. The exhausted-outcome control constructs that outcome to test ownership and exception conversion. It does not reach the domain's activity limit. The inherited GCC multiworker host-lock failure was not repeatedly retried; local Clang is unavailable. [Control scope](https://github.com/burdettadam/darlingserver/blob/31997fa83b3affad1b56df99690f68e8d026bbd7/tests/blocking-offload.md).

The 46 new read assertions cover scalar, vector and positioned paths across two handle profiles. Their before comparison deliberately combines the candidate outcome, truthful enrollment adapter and controls with old production read bodies. The original adapter did not enroll domains. All 640 original assertion labels remain, and the same 686 labels run before and after. Final inputs remained unchanged and match the published candidate. These are plain GCC component controls; their native-worker seam does not model `std::thread` launch failure or actual microthread scheduling. [Read-control scope](https://github.com/burdettadam/darlingserver/blob/31997fa83b3affad1b56df99690f68e8d026bbd7/tests/open-file-description.md).

Retained evidence includes the first baseline whose header changed during compilation, the successful immutable baseline repeat, a snapshot-copy symlink failure before test execution, and both initial compiler failures from a test accessing a private operation field. The fixture correction uses the existing Process domain and real selector; it exposes no production field. Review also corrected cancellation-observation ordering before final validation. Actual-source syntax checks used project headers and source-generated inputs with stable hashes; they establish syntax, not linking or guest execution.

## Completed hosted validation

[Run 48994725759, attempt 1](https://github.com/burdettadam/darling/actions/runs/48994725759) completed successfully at the exact runtime above. The existing workflow, two profiles, native cases, environment and transport bounds were unchanged.

| Gate | Ordinary profile | Inverse profile |
| --- | --- | --- |
| Job | [150697140272](https://github.com/burdettadam/darling/actions/runs/48994725759/job/150697140272) | [150697140689](https://github.com/burdettadam/darling/actions/runs/48994725759/job/150697140689) |
| Shared focused controls | 32 groups passed | Intentionally run once in ordinary |
| Actual production core, `stubs: false` | Built | Built independently |
| Native message CTests | Both executed and passed | Both executed and passed |
| Ordered VM cases | 5/5 expected results | 4/4 expected results |

The two exact native CTest names are `darlingserver_message_recv_reuse` and `darlingserver_message_send_stall`: four executions of two tests across the profiles. Ordinary retained signed execution, unsigned/tampered refusal, ordinary replacement and replacement with stderr closed. Its recorded child wait statuses were `0, 256, 256, 0, 0`. Inverse retained the first three cases and inverse lifetime, with statuses `0, 256, 256, 0`. Every required case cleanup observation passed.

Both ordinary replacement cases first observed the exact predecessor Task/Thread pair freed at `before-guest-resume`, with the selected current context surviving. Inverse retained predecessor references through successor exit, first observed the current native pair freed at `after-guest-exit`, then observed the predecessor pair at `after-current-free`; C++ Process/Thread weak expiration was separate. All 18 required inverse controls passed. These are combined pair observations, not individual allocator-return timestamps or Task-versus-Thread ordering. Broader retirement/reset flags remain false.

### Retained evidence and limits

Nine byte-complete printed report/result groups per profile and every bounded case projection were recovered from the complete available decoded job logs. The native report itself was printed only as head and tail excerpts; its middle was not recovered or reconstructed. The hosted open-description excerpt retains its final 32 KiB, including the 686/686 result and one complete set of 23 distinct new refusal labels. Both handle-profile sets, comprising all 46 new assertions, are retained in the local before/after logs.

| Measurement | Ordinary | Inverse |
| --- | ---: | ---: |
| Complete available decoded job log | 1,496,912 bytes | 1,169,479 bytes |
| Reported native body | 269,780 bytes | 258,188 bytes |
| Printed native head plus tail | 65,536 bytes | 65,536 bytes |
| Unavailable native middle | 204,244 bytes | 192,652 bytes |
| Initial result / limit | 41,037 / 49,152 bytes | 29,503 / 32,768 bytes |
| Namespace producer / limit | 253,584 / 256,000 bytes | 241,992 / 256,000 bytes |
| Namespace pipe / limit | 253,584 / 262,144 bytes | 241,992 / 262,144 bytes |

The ordinary producer has 2,416 bytes of headroom; the inverse producer has 14,008. Initial-result headroom is 8,115 and 3,265 bytes respectively. Producer output and pipe capture agree; the later parent diagnostic adds 24 bytes. No output limit was raised.

Both profiles' declared 87-file root and 122-file Server source maps match immutable Git blobs. Those maps are not complete runtime or binary inventories. Each profile also retained the identical 3,741-byte allocator-link projection, SHA256 `c95c5d1a9550a6a349dd3f1418ce7515a615ee7dbaf55c055c2c263d696e7772`. Full build inventories, original ELF/object bytes and inspection-output bodies remain unavailable. Generated-input, object membership and built-to-package joins are source-bound live validation, not offline binary reproduction; built and packaged identities remain distinct.

The new refusal assertions are focused host/component controls. The existing real VM cases provide integration regressions without introducing production sealing. This run does not rescore the historical unmodified-sudo ledger.

## Remaining work and provenance

Ten typed consumers still use the compatibility wrapper. Directory and loader-path delivery are the next bounded conversions. Failed-exec recovery, exact image/attempt/recipient joins and a still-current guest refusal contract remain separate gates before any production seal caller. No blanket drain, new guest errno, teardown authority, startup activation or sudo qualification follows from this increment.

This work is AI-assisted, based on project-owned implementation, existing contracts and focused controls. No restricted implementation material was used. Development remains on the user's forks; no upstream PR was opened, and the existing PR #2831 branch was preserved.
