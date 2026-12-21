# Twelfth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`473b1769a8b42db5dd116f51a276407de2bdeea2`](https://github.com/burdettadam/darling/commit/473b1769a8b42db5dd116f51a276407de2bdeea2),
tree `1c542080321b65b4842158cd938ae8a2b9900c31`.
Evidence: [public fork run 46937688023](https://github.com/burdettadam/darling/actions/runs/46937688023),
[job 143663482865](https://github.com/burdettadam/darling/actions/runs/46937688023/job/143663482865),
attempt 1, completed 2 December 2026 with workflow conclusion **failure**.

**The actual native isolation prerequisite, complete source build and installation,
136/136 host tests, and both 32/32 sudo recipe suites passed. The original file-object
guest gate also passed. Qualification remains `NOT_QUALIFIED`: 9 gates passed,
10 failed and 5 were not run.** This report records this exact execution; later
component changes are outside its evidence.

## Exact candidate and receipt

| Record | Exact value |
|---|---|
| Root commit | `473b1769a8b42db5dd116f51a276407de2bdeea2` |
| Root tree | `1c542080321b65b4842158cd938ae8a2b9900c31` |
| Root parent | `8a85323194099ac839e5f286bc4f8995f9057f8b` |
| darlingserver gitlink | `9d3d3f866eef9b84ac7983d59a15b4f8c25f1ce1` |
| XNU gitlink | `c22807a0d9caf8eec275560cb77bb77f6a4f61f7` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Run / attempt / job | `46937688023:1` / `143663482865` |
| Source/runtime receipt SHA-256 | `b6b9c66f3f7e1fb798616c7ab17fff0d06c2cf0357b29f45b25f2ee19e8b71e1` |

The ledger validates the source/runtime receipt and exact component pins. The run
used the existing public `ubuntu-26.04` runner and `ci-approval` environment, without
caches or uploaded artifacts. The saved complete job-log text has SHA-256
`31bd2d13bb2bea05052d16897e574422a49f9c2d1e6c597dbd9a1ff14e9e4c8f`.

## Actual native isolation prerequisite

The corrected probe reached stage **12 (`COMPLETE`)**, with zero child errno and
command exit zero. This is actual privileged namespace execution on the runner,
in addition to the ordinary controller controls.

| Observation | Outer | Private child |
|---|---|---|
| Mount namespace `(device, inode)` | `(5, 4026531832)` | `(5, 4026532307)` |
| PID namespace `(device, inode)` | `(5, 4026531836)` | `(5, 4026532308)` |
| User namespace `(device, inode)` | `(5, 4026531837)` | Same user namespace |
| `/etc` identity | `(66305, 44)` | `(66305, 8062491)` |
| `/usr` identity | `(66305, 1707)` | `(66305, 8062489)` |
| Package database identity | `(66305, 97999)` | `(66305, 8062494)` |

The private root was `(66305, 8062488)`. The child reported namespace PID 1
(host PID 2426), five inherited pipe descriptors, and two processes in its private
proc view. The fixed private empty-database `dpkg-query` exited zero with zero
output bytes. A detached worker was observed as namespace PID 3 (host PID 2428).
Both retained process lifetimes were nonterminal immediately before teardown;
SIGKILL (9) terminated the namespace init and worker, and cleanup was observed.

The before/after outer observations were identical, including all 5,225 database
objects, directory and namespace identities, and absent outer canaries:

| Preserved observation | SHA-256 |
|---|---|
| Database entries | `398ec605ef18cc5e2b85507c192d11314071c012d91418fac4d7e1b276e865db` |
| Mount table | `3cd0f256f66bef72331a143aeba08462928af3e763d1dff00bb4bfdfd86abc72` |
| Before and after inventory output | `fd1e0caea03e73b31573ca6d8b3e1e04b0a273815632783feac02c9880c2eea0` |
| Actual native probe output | `3aec55bce544e2501f40785a321989381af1168313acaa5a23ffdb3ce83667b4` |

`separation_observed`, `outer_inputs_unchanged`, `cleanup_observed` and
`private_root_removed` are true; the problems list is empty. This early control
explicitly observed no source-installed runtime. It demonstrates the fixed native
filesystem/process separation and forced-cleanup invocation. `guest_execution`,
`package_installation`, `package_manager_qualified`, `runtime_qualified`,
`rollback_qualified`, `original_runtime_restoration_qualified` and
`general_security_sandbox_qualified` all remain **false**.

## Built and passing guest evidence

The complete source build and installation succeeded. All **136 host CTests**
passed, including the previously failing Libinfo cold-initialization control.
The unchanged sudo recipe and system-layout recipe each passed **32/32**.

`guest-files.object-lifecycle` passed. Its existing owner-denial assertions require
`EPERM` for giving an ordinary owner's file to another UID through both the open
descriptor and another hard-link name, and verify unchanged object state. The
original gate therefore passes in this run; the log reports its successful CTest
result without printing each successful assertion. This does not qualify root-owned
lower files or copy-up ownership.

Ordinary IPC passed **4/4**, file attribute formats **1/1**, and Root lifecycle
**4/4**: fresh prefix, existing prefix, shutdown and no survivors. Lifecycle
observations are bound to this source and receipt with expected native UID/GID
1001. Ordinary ownership persistence passed **27 preparation checks** and
**16 verification checks** across restart.

All **eight ordinary account cases, 189 checks**, passed: lookup 16, groups 14,
OpenDirectory 64, same-user PAM account checks 14, denied-shell account checks 21,
unknown-account checks 21, concurrent reentrant lookup 15, and reentrant caller-buffer
checks 24. These retain `authentication=unqualified` and `session=unqualified`.

## Remaining failures and unreached bodies

The first failing guest family is supplementary groups: its ordinary case passes,
while setuid, setgid and combined set-ID cases fail. Independent privilege/access
cases fail **4/4**. The paired-ID fixture and all three credential-completion cases
fail their required entry prerequisites: the selected fixture is not observed with
root ownership/effective root IDs, and the ordinary caller remains
`ruid=euid=rgid=egid=1001`. Those failures do not provide results for the later
paired saved-ID formulas, concurrent transitions, child independence or exec
transition bodies.

The separate fork-boundary producer reports `not_reached`, fixture stage 1 with
`EINVAL`, and all fork/exec/full-transition qualification flags false. It completes
cleanup but does not supply the combined transition-boundary gate. Both that gate
and reviewed saved-ID rules remain `not_run`.

Single-file copy-up preparation and verification each fail **1 of 3 checks**:
observed ownership is `1001:1001`, expected `0:0`. Hard-link preparation fails
**3 of 11 checks**, solely the parent directory and two lower-name ownership
expectations. Exactly two links and same-object alias identity pass before mutation.
Verification fails **3 of 8 checks**: directory owner, source owner and the missing
renamed alias. Preparation never reached the write/rename; the missing alias is
not evidence that a performed rename lost it.

Startup and restarted mount observations both record kernel `overlay`,
`rw,relatime`, with super-options
`rw,lowerdir=/usr/libexec/darling,upperdir=/proc/self/fd/3,workdir=/proc/self/fd/5,nouserxattr`.
The `index` setting is not reported. These native mount observations do not qualify
guest ownership or post-copy-up hard-link semantics.

Direct policy fails **11/11**, extended PAM **1/1**, sudo authentication **5/5**,
and command contracts **7/7**. The direct phase consequently has **8 passing account
cases and 24 failures**. The extended PAM and authentication fixtures reject the
missing ordinary-to-root entry before their authentication/session bodies. Policy
and command failures retain their failed direct-sudo identity prerequisites; they
do not prove the requested denial, environment, PTY, signal or status behavior.

Active-policy rejection is not invoked because the direct positive policy gate
fails. Normal-path runtime/restoration records are `blocked`, and package-manager
lifecycle is not invoked. Debian artifact preparation also reports `blocked`, with
an empty commands list, before source copying or package builds. System-layout
inventory and file rehearsal pass; native
isolation success does not turn these blocked delivery operations into executed
install, upgrade, removal or rollback results.

## Complete qualification ledger

Counts below are ledger test counts, not the number of assertions inside fixtures.

| Gate | Status | Tests |
|---|---|---:|
| Complete CLI and host regressions | passed | 136 |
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

Each listed seal validates the evidence cohort. A valid seal is separate from the
phase command's success: the failing commands below remain nonzero. The ledger
records active-policy and packages as not invoked, without phase seals.

| Phase | Command status | Seal SHA-256 |
|---|---:|---|
| build | 0 | `4d951fad3cd49f20e8d9980986111ee94721b390f4a1ddcde10c0d456bf361d7` |
| system | 0 | `6471de863c9cacd112abe06b4a161933d3e00b2cbde8b920a50d34a70418fc3e` |
| primitives | 1 | `2e21b9aee1333ee78cb50b920667b232340f92ba31402e10937ae37d3952a950` |
| direct | 1 | `0df367e3db2e3922e2db3176f76e2a0c31a24f637ff02d8be55e522adc975c84` |
| delivery-runtime | 1 | `c9f61c966b9646b6f5ff55a00f3ee1c9af896e9484f4293f70b2f38cebafbbed` |
| package-artifacts | 1 | `5c14fcab3f196334a5cb7ebb53c162d7424a0c828c56acf543a3db6586d04207` |

The original 24-gate ledger remains **9 passed / 10 failed / 5 not_run**. No
replacement, authentication, package lifecycle, saved-ID or complete fork/exec
transaction qualification follows from this run.
