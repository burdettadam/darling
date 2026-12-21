# Thirteenth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`06aa4a60eac0fec0fb965fea85f9e12da69a2279`](https://github.com/burdettadam/darling/commit/06aa4a60eac0fec0fb965fea85f9e12da69a2279),
tree `1c310f784341512861f0ee2e40c53d1e6bf6f893`.
Evidence: [public fork run 46949330932](https://github.com/burdettadam/darling/actions/runs/46949330932),
[job 143705999252](https://github.com/burdettadam/darling/actions/runs/46949330932/job/143705999252),
attempt 1, completed 2 December 2026 with workflow conclusion **failure**.

**The complete source build and installation, 137/137 host tests, both 32/32
sudo recipes, and actual native isolation prerequisite passed. Qualification
remains `NOT_QUALIFIED`: 9 gates passed, 10 failed and 5 were not run.** The new
server vchroot-publication control passed in this full composition. This report
records only the thirteenth candidate; the separate native backend experiment
and later documentation commits are outside this run.

## Exact candidate and receipt

| Record | Exact value |
|---|---|
| Root commit | `06aa4a60eac0fec0fb965fea85f9e12da69a2279` |
| Root tree | `1c310f784341512861f0ee2e40c53d1e6bf6f893` |
| Root parent | `473b1769a8b42db5dd116f51a276407de2bdeea2` |
| darlingserver gitlink | `4c6c93b349caae7735fd8b05c3daeb99193137f8` |
| XNU gitlink | `c22807a0d9caf8eec275560cb77bb77f6a4f61f7` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Source branch | `test/sudo-milestones-2-6` |
| Run / attempt / job | `46949330932:1` / `143705999252` |
| Source/runtime receipt SHA-256 | `e53f405e7abeb5db9f502b6f31c1be9a291d1cc192aeeee42238c24120d32740` |

The receipt validates the exact source, recursive gitlinks and installed runtime.
The public `ubuntu-26.04` runner used the existing `ci-approval` environment,
without caches or uploaded artifacts. The saved complete job-log text has SHA-256
`94b52fe7e9e8382e36dd361aa95853fe0e91a275963ba8a164aa65027f9a40eb`.

## Source, host and passing guest evidence

The source build and installation succeeded. All **137 host CTests** passed,
including `darlingserver_vchroot_publication` (1.96 seconds) and the existing
Libinfo cold-initialization control. The unchanged sudo and system-layout recipe
suites each passed **32/32**. This is one additional required host registration
compared with the twelfth candidate; the original baseline and earlier component
controls remain required.

The original `guest-files.object-lifecycle` gate passed, retaining its `EPERM`
checks for an ordinary owner attempting to give a file to another UID through
both its descriptor and another hard-link name, plus unchanged-object checks.
The log reports the successful CTest result without printing its individual
successful assertions. This result does not qualify root-owned lower files or
copy-up ownership.

Ordinary IPC passed **4/4**, file attribute formats **1/1**, and Root lifecycle
**4/4**: fresh prefix, existing prefix, shutdown and no survivors. Lifecycle
observations bind this source and receipt with native UID/GID 1001. Ordinary
ownership persistence passed **27 preparation checks and 16 verification checks**
across restart.

All **eight ordinary account cases / 189 checks** passed: lookup 16, groups 14,
OpenDirectory 64, same-user PAM account checks 14, denied-shell account checks 21,
unknown-account checks 21, concurrent reentrant lookup 15, and reentrant caller-buffer
checks 24. They continue to report authentication and session qualification as false.

## Actual native isolation prerequisite

The probe reached stage **12 (`COMPLETE`)**, with zero child errno and command
exit zero. This was actual namespace execution on the runner.

| Observation `(device, inode)` | Outer | Private child |
|---|---|---|
| Mount namespace | `(5, 4026531832)` | `(5, 4026532260)` |
| PID namespace | `(5, 4026531836)` | `(5, 4026532261)` |
| User namespace | `(5, 4026531837)` | Same user namespace |
| `/etc` | `(2049, 44)` | `(2049, 8062492)` |
| `/usr` | `(2049, 1707)` | `(2049, 8062490)` |
| Package database | `(2049, 97999)` | `(2049, 8062495)` |

The private root was `(2049, 8062489)`. Namespace PID 1 was host PID 2621;
the detached worker was namespace PID 3, host PID 2623. The probe recorded five
inherited pipe descriptors, two processes in private proc, and a fixed private
empty-database `dpkg-query` with status zero and zero output bytes. Both retained
lifetimes were nonterminal immediately before SIGKILL (9) teardown; cleanup was
observed and the private staging root was removed.

The complete outer observations were equal before and after, including all
5,225 database objects, directory/namespace identities and absent outer canaries:

| Preserved observation | SHA-256 |
|---|---|
| Database entries | `75c9d4dec700ac54b232a6747732ba0a5d4212dc7a683c23271ffea139fcb338` |
| Mount table | `b34c958ac368a990c253be1219bea5b558728e92020f067afd4c1cf8290ef356` |
| Both inventory outputs | `9d0658f90da72c3555d8b3f27e31543fd1a1f1e3987bb9ebc0eb2048b9903e86` |
| Actual native probe output | `057e5b0d74061e8eb4c902a9eace3ba361c739e6135ce6a96f79d22c26425537` |

`separation_observed`, `outer_inputs_unchanged`, `cleanup_observed` and
`private_root_removed` are true; there are no reported problems. The early control
explicitly observed no source-installed runtime. Its scope remains the fixed
native filesystem/process separation and forced-cleanup invocation.
`guest_execution`, `package_installation`, `package_manager_qualified`,
`runtime_qualified`, `rollback_qualified`, `original_runtime_restoration_qualified`
and `general_security_sandbox_qualified` all remain **false**.

## Remaining failures and unreached work

Supplementary groups is the first failing guest family: its ordinary case passes,
while its three set-ID cases fail. All four independent privilege/access cases
fail. Paired-ID and three credential-completion cases fail their required entry
prerequisites, with the ordinary fixture observing
`ruid=euid=rgid=egid=1001` instead of the required effective root IDs and root-owned
fixture metadata. Later paired saved-ID, concurrent transition, child-independence
and exec-transition bodies are not qualified by these failures.

The separate fork-boundary producer reports `not_reached`: the fixture rejects
stage 1 with `EINVAL`. Cleanup completes, but fork, exec-boundary and full-transition
qualification flags remain false. The combined fork/exec boundary and reviewed
saved-ID gates remain `not_run`.

Single-file copy-up preparation and verification each fail **1 of 3 checks**:
observed guest owner `1001:1001`, expected `0:0`. Hard-link preparation fails
**3 of 11 checks**, covering the directory and both lower-name owners. Exactly
two links and same-object alias identity pass before mutation. Verification fails
**3 of 8 checks**: directory owner, source owner and missing renamed alias. The
failed preparation never reached the write/rename, so this is not evidence of
alias loss after a performed rename.

Both startup and restarted observations identify kernel `overlay`, mount ID 320,
options `rw,relatime`, and super-options
`rw,lowerdir=/usr/libexec/darling,upperdir=/proc/self/fd/3,workdir=/proc/self/fd/5,nouserxattr`.
The `index` setting is unreported. Native mount observations do not qualify guest
ownership or hard-link behavior after copy-up.

Direct policy fails **11/11**, extended PAM **1/1**, sudo authentication **5/5**,
and command contracts **7/7**. Together with accounts, the direct phase has
**8 passing cases and 24 failures**. PAM/authentication fixtures reject the missing
ordinary-to-root entry before their authentication/session bodies. Direct policy
and command failures retain their failed direct-sudo identity prerequisites;
requested denial, environment, PTY, signal and status behavior remains unqualified.

Active-policy rejection is not invoked because the direct positive policy gate
fails. Normal-path runtime/restoration is `blocked`. Debian artifact preparation
also reports `blocked`, with an empty commands list before source copying or
package builds. Package-manager lifecycle is not invoked. Passing system-layout
inventory and file rehearsal, and passing native isolation, do not supply executed
installation, upgrade, removal or rollback results.

## Complete qualification ledger

Counts are ledger test counts, not assertions inside fixtures.

| Gate | Status | Tests |
|---|---|---:|
| Complete CLI and host regressions | passed | 137 |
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

These seals validate the evidence cohort, separately from command success.
Nonzero phase commands remain failures. Active-policy and packages were not invoked
and have no phase seals.

| Phase | Command status | Seal SHA-256 |
|---|---:|---|
| build | 0 | `c8c0209ae7c84a8911f00ccf4d6750ca2476120f58cbf5bf167bebcf2d72ceac` |
| system | 0 | `c1ce7c66f6200763332ed013aeca21922ebe20d729e21ab7a5d6da5f79be1e23` |
| primitives | 1 | `674725a73cb8bfa02c036e9c62da79bcdbb9226fa1fe9c97870e15c077e2aa92` |
| direct | 1 | `7ed4a7118cb258d26b4ce8d72c432c67304ec76850f7b7a8607fdd9cb7f2273d` |
| delivery-runtime | 1 | `ad2de704b31ed7f2b4ecc7d4e02108d38c26d7cdfde15b512dc3a2357cebd4db` |
| package-artifacts | 1 | `eb0262e85d45dbd940970e51b7c9a2ee5e1e73a9369dbed445857ae22b584f2f` |

The final ledger is **9 passed / 10 failed / 5 not_run**. This run does not qualify
the sudo replacement, authentication, package lifecycle, saved-ID rules or complete
fork/exec transaction boundaries.
