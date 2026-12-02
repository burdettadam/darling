# Tenth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`d2026b7bb05179dd534dc268473f7a85484d434a`](https://github.com/burdettadam/darling/commit/d2026b7bb05179dd534dc268473f7a85484d434a),
tree `6cc9288602be47a8521def50c1209c7ff1c5b25a`.
Evidence: [public fork run 46932242846](https://github.com/burdettadam/darling/actions/runs/46932242846),
[job 143643831329](https://github.com/burdettadam/darling/actions/runs/46932242846/job/143643831329),
attempt 1, completed 2 December 2026. The acceptance ledger records
**NOT_QUALIFIED: 7 passed, 12 failed and 5 not-run gates**, across 24 required gates.

**The complete Darling CLI source build and installation succeeded. The host
suite passed 133 of 134 CTests; its new Libinfo cold-initialization control
failed while compiling an actual-source native fixture.** Both unchanged-sudo
recipes passed **31/31 CTests**. All eight ordinary-account guest cases passed
**189 checks**, and all four Root prefix lifecycle cases passed. The expanded
ownership run observed both kernel overlay mounts and the initial lower hard-link
pair, but failed ownership prerequisites before copy-up or alias rename.

This report describes only this execution. The
[ninth-candidate report](NINTH-CANDIDATE-RESULTS.md) remains historical and
unchanged. The filesystem capability control that failed in the ninth candidate
passes in this run;
the new cold-initialization fixture compile failure keeps the complete-host
gate failed. Later repairs and development do not change this run's result.

## Exact source and runtime cohort

| Record | Exact value |
|---|---|
| Root commit | `d2026b7bb05179dd534dc268473f7a85484d434a` |
| Root tree | `6cc9288602be47a8521def50c1209c7ff1c5b25a` |
| Root parent | `a1734f509880b0b3599b2d3a79573ba413b0631a` |
| darlingserver gitlink | `fdcbd48853a260be5430dffa69ef49f07d647c17` |
| XNU gitlink | `8812a76705edf71298b5679425a93811e4e9dc58` |
| Libinfo gitlink | `275ece46d597351456ab4bf400b20ef5d3737518` |
| Unchanged upstream sudo | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Run / attempt | `46932242846:1` |
| Job | `143643831329` |
| Source/runtime receipt SHA-256 | `70bd510b37592475135560257c75aa307d667cb6111f7b3e5d201827d9e3a825` |

The final receipt passed, and all six invoked phase seals passed their
integrity checks against this source/runtime cohort. The `system` phase
command returned zero; `build`, `primitives`, `direct`, `delivery-runtime`
and `package-artifacts` each retained command status 1. A valid seal binds
the evidence and preserves these failures; it does not make its command pass.
The `active-policy` and `packages` phases were not invoked.

The runner reported Ubuntu 26.04.1, image `ubuntu-26.04` version
`20261122.9.1`. The workflow used the existing public runner and `ci-approval`
environment, without caches or uploaded artifacts.

## Source build, installation and the first failing prerequisite

The log reaches `[100%] Built target curlexe`, runs `darling-install`,
records the installed runtime, then runs host CTest. The unchanged sudo
build completes afterward. Live source, recursive gitlink and installed-image
verification passes before the build phase seals. The full Darling build
did not stop at a production compiler or linker error.

All original **128** required host test names are present and passed.
The six added component controls have these exact results:

| Added host case | Result |
|---|---|
| `darlingserver_filesystem_object` | Passed |
| `darlingserver_filesystem_capabilities` | Passed |
| `darlingserver_process_info` | Passed |
| `xnu_process_info_credentials` | Passed |
| `libinfo_reentrant_storage` | Passed |
| `libinfo_cold_initialization` | Failed during native fixture compilation |

The new control reports native compiler
`cc (Ubuntu 15.2.0-16ubuntu1) 15.2.0`. The extracted
`si_module_with_name` body in `publication.inc:53` calls `asprintf` without
checking its return value. The compiler diagnoses
`[-Werror=unused-result]` because the native declaration carries
`warn_unused_result`. The driver retains `-Wall -Wextra -Werror` and
`-fsanitize=thread`; its compile command returns 1 before the first cold
publication executable exists. Host CTest returns 8, and the enclosing build
phase returns 1.

This is the first failed workflow prerequisite. **No cold-initialization
concurrency or sanitizer case executed in this CI run.** The native compile
failure does not demonstrate that the revised once protocol races, and local
controls from another toolchain cannot substitute for this missing CI result.
The actual production fallback's unchecked allocation result is a separate,
bounded repair target; this report records no repaired or rerun outcome.

The early native fork-controller suite passed **28 controls**, and the early
lifecycle producer/result suite passed **26 controls**. The isolated and
system-layout sudo recipes each passed all **31 CTests**. These recipe results
include build and evidence controls; they do not establish privileged guest
execution or a native package transaction.

## Root prefix lifecycle and ordinary accounts

The independent lifecycle JUnit contains four tests with zero failures,
errors or skips: `guest-lifecycle.fresh`, `.existing`, `.shutdown` and
`.no-survivors`. Fresh and restarted instances independently report **Root**
launcher mode with ordinary native/guest UID/GID **1001**. The ordinary marker
persists, bounded shutdown completes for both instances, and stopped-state
checks pass.

| Lifecycle evidence | SHA-256 |
|---|---|
| Observations JSON | `11f411add8d4d2e7c33493e5e9a4c875625c3da897a061e58e425413cc3d9c56` |
| Lifecycle JUnit | `8d10e7edb01408425557d2747f584528249ea064cf636169d32dcae4eec9393b` |
| Fresh mode log | `36e7eb54310ec2fb24cc57eef5e698d98071b5d7caae1339963290c6ebf4ff2f` |
| Existing mode log | `637659c9fe90eac503e4680398aebad53fda47020e89aa11d3bb7658f85bc05b` |

The account image runs against the source-built SDK/runtime, including this
candidate's Libinfo storage and cold-publication changes. All eight real guest
cases retain ordinary identity and installed groups:

| Case | Checks | Result |
|---|---:|---|
| `guest-accounts.lookup` | 16 | Passed |
| `guest-accounts.groups` | 14 | Passed |
| `guest-accounts.opendirectory` | 64 | Passed |
| `guest-accounts.pam-same-user` | 14 | Passed |
| `guest-accounts.pam-denied-shell` | 21 | Passed |
| `guest-accounts.pam-unknown` | 21 | Passed |
| `guest-accounts.reentrant-concurrent` | 15 | Passed |
| `guest-accounts.reentrant-buffers` | 24 | Passed |
| **Total** | **189** | **Eight passing cases, zero failures.** |

The concurrent case completes 256 calls across four threads. The buffer case
checks all pointer-alignment offsets for `getpwnam_r`, `getpwuid_r`,
`getgrnam_r` and `getgrgid_r`, including group-vector alignment and bounds,
insufficient storage, exterior guards and retry behavior. These observed
ordinary calls do not establish all cold-start interleavings. Each account
result leaves password authentication and sessions unqualified.

| Account evidence | SHA-256 |
|---|---|
| Account fixture image | `bb4d154798eb37ba3e42e371feaed1beb1eaa736849c8e884c7abe0ce2ab7f3d` |
| Account JUnit | `18bcf03e7edf0075e1658cb397ec8ab7075402cd7f3b27cc08d02899c5375804` |
| PAM inputs, before and after | `ebdc03f7f9b186118db6fbf672438e746ceb05bc4cf8b25ba1ef6ff2f1c10d36` |
| Staged account manifest | `6feb5a5cf64fa08641194b492d57e27a6663c5096459ebbf18d7b7c73e6b32af` |

## Expanded ownership and mount observations

The ordinary persistence case passes **27 preparation checks** and **16
post-restart checks**, including its created file, hard-link alias, rename,
contents, ownership/mode and enforced read-only mode. Its success is separate
from the lower-root-owned copy-up prerequisites.

The new mount observer runs against the actual ownership fixture's server at
startup and after restart. Both records identify Root mode, the installed
server and the selected prefix. Their independently read mount information is:

| Field | Observed value at both stages |
|---|---|
| Filesystem type / source | `overlay` / `overlay` |
| Mount options | `rw,relatime` |
| Superblock options | `rw,lowerdir=/usr/libexec/darling,upperdir=/proc/self/fd/3,workdir=/proc/self/fd/5,nouserxattr` |
| Filesystem magic | `2035054128` |
| Server user namespace matches observer | Yes |
| Server mount namespace differs from observer | Yes |
| Overlay `index` setting | **Unreported; unknown** |

The startup and restarted native server PIDs are 187326 and 187453,
respectively. The same recorded namespace/mount identifiers across restart
are not used to infer a surviving server; these are separately observed
instances. No `index=on` or `index=off` value appears in the mount record,
and the selected `overlayfs` mode or `nouserxattr` option does not establish it.

| Ownership mount evidence | SHA-256 |
|---|---|
| Startup mode/mount log | `09058e4b6301d406a035d4cc20289141160f73da459800fcd1df44f10cc75d53` |
| Restarted mode/mount log | `14f32fe5aae243befff808844d4f36aad36c66c49e3be9ffc48932983cd5f414` |
| Native observer image | `3cffa5c881603f92555f9fac1498701fcfbc006fdb9f098e7e2cfce40007f26b` |
| Selected ownership mode record | `724fe20b1ace73e7565b3a660a3e3b4a85b933852fd32dbcf631762400697937` |

Single-file copy-up preparation and verification each stop at **3 checks,
1 failure**: guest-visible ownership is `1001:1001/0666`, while the native
lower fixture requires `0:0/0666`. Its write/truncate operation is not reached.

The new hard-link lower fixture is independently recorded as a root-owned
mode-0777 directory containing `source` and `alias`, both root-owned
mode-0666 files. The two native names have device/inode **2049/2310069**,
link count **2**, length **31**, and identical content hash
`d6b958d5e05479fdff0592466619b87fef31cacb22ca946be1359fe002e6eca0`.
The lower snapshot hash is
`d64130faf2fafaab79a341aa86fbfc7e3efe9b0a3c02aa9c4c6425981fb9e685`.

Hard-link preparation records **11 checks, 3 failures**. The directory and
both lower files are reported as owned by guest UID/GID 1001 instead of 0;
their expected modes match. The initial guest pair does pass exact link count
2 and common-object identity checks. Those are **pre-mutation lower-object
observations**: failed owner prerequisites prevent the writable open,
content replacement and alias rename.

After restart, hard-link verification records **8 checks, 3 failures**:
directory ownership, source ownership and the expected renamed alias.
The last check looks for a name that preparation never created. It is not
evidence that an executed rename or copy-up lost an alias. Native upper
inspection likewise reports absent single-file and hard-link source paths
after the unreached mutations. The ownership records retain
`guest_ownership_qualified: false`; no successful copy-up, post-copy-up alias
coherence or lower-layer preservation after mutation is established.

## Credential, file-object and direct sudo boundaries

Ordinary IPC passes four cases, and the file-attribute-format case passes
2,773 checks. The ordinary group lane passes 22 checks; all three set-ID
lanes fail their entry identity. The paired-ID fixture rejects its
root-owned mode-6755/privileged-entry prerequisites.

All three credential-completion cases observe
`ruid:euid:rgid:egid = 1001:1001:1001:1001`, where their entry contract requires
`1001:0:1001:0`. Concurrent credential mutation, child activation and
exec-transition bodies are not reached. Passing Process/XNU native observer
controls remain distinct from guest transition proof.

The partial fork-boundary result is `not_reached` at `connect`, with no
events or native exit observations and completed cleanup. Its fixture error
has all four IDs equal to 1001; fork, full-transition and exec-boundary flags
are false. The normalized packet's errno 22 accompanies an assertion
failure whose guest diagnostic reports errno 0. It does not demonstrate a
failing native syscall or an observed fork/exec ordering. The reviewed
saved-ID record remains `unresolved`, with review/runtime qualification false.

The 98-check file-object case still fails two give-away assertions: descriptor
and alternate-name owner changes return success where the ordinary caller
requires `EPERM`. The four 57-check privilege lanes retain **6, 7, 9 and 14**
failures. These results do not supply an undocumented saved-ID formula.

The separate bootstrap diagnostics again show native sudo
`0:0:4755` versus guest stat `1001:1001:104755`, and native sudoers
`0:0:0440` versus guest stat `1001:1001:100440`. Sudo rejects the ownership of
its configuration and executable. Legacy bootstrap attempts fail to set
guest user ID 0.

All 32 direct cases are attempted. The eight ordinary-account cases pass;
the other **24** fail: eleven policy cases, one privileged PAM lifecycle
case, five authentication cases and seven command cases. The policy matrix
cannot pass its direct-root positive prerequisite. PAM/authentication bodies
stop at privileged entry, and guest PAM metadata does not match the staged
expectation. Command drivers complete transport/reap observations but sudo
rejects ownership before the target probes execute. These failures do not
qualify negative policy/password decisions or target command semantics.

## Complete acceptance ledger

The following rows reproduce this run's final acceptance JSON. Some gates
share results, so their test counts must not be added as unique executions.

| Required gate | Status | Recorded tests |
|---|---|---:|
| Complete CLI and host regressions | failed | 134 |
| Unchanged sudo build | passed | 31 |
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
| Persistent ownership and copy-up | failed | 3 |
| Direct sudo and policy | failed | 11 |
| Active policy rejection | not_run | 0 |
| Ordinary account, directory and PAM account checks | passed | 8 |
| Real PAM and account/session | failed | 1 |
| Sudo authentication and account rejection | failed | 5 |
| Arguments, environment, PTY, signals, status | failed | 7 |
| System layout build | passed | 31 |
| Package inventory and file rehearsal | passed | 31 |
| Normal-path fresh/upgrade/persistence/rollback | not_run | 0 |
| Package-manager install, upgrade and removal | not_run | 0 |
| Prefix lifecycle and shutdown | passed | 4 |

The direct positive failure correctly leaves active policy rejection unrun.
Normal-path runtime/restoration is blocked by prerequisites. Debian artifact
preparation retains an empty command list and `status: blocked`; guest
execution, installation changes and package-manager qualification are false.
The native package lifecycle phase is not invoked. Independent Root prefix
lifecycle evidence does not qualify Rootless/NonRoot mode, storage migration,
privileged credential transitions, native package recovery or replacement.
