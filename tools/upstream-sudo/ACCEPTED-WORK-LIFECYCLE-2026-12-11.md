# Accepted native work and cooperative retirement

## Status

This is an **untested implementation batch**, reviewed by reading source and
diffs. The user explicitly requested substantial feature work and prohibited
tests until approval. No tests, builds, compiler checks, linters, guest runs or
CI were executed for this batch. Publication uses `[skip ci]` without a workflow
dispatch or an opt-in CI marker.

The last validated runtime remains root
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).
Its result does not validate the new source. The historical sudo ledger remains
**9 passed / 10 failed / 5 not run; NOT_QUALIFIED**. Restricted startup and
production switches remain off.

## Runtime features

`Thread::runBlocking` now has a cancellation-aware overload alongside the
existing callable-only API. Accepted work records its originating Thread, target
Process, image and admission sequences, exact exec attempt, operation kind and
phase. Startup work also records the specific Bind, Admit or Confirm phase.

Execution moves through `Queued`, `Running` and `Completed`. Only actual return
or exception from the callback publishes completion. Requesting cancellation,
discarding a microthread stack and retiring an image are independent events.
A canceled queued callback still runs its refusal path, so a default result can
never masquerade as a completed successful operation.

The Thread now retains accepted callbacks independently of stack attachment.
Discarding a stack requests cancellation without removing an unfinished
callback from accepted-work accounting. Callback captures survive until actual
return. The existing completion gate and exact native-thread wake check remain
in use, and capture destruction happens outside the Thread lock.

Internal snapshot and count APIs describe queued/running/completed entries,
attachment state, cancellation requests and observed requests. Scoped requests
can select exact identities and phases. Thread lifetime accepted/completed
totals survive record removal, and accepted identifiers cannot wrap or repeat.
Snapshots are observations of accepted work, not a sealed admission set or a
proof that an entire image has stopped.

## Process and exec ownership

The current image/admission generation has a shared cancellation domain.
Operations retain it at the same point as their Process selection. Retirement
therefore reaches an old selection even if it enters the worker queue after
the Process changed generations.

Successful checkout advances the admission sequence and installs a fresh domain
for the same image. Earlier selections become stale and receive cancellation;
if native exec fails, subsequent operations can use the current image through
the fresh domain. The existing irreversible replacement selection changes the
image identity and retires its predecessor's domain.

Each prepared exec owns a separate attempt domain. Bind uses a child domain
which inherits attempt cancellation. Moving the attempt from pending to active
retires Bind alone; replacement capture, Admit and Confirm retain the attempt
parent. Cancellation/failure of a checkout, completed-attempt retirement and
Process death request cancellation only after existing authoritative state has
been invalidated. Thread death and stack retirement also request cancellation.

No retirement path waits for all callbacks, interrupts a native syscall,
releases a running callback's resources, changes credential policy or introduces
a new exec-refusal errno.

## Integrated operations

| Operation | Added behavior |
| --- | --- |
| Scalar reads | Check current selection and cancellation before and after acquiring the description lock and before retained-memory delivery. |
| Vector and positioned reads | Observe retirement at source-chunk and destination-vector boundaries while retaining committed byte prefixes and shared-offset rules. |
| Directory delivery | Check before locking, preparing and delivering records/cookies; retain the existing exact records-plus-cookie commit boundary. |
| Executable preparation | Check before path resolution, between source-preparation stages and before publishing the prepared source. |
| Loader path | Associate delivery with the exact image/admission domain and check before writing. |
| Initial memory capture | Retain the startup candidate, native lifetime and Thread in accepted work; validate the exact initial context before and after capture. |
| Replacement memory capture | Retain the existing Task, Thread, image and supervisor owners; validate the exact transition before and after the exchange. |
| Startup Bind/Admit/Confirm | Retain phase-specific provenance and check authoritative phase/owner state between native stages and at final publication. |
| Region residency | Add cancellation checkpoints to the shared smaps cursor, reads, retries and parsing; canceled observations never publish partial counts. |
| Region lookup and next-region traversal | Move both the native query and text fallback into tracked work, observe cancellation between native steps, and publish only against the selected image generation. |

Memory observations retain their existing cross-task behavior: the target
Process supplies the image domain, while the actual current Thread supplies
the worker origin. Known address-space transition windows are unavailable for
mapping observations until the existing replacement readiness point. These
lookups preserve their existing unavailable-result conventions.

The initial Checkin call chain also transfers its Thread owner through Server
and Process into the capture worker. It reacquires any later Process owner only
after capture returns, leaving no extra capture-related owner on an abandoned
caller frame.

## Inspection and remaining work

Manual review covered the shared API bindings, cancellation ordering, native
lock order, result ownership, exact wake selection, partial-read progress,
directory commit semantics, phase-specific retirement and cross-task mapping
queries. Review is not runtime evidence. No test files or assertions were
removed or weakened, and no new test scaffolding was added in this pass.

After explicit approval, existing host stubs and source-extraction fixtures
will need adaptation for the new overload and private memory-query signatures
before compiling/running the relevant suites. Native callback cancellation is
cooperative: a request cannot stop an already-running syscall or prove its
completion time. The existing supervisor exchange finishes its own protocol
before the callback revalidates publication. Final predecessor destruction,
all-old-work completion, observer retirement, restricted startup and unmodified
sudo qualification remain separate unfinished milestones.
