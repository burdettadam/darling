# Integration handoff for milestones 2–6

The recovered pre-continuation candidate with recorded guest execution is
[`9aa282ff908d92fd0134ac85f9d697834c6ee7fe`](https://github.com/burdettadam/darling/commit/9aa282ff908d92fd0134ac85f9d697834c6ee7fe),
tree `dec67acc87216fa50af68a4ae863118beb79a0ce`.
Its [eighth validation run](https://github.com/burdettadam/darling/actions/runs/46903583888)
concluded **NOT QUALIFIED: 7 passed, 11 failed and 6 not-run gates**.
The ordinary-account gate passed all eight cases and 185 checks. The new partial
fork fixture built, then rejected its effective-root entry before tracing.
See [EIGHTH-CANDIDATE-RESULTS.md](EIGHTH-CANDIDATE-RESULTS.md) for the actual
runtime observations. This document specifies integration interfaces; it
supplies no successful runtime evidence itself.

The user's 2 December instruction includes milestone 1 implementation in this
combined continuation. The saved-ID decision and native package lifecycle gaps
below remain independent milestone 2 and 5 contracts; prefix lifecycle results
cannot supply either gate. See [CONTINUATION-2026-12-02.md](CONTINUATION-2026-12-02.md)
for current implementation, composed executions and outstanding work after the
frozen eighth candidate. The ninth candidate already supplies genuine Root
lifecycle observations and expanded ordinary-account results; its remaining
failures are recorded in [NINTH-CANDIDATE-RESULTS.md](NINTH-CANDIDATE-RESULTS.md).
No upstream submission or maintainer message is authorized by this handoff.

## Architecture-aligned continuation interface

The [working architecture](ARCHITECTURE.md) retains the existing selected overlay
path, shared filesystem entry points, server `Process` credential authority and
Libinfo → OpenDirectory → PAM layering. First target Root startup with an
ordinary guest caller; Rootless and NonRoot require separate evidence.

The architecture-aligned continuation uses these interfaces, with their original
evidence in the eighth-candidate report and subsequent executions tracked in the
combined continuation. The interfaces remain independent
within the combined implementation track:

| Work | Interface | Qualification boundary |
|---|---|---|
| Ordinary accounts and PAM account-only behavior | `results/account-contracts.status`, `account-contracts/results/ctest.xml`, phase `direct` | All eight `guest-accounts.*` cases passed in the eighth candidate, with unchanged before/after real inputs, bound fixture dependency and complete direct cleanup. Does not qualify privileged metadata, passwords, credentials, sessions or sudo authentication. |
| Actual credential transition boundaries | `results/credential-transition-boundaries.status`, `privilege-contracts/results/credential-transition-boundaries.xml`, phase `primitives` | Required M2 evidence for `guest-credentials.fork-boundary-snapshot` and `.exec-transaction-boundary`. The fork-only producer emits separate partial observations; an independent exec transaction witness is still missing. Existing child-independence and returning exec-failure cases cannot substitute. |
| Partial actual-fork experiment | `results/credential-fork-boundary.status`, `privilege-contracts/results/credential-fork-boundary.{json,xml}`, phase `primitives` | Verified fixture-only native tracing, parent transition while the newborn is stopped, child inheritance and complete controller cleanup. A passing partial result cannot fill the full gate; precondition and ordering failures stay explicit. |
| Finished Debian archive preparation | `results/package-artifacts.status`, `package-artifacts/results/{prerequisites,report,archives}.json`, phase `package-artifacts` | Archive inspection only after every earlier gate except native package lifecycle passes. No new acceptance gate or package lifecycle result is supplied; blocked preparation has no archives receipt. |

The account cases are `guest-accounts.lookup`, `.groups`, `.opendirectory`,
`.pam-same-user`, `.pam-denied-shell`, `.pam-unknown`, `.reentrant-concurrent`
and `.reentrant-buffers`. The existing privileged
tests remain independently required. The new artifact phase is separate from
`packages`, so artifact preparation cannot seal or fill later lifecycle outputs.

The transition-boundary gate remains milestone 2 work, including its missing
exec producer and actual guest qualification, independently of milestone 1. See
[credential-completion/TRANSITION-BOUNDARIES.md](credential-completion/TRANSITION-BOUNDARIES.md)
for the observable ordering and failure/commit requirements.

Milestone 1 should record actual launcher mode separately from filesystem
selection and mounted-backend identity. Do not infer Root mode from an
`overlayfs` selection or treat a selected backend name as proof of its mounted
implementation. The fresh/existing lifecycle cases must assert the actual
intended startup mode; their status/JUnit interface below is unchanged.

## Milestone 1 lifecycle interface

The exact acceptance interface is declared in [acceptance.py](acceptance.py).
All result paths here are relative to `$SUDO_DARLING_EXPERIMENT`.

| Field | Required evidence |
|---|---|
| Gate | `Prefix lifecycle and shutdown` |
| Status | `results/lifecycle.status`, containing `0` after actual successful execution |
| JUnit | `lifecycle/results/ctest.xml` |
| Required cases | `guest-lifecycle.fresh`, `guest-lifecycle.existing`, `guest-lifecycle.shutdown`, `guest-lifecycle.no-survivors` |
| Owning phase | `primitives` |

The frozen eighth candidate declared this interface without a runtime producer.
The combined continuation now supplies genuine lifecycle observations before
the primitives command returns and [run-phase.py](run-phase.py) seals its
outputs; all four cases passed in the ninth candidate's Root-mode execution.
Each new composition must repeat them. A successful shutdown log or
`runtime_stopped=true` workflow output alone does not fill this independent gate.

Every result must identify the same full source candidate, workflow run/attempt
and verified runtime receipt. A completed phase cannot acquire additional
evidence afterwards. Integration of new implementation commits therefore needs
a new exact candidate, rebuild and fresh experiment.

## Existing independent backend contracts

[run-privilege-contracts.sh](run-privilege-contracts.sh) already produces the
following interfaces. Status files are under `results/`; JUnit files are under
`privilege-contracts/results/`. Each required status must be zero and each
required case must pass without a failure, skip or missing assertion.

| Gate | Status file | JUnit file | Required cases |
|---|---|---|---|
| File object contracts | `file-identity.status` | `file-identity.xml` | `guest-files.object-lifecycle` |
| Independent set-ID and access | `guest-privileges.status` | `ctest.xml` | `guest-privileges.normal`, `.setuid`, `.setgid`, `.setid` |
| Supplementary groups | `groups.status` | `groups.xml` | `guest-groups.normal`, `.setuid`, `.setgid`, `.setid` |
| Credential visibility, child independence and exec results | `credential-completion.status` | `credential-completion.xml` | `guest-credentials.concurrent`, `.fork-activation`, `.exec-transitions` |
| Documented paired IDs | `credential-pairs.status` | `credential-pairs.xml` | `guest-credentials.pairs` |
| Persistent ownership and copy-up | `ownership-persistence.status` | `ownership-persistence.xml` | `guest-files.persistence`, `guest-files.copy-up` |
| Independent guest run completion | `privilege-contracts.status` | `ordinary-ipc.xml` | `guest-ipc.payload-trailers-timeouts`, `.cross-process`, `.port-sets`, `.out-of-line` |

The last row also retains runner cleanup failures. Passing individual suites
cannot hide incomplete execution or a failed shutdown boundary. The ordinary
IPC and file-attribute gates must continue passing as well.

### Persistent ownership evidence

The [ownership producer](ownership-persistence/README.md) requires all thirteen
`results/ownership-<stage>.status` values to be zero:

`build`, `stop-initialized`, `mode-selection`, `mode-startup`,
`prepare-persistence`, `prepare-copy-up`, `stop-prepared`, `backing-prepared`,
`restart`, `configure`, `ctest`, `stop-verified`, `backing-verified`.

The sealed primitive output inventory also includes `probes.sha256` and these
receipts under `privilege-contracts/results/`:

- `ownership-lower-before.json`
- `ownership-mode-selection.json`
- `ownership-backing-prepared.json`
- `ownership-backing-verified.json`

[backing.py](ownership-persistence/backing.py) checks an explicit supported
overlay mode, initial upper-object absence, the unchanged lower object, a
distinct modified upper object, and matching stopped observations. These native
backing checks remain separate from the ordinary guest ownership, mode, content,
hard-link, rename and access assertions. Copy mode cannot stand in for copy-up.

## Downstream execution still required

After backend integration, the existing direct producers must independently
pass the eleven policy cases, three active-policy rejection cases, one raw-PAM
account/session case, five actual-sudo authentication cases and seven command
cases. Their exact names and status/JUnit paths remain in [acceptance.py](acceptance.py).

The [direct runner](run-direct-contracts.sh) checks the unchanged signed sudo,
actual merged configuration, fixture and PAM dependencies before and after the
test sequence. PAM/authentication additionally require the intended guest
metadata. Early ownership or privilege-entry failure cannot qualify a negative
policy or account case. The [active-policy runner](run-active-policy-contracts.sh)
requires the same candidate's passing positive direct profile.

The [normal-path runner](delivery-runtime/README.md) excludes only its own gate
and the later native package gate from prerequisites. It will not mutate the
installation until all other gates, including lifecycle and reviewed saved IDs,
pass. Its 72 original guest cases and seven derived assertions cover the
fresh/existing/restarted scenarios and exact restoration observations. They do
not establish released-package upgrade compatibility or old-policy authentication
after rollback.

## Independent saved-ID decision

The `Reviewed saved-ID transition rules` gate requires
`results/credential-saved-ids.status = 0`,
`privilege-contracts/results/credential-saved-ids.xml`, and the actual guest case
`guest-credentials.saved-ids`, all in the `primitives` phase.

The current [saved-ID review](credential-pairs/SAVED-ID-REVIEW.md) remains
unresolved. Its source-bound diagnostic producer exits **2**, writes
`credential-saved-id-review.json`, and leaves both review and runtime
qualification flags false. That receipt, bounded native observations, or a
passing `guest-credentials.pairs` case cannot replace the separate gate.
A reviewed target contract and corresponding independent guest evidence are
still required; no general update formula has been invented.

## Independent native package lifecycle

The existing [CLI package producer](PACKAGE-PRODUCER.md) requires all earlier
gates, including normal-path runtime and restoration. It excludes the native
package lifecycle gate itself so that package construction is not circular.

The reserved `packages` phase still needs a real execution producer and workflow
integration for:

| Field | Required evidence |
|---|---|
| Gate | `Package-manager install, upgrade and removal` |
| Status | `results/package-lifecycle.status = 0` |
| JUnit | `delivery-runtime/results/package-lifecycle.xml` |
| Required cases | `guest-packages.install`, `guest-packages.upgrade`, `guest-packages.remove`, `guest-packages.rollback` |

Parsed native recipes, archive ownership/modes/signatures/configuration
metadata, and real package-manager install/upgrade/remove/rollback observations
remain necessary. Host file staging, Debian/RPM loop controls and the normal-path
file transaction cannot supply those results.

## Review boundary

The test branch remains an exact frozen candidate. Later report and handoff
documentation can advance the separate review branch without changing that
candidate's result. The combined continuation composes component pins in a new
fork candidate while preserving the existing integration branch and the branch
behind upstream PR #2831. Every newly integrated implementation requires
fresh matching receipts; no earlier failed result is waived or carried forward
as a pass.
