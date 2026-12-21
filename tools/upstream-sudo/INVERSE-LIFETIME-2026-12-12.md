# Inverse native lifetime and callback accounting

## Completed source and validation

Runtime [1104fe65d75fae33175ea482b528d734a03af0ba](https://github.com/burdettadam/darling/commit/1104fe65d75fae33175ea482b528d734a03af0ba),
tree `ba6295847a4af8a6cde6a1ac197e85c2cc6f4a04`, selects Server
[af721e8252e6f1bd0089197a263cbdb04da89ad3](https://github.com/burdettadam/darlingserver/commit/af721e8252e6f1bd0089197a263cbdb04da89ad3),
tree `253a62c5102c2af431cc92f20ea49f81b6be9f6f`. Other selected gitlinks remain
those listed in [the latest checkpoint](LATEST-CHECKPOINT.md).

[Run 48974659196](https://github.com/burdettadam/darling/actions/runs/48974659196),
attempt 1, completed successfully. Job `150633146778` is the ordinary profile;
job `150633147029` is the inverse profile. Both jobs bind the exact runtime
commit, build the actual production core with `stubs: false`, execute
`darlingserver_message_recv_reuse` and `darlingserver_message_send_stall`, and
complete their fixed Linux 7.3 VM profile. Each named CTest executed once in
each job; successful output does not expose internal assertion counts.

The ordinary job also passed all 32 focused groups, including 83 initial-Mach-O
contract tests, 35 native-build contract tests, 59 VM-contract tests and the
expanded blocking-offload controls. The inverse job intentionally skips that
shared focused stage and performs its own core, link-proof, native-message and
VM validation. Matrix concurrency groups include the profile, so the sibling
jobs cannot cancel one another. No caches or artifact uploads are used.

## Inverse lifetime result

The new binding-11/result-13 profile contains four ordered cases within the
existing 32 KiB limit: signed execution, unsigned refusal, tampered refusal and
`ordinary-replacement-inverse-lifetime`. All four completed. Their expected
child wait statuses were `0, 256, 256, 0`; cleanup observations passed for each.

The inverse fixture retains the exact predecessor native Task and Thread at
the pre-exec barrier. At the replacement barrier it observes distinct current
native objects, releases its current references, and drops its strong C++
Process/Thread owners. Later observation uses weak references without
reacquiring those owners. After normal guest exit, the receipt establishes:

1. Both exact current native allocations were freed, and the registries retired.
2. Retained predecessor allocations remained unfreed, while their production
   ownership still kept both C++ contexts alive.
3. Releasing the predecessor references on the existing unborrowed kernel lane
   was followed by both exact predecessor frees and separate C++ weak expiration.

All 18 required inverse controls were true. The paired current-free observation
is `after-guest-exit`; the paired predecessor observation is
`after-current-free`. These are the first combined observations of each pair;
they do not timestamp either individual free relative to guest exit or order
Task and Thread within a pair.
The fixture released exactly two owned Task and two owned Thread references.
No post-exit guest impersonation or additional work drain was introduced.

The ordinary binding-10/result-12 profile independently retained all five
cases. Both original replacement cases, including closed stderr, observed the
exact predecessor frees at `before-guest-resume`, with forwarding and retained
negative controls and replacement-current survival. All cleanup checks passed.

## Callback-accounting foundation

Server now provides a coherent domain activity count and permanent idle seal.
One packed atomic arbitrates enrollment against sealing. Ancestor admission
reservations precede child enrollment and roll back on child refusal; each
accepted control completes exactly once after callback return or exception.
Typed in-place callbacks use the same accounting. Async enrollment occurs after
allocations and origin/stack validation, before the manually locked completion
gate and noexcept queue publication.

Cancellation, stack retirement and capture destruction do not decrement this
count. Temporary ancestor reservations can conservatively count as busy before
full admission. Idle may precede Thread completion publication, wake delivery
or retained-capture destruction. The existing domain lineage also does not yet
aggregate callbacks across every admission epoch of a native image.

`trySealIdle()` has no production caller. The primitive supplies no waiting,
result-publication, image-replacement or native-destruction authority. Internal
sealed/exhausted refusals are explicit exceptions, and no new guest errno or
exec checkout behavior is enabled. See the Server
[blocking-offload contract](https://github.com/burdettadam/darlingserver/blob/af721e8252e6f1bd0089197a263cbdb04da89ad3/tests/blocking-offload.md).

The local single-worker baseline passed 10 groups; the expanded implementation
passed 15, covering queued/running work, hierarchy, exceptions, retired stacks,
retained captures, allocation refusal and 128 real admission/seal race rounds.
The new behavioral check failed before production enrollment was integrated.
A GCC multiworker harness failure was identical before and after this change;
its logs remain preserved. Local Clang was unavailable. The hosted toolchain
passed its configured focused controls and both actual production builds.

## Actual receipt bounds and recoverable evidence

All limits remain unchanged. Producer and pipe sizes are distinct from the
parent-augmented diagnostic object.

| Receipt boundary | Ordinary bytes / limit | Inverse bytes / limit |
| --- | --- | --- |
| Initial result | 41,038 / 49,152 | 29,494 / 32,768 |
| Namespace producer | 253,561 / 256,000 | 241,951 / 256,000 |
| Actual namespace pipe payload | 253,561 / 262,144 | 241,951 / 262,144 |
| Namespace after parent augmentation | 253,585 | 241,975 |

Producer headroom is 2,439 bytes in ordinary and 14,049 in inverse. Initial
result headroom is 8,114 and 3,274 bytes respectively. The separate four-case
profile avoids adding another case to the already tight ordinary aggregate.
The earlier inverse size estimate was conditional; these are actual runtime
measurements.

The complete available decoded logs are 1,491,730 bytes for ordinary (SHA-256
`7d7066b4d81b931a110858b3d2c99324efeed2202a65cc9a66d0e980ad773878`) and 1,170,064
bytes for inverse (`b18ff62e72961cc6d47b93a83a949ff513162123af80f43151b2542fbe3a9141`).
Nine byte-complete printed reports and the header plus every case projection
were recovered from each job.

The native bodies were reported as 269,757 and 258,147 bytes; each emitted only
65,536 head/tail bytes. The omitted 204,221 and 192,611 middle bytes were not
reconstructed. Their full-body digests are telemetry rather than independently
recomputed hashes. Complete allocator-link projections are available, but full
build inventories and ELF bytes are not independently recovered. Exact-source
live CI performs the deeper inventory, generated-input and built/package joins;
the recovered evidence does not claim an offline binary reproduction.

## Qualification and continuation

The new evidence qualifies these bounded lifetime profiles. All-old-work
retirement, Mach-observer retirement, observer reset, selected native fork,
restricted startup and unmodified sudo remain separate gates. Their broader
flags remain false. Production activation remains OFF; the full sudo ledger is
unchanged at **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

The next accounting increment is a stable image-lifetime parent across canceled
admission epochs, keeping exact replacement-attempt work independent. Production
admission enforcement still needs a defined late-enrollment contract and a
coherent failed-handoff recovery policy. No blanket wait or implicit completion
from cancellation is authorized by the current work.

Provenance: AI-assisted implementation and independent source/evidence review
of project-owned runtime and fixture contracts. No external implementation code,
restricted Apple material or application-specific behavior informed these changes.
