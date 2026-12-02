# Seventh milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`66609f4fc45a792dd277f3e18e2d0a2d782f012e`](https://github.com/burdettadam/darling/commit/66609f4fc45a792dd277f3e18e2d0a2d782f012e),
tree `b2032db14580d668b3f10356d86e4b830bf930cf`.
Evidence: [public fork run 46870214267](https://github.com/burdettadam/darling/actions/runs/46870214267),
[job 143422095670](https://github.com/burdettadam/darling/actions/runs/46870214267/job/143422095670),
attempt 1. The acceptance ledger concluded **NOT_QUALIFIED**:
**7 passed, 11 failed and 6 not-run gates**, across the expanded 24-gate matrix.

The new ordinary-account fixture compiled, linked against the real guest SDK,
was signed, and passed all six guest cases with **150 checks and zero failures**.
This supplies bounded account/directory and PAM account-only evidence through
the existing Libinfo → OpenDirectory → PAM path. Password authentication,
credential establishment, session behavior and actual sudo commands remain
unqualified: their existing tests still fail ownership or privileged entry.

The architecture alignment also makes the missing actual fork/managed-exec
boundary evidence independently required. Its producer remains absent. The
new archive phase was invoked and recorded an explicit blocked preflight;
candidate package construction and package-manager lifecycle did not begin.

## Observed build and guest results

| Area | Result in this run | Acceptance boundary |
|---|---|---|
| Complete CLI and baseline host regressions | 128/128 CTests passed. | Complete build/host gate passed. |
| Isolated unchanged upstream sudo | 28/28 recipe CTests passed. | Includes input verification, actual sudo build and all required host controls. |
| System unchanged upstream sudo | 28/28 recipe CTests passed. | System build passed; normal guest replacement was not installed. |
| Ordinary accounts, directory and account-only PAM | Six CTests, 150 checks, zero failures. | New ordinary-account gate passed with bound inputs and successful cleanup. |
| Ordinary IPC and attributes | Four IPC CTests and 2,773 attribute checks passed. | Both corresponding gates passed. |
| Supplementary groups | 22 ordinary-lane checks passed; three privileged lanes failed. | Complete groups gate remains failed. |
| Ordinary ownership persistence | 27 preparation and 16 post-restart checks passed. | Ordinary persistence passed inside the failed combined ownership gate. |
| Copy-up | Guest lower ownership was 1001:1001 instead of required 0:0. | The fixture stopped before write/truncate; copy-up mutation remains untested. |
| Existing direct policy/PAM/authentication/command cases | All 24 existing cases were attempted and failed. | Existing sudo ownership and privilege-entry failures remain. |
| System inventory and host file rehearsal | Both statuses were 0; inventory had no blockers. | Build/stage and rehearsal evidence, not package installation or guest replacement. |
| Normal-path delivery | Explicit blocked preflight with 15 unsatisfied prerequisites. | No normal-path transaction or guest scenario began. |
| Debian archive preparation | Explicit blocked preflight with 16 unsatisfied prerequisites. | No source copy, candidate package build or archive inspection began. |

Both sudo layouts retain unchanged upstream sudo commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The two extra recipe controls cover
ordinary-account test machinery and native Debian archive inspection; host
controls do not substitute for the separate guest or package lifecycle gates.

## New ordinary-account evidence

The six actual guest cases ran as the expected ordinary caller, with real and
effective UID/GID all **1001**. Every case required matching caller IDs and
matching installed supplementary-group observations before and after its work.
The installed-group observer is a separate POSIX translation unit; account
group discovery uses the directory API independently.

| Case | Checks | Observed scope |
|---|---:|---|
| `guest-accounts.lookup` | 16 | Name/UID lookup and bounded enumeration agree on the three staged public user records; the reserved absent name/UID has no record. |
| `guest-accounts.groups` | 14 | Name/GID lookup and enumeration agree on the fixture group. Discovery deduplicates its supplied base and finds actual membership when a distinct base group is supplied. |
| `guest-accounts.opendirectory` | 64 | Local and search nodes agree with Libinfo on user attributes, numeric UID queries, absence and explicit group membership. |
| `guest-accounts.pam-same-user` | 14 | The current caller resolves by UID/name and the real service accepts an account-only transaction for that caller. |
| `guest-accounts.pam-denied-shell` | 21 | A valid-account transaction succeeds first; the denied-shell account then returns exactly `PAM_PERM_DENIED`. |
| `guest-accounts.pam-unknown` | 21 | A valid-account transaction succeeds first; the reserved unknown account then returns exactly `PAM_USER_UNKNOWN`. |
| **Total** | **150** | **All six cases passed; zero failed checks.** |

The selected guest OpenPAM values in the log are **0** for success, **7** for
permission denied and **13** for unknown user. Both negative cases first recorded
account result 0 from their valid control. Their rejected transactions then
returned the expected code, retained the selected account name and ended with
`pam_end` result 0. The fixture required no authentication prompts or failed
conversation callback, including callbacks during teardown.

These are account-facility transactions through `darling-sudo-test`. They never
invoke password authentication, credential establishment or a PAM session. The
test output explicitly retains `authentication=unqualified session=unqualified`.
Passing these cases does not establish correct privileged metadata or repair
the independent failed guest-ownership assertions.

### Input and cleanup binding

`account-fixture-build.status`, `account-contracts.status`, `pam-inputs.status`
and `direct-runtime.status` were all **0**. All four direct-prefix startup
statuses also returned 0. The account gate reports six cases, no problems, the
same source/runtime cohort and these sealed inputs:

| Input | SHA-256 |
|---|---|
| Runtime receipt | `6f48c2441da1c1dbb1d4a60ea9fd5ed8600a3248c6117e3fbe7f49de9256b636` |
| Ordinary account image | `bc50219565357b9c69c3f165d651bf3bbf2d5c2852b80216f65d0984802c1953` |
| PAM input receipt, before and after | `b85cb79869bc6126275cdab91a1a95ee015f57c4ff19caf1cdb096d7435c4150` |
| Staged account manifest | `c25994e821bc098ebae612303f107e68c277c4c19efbeb59610fc4c70f32a4b2` |

The image is `/opt/darling-account-contracts/account-contract`, installed mode
0755 and included in the real module/dependency input closure. Original account
objects were restored after verified shutdown. This direct-prefix cleanup does
not fill normal-path rollback, native package rollback or the independent
milestone 1 lifecycle gate.

## Preserved ownership, credential and sudo failures

Ordinary ownership persistence repeated the prior 27/16-check pass. The selected
filesystem configuration was again `overlayfs`. Copy-up preparation and
verification each reported three checks with one failed ownership precondition:
guest **1001:1001/0666** versus required **0:0/0666** for the lower fixture owned
by native root. The C test returns before writing at that point. The absent
upper object consequently does not establish failure of an attempted copy-up.

File-object, set-ID/access, privileged-group and paired-ID cases remain failed.
The 98-check file-object case retains two ordinary ownership give-away failures:
descriptor and alternate-name operations return success where the test requires
`EPERM`. The four 57-check privilege/access lanes retain 6, 7, 9 and 14 failures
respectively, including the existing identity, ownership/access and taint gaps.
These reached assertions match the sixth candidate.

All three existing credential completion cases failed their initial effective
root entry check, before their transition bodies. The malformed executable now
uses an unrecognized binary header, avoiding the selected source's fallback
through a shell for printable text; this run does not qualify its later
returning-exec body.

All **30 direct cases** were attempted: the six new ordinary cases passed, while
the existing **11 policy + 1 raw PAM + 5 sudo authentication + 7 command** cases
failed. The policy cases failed their common positive prerequisite. The raw PAM
driver and sudo authentication driver failed privileged entry; their intended
password/session or sudo authentication bodies were not reached. Command-driver
transport/reaping checks ran, but sudo's ownership rejection prevented the
intended command probes. An ownership/module/entry error is still not a passing
negative policy or authentication result.

The acceptance ledger separately records the following absent evidence:

- Actual fork-boundary capture and managed-exec prepare/commit/cancellation.
- Reviewed general paired-setter saved-ID transition rules.
- Active unsafe-policy execution after a successful positive profile.
- Normal-path fresh/upgrade/persistence/rollback execution.
- Native package install, upgrade, removal and rollback.
- Milestone 1 prefix lifecycle and shutdown cases.

The saved-ID review still returns its explicit unresolved result. Existing host
models, three credential completion cases and prefix cleanup do not fill either
missing milestone 2 gate. See the [transition-boundary contract](credential-completion/TRANSITION-BOUNDARIES.md),
including the later observer review that rejects stale task ports and cached
caller process-info fields as complete process-authority evidence.

## Delivery and archive preparation

The system inventory again accepted **81 entries and 87 inspected images**
(13 stage images and 74 runtime images), with an empty blocker list. The real
production `sudo` PAM service was included and dependency/signing inspection
completed. Its receipt keeps `authentication_qualified: false` and
`guest_execution: false`.

Normal delivery preflight listed 15 failed or absent prior gates and recorded
both runtime and restoration statuses as `blocked`. The new artifact preflight
listed those same 15 plus normal-path delivery, for 16 blockers, and recorded
`package-artifacts.status: blocked`. Both commands returned 1 through their
intended blocked branches; neither failed with a new runner exception.

The artifact runner's blocked branch never enters source copying, the native
Debian recipe or archive inspection. No candidate package installation command
ran. Earlier host dependency installation is a separate part of setting up the
disposable source-build runner. The reserved `packages` phase was not invoked,
and package lifecycle status/JUnit remain absent.

The frozen run prints the blocked status and blocker names, but does not print
the full artifact report or its output inventory. A subsequent review commit
adds bounded report/log publication for future runs, as described below. Do not
treat unavailable archive data as inspected or retained archive evidence.

## Provenance and phase outcomes

All six invoked phase seals validated against the exact source/runtime receipt.
A valid seal proves input/output binding; it does not turn a failed command into
a behavioral pass.

| Phase | Recorded command status | Meaning |
|---|---:|---|
| `build` | 0 | Complete CLI, baseline host suite and isolated sudo recipe passed. |
| `system` | 0 | System sudo recipe, inventory and file rehearsal passed. |
| `primitives` | 1 | Independent failures and missing required interfaces retained. |
| `direct` | 1 | New ordinary account gate passed; the existing 24 cases failed. |
| `delivery-runtime` | 1 | Intended blocked preflight before normal-path mutation. |
| `package-artifacts` | 1 | Intended blocked preflight before candidate package work. |

Active policy and native packages were not invoked. The new 24-gate total is not
directly interchangeable with CI6's 22-gate total: this candidate adds one passed
ordinary-account gate and one explicitly not-run transition-boundary gate. The
other eleven failed and five not-run gates remain.

Selected component pins are unchanged, including darlingserver `27efd291…`,
XNU `e61ed455…`, Libinfo `7e923de2…`, Libc `9f761b94…`, libutil `1f2161f2…`,
OpenPAM `8362545b…` and PAM modules `241bbee0…`. The receipt records their full
SHAs. The declared first target remains x86_64 with Root launcher startup and an
ordinary guest caller. Actual launcher-mode observation is still required;
the overlay selection alone does not establish it. Rootless and NonRoot have
not been qualified by this workflow.

## Follow-up revision and remaining work

Review commit [`68f2e00dca41da6567116e1840cb3d80092bfb53`](https://github.com/burdettadam/darling/commit/68f2e00dca41da6567116e1840cb3d80092bfb53)
adds a compact artifact report and bounded native build stdout/stderr tails.
Its **32 host controls pass** locally; the frozen CI7 recipes ran the preceding
**30-control** archive implementation. The follow-up changes diagnostics, keeps
blocked/build statuses intact and supplies no new guest or archive qualification.
The later observer note and this result report are documentation, not another
runtime execution.

Milestone 1 retains ownership/backend and process/prefix lifecycle work. This
track retains the independent milestone 2 boundary producer and saved-ID review,
remaining full PAM/command qualification, and native package lifecycle producer.
Integrating implementation changes requires another exact candidate and fresh
execution. The existing failed assertions remain required.

All changes, review and this execution stay in the public fork. The shared
integration branch and branch backing PR #2831 were not moved by this work; no
upstream submission or maintainer contact follows from this partial result.
The architecture changes use the supplied design, public API contracts and the
selected existing source; no restricted Apple implementation or binary
instruction inspection informed this increment.
