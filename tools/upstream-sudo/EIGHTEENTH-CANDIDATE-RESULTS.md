# Eighteenth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`092e31bc8e46d751a4eddfbeb335c1da5c266bf7`](https://github.com/burdettadam/darling/commit/092e31bc8e46d751a4eddfbeb335c1da5c266bf7),
tree `0bb0f5d9d1106965e820ea27669ac013a97828a9`.
Evidence: [public fork run 47006150795](https://github.com/burdettadam/darling/actions/runs/47006150795),
[job 143911697024](https://github.com/burdettadam/darling/actions/runs/47006150795/job/143911697024),
attempt 1, completed 2 December 2026 at **18:22:50 MST**
(3 December 2026 at 01:22:50 UTC) with workflow conclusion **failure**.

**The complete source build and installation, all 146 host tests, both
32-test unchanged-sudo recipe suites and the actual native isolation
prerequisite passed. Qualification remains `NOT_QUALIFIED`: 9 gates passed,
10 failed and 5 were not run.** Privileged guest entry and trusted guest
ownership prerequisites still fail.

This exact composition adds the ordinary-installation guest metadata declaration
producer and the native Kqchan ordering control. Their required host registrations
both pass on the full runner. The producer declares a partial set of intended
guest metadata; every entry remains unadmitted and no runtime authority is
activated. The separate native-backing-access experiment is outside this source
composition and was not executed by this workflow.

## Exact candidate and receipt

| Record | Exact value |
|---|---|
| Root commit | `092e31bc8e46d751a4eddfbeb335c1da5c266bf7` |
| Root tree | `0bb0f5d9d1106965e820ea27669ac013a97828a9` |
| Root parent | `bc011b4585fea54af2705c1f1099c0caccdd7faa` |
| darlingserver gitlink | `e4438b6346ae1fdc39b0e4a086221b8649f8de6e` |
| XNU gitlink | `539e2b986b55c1e9a6f389de0f0c9252424745a7` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Source branch | `test/sudo-milestones-2-6` |
| Run / attempt / job | `47006150795:1` / `143911697024` |
| Source/runtime receipt SHA-256 | `ab10f1ebd2744cc2f91afd1b8581be31e747666e8f385a04ff074b91421cc22c` |
| Complete decoded job-log SHA-256 | `219a20be464d566fda1595270e972998badb64ecf4f93217e62c65092bd88482` |

The saved UTF-8 log is 851,447 bytes. The receipt validates the exact source,
recursive gitlinks and installed runtime. The existing `ci-approval` environment
and free public `ubuntu-26.04` runner were used, without Actions caches or
artifact uploads.

## Passing source and host evidence

The complete matched server/XNU/loader source build and installation succeeded.
Both unchanged-sudo recipe suites passed **32/32**. The core CTest execution
finished in 15.79 seconds, passing **146/146** named cases. Every required name
from this immutable candidate's acceptance ledger is present exactly once as
passed; no required case is missing. The build phase command and its complete
CLI/host gate both passed.

| Required component registration | Actual runner result |
|---|---|
| `guest_metadata_declarations` | Passed, 5.35 seconds |
| `darlingserver_kqchan_ordering` | Passed, 5.07 seconds |
| `darlingserver_startup_directories` | Passed, 2.64 seconds |
| `xnu_vchroot_object_metadata` | Passed, 1.29 seconds |
| `darlingserver_exec_protocol_transport` | Passed, 4.33 seconds |

All earlier required names remain present, including the Process/exec attempt,
readable-object, fork-completion, original Message and loader/XNU transition
controls. There are no failed host cases in this run. Candidate 16's metadata
compiler-selection failure and candidate 15's transport compilation failure
remain recorded in their respective
[sixteenth](SIXTEENTH-CANDIDATE-RESULTS.md) and
[fifteenth](FIFTEENTH-CANDIDATE-RESULTS.md) results.

The new [installation declaration producer](../../cmake/guest-metadata.md)
authors intended UID/GID/mode for **28 base-image objects: 14 directories and
14 symlinks**. Coverage is explicitly partial. Its 22-case focused suite is the
body of the passing `guest_metadata_declarations` host registration and includes
real private CMake installs. The native Kqchan registration exercises its scoped
receiving/ordering control; it supplies no independent guest transition result.

The complete ordinary installation command succeeded, but the retained Actions
log contains no `share/darling/guest-metadata/core.json` install-path line or
catalog-byte readback. Successful ordinary-install logging prints only its last
15 lines, and final diagnostics print its last 70 lines. This limits the
retained observation of that catalog; it is not evidence that installation
omitted the file. No installed catalog-byte validation, generation admission or
runtime metadata result is claimed from this log.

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
OverlayFS mount with mount ID 337. The server mount namespace was
`(5, 4026532263)`, distinct from the observer's `(5, 4026531832)`; both used user
namespace `(5, 4026531837)`.

The observed super-options are:

```text
rw,lowerdir=/proc/self/fd/6,upperdir=/proc/self/fd/3,workdir=/proc/self/fd/5,nouserxattr
```

This records the descriptor-based lower source in the actual assembled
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
| `/etc` | `(2049, 44)` | `(2049, 8062523)` |
| `/usr` | `(2049, 1707)` | `(2049, 8062521)` |
| Package database | `(2049, 97999)` | `(2049, 8062526)` |

The private root was `(2049, 8062520)`. Namespace PID 1 was host PID 2646;
the detached worker was namespace PID 3, host PID 2648. The probe observed five
inherited pipe descriptors, two processes in private proc and a fixed private
empty-database `dpkg-query` with status zero and zero output bytes. Both retained
lifetimes were live before SIGKILL (9); cleanup and private-root removal were
observed.

Outer observations were equal before and after, including all **5,225 database
objects**, namespace and directory identities, and absent canaries. Database
entries SHA-256 was
`b3108c163529d04e7187d8edf1f3a2b8a16da4df8209329356674413ff93e7e9`;
mount-table SHA-256 was
`ccab289984668f4f7a2f74aafd5a79cc09b0996f32e7bcedd52899ee9546d72b`.
Both inventory outputs had SHA-256
`8d43cb538a8f37b2780b81fdcbdf0420d5ea42562187067e0c29daedb221fbf7`.

Separation, unchanged outer inputs, cleanup and private-root removal are true;
there are no reported isolation problems. This early control observed no
source-installed runtime. Guest execution, package installation, package-manager,
runtime, rollback, original-runtime restoration and general sandbox qualification
all remain **false**.

## Remaining failures and unreached work

There is no failing host case in this candidate. The remaining guest
prerequisite failures match the seventeenth candidate.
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
| Complete CLI and host regressions | passed | 146 |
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
| build | 0 | `0af4d2008dec1668c1fcd5bbee5330ec656a42f560993354087e76799468ddd3` |
| system | 0 | `e0c0921b6eba6c132f6f5e9193ce25e2702a3ce37c2c371c105dc249f552f4c6` |
| primitives | 1 | `4e8b546e202e8840a301cc9169115723254b96a2583571c451044671b30120c7` |
| direct | 1 | `6407e0eb633a54db054c567182e8423463396e002146eec03a865bbfd61020bd` |
| delivery-runtime | 1 | `079c4181f3fedab82fc4dfa9185d23a97aca5559914cd930c4f8080b75553de4` |
| package-artifacts | 1 | `6e0c2e2856e89d36ba7e6ce46e0f0242a1a8452d2467b1a21f79702fab537ab6` |
