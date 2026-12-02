# Third milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`6c4d0770f561b1d4f303e8194bc6075456255579`](https://github.com/burdettadam/darling/commit/6c4d0770f561b1d4f303e8194bc6075456255579).
Evidence: [public fork run 46837327133](https://github.com/burdettadam/darling/actions/runs/46837327133),
[job 143308917806](https://github.com/burdettadam/darling/actions/runs/46837327133/job/143308917806),
attempt 1. The recorded acceptance ledger concluded **NOT_QUALIFIED**:
**5 passed, 11 failed and 6 not-run gates**, across this candidate's 22-gate matrix.

The core source/runtime input receipt and the recorded build, primitives,
direct and system phase seals validated. The latter three phases retained
command status 1. Successful provenance validation does not turn their failed
commands into behavioral passes. The separate PAM input-closure snapshot failed,
and the active-policy phase was not invoked.

## Observed results

| Area | Result in this run | Acceptance boundary |
|---|---|---|
| Complete CLI and existing host regressions | 128/128 CTests passed. | Recorded host coverage passed. |
| Unchanged upstream sudo, isolated layout | 21/21 recipe CTests passed. | Build and staging passed. |
| Unchanged upstream sudo, system layout | 21/21 recipe CTests passed. | Build and staging passed; normal-path replacement remains unqualified. |
| Ordinary IPC | 4/4 guest CTests passed. | Ordinary IPC gate passed. |
| File attributes | 2,773 checks passed in one guest CTest. | Attribute-format gate passed. |
| Supplementary groups | 22 ordinary-lane checks passed; the three privileged lanes failed. | Complete groups gate failed. |
| File objects, set-ID/access and documented paired IDs | Required guest gates failed. | Independent privilege and ownership contracts remain unqualified. |
| Credential activation and exec completion | Source-SDK compilation passed; all three cases entered with effective UID/GID 1001 instead of required 0. | Cases failed before exercising the intended credential operations. |
| Independent guest run completion | Aggregate status 1. | Partial primitive successes did not qualify the complete run. |
| Raw PAM and actual sudo authentication fixtures | Both source-SDK builds returned status 0. | Compilation passed; neither suite reached a guest transaction result. |
| Direct policy and command behavior | Both suites remained `not-run`; their JUnit files were absent. | Their acceptance gates failed because direct runtime preparation and PAM input collection failed. |
| Delivery inventory and file rehearsal | Inventory failed for `Missing guest dependency: /etc/pam.d/sudo`; host file rehearsal passed. | Combined delivery gate failed; no package-manager lifecycle was qualified. |

Both sudo layouts used unchanged upstream commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The raw-PAM and authenticated-sudo
build results are preparation evidence, not evidence of accepted passwords,
rejected accounts, set-ID entry or observable session cleanup.

## Direct-prefix sequence

This candidate added a restart control before installing the disposable account
fixture. The log records the following sequence:

| Stage | Observed result |
|---|---|
| Fresh-prefix initialization | `direct-startup-initialize.status: 0`; guest `id` completed. |
| Shutdown and unmodified-prefix restart | Shutdown verified; `direct-startup-unmodified.status: 0`; guest `id` completed again. |
| Account and service preparation/install | Preparation returned 0, the stopped-prefix transaction reported `installed`, and its metadata scope remained native staging only. |
| PAM input snapshot | Failed with the Foundation image-format diagnostic below; `pam-inputs.status: 1`. |
| Startup after account installation | Exceeded the 60-second bound; launcher status 124, guest wrapper status 1 and `direct-startup-direct.status: 1`. |
| Cleanup | Shutdown verified before account restoration; the transaction reported `restored`, with zero retained state directories. |

The installer recorded native ownership changing from **1001:1001 to 0:0** for
`passwd`, `master.passwd` and `group`. Native `master.passwd` permissions changed
from 0644 to **0600**; the other two files remained 0644. These are observations
of host filesystem metadata. The guest metadata check did not run, and the
installer explicitly left both guest ownership and authentication unqualified.

**The post-install startup timeout's cause is not established.** The successful
unmodified restart distinguishes the two startup stages. It does not isolate
which fixture change, runtime interaction or other condition caused the later
timeout, nor does it attribute that timeout to milestone 1. The recorded native
ownership change is evidence for investigation, not a demonstrated cause.

No direct-policy, command, raw-PAM or actual-sudo-authentication JUnit cases were
reached. Their individual status files remained `not-run`, while all four
acceptance gates were `failed` because prerequisite statuses were nonzero. A
startup failure cannot count as an expected policy or account rejection. The
direct phase retained status 1 after successful cleanup.

## Input collection and later candidate changes

The merged-namespace resolver progressed beyond the second candidate's
`Missing guest dependency: /etc/passwd` failure. This run then stopped at a
different input-collection boundary:

```text
Expected a thin x86_64 Mach-O image: /usr/libexec/darling/System/Library/Frameworks/Foundation.framework/Versions/C/Foundation
```

This is a receipt collector failure, not a guest loader result. It did not
produce a valid PAM image-closure receipt, and neither that diagnostic nor the
earlier missing-path diagnostic establishes the cause of the startup timeout.

Two subsequent changes belong to **the fourth candidate, not this run**:

- The [native ownership correction](https://github.com/burdettadam/darling/commit/2954931baa6f40c2d984fd072ee82571112046fc)
  preserves validated native ownership of existing account files and uses the
  prefix's native owner for new fixture objects. Requested guest ownership and
  mode checks remain mandatory.
- The [universal Mach-O receipt support](https://github.com/burdettadam/darling/commit/6c4c8b1aca5713b2ae54981507d726ac526e2828)
  allows a validated x86_64 slice in a universal dependency while retaining
  full-file hashes and signing checks.

Their later runtime outcomes are outside this report. Neither change
retroactively repairs CI3 or establishes that its timeout is resolved.

## Remaining qualification gaps

Six gates did not run: reviewed saved-ID transition rules; persistent ownership
and copy-up; active-policy rejection; normal-path fresh/upgrade/persistence/
rollback; package-manager install/upgrade/removal; and prefix lifecycle/shutdown.
The active-policy gate also lacked its required same-candidate direct positive
policy result. Successful cleanup of this disposable prefix does not fill the
independent lifecycle gate.

Milestone 1 ownership and process-lifecycle qualification remains a prerequisite.
Milestone 5 also has independent production PAM service, normal-path runtime,
upgrade, rollback and package-manager evidence gaps. The saved-ID review gate
remains unresolved; this candidate supplies no reviewed rule or passing runtime
evidence for it. All required results must qualify one exact candidate before
replacement can be accepted.

See [MILESTONES-2-6.md](MILESTONES-2-6.md) for scope and acceptance boundaries.
No failed test was waived, and shim-bootstrap diagnostics fill no direct gate.
