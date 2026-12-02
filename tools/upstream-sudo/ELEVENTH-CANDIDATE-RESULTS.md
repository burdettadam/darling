# Eleventh milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`8a85323194099ac839e5f286bc4f8995f9057f8b`](https://github.com/burdettadam/darling/commit/8a85323194099ac839e5f286bc4f8995f9057f8b),
tree `31fdbd61e851d9d4fda3c1cd29f57d2ad7e7a839`.
Evidence: [public fork run 46935714419](https://github.com/burdettadam/darling/actions/runs/46935714419),
[job 143656722864](https://github.com/burdettadam/darling/actions/runs/46935714419/job/143656722864),
attempt 1, completed 2 December 2026.

**The actual native package-isolation prerequisite failed before source
preparation. No Darling source build, installation, guest phase or qualification
ledger ran.** The ordinary controller suites passed, and the failed isolation
attempt preserved the recorded outer state and removed its private staging root.
This report describes only this execution; later repairs cannot change it.

## Exact candidate

| Record | Exact value |
|---|---|
| Root commit | `8a85323194099ac839e5f286bc4f8995f9057f8b` |
| Root tree | `31fdbd61e851d9d4fda3c1cd29f57d2ad7e7a839` |
| Root parent | `d2026b7bb05179dd534dc268473f7a85484d434a` |
| darlingserver gitlink | `9d3d3f866eef9b84ac7983d59a15b4f8c25f1ce1` |
| XNU gitlink | `c22807a0d9caf8eec275560cb77bb77f6a4f61f7` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Run / attempt | `46935714419:1` |
| Job | `143656722864` |

The runner used `ubuntu-26.04`, image version `20261122.9.1`, in the existing
`ci-approval` environment, with no caches or uploaded artifacts. The component
gitlinks identify the candidate; this run did not build or execute them.

## First failed prerequisite

| Observed operation | Result |
|---|---|
| Native fork-controller controls | **28/28 passed** |
| Lifecycle producer/result controls | **26/26 passed** |
| Ordinary package-isolation controls | **26/26 passed** |
| Compile the actual native isolation probe | Passed with `-std=c11 -Wall -Wextra -Werror -O2` |
| Execute the actual namespace control | **Failed**, command exit 1 |

The probe reports `child_started: true`, `child_stage: 3` and `child_errno: 22`
(`EINVAL`). In the exact candidate, stage 3 is `ROOT_MOUNT`: entry into the
staged root, its recursive self-bind, and subsequent canonical-path re-entry
and identity validation. The recorded stage aggregates those operations; the
log does not identify one failing syscall.

The controller retains `status: failed`, `separation_observed: false` and the
problem `Actual fixed native isolation control did not pass`. The workflow's
fifth step therefore fails before disposable source-runner preparation.

Pivot/detach, private proc and descriptor checks, the private empty-database
`dpkg-query`, canaries, and the detached-worker teardown demonstration were
unreached. In particular, the zero-initialized `query_status: 0` is **not** an
executed query result. `detached_worker_observed` and
`lifetimes_live_before_teardown` are false, and `teardown_signal` is zero.

## Preserved outer observations and cleanup

Both root read-only native database inventories returned zero. The complete
before/after outer observations are equal, including the 5,225 database
objects, directory identities, user/mount/PID namespace identities, absent
outer canaries, and these hashes:

| Recorded value | Identical before and after |
|---|---|
| Database inventory SHA-256 | `ea95392072b056f2019221808b931d5c77c8bbab36684e9a93ee4fd89989c790` |
| Mount table SHA-256 | `2c6d485f99cc90d4768e3c685a0049ff3c4f5fb2cdcee1efeaa1ff98c8de5e9a` |
| Inventory output SHA-256 | `f14417d8c5281bb9b678785475019f8b4c24eef860266834b3107c800ffe69b0` |

The producer records `outer_inputs_unchanged: true`, the native failed-setup
cleanup records `cleanup_observed: true`, and `private_root_removed: true`.
These observations demonstrate cleanup of this failed setup. They do not
demonstrate the intended forced termination of a live namespace init and its
detached worker. The source-runtime observation explicitly says no installed
runtime is present because this is an early control; there is no runtime
restoration result.

## Unreached work and qualification boundary

Job steps 6–14 are skipped: source preparation, complete Darling and unchanged
sudo builds, installation, normal-path stage, primitives, bootstrap diagnostics,
accounts/direct/PAM/command contracts, active policy, delivery and Debian
archive inspection. The final diagnostics step succeeds and prints the failed
prerequisite report; it does not qualify the candidate.

There is **no 136-host or 32-recipe execution result**, no Root lifecycle or
account guest result, and no 24-row acceptance ledger for this run. The early
28/26/26 ordinary controls cannot substitute for any of those phases. All
producer qualification flags remain false: guest execution, package
installation, package-manager qualification, runtime qualification, rollback,
original-runtime restoration, and general security-sandbox qualification.

The [tenth-candidate report](TENTH-CANDIDATE-RESULTS.md) remains the latest full
execution report. Its results, and the
[ninth-candidate report](NINTH-CANDIDATE-RESULTS.md), remain historical and are
not projected onto this candidate.
