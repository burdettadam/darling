# Fourteenth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`9bddae118f8ec2d9c0a688dcd55ff19117bd591a`](https://github.com/burdettadam/darling/commit/9bddae118f8ec2d9c0a688dcd55ff19117bd591a),
tree `56203614a9e2cb033e311e6cf58817c8cb9a3137`.
Evidence: [public fork run 46979686115](https://github.com/burdettadam/darling/actions/runs/46979686115),
[job 143816933516](https://github.com/burdettadam/darling/actions/runs/46979686115/job/143816933516),
attempt 1, completed 2 December 2026 at 22:20:05 UTC with workflow conclusion
**failure**.

**The complete source build and installation, all 142 host tests, both 32-test
unchanged-sudo recipe suites and the actual native isolation prerequisite
passed. Qualification remains `NOT_QUALIFIED`: 9 gates passed, 10 failed and
5 were not run.** The first connected managed-exec lifecycle increment built
and ran in this exact composition. Privileged-entry and trusted guest ownership
preconditions still fail. The direct-image descriptor handoff developed after
this candidate is outside this execution.

## Exact candidate and receipt

| Record | Exact value |
|---|---|
| Root commit | `9bddae118f8ec2d9c0a688dcd55ff19117bd591a` |
| Root tree | `56203614a9e2cb033e311e6cf58817c8cb9a3137` |
| Root parent | `a7d32c74d7b7aa046b1eb95e134cb9395af7edb9` |
| darlingserver gitlink | `041e85eda5c74ab7b118fa02dff29ac53eaa8e84` |
| XNU gitlink | `c9cfaaeb3fc7408eb15134300c428e3e5cbd6439` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Source branch | `test/sudo-milestones-2-6` |
| Run / attempt / job | `46979686115:1` / `143816933516` |
| Source/runtime receipt SHA-256 | `7cfd5870739fa3968f89d1e3c4724d3db2698ec54210d023fd505efbedfdc53e` |
| Complete decoded job-log SHA-256 | `64cd0a798f504f0272d9731495ee341d5ad2d830387c615cc50845585ad0ba10` |

The saved UTF-8 log is 844,639 bytes. The receipt validates the exact source,
recursive gitlinks and installed runtime. The existing `ci-approval` environment
and free public `ubuntu-26.04` runner were used, without Actions caches or
artifact uploads.

## Passing source, component and guest evidence

All **142/142 host CTests** passed. This includes the five newly required
registrations: `darlingserver_fork_completion`, `darlingserver_readable_object`,
`darlingserver_exec_protocol_transport`, `mldr_exec_transition` and
`mldr_xnu_exec_transition`. The previous 137 required cases remain present.
The complete matched server/XNU/loader source build and installation succeeded.
Both unchanged-sudo recipe suites passed **32/32**.

Ordinary IPC passed **4/4**, file attribute formats **1/1**, and the original
file-object contract **1/1**, including its existing forbidden owner-change
assertions. All four Root prefix lifecycle cases passed: fresh prefix, existing
prefix, shutdown and no survivors. Ordinary ownership persistence passed
**27 preparation checks and 16 verification checks** across restart.

All **eight ordinary-account cases / 189 checks** passed: lookup 16, groups 14,
OpenDirectory 64, same-user PAM account checks 14, denied-shell account checks 21,
unknown-account checks 21, concurrent reentrant lookup 15 and caller-buffer
checks 24. Their authentication and session qualification remain false.

The new host controls establish the scoped component behavior described in
[the protocol-1 implementation record](LIFECYCLE-TRANSITIONS-2026-12-02.md).
Their success does not replace an independent guest credential-boundary result.
Passing ordinary launch and lifecycle also does not establish privileged entry.

## Actual native isolation prerequisite

The native probe reached stage **12 (`COMPLETE`)**, with child errno zero and
command status zero. The runner actually executed the namespace child.

| Observation `(device, inode)` | Outer | Private child |
|---|---|---|
| Mount namespace | `(5, 4026531832)` | `(5, 4026532692)` |
| PID namespace | `(5, 4026531836)` | `(5, 4026532693)` |
| User namespace | `(5, 4026531837)` | Same user namespace |
| `/etc` | `(64512, 44)` | `(64512, 4818468)` |
| `/usr` | `(64512, 1708)` | `(64512, 4818466)` |
| Package database | `(64512, 97978)` | `(64512, 4818471)` |

The private root was `(64512, 4818454)`. Namespace PID 1 was host PID 2589;
the detached worker was namespace PID 3, host PID 2591. The probe observed five
inherited pipe descriptors, two processes in private proc and a fixed private
empty-database `dpkg-query` with status zero and zero output bytes. Both retained
lifetimes were live before SIGKILL (9); cleanup and private-root removal were
observed.

Outer observations were equal before and after, including all **5,247 database
objects**, namespace and directory identities, and absent canaries. Database
entries SHA-256 was
`69c7107ed9ac778f7265ebd24788948a13034c28d196cd8b2cf6efc55fe820d5`;
mount-table SHA-256 was
`287661bed3a0c97a7ecac49893b21bdd5a104bb4b1c02cb4f16e4acbefa28362`.
Both inventory outputs had SHA-256
`76ed85e8b6f76ef2db24567db865e5fd574fac10fda3bcd96241d15060c955a3`.

Separation, unchanged outer inputs, cleanup and private-root removal are true;
there are no reported isolation problems. This early control observed no
source-installed runtime. Guest execution, package installation, package-manager,
runtime, rollback, original-runtime restoration and general sandbox qualification
all remain **false**.

## Remaining failures and unreached work

The distribution and prerequisite failures match the thirteenth candidate.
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
| Complete CLI and host regressions | passed | 142 |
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
| build | 0 | `f534342c0075d3a0fce8fd31ba409359c9becff21f388595fd031c445ce98ee1` |
| system | 0 | `198b1e85a1e3ff31fd6aba8a034c65fa0ddb0e6f37b364ee0516fff900333eb6` |
| primitives | 1 | `f72a60f2421b22c54dbca0cfaaa052add4509c6863dd4c2c33e77d86e503a4f6` |
| direct | 1 | `96909d9a255a7b60c841f6478be205f0eedb94045e6944e1df47ad81913f98f7` |
| delivery-runtime | 1 | `9382793e5fdf7401171a428465a75648783f40690d966f9064de3d8a93d95355` |
| package-artifacts | 1 | `5207b19b5bb473290b367065dfbca3f7cc9a621348bba2e891166ef50e3fdfde` |
