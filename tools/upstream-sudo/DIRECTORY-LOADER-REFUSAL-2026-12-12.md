# Directory and loader-path refused submissions — 2026-12-12

**The directory and loader-path consumers now use the retained refusal outcome introduced in the preceding milestone.** Existing delivery semantics and compatibility exceptions remain intact. Production activation and restricted startup remain off; the historical unmodified-sudo ledger remains **NOT_QUALIFIED: 9 passed, 10 failed, 5 not run**.

The implementation is [Server `c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f`](https://github.com/burdettadam/darlingserver/commit/c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f), tree `c86baab50d58fd090ac5a225dc0692a2162e3f1a`, extending Server `31997fa83b3affad1b56df99690f68e8d026bbd7`. The tested [root runtime `38d1691a09fc1ced051834b8a660a9a021d637fd`](https://github.com/burdettadam/darling/commit/38d1691a09fc1ced051834b8a660a9a021d637fd) selects that gitlink. Its parent is the previous reporting checkpoint `81c9218e208859affad4cf2d077f890637284818`. This reporting checkpoint changes Markdown only and is distinct from the runtime.

## Consumer behavior

The [directory helper](https://github.com/burdettadam/darlingserver/blob/c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f/src/process-directory-delivery.cpp) and [loader-path method](https://github.com/burdettadam/darlingserver/blob/c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f/src/process-readonly-filesystem.cpp) each share one stateless authoritative checker between their accepted callback and refused caller. The existing `BlockingSubmission` retains callable, Process, operation and selected captures through the recheck. Process and Thread locks are released before the refused outcome retires its owners. There is no extra owning checker capture on a discardable caller stack.

Only an actual returned refused outcome takes this path. Earlier allocation, origin, stack or other preparation exceptions keep their existing behavior. A still-current selection, including cancellation alone, preserves the compatibility exception. No guest errno is invented, and an uninvoked callback's default result cannot become success. Accepted cancellation observation remains after authoritative checks even if an earlier status has already failed.

Directory refusal preserves records, base cookie, caller output count and nonzero directory position. Accepted callbacks preserve the prior prepare, record delivery, base-cookie delivery and commit sequence. The accepted body is byte-identical after renaming its checker calls. A later base-cookie failure may leave already-written records visible; position and count remain uncommitted. This work does not introduce rollback of accepted partial effects.

Loader refusal retains the moved path and selected image and writes nothing. Validation, capacity truncation, the terminating NUL, exact-length success, native error propagation and short-write `EFAULT` remain unchanged. The method still has no local catch-all or submission exception translation.

## Focused comparisons

| Control | Old implementation or baseline | Candidate |
| --- | ---: | ---: |
| Immutable full directory suite | 686/686 | All original assertions retained |
| Directory suite with new controls | 690/708; 18 expected failures | 708/708 |
| Extracted loader method with identical new controls | 56/71; 15 expected failures | 71/71 |
| Final source-bound loader repeats | 56/71 | 71/71 |
| Full Process runner | Existing suite retained | 625/625 plus loader 71/71 |
| New CMake target and exact-name CTest | New registration | 1/1, loader 71/71 |
| Actual changed production files against project headers | Both syntax checks passed | Both syntax checks passed |

The directory comparison uses immutable full source snapshots. The loader before composition uses the immutable old body and native sources with the new companion; its candidate uses the live owned tree, with final pre/post hashes proving stability. Both comparisons preserve identical ordered assertion labels. These local checks use GCC 14.2 without sanitizers. The complete Process runner took 65.002 seconds, below the existing 180-second hosted budget.

Directory controls add 11 cases under each of Export and IdentityOnly, for 22 assertions. They cover current and cancellation-only compatibility exceptions, authoritative invalidation and precedence, untouched output and position, absent worker/delivery starts, and final unlocked owner release. The ordinary development fixture dynamically reaches unpublished-owner `EOPNOTSUPP`; the later exact published-image-pointer `ESTALE` branch is source-reviewed only. Retention inside the locked recheck is source-proven, while these controls dynamically observe final release.

The handle-independent loader companion extracts the entire actual method and cancellation mask on every build, rejecting ambiguous boundaries. It reuses unchanged Process declarations and the v42 Thread adapter, actual operation/image owners, real FD retirement and native memory writes. Its readonly selector, selected-exec admission and publication statuses are explicit model seams. It observes moved-path and operation ownership during the recheck, no callback/write after refusal, and unlocked retirement. Accepted controls include full/truncated/maximal paths, NUL termination, real partial and unmapped-memory faults, separately labeled injected native errors, and exception propagation.

The companion does not establish selected startup authority, memory permissions or real microthread scheduling. Sealed refusal is exercised directly. Earlier exhausted-outcome evidence constructs the outcome to test ownership/conversion; it does not saturate a real activity counter. Existing core controls remain responsible for actual extracted Thread preparation, enrollment, queue and suspension behavior.

Two setup attempts remain retained: the directory baseline compiled but lacked the standalone publisher configuration, and the loader's first timing command could not find `/usr/bin/time` before compilation. Corrected runs use the actual publisher root and shell timing builtin. Review tightened source binding and exhausted-outcome wording; the two short loader comparisons were repeated with final source hashes. No failed behavioral control was removed or weakened.

## Hosted integration

[Run 49005158371, attempt 1](https://github.com/burdettadam/darling/actions/runs/49005158371) completed successfully. The workflow, profiles, cases, environment, production build paths and output bounds are unchanged.

| Gate | Ordinary | Inverse |
| --- | --- | --- |
| Job | [150730903407](https://github.com/burdettadam/darling/actions/runs/49005158371/job/150730903407) | [150730903782](https://github.com/burdettadam/darling/actions/runs/49005158371/job/150730903782) |
| Shared focused controls | 32 groups passed | Intentionally shared from ordinary |
| Actual production core | Built, `stubs: false` | Independently built, `stubs: false` |
| Native message CTests | Both passed | Both passed |
| Ordered VM cases and cleanup | 5/5 expected | 4/4 expected |

The exact native test names are `darlingserver_message_recv_reuse` and `darlingserver_message_send_stall`, giving four executions of two tests. Ordinary child wait statuses were `0, 256, 256, 0, 0`; inverse statuses were `0, 256, 256, 0`. The unsigned and tampered refusal cases are expected failures of execution, not failed validation cases.

Ordinary retained predecessor Task/Thread frees at the first combined `before-guest-resume` observation and survival of the current context. Inverse retained predecessor references through successor exit, first observed current paired frees at `after-guest-exit`, then predecessor paired frees at `after-current-free`. C++ weak expiration is recorded separately. All required inverse controls passed; broader retirement/reset flags remain false. These phases do not establish individual allocator-return timestamps or order within a pair.

## Retained evidence

Nine byte-complete printed report/result groups per profile and every case projection are retained alongside each full available decoded job log. The independent audits bind run, attempt, job, root tree/parent, selected component checkout rows, source maps, production build, cases, cleanup and output limits. A separate consumer audit binds all nine changed files to reviewed/frozen/published Git blobs and checks the exact hosted focused-group output.

The directory hosted tail retains one complete 11-assertion refusal set and the 708/708 suite result; both handle-profile sets are present in the full local logs. The loader executes last in the existing Process group, retaining its complete ordered 71-assertion report plus the 625/625 Process result. The new consumer controls remain component evidence; unchanged actual VM cases provide integration regressions without production sealing.

| Measurement | Ordinary | Inverse |
| --- | ---: | ---: |
| Full available decoded job log | 1,495,653 bytes | 1,169,205 bytes |
| Reported native body | 269,743 bytes | 258,203 bytes |
| Printed native head plus tail | 65,536 bytes | 65,536 bytes |
| Unavailable native middle | 204,207 bytes | 192,667 bytes |
| Initial result / limit | 41,041 / 49,152 | 29,500 / 32,768 |
| Namespace producer / limit | 253,547 / 256,000 | 242,007 / 256,000 |
| Namespace pipe / limit | 253,547 / 262,144 | 242,007 / 262,144 |

Producer headroom is 2,453 bytes ordinary and 13,993 inverse; initial-result headroom is 8,111 and 3,268. Producer output and pipe capture agree, with the later parent diagnostic accounted separately. No omitted native body or full initial aggregate is reconstructed.

Both profiles' declared 87-file root and 122-file Server source maps match immutable Git blobs. They are not complete runtime or binary inventories. Full build inventories, original ELF/object bytes and inspection-output bodies remain unavailable. Allocator-link projections and live generated-input/object/package joins are retained at their actual scope; deeper source-bound validation is not offline binary reproduction. Built and packaged identities remain distinct.

## Remaining gates

Eight typed Process consumer sites still use `runBlocking` compatibility conversion. The next bounded task is `readonlyFilesystemPrepareExec`, preserving path/operation/image ownership and publishing its FD, size and prepared-exec state only after actual completion. Initial and replacement capture, exec-startup and memory-query/protection consumers need separate result and cleanup analysis.

Production sealing also needs a still-current guest refusal contract and failed-handoff recovery with exact image/attempt/recipient joins. Cancellation acknowledgement is not completion or proof of predecessor resumption. This increment supplies no blanket drain, teardown authority, selected-fork qualification, application/privilege qualification, startup activation or full-sudo rescore.

Provenance: AI-assisted implementation and review based on project-owned source and existing contracts. No restricted implementation material was used. Development remains on the user's forks; no upstream PR was opened, and PR #2831's branch was preserved.
