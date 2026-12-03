# Seventeenth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`bc011b4585fea54af2705c1f1099c0caccdd7faa`](https://github.com/burdettadam/darling/commit/bc011b4585fea54af2705c1f1099c0caccdd7faa),
tree `8a08d4c7528a69dd510bfbfc91245ece34cea150`.
Evidence: [public fork run 47000943829](https://github.com/burdettadam/darling/actions/runs/47000943829),
[job 143893098927](https://github.com/burdettadam/darling/actions/runs/47000943829/job/143893098927),
attempt 1, completed 2 December 2026 at **17:43:32 MST**
(3 December 2026 at 00:43:32 UTC) with workflow conclusion **failure**.

**The complete source build and installation, all 144 host tests, both
32-test unchanged-sudo recipe suites and the actual native isolation
prerequisite passed. Qualification remains `NOT_QUALIFIED`: 9 gates passed,
10 failed and 5 were not run.** Privileged guest entry and trusted guest
ownership prerequisites still fail.

This exact composition contains the Root startup-directory reference foundation
and the correction for candidate 16's empty-compiler metadata registration.
The new startup-directory registration and corrected metadata registration both
pass on the full runner. The image-installation metadata producer and later
Kqchan transport control developed afterward are outside this source cohort.

## Exact candidate and receipt

| Record | Exact value |
|---|---|
| Root commit | `bc011b4585fea54af2705c1f1099c0caccdd7faa` |
| Root tree | `8a08d4c7528a69dd510bfbfc91245ece34cea150` |
| Root parent | `3aedc87309e25b563370b1513d1cbcccee21e3b4` |
| darlingserver gitlink | `835fcaa7e2b5b672a7b31f15151c9819e689e10b` |
| XNU gitlink | `539e2b986b55c1e9a6f389de0f0c9252424745a7` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Source branch | `test/sudo-milestones-2-6` |
| Run / attempt / job | `47000943829:1` / `143893098927` |
| Source/runtime receipt SHA-256 | `eec8662011d04596aefa8579b94969dcc131eb5a825915f7e51b043e29fccca3` |
| Complete decoded job-log SHA-256 | `2888004e60c9cbb6fe8d8261470d8aa7844387ca98988cb1bab57b068c2a27e2` |

The saved UTF-8 log is 845,838 bytes. The receipt validates the exact source,
recursive gitlinks and installed runtime. The existing `ci-approval` environment
and free public `ubuntu-26.04` runner were used, without Actions caches or
artifact uploads.

## Passing source and host evidence

The complete matched server/XNU/loader source build and installation succeeded.
Both unchanged-sudo recipe suites passed **32/32**. The core CTest execution
finished in 12.84 seconds, passing **144/144** named cases. The build phase
command and its complete CLI/host gate both passed.

| Required component registration | Actual runner result |
|---|---|
| `darlingserver_startup_directories` | Passed, 2.30 seconds |
| `xnu_vchroot_object_metadata` | Passed, 1.28 seconds |
| `darlingserver_exec_protocol_transport` | Passed, 4.27 seconds |

All earlier required names remain present, including the Process/exec attempt,
readable-object, fork-completion, original Message and loader/XNU transition
controls. There are no failed host cases in this run.

The integrated metadata registration now uses its native compiler default when
the optional `HOST_CC` selection is absent or empty. It invokes the unchanged
driver and controls instead of attempting to execute `-D_GNU_SOURCE`. The
required registration's actual success here resolves that composed execution
failure; it does not amend the failed
[sixteenth run](SIXTEENTH-CANDIDATE-RESULTS.md). The earlier transport-driver
compilation failure remains in the
[fifteenth record](FIFTEENTH-CANDIDATE-RESULTS.md).

The source and native control boundaries are recorded in the
[startup-directory implementation](STARTUP-DIRECTORIES-2026-12-02.md),
[held-object metadata implementation](RESOLVED-METADATA-2026-12-02.md) and
[exec source handoff](EXEC-IMAGE-HANDOFF-2026-12-02.md). Passing these host
controls does not establish guest metadata authority, privileged entry or a
complete guest credential transition.

## Passing ordinary guest evidence

Ordinary IPC passed **4/4**, file attribute formats **1/1**, and the original
file-object contract **1/1**, including its existing forbidden owner-change
assertions. All four Root prefix lifecycle cases passed: fresh prefix, existing
prefix, shutdown and no survivors. Ordinary ownership persistence passed
**27 preparation checks and 16 verification checks** across restart.

All **eight ordinary-account cases / 189 checks** passed: lookup 16, groups 14,
OpenDirectory 64, same-user PAM account checks 14, denied-shell account checks 21,
unknown-account checks 21, concurrent reentrant lookup 15 and caller-buffer
checks 24. Their authentication and session qualification remain false.

The passing controls establish only their scoped component behavior. Passing
ordinary launch and lifecycle does not establish privileged entry. The separate
five-case native fork-admission experiment was not executed by this workflow
and supplies no guest qualification result here.

## Actual Root kernel-overlay setup observation

Both ownership mount observers identify Root mode, a matching installed server
and prefix, and native server UID/GID **1001:1001**. They report an actual kernel
OverlayFS mount with mount ID 336. The server mount namespace was
`(5, 4026532263)`, distinct from the observer's `(5, 4026531832)`; both used user
namespace `(5, 4026531837)`.

The observed super-options are:

```text
rw,lowerdir=/proc/self/fd/6,upperdir=/proc/self/fd/3,workdir=/proc/self/fd/5,nouserxattr
```

This records the new descriptor-based lower source in the actual assembled
mount, together with successful ordinary lifecycle on the composed server.
The observer does not expose the complete `StartupDirectories` capture state or
an installed metadata admission result. The retained-directory foundation still
does not grant guest ownership, authorize copy-up or activate set-ID. Rootless,
NonRoot and other backend behavior are not qualified by this Root-mode run.

## Actual native isolation prerequisite

The native probe reached stage **12 (`COMPLETE`)**, with child errno zero and
command status zero. The runner actually executed the namespace child.

| Observation `(device, inode)` | Outer | Private child |
|---|---|---|
| Mount namespace | `(5, 4026531832)` | `(5, 4026532260)` |
| PID namespace | `(5, 4026531836)` | `(5, 4026532261)` |
| User namespace | `(5, 4026531837)` | Same user namespace |
| `/etc` | `(2049, 44)` | `(2049, 8062509)` |
| `/usr` | `(2049, 1707)` | `(2049, 8028185)` |
| Package database | `(2049, 97999)` | `(2049, 8062522)` |

The private root was `(2049, 8028184)`. Namespace PID 1 was host PID 2637;
the detached worker was namespace PID 3, host PID 2639. The probe observed five
inherited pipe descriptors, two processes in private proc and a fixed private
empty-database `dpkg-query` with status zero and zero output bytes. Both retained
lifetimes were live before SIGKILL (9); cleanup and private-root removal were
observed.

Outer observations were equal before and after, including all **5,225 database
objects**, namespace and directory identities, and absent canaries. Database
entries SHA-256 was
`75adef76a3ca94c120e76000a430adbe95b1f431508c9656a0cb428aee28220d`;
mount-table SHA-256 was
`07c0d368d4f65bee24854834d6031ab863c4f09cc17752121aeb45be868ce1bb`.
Both inventory outputs had SHA-256
`d838bfe751756fa4cebf11d6744133a6d8849ead76176a04e61f49fe7012cfd7`.

Separation, unchanged outer inputs, cleanup and private-root removal are true;
there are no reported isolation problems. This early control observed no
source-installed runtime. Guest execution, package installation, package-manager,
runtime, rollback, original-runtime restoration and general sandbox qualification
all remain **false**.

## Remaining failures and unreached work

There is no failing host case in this candidate. The remaining guest
prerequisite failures match the sixteenth candidate.
Supplementary groups is the first failing guest family: the ordinary case
passes, while the three set-ID cases fail expected identities. All four
independent privilege/access cases fail. Paired-ID and credential-completion
fixtures still fail their root/set-ID entry requirements. They do not qualify
the later paired saved-ID, concurrent mutation, child-independence or exec
transition bodies.

The separate fork-boundary producer reports `not_reached`; its controller
records rejection at stage 1 with `EINVAL`. The fixture's diagnostic line prints
stage 1 and errno zero, so those two distinct observations must not be collapsed
into a successful boundary observation. Cleanup completes. Fork, exec-boundary
and full-transition qualification remain false; the combined credential-boundary
and reviewed saved-ID gates remain `not_run`.

Single-file copy-up preparation and verification each fail **1 of 3 checks**
because guest ownership is `1001:1001`, expected `0:0`. Hard-link preparation
fails **3 of 11 checks**, covering lower directory/name owners. Verification
fails **3 of 8 checks**, including a missing renamed alias. Preparation stopped
before the write and rename; the later missing path is not evidence of alias
loss after a performed rename.

Direct sudo still rejects its non-root guest owner; the bootstrap set-UID
diagnostics fail with `EPERM`. Direct policy fails **11/11**, extended PAM
**1/1**, sudo authentication **5/5** and command contracts **7/7**. These remain
prerequisite failures, with dependent authentication, account/session, policy,
environment, terminal, signal and exit-status behavior unqualified.

Active-policy rejection is not invoked because its direct positive control
fails. Normal-path runtime/restoration and package artifact preparation are
blocked. Package-manager installation, upgrade, removal and rollback do not run.
Passing native isolation and file rehearsal do not supply those results.

## Complete qualification ledger

Counts below are ledger test counts, not assertions inside fixtures.

| Gate | Status | Tests |
|---|---|---:|
| Complete CLI and host regressions | passed | 144 |
| Unchanged sudo build | passed | 32 |
| Ordinary IPC | passed | 4 |
| File attribute formats | passed | 1 |
| Supplementary groups | failed | 4 |
| File object contracts | passed | 1 |
| Independent set-ID and access | failed | 4 |
| Documented paired IDs | failed | 1 |
| Independent guest run completion | failed | 4 |
| Credential visibility, child independence and exec results | failed | 3 |
| Credential fork and exec transition boundaries | not_run | 0 |
| Reviewed saved-ID transition rules | not_run | 0 |
| Persistent ownership and copy-up | failed | 3 |
| Direct sudo and policy | failed | 11 |
| Active policy rejection | not_run | 0 |
| Ordinary account, directory and PAM account checks | passed | 8 |
| Real PAM and account/session | failed | 1 |
| Sudo authentication and account rejection | failed | 5 |
| Arguments, environment, PTY, signals, status | failed | 7 |
| System layout build | passed | 32 |
| Package inventory and file rehearsal | passed | 32 |
| Normal-path fresh/upgrade/persistence/rollback | not_run | 0 |
| Package-manager install, upgrade and removal | not_run | 0 |
| Prefix lifecycle and shutdown | passed | 4 |

## Phase seals

These seals validate the evidence cohort separately from command success.
Nonzero phase commands remain failures. Active-policy and packages were not
invoked and have no phase seals.

| Phase | Command status | Seal SHA-256 |
|---|---:|---|
| build | 0 | `d76a7720d829a1be35854ed3df2ebf3abfa6cc240fd26f8fcc777e206e3b13cf` |
| system | 0 | `935225a1e7b5ee9564c1f7b8e56dd6c8489e9b93e3ae86bb96245e351b613bc3` |
| primitives | 1 | `0e01a7074d4ddfec6b783ad40d32c0d8bf5935e82518fc1e7ff4ce8e3a6249b5` |
| direct | 1 | `6243dd30eec546d8e3fa5ca5658c3dd0a598689ba34d136162686ee025c439ee` |
| delivery-runtime | 1 | `40329647ea5d538c4bc9db68d9dc813ec0981b3a11639e782860907586aad706` |
| package-artifacts | 1 | `9b8e491cf322895dfa735c7bf5306ff36a8ce36a9f222b7788d1590b7564b723` |
