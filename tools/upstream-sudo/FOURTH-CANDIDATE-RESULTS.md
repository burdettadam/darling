# Fourth milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`6c4c8b1aca5713b2ae54981507d726ac526e2828`](https://github.com/burdettadam/darling/commit/6c4c8b1aca5713b2ae54981507d726ac526e2828).
Evidence: [public fork run 46841633545](https://github.com/burdettadam/darling/actions/runs/46841633545),
[job 143323470494](https://github.com/burdettadam/darling/actions/runs/46841633545/job/143323470494),
attempt 1. The acceptance ledger concluded **NOT_QUALIFIED**:
**5 passed, 11 failed and 6 not-run gates**, across the 22-gate matrix.

All four direct-prefix startups now passed. The PAM dependency snapshots matched
before and after execution, and cleanup completed. All 24 direct policy, raw-PAM,
actual-sudo-authentication and command CTests were attempted. They failed at
guest ownership or privilege-entry boundaries, so the run does not qualify
password decisions, account rejection, session accounting or command behavior.

## Observed results

| Area | Result in this run | Acceptance boundary |
|---|---|---|
| Complete CLI and existing host regressions | 128/128 CTests passed. | Recorded host coverage passed. |
| Unchanged upstream sudo, isolated layout | 21/21 recipe CTests passed. | Build and staging passed. |
| Unchanged upstream sudo, system layout | 21/21 recipe CTests passed. | Build and staging passed; normal-path replacement remains unqualified. |
| Ordinary IPC | Four guest CTests passed. | Ordinary IPC gate passed. |
| File attributes | 2,773 checks passed. | Attribute-format gate passed. |
| Supplementary groups | 22 ordinary-lane checks passed; three privileged lanes failed. | Complete groups gate failed. |
| File objects, set-ID/access and documented paired IDs | Required guest cases failed. | Independent privilege and ownership contracts remain unqualified. |
| Credential activation and exec completion | All three fixtures compiled and ran; effective UID/GID were 1001 instead of required 0 at entry. | Concurrent, fork and exec case bodies were not reached. |
| Direct sudo and policy | All 11 CTests attempted and failed. | Direct positive execution and policy acceptance failed. |
| Raw PAM | One CTest attempted; one privilege-entry check failed. | No real PAM transaction body was exercised. |
| Actual sudo authentication | All five CTests attempted; each failed its privilege-entry check. | No password/account/session body was exercised. |
| Command behavior | All seven CTests attempted and failed. | Required argv, environment, pipe, PTY, status and signal behavior remains unqualified. |
| Delivery inventory and file rehearsal | Inventory failed for the missing production `/etc/pam.d/sudo`; host file rehearsal passed. | Combined delivery gate failed. |

Both sudo layouts used unchanged upstream commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The fixture builds, recipe controls and
host file rehearsal do not count as guest behavioral acceptance.

## Setup corrections verified by this run

The native account installer preserved the initialized prefix's **1001:1001**
ownership for the existing account files. It retained mode **0600** for
`master.passwd` and **0644** for `passwd` and `group`. These native metadata
observations are separate from the guest ownership assertions.

`direct-startup-initialize`, `direct-startup-unmodified`,
`direct-startup-direct` and `direct-startup-authenticated` each returned **0**.
The native-owner correction and validated universal-image receipt support are
therefore covered by this candidate's completed sequence. This does not establish
a unique cause for the earlier candidate's startup timeout.

`pam-inputs.status` returned **0**. The collector resolved the actual merged
guest paths and accepted the bounded x86_64 slice in the universal Foundation
dependency while retaining full-file hashes. The before/after input records
matched. A later isolated `sudo.conf` receipt-binding improvement is outside this
candidate's coverage and must be validated on a rebuilt candidate.

## Remaining guest ownership and privilege failures

`pam-guest-metadata.status` returned **1**. The guest reported **1001:1001** for
the fixture's system/private files and homes. Required metadata included root
ownership for system files and home ownership for the distinct fixture users
60010, 60011 and 60012 with group 60020. Native staging did not manufacture a
successful guest ownership result.

The unchanged sudo binary diagnosed its configuration as owned by UID 1001
instead of 0 and rejected its executable for lacking the required root-owned
set-ID entry conditions. The raw-PAM fixture reported one failed entry check;
the five actual-sudo authentication cases each reported their failed privileged
entry check and a passing distinct-identity fixture check. Neither result
reached the intended authentication or session operations.

The negative policy and account cases retain required positive controls. Early
ownership or privilege failure does not count as the expected rejection.

## Cleanup and provenance

Policy changes occurred only while the disposable prefix was verified stopped.
The account transaction reported `restored`, with zero retained state
directories, and shutdown survivor checks completed. `direct-runtime.status`
returned **0** after cleanup. The direct phase nevertheless retained command
status **1** for the failed behavioral suites.

The core source/runtime receipt and build, system, primitives and direct phase
seals validated. The active-policy phase was not invoked. Provenance integrity
does not convert failed guest cases into passing acceptance gates.

## Work outside this candidate

Six gates did not run: reviewed saved-ID transition rules; persistent ownership
and copy-up; active-policy rejection; normal-path fresh/upgrade/persistence/
rollback; package-manager install/upgrade/removal; and prefix lifecycle/shutdown.
The later ownership-persistence producer, production PAM service, explicit
saved-ID review receipt, normal-path runner and package producer require their
own candidate evidence. They do not retroactively repair this ledger.

Milestone 1 remains owned by the other implementation track. The general
saved-ID rule also remains unresolved, and native package-manager lifecycle
acceptance is still required. All required gates must pass on one exact source
and runtime candidate before replacement is accepted.

See [MILESTONES-2-6.md](MILESTONES-2-6.md) for scope and review boundaries.
