# Native replacement capture refusal — 2026-12-12

**Current replacement-capture refusal is observed through actual ExecCheckin dispatch, a successfully sent error reply, terminal loader exit and exact weak-owner retirement.** The matched ordinary replacement also completes. This is a fixture-only native milestone; production activation and restricted startup remain OFF.

## Source and behavior

Root runtime [`ba13fd0a53aa4995afb67a025beddf4ec9088338`](https://github.com/burdettadam/darling/commit/ba13fd0a53aa4995afb67a025beddf4ec9088338) selects Server [`e1617b0d73f5555f4084c2c467c0c982d7bf5485`](https://github.com/burdettadam/darlingserver/commit/e1617b0d73f5555f4084c2c467c0c982d7bf5485). The Server change is confined to its existing test fixture header. Production activation and restricted startup remain OFF.

The new isolated five-case profile adds one current replacement-capture refusal beside a matched ordinary replacement. A fixture link wrapper observes the exact Process, Thread, selected attempt and supplied cancellation domain at the real submission boundary. It seals that otherwise-current idle domain and forwards the original options and callable into real submission. Persistent observation state retains only weak owners and scalar identities.

The observed refusal returned Sealed admission with incomplete work and a still-current, unpublished selection. Authenticated ExecCheckin dispatch produced one successfully sent `-EIO` reply to the exact recipient, followed by the loader's normal exit with status 1. The supervisor projection reports zero replacement captures, `last_capture: null` and terminal channel EOF. The source-bound fixture requires the exact Server actor to remain alive before accepting that EOF. Bind occurred once; Admit, Confirm and ExecComplete remained zero. The matched control returned accepted, completed work, sent reply code 0 and completed all phases. The wrapper records matched submissions; it has no separate callback-entry counter.

The observer retains real native exec and terminal wait events under a separate receipt format. Fixture strong Process/Thread owners are dropped before registry and weak-owner retirement waits. Expiry covers the exact observed Process, Thread, selected attempt and domain; it does not report individual native allocation frees or predecessor recovery after native exec.

## Build and local validation

The retained native link proof records 13 exact source/header identities, 11 object identities and 35 inspection references in each profile. Live validation joins them to compiled Git inputs and checks production direct routes, fixture wrappers, real-function forwarding and the ExecCheckin capture route. Existing shared-source compilation checks and allocator-route proof remain required.

| Local gate | Result |
| --- | --- |
| Initial Mach-O fixture contracts | 95 tests passed, including five native receipt controls |
| Native build contracts | 40 tests passed |
| VM/profile contracts | 61 tests, one existing host-runtime-ownership skip |
| Recovery contracts | 31 tests passed |
| Baseline and candidate fixture syntax; new observer syntax | Passed against verified retained project/generated headers |

Earlier missing-CMake and dangling-symlink-preflight attempts remain retained with their resolved follow-ups. Local ptrace is unavailable, so native observer execution has no local passing claim. The corrected hosted run supplied all 14 real child observer controls. Before the first hosted run, a two-file logging correction preserved explicit `last_capture: null` while leaving missing evidence absent; the actual workflow projection control passed again.

## Hosted evidence

The first [combined run 49031718629](https://github.com/burdettadam/darling/actions/runs/49031718629), attempt 1 at `097e1f1272feefe2035f2d81d5b3203d56253f34`, is retained as failed. Ordinary and inverse profiles passed. Thirteen of fourteen fixture cases completed; the new refusal case failed while constructing its final native receipt. Its complete log and exact source identify the mismatch: the shared initial-rejection receipt required empty stdout, while replacement refusal must retain the original PRE marker. No successful refusal receipt was emitted, and no acceptance is claimed from that failed case.

The two-file correction gives the three stream outcomes explicit names and preserves the original checks. Five focused host tests compile the actual receipt, call site, constants and digest helper. The same controls produce two failures against the old implementation; all five pass inside the corrected 95-test suite. They exercise validation and serialization using endpoint-state scaffolding, not actual descriptor closure or Server/RPC behavior.

Corrected [combined run 49035133812](https://github.com/burdettadam/darling/actions/runs/49035133812), attempt 1, passed all three profiles at `ba13fd0a53aa4995afb67a025beddf4ec9088338`:

| Profile | Completed native cases | Job |
| --- | ---: | --- |
| Ordinary | 5 | [150828068048](https://github.com/burdettadam/darling/actions/runs/49035133812/job/150828068048) |
| Inverse | 4 | [150828068609](https://github.com/burdettadam/darling/actions/runs/49035133812/job/150828068609) |
| Refusal | 5 | [150828067783](https://github.com/burdettadam/darling/actions/runs/49035133812/job/150828067783) |

The retained logs separately establish 14 native case observations, six native message-queue CTests, and 14 native-exec observer controls in the ordinary focused step. The completed cases include expected unsigned/tampered signing refusals. Each profile retains ten complete printed report groups. Evidence audits accepted 174/126/140 profile checks and 62 cohort joins with stable inputs. Separate observer workflows were correctly skipped because their dedicated trigger marker was absent; those skips supply no execution evidence.

The complete retained refusal trace records two native exec events, the initial capture only, terminal wait status 256 / exit code 1, restored signal mask, and no abort cleanup, slot sampling or detach receipt. The four observed weak owners expire, and the native registries retire. No cleanup-after-reply ordering or individual allocation-free timestamp is asserted.

Retained source hashes were compared with immutable Git source. Full native report bodies, full build inventories, original compiled dependency rows, object bytes and raw inspection output remain unavailable as complete retained artifacts. The full independent supervisor handoff and a separate live actor-pidfd sample are also unavailable. Exact compiled membership, full supervisor joins and the live-actor requirement therefore depend on the executed source-bound validators. The retained projections and their hashes do not independently recreate those underlying records.

## Qualification and next step

Full unchanged sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run** across the historical candidate-18 qualification gates. This scoped fixture does not rescore those gates or authorize production sealing.

The next proposed increment is a returning native-exec failure after successful selected Checkout and Bind: observe the actual native error and matched cancellation acknowledgement, then establish continued use of the existing image before a fresh successful replacement. Direct, bounded syscall entry/return observation remains an engineering prerequisite. This would add a partial returning-failure witness; it would not establish saved-ID commit timing, privileged recovery permissions or the full fork/exec transition gate. Production sealing and activation remain OFF.

Provenance: AI-assisted implementation and review using existing project contracts and source; no restricted material was used.
