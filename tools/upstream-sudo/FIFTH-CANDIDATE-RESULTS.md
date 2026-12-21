# Fifth milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`29b5fc8ded60ff8fcbdac53c1f1213403df113ad`](https://github.com/burdettadam/darling/commit/29b5fc8ded60ff8fcbdac53c1f1213403df113ad),
tree `21c5d57b5e53a9977f6c4a81912f6b8bfb67a780`.
Evidence: [public fork run 46849355001](https://github.com/burdettadam/darling/actions/runs/46849355001),
[job 143349738758](https://github.com/burdettadam/darling/actions/runs/46849355001/job/143349738758),
attempt 1. The acceptance ledger concluded **NOT_QUALIFIED**:
**2 passed, 9 failed and 11 not-run gates**, across the 22-gate matrix.

The complete CLI built and all 128 baseline host CTests passed. The isolated
upstream sudo build-and-stage CTest also passed. The recipe suite nevertheless
failed with 25/26 tests passing because the new ownership helper shadowed a
Python 3.14 standard-library module. This retained failures in both aggregate
build gates and prevented the later system and direct phases from running.
Independent guest checks still ran and retained their ownership and privilege
failures. No downstream result from an earlier candidate qualifies this one.

## Observed results

| Area | Result in this run | Acceptance boundary |
|---|---|---|
| Complete CLI and baseline host regressions | 128/128 CTests passed; `darling-ctest.status` was 0. | The combined gate failed because `build-integration.status` was 1 after the recipe failure. |
| Isolated unchanged upstream sudo | `upstream_sudo_build` passed in 25.23 seconds; the complete recipe suite passed 25/26. | The build-and-stage operation passed, but the `Unchanged sudo build` gate failed on its required recipe controls. |
| Ordinary IPC | Four guest CTests passed. | Ordinary IPC gate passed. |
| File attributes | 2,773 checks passed without failures. | Attribute-format gate passed. |
| Supplementary groups | The ordinary lane passed 22 checks; the three privileged lanes failed. | Complete groups gate failed. |
| File objects | The fixture reported 98 checks and two failures. | File-object gate failed. |
| Independent set-ID and access | All four required guest CTests failed. | Credential and access contracts remain unqualified. |
| Documented paired IDs | The root-owned fixture and effective-root entry checks failed. | The pair-transition body was not reached. |
| Credential activation and exec completion | All three CTests failed their initial credential check. | Concurrent, fork and exec behavior was not qualified. |
| Persistent ownership and copy-up | Initial host backing inspection failed; `ownership-build.status` and `ownership-persistence.status` were 1. | Neither ownership guest CTest ran; the required JUnit file was absent. |
| Saved-ID review diagnostic | The source-bound review receipt was emitted with exit status 2 and both qualification flags false. | The separate reviewed saved-ID runtime gate remained not run. |

The isolated build used unchanged upstream sudo commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. Its successful CTest invokes the real
build-and-stage script. This result does not imply that either direct sudo
execution or the system layout was tested in this run.

## Confirmed host-tooling failure

The recipe selected Python **3.14.4**. During
`upstream_sudo_ownership_persistence`, importing `unittest` reached Python's
`dataclasses` code, which tried to use the standard `inspect.signature` API.
The local `ownership-persistence/inspect.py` had occupied that module name.
The logged failure was:

```text
AttributeError: module 'inspect' has no attribute 'signature'
```

The same name collision occurred when the primitive runner invoked the helper
to snapshot the lower backing object: `argparse` reached the same standard
library dependency. Ownership preparation therefore failed before mode
selection, restart or the persistence/copy-up guest cases. This is a confirmed
test-tooling defect; the absent ownership CTests provide no observation of the
guest's persistence or copy-up behavior.

`sudo-recipe-ctest.status` was **8**, and the build phase retained command status
**1**. The remaining 25 recipe CTests passed, including the production-PAM,
package-producer, normal-path-runner and input-receipt host controls. Those host
controls did not execute the corresponding downstream guest phases.

A subsequent helper rename or other correction requires a new candidate and
matching execution evidence. It cannot change this candidate's failed statuses
or qualify the skipped work retroactively.

## Retained guest and review boundaries

The paired-ID fixture observed `(ruid,euid,rgid,egid) =
(1001,1001,1001,1001)` and failed its required root-owned mode-6755 entry checks.
The concurrent, fork-activation and exec-transition fixtures likewise observed
`1001:1001:1001:1001` instead of the required `1001:0:1001:0`. Their intended
transition bodies were not reached. The independent file, group and access
failures remain separate from the Python helper defect.

The saved-ID diagnostic recorded the exact candidate SHA and emitted
`privilege-contracts/results/credential-saved-id-review.json` with
`review_status: unresolved`, `review_qualified: false` and
`runtime_qualified: false`. Its status was
`results/credential-saved-id-review.status = 2`.
The required `credential-saved-ids.status`, `credential-saved-ids.xml` and
`guest-credentials.saved-ids` result remained absent. A valid unresolved review
receipt preserves the decision boundary; it does not supply a reviewed rule or
a successful guest test.

## Phases not reached

The system, direct, active-policy, normal-path delivery and package phases were
not invoked. Consequently this run provides no system-layout build or production
PAM service inventory, direct policy/command/PAM/authentication execution,
active-policy rejection, normal-path restoration, or native package lifecycle
result. In particular, the direct-prefix startup and input checks that passed
in the fourth candidate were not repeated here.

The eleven not-run gates were reviewed saved-ID transitions; direct sudo and
policy; active policy rejection; real PAM/account/session; sudo authentication
and account rejection; command behavior; system layout; package inventory and
file rehearsal; normal-path fresh/upgrade/persistence/rollback; native package
install/upgrade/removal; and prefix lifecycle/shutdown.

## Cleanup and provenance

The primitive runner completed its shutdown and no-survivors check, then
retained `privilege-contracts.status = 1` for the failed execution. This cleanup
observation does not fill the independent lifecycle gate.

The source/runtime receipt validated, with SHA-256
`35bf06c2304a3419a346bbe9e3591e9834b247889cdad59c55f7bc176e7ee463`.
The build and primitives phase seals also validated, each retaining command
status **1**. Here a valid seal establishes the identity and integrity of the
recorded failed result; it does not make the behavioral gate pass.

Milestone 1 remains in the other implementation track. The unresolved general
saved-ID contract remains independent milestone 2 work, and real native
package-manager lifecycle evidence remains independent milestone 5 work. All
required gates must pass on one exact source/runtime candidate before
replacement is accepted. See [MILESTONES-2-6.md](MILESTONES-2-6.md) and the
[integration handoff](INTEGRATION-HANDOFF-2-6.md) for those interfaces.
