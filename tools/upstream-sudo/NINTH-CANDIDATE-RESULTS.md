# Ninth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`a1734f509880b0b3599b2d3a79573ba413b0631a`](https://github.com/burdettadam/darling/commit/a1734f509880b0b3599b2d3a79573ba413b0631a),
tree `849d35fa826a9b0ed732a90cebee21b9ac713cc4`.
Evidence: [public fork run 46926279803](https://github.com/burdettadam/darling/actions/runs/46926279803),
[job 143621909542](https://github.com/burdettadam/darling/actions/runs/46926279803/job/143621909542),
attempt 1, completed 2 December 2026. The exact candidate's acceptance ledger
concluded **NOT_QUALIFIED: 7 passed, 12 failed and 5 not-run gates**, across
24 required gates.

**The full CLI source compilation and installation completed. The build workflow
step failed because one host regression failed: 132 of 133 host CTests passed.**
Both unchanged-upstream-sudo recipes passed **30/30 CTests**. All eight real
guest account cases passed **189 checks**, including the expanded alignment
assertions. The new independent prefix lifecycle gate passed all four cases,
with Root mode recorded for its fresh and restarted server instances.

This is a historical report of this execution. The
[eighth-candidate report](EIGHTH-CANDIDATE-RESULTS.md) remains unchanged.
The ninth candidate adds a passing lifecycle gate but loses the complete-host
gate because of its new capability control: the net count is still seven
passing gates. The credential, ownership and direct-sudo prerequisites remain
unsatisfied.

## Exact source and runtime cohort

| Record | Exact value |
|---|---|
| Root commit | `a1734f509880b0b3599b2d3a79573ba413b0631a` |
| Root tree | `849d35fa826a9b0ed732a90cebee21b9ac713cc4` |
| Root parent | `924a307e03619988e73b8007e649327b7d637e9e` |
| darlingserver gitlink | `14d0a7d7702dc79409ab5c8b9d275830d97609d2` |
| XNU gitlink | `8812a76705edf71298b5679425a93811e4e9dc58` |
| Libinfo gitlink | `a13e682ac4ea66347ed3c75ca1e71496756fcef6` |
| Unchanged upstream sudo | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Run / attempt | `46926279803:1` |
| Job | `143621909542` |
| Source/runtime receipt SHA-256 | `22e8f77cd39296f2fc814eebc4f7b535b215581e416d8efdd191f13e760e905c` |

The final ledger's source/runtime receipt passed. Each invoked phase seal
validated against that cohort, including source revisions, recursive gitlinks
and installed runtime hashes. Seal validity records evidence integrity; it does
not turn a nonzero phase command into a passing functional gate.

The runner reported Ubuntu 26.04.1, image `ubuntu-26.04` version
`20261122.9.1`. The workflow retained the existing public runner,
`ci-approval` environment and no-cache/no-artifact policy.

## Source build, installation and host controls

The log reaches `[100%] Built target curlexe`, completes
`darling-install`, and records installed kernel-library and dyld hashes before
starting host CTest. There is no compiler or linker failure in this run.
The isolated sudo build subsequently completes, both source/runtime
verifications pass, and the build phase seals with command status **1** because
the required host test suite returned **8**.

Every one of the original 128 required host names is present and passed.
The five added component controls have these exact results:

| Added host case | Result |
|---|---|
| `darlingserver_filesystem_object` | Passed |
| `darlingserver_filesystem_capabilities` | Failed |
| `darlingserver_process_info` | Passed |
| `xnu_process_info_credentials` | Passed |
| `libinfo_reentrant_storage` | Passed |

The capability control prints three passing
`unavailable declarations return the required error and preserve references`
rows, then one failed row with that same assertion. It is the only failed host
CTest and the first failing workflow prerequisite. Its failure is retained in
the complete CLI/host gate; successful compilation and installation do not
waive it.

The early native fork-controller suite passed **28 controls**, and the early
lifecycle producer/result suite passed **25 controls**. Both the isolated and
system-layout sudo recipes passed their full **30 CTests**. These recipe passes
include test machinery and source-build controls; they do not establish
privileged guest behavior.

### Separate repair diagnosis

The host failure is localized to the capability fixture's unavailable-declaration
matrix. This log identifies the failed assertion but does not print which
compile-time variant failed or demonstrate a production filesystem operation
failure. Any subsequent header-compatibility diagnosis or fixture repair is
separate from this candidate's result. This report records no repaired run.

## Root prefix lifecycle

The independent lifecycle producer records these four passing cases:

| Case | Observed result |
|---|---|
| `guest-lifecycle.fresh` | Initially absent prefix started; the ordinary guest created its bound marker. |
| `guest-lifecycle.existing` | The restarted prefix preserved the same marker and ordinary identity. |
| `guest-lifecycle.shutdown` | Bounded shutdown completed for both instances. |
| `guest-lifecycle.no-survivors` | The required stopped-state observations completed. |

Both native mode observations report **Root**, with ordinary native/guest
UID/GID **1001**. The JUnit record contains four tests, zero failures, zero
errors and zero skips. Its source, run and receipt match the final primitives
phase seal.

| Lifecycle evidence | SHA-256 |
|---|---|
| Observations JSON | `4aceaa455fb084ed15ab8f545ef0d16fef4d1d48ba24f851fa5b2592623583e6` |
| Lifecycle JUnit | `3fcdfa742250590d04876f75a73bd7a9399cdfa5374679e6a42985d7285b95e9` |
| Fresh mode log | `11fb027b135905ad504091b042a869667b11f578cc5fe93537209d241d9507f9` |
| Existing mode log | `6574f828f7808f414d80905e298ccf99ceda85282fd3129af300761c3eb63da8` |

These observations establish the bounded lifecycle gate for this Root-mode
cohort. They do not qualify Rootless or NonRoot mode, storage migration,
package lifecycle or privileged credentials. The blocked package artifact
report still has its own `observed_startup_mode: null`; the independent
lifecycle result does not rewrite that report.

## Eight ordinary-account cases

The candidate selects the Libinfo storage correction at `a13e682`.
The signed account image runs through the real source-built SDK/runtime and
links CoreFoundation, OpenDirectory and PAM. All cases require ordinary
real/effective UID/GID 1001 and unchanged installed groups.

| Case | Checks | Result |
|---|---:|---|
| `guest-accounts.lookup` | 16 | Public lookup and bounded enumeration passed. |
| `guest-accounts.groups` | 14 | Group lookup, enumeration and membership discovery passed. |
| `guest-accounts.opendirectory` | 64 | Public local/search-node attributes and membership matched. |
| `guest-accounts.pam-same-user` | 14 | Ordinary account-only PAM transaction passed. |
| `guest-accounts.pam-denied-shell` | 21 | Positive transaction and expected shell-account rejection passed. |
| `guest-accounts.pam-unknown` | 21 | Positive transaction and expected unknown-account rejection passed. |
| `guest-accounts.reentrant-concurrent` | 15 | Four threads completed 256 calls with independent retained results. |
| `guest-accounts.reentrant-buffers` | 24 | All four APIs passed alignment, bounded-storage, `ERANGE`, exterior-guard and retry assertions. |
| **Total** | **189** | **Eight passing cases, zero failures.** |

The concurrent case records 64 calls per API across four threads. The buffer
case now asserts valid caller storage at every pointer-alignment offset for
each of `getpwnam_r`, `getpwuid_r`, `getgrnam_r` and `getgrgid_r`, including
the returned group-member vector's alignment and bounds. Its four added
aggregate assertions increase the earlier buffer case from 20 to 24 checks.
These are the expanded assertions executed by this candidate, not an inferred
pass from the eighth candidate's smaller fixture.

| Account evidence | SHA-256 |
|---|---|
| Account fixture image | `bb4d154798eb37ba3e42e371feaed1beb1eaa736849c8e884c7abe0ce2ab7f3d` |
| Account JUnit | `78e7bb1363b99bb84ecc96f451e7e0de773fda1608ec0805c006da25830a5ed9` |
| PAM inputs, before and after | `1362d11e296367554385ff3f04d314d03d495912983c94a4c9351590afe1d786` |
| Staged account manifest | `097050fe07a49c1d0d4cb3d1cdde09b1ed8e1b9330987512360a8f822de2c989` |

This evidence does not establish all cold provider-publication interleavings,
integer-width boundaries or general Libinfo thread safety. This run contains
the storage revision identified above. The account-only PAM results explicitly
leave password authentication and sessions unqualified.

## Remaining ownership and credential failures

The ordinary IPC gate passed four cases, and the file-attribute-format gate
passed its one case. The ordinary group lane passed 22 checks, but the three
set-ID lanes failed their required execution identity. The paired-ID fixture
also rejected its root-owned mode-6755/privileged-entry prerequisites.

All three credential-completion cases observed
`ruid:euid:rgid:egid = 1001:1001:1001:1001`, while requiring
`1001:0:1001:0`. They stopped before the concurrent credential, child
activation or exec-transition bodies. Thus the passing native Process and XNU
observer controls do not yet constitute independent guest transition evidence.

The partial fork-boundary report records `status: not_reached`,
`stage: connect`, an empty event list, no native exit observations and completed
cleanup. Its stage-1 fixture record has all four IDs equal to 1001; fork,
full-transition and exec-boundary qualification flags are false. The normalized
error packet carries 22 while guest stderr prints errno 0 for the failed
assertion; this is not an observed failing syscall with `EINVAL`.
Neither a fork ordering nor a managed-exec boundary was observed.

The 98-check file-object fixture has two failed give-away assertions:
descriptor and alternate-name owner changes return success where the ordinary
caller expects `EPERM`. The four 57-check privilege lanes retain **6, 7, 9 and
14** failures, including guest-visible ownership, set-ID identity, taint and
saved-ID recovery assertions. Those aggregate failures do not supply new
undocumented saved-ID semantics.

Ordinary ownership persistence passes its 27 preparation and 16 post-restart
checks. Copy-up preparation and verification stop at the lower object's
ownership precondition: guest-visible `1001:1001/0666` versus expected
`0:0/0666`. The write/truncate body is not reached. A subsequent native
inspection reports the absent prefix path
`/opt/darling-ownership-contracts/lower` and the ownership sequence returns
nonzero. The missing upper path after an unreached mutation is not independent
proof that an attempted copy-up failed.

The separate bootstrap diagnostics establish the ownership mismatch directly:
the native installed sudo image is `0:0:4755`, but guest stat reports
`1001:1001:104755`; native sudoers is `0:0:0440`, while guest stat reports
`1001:1001:100440`. Sudo rejects the guest-visible ownership of its configuration
and executable. The legacy bootstrap attempts then fail with
`Setting sudo user ID 0 failed: Operation not permitted`.

All 32 direct cases were attempted: the eight ordinary-account cases passed,
while the existing **24** policy, privileged PAM, authentication and command
cases failed. Eleven policy cases could not pass their common direct-root
positive prerequisite. The raw-PAM case failed its first set-ID entry check,
and all five authentication cases also failed privileged entry. PAM guest
metadata disagreed with the independently staged expectation. Seven command
drivers reached transport/reap checks, but sudo rejected ownership before
executing their target probes. These early failures do not qualify negative
policy/password decisions or command execution semantics.

## Complete acceptance ledger

This table is transcribed from this run's final acceptance JSON. The test
counts belong to their gates; some gates share evidence, so summing the column
would double-count executions.

| Required gate | Status | Recorded tests |
|---|---|---:|
| Complete CLI and host regressions | failed | 133 |
| Unchanged sudo build | passed | 30 |
| Ordinary IPC | passed | 4 |
| File attribute formats | passed | 1 |
| Supplementary groups | failed | 4 |
| File object contracts | failed | 1 |
| Independent set-ID and access | failed | 4 |
| Documented paired IDs | failed | 1 |
| Independent guest run completion | failed | 4 |
| Credential visibility, child independence and exec results | failed | 3 |
| Credential fork and exec transition boundaries | not_run | 0 |
| Reviewed saved-ID transition rules | not_run | 0 |
| Persistent ownership and copy-up | failed | 2 |
| Direct sudo and policy | failed | 11 |
| Active policy rejection | not_run | 0 |
| Ordinary account, directory and PAM account checks | passed | 8 |
| Real PAM and account/session | failed | 1 |
| Sudo authentication and account rejection | failed | 5 |
| Arguments, environment, PTY, signals, status | failed | 7 |
| System layout build | passed | 30 |
| Package inventory and file rehearsal | passed | 30 |
| Normal-path fresh/upgrade/persistence/rollback | not_run | 0 |
| Package-manager install, upgrade and removal | not_run | 0 |
| Prefix lifecycle and shutdown | passed | 4 |

The five not-run gates retain their missing or blocked prerequisites.
Complete fork/exec transition evidence and reviewed saved-ID results were
absent. Active policy rejection was not invoked because its required positive
direct-policy cohort failed. Normal delivery and restoration recorded blocked
preflights, and the package lifecycle phase was not invoked.

The package artifact report records an empty command list,
`guest_execution: false`, `installation_changed: false` and
`package_manager_qualified: false`. It stops before genuine candidate package
preparation or installation. System inventory and file rehearsal passing does
not change that boundary.

## Phase seals and conclusion

| Invoked phase | Command status | Recorded outcome |
|---|---:|---|
| `build` | 1 | Full compile/install and isolated sudo recipe complete; one host CTest failed. |
| `system` | 0 | System sudo recipe, inventory and file rehearsal passed. |
| `primitives` | 1 | Lifecycle passed; ownership and privileged-entry failures remained. |
| `direct` | 1 | Eight account cases passed; the other 24 direct cases failed. |
| `delivery-runtime` | 1 | Blocked before normal-path replacement. |
| `package-artifacts` | 1 | Blocked before genuine candidate archive work. |

All six invoked phase seals and the final source/runtime receipt passed their
integrity checks. Functional qualification remains **NOT_QUALIFIED** with
**7 passed, 12 failed and 5 not-run gates**. No passing host control, isolated
recipe, lifecycle case or account-only result fills the failed or absent
privileged gates.
