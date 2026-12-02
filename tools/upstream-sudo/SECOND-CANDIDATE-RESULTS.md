# Second milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`20cc8b5480cfc96bfc2733ec74b4d9eba04208e0`](https://github.com/burdettadam/darling/commit/20cc8b5480cfc96bfc2733ec74b4d9eba04208e0).
Evidence: [public fork run 46832744629](https://github.com/burdettadam/darling/actions/runs/46832744629),
[job 143293608380](https://github.com/burdettadam/darling/actions/runs/46832744629/job/143293608380).
The recorded acceptance ledger concluded **NOT_QUALIFIED**:
**5 passed, 11 failed and 6 not-run gates**, across this candidate's 22-gate matrix.
The source/runtime receipt and recorded phase seals passed validation. They establish
provenance; failed phase commands and missing behavioral evidence remain failures.

## Observed results

| Area | Result in this run | Acceptance boundary |
|---|---|---|
| Complete CLI and existing host regressions | 128/128 CTests passed. | Recorded host coverage passed. |
| Unchanged upstream sudo, isolated layout | 21/21 recipe CTests passed. | Build and staging passed. |
| Unchanged upstream sudo, system layout | 21/21 recipe CTests passed. | Build and staging passed; normal-path replacement remains unqualified. |
| Ordinary IPC | 4/4 guest CTests passed. | Ordinary IPC gate passed. |
| File attributes | 2,773 checks passed in one guest CTest. | Attribute-format gate passed. |
| Supplementary groups | 22 ordinary-lane checks passed; privileged lanes failed. | Complete groups gate failed. |
| File objects, set-ID/access and paired IDs | Required guest gates failed. | Independent privilege and ownership contracts remain unqualified. |
| Credential activation and exec completion | The fixture compiled; all three cases entered with effective UID/GID 1001 instead of required 0. | Cases failed before exercising the intended credential operations. |
| Raw PAM fixture | Source-SDK compilation passed. | No guest PAM transaction result was reached. |
| Actual sudo authentication fixture | Source-SDK compilation failed under Clang's uninitialized-variable diagnostic. | No actual sudo authentication case ran. |
| Delivery inventory and rehearsal | Inventory failed; host file rehearsal passed. | Combined delivery gate failed; no package-manager lifecycle was qualified. |

## Direct-prefix preparation and unresolved startup failure

The disposable prefix initialized and shut down with verification. Account and
PAM-profile preparation, stopped-prefix installation and eventual restoration
completed. The installer explicitly reported native staging metadata only, with
both guest ownership and authentication unqualified. These successful file
transactions do not establish working guest account lookup or password checks.

The input-receipt collector then reported `Missing guest dependency: /etc/passwd`.
The following post-install startup exceeded its 60-second bound: the launcher
returned status 124 and the guest wrapper returned status 1. Shutdown was
verified before fixture restoration, which reported success. The direct phase
retained its failed status despite successful cleanup.

**The restart timeout's cause is not established.** This run does not isolate
ordinary prefix restart from fixture installation, and does not attribute the
timeout to milestone 1 or to a particular account/backend change. No direct
policy, command, raw-PAM or authenticated-sudo JUnit cases were reached. Missing
execution cannot count as a successful rejection or a password failure.

## Subsequent fixes and remaining evidence

The authentication driver called an always-exiting helper without declaring its
non-returning contract. Clang therefore treated a short-circuited ID check as a
path to an uninitialized group value. The subsequent
[`_Noreturn` fix](https://github.com/burdettadam/darling/commit/c9c7b6c419650c9b8c5b441eca7126e90ac2df19)
preserves the failed-ID exit behavior; local Clang compilation and the 24 host
controls passed. This does not retroactively repair this candidate's SDK build.

The receipt collector's separate-tree lookup was subsequently corrected to
[resolve the merged guest namespace](https://github.com/burdettadam/darling/commit/058b5ed4072fcbe8c80a7a671724cf4356af0c98).
Its missing-path diagnostic alone does not prove `/etc/passwd` was unavailable
to the guest. A later candidate adds an untouched-prefix restart control before
account installation to distinguish the two startup stages; its outcome is
separate evidence, not a result of this run.

Six gates did not run: reviewed saved-ID rules; persistent ownership/copy-up;
active-policy rejection; normal-path fresh/upgrade/persistence/rollback;
package-manager install/upgrade/removal; and prefix lifecycle/shutdown.
Direct-policy success remains a prerequisite for active-policy rejection.
Production PAM service delivery, normal-path runtime execution and real package
lifecycle coverage still require their own implementation and passing evidence.
Milestone 1 remains necessary, without being the only outstanding work.

See [MILESTONES-2-6.md](MILESTONES-2-6.md) for scope and acceptance boundaries.
No failed test was waived, and shim-bootstrap diagnostics fill no direct gate.
