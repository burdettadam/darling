# Sixth milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`ca6624f4c3b700360692e80464c5b279180dedb5`](https://github.com/burdettadam/darling/commit/ca6624f4c3b700360692e80464c5b279180dedb5),
tree `26499c2e31161a66b41dd230758d7937e261ef91`.
Evidence: [public fork run 46853640335](https://github.com/burdettadam/darling/actions/runs/46853640335),
[job 143364455704](https://github.com/burdettadam/darling/actions/runs/46853640335/job/143364455704),
attempt 1. The recorded acceptance ledger concluded **NOT_QUALIFIED**:
**6 passed, 11 failed and 5 not-run gates**, across the 22-gate matrix.

The corrected tooling passed on the hosted runner. Both sudo layouts built,
the production PAM service completed the system inventory, and ordinary file
ownership/mode/content and hard-link behavior survived a guest restart. The
root-owned copy-up fixture still appeared guest-owned by 1001:1001, so its
mutation was not attempted. Direct sudo and the privileged PAM/authentication
drivers likewise failed ownership or privilege-entry checks. Normal-path
delivery recorded an explicit blocked result before installation changes.

## Observed results

| Area | Result in this run | Acceptance boundary |
|---|---|---|
| Complete CLI and baseline host regressions | 128/128 CTests passed. | Combined build/host gate passed. |
| Isolated unchanged upstream sudo | 26/26 recipe CTests passed. | Build, staged images and required host controls passed. |
| System unchanged upstream sudo | 26/26 recipe CTests passed. | System build passed; this did not install normal guest sudo. |
| Ordinary IPC and attributes | Four IPC CTests and 2,773 attribute checks passed. | Both corresponding gates passed. |
| Supplementary groups | 22 ordinary-lane checks passed; three privileged lanes failed. | Complete groups gate failed. |
| File objects, set-ID/access and paired IDs | Required guest cases failed. | Existing ownership and credential gaps remain. |
| Concurrent/fork/exec credential completion | All three cases ran and failed initial effective-root entry. | Intended transition bodies were not reached. |
| Ordinary ownership persistence | 27 preparation and 16 post-restart verification checks passed. | The ordinary persistence case passed within a failed combined ownership gate. |
| Copy-up | Preparation and verification each reported three checks with one failed ownership precondition. | The copy-up mutation was not exercised or qualified. |
| Direct policy, raw PAM, actual sudo authentication and commands | All 24 CTests were attempted and failed. | Required sudo/privilege entry remained unavailable. |
| System inventory and file rehearsal | Both statuses were 0. | The inventory/rehearsal gate passed. |
| Normal-path delivery | Both runtime/restoration statuses were `blocked`; no guest JUnit was produced. | The phase was invoked, but installation and guest testing did not begin. |

Both layouts used unchanged upstream sudo commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The recipe controls now include the
renamed backing helper and the import-collision regressions. This run validates
the correction to CI5's Python startup defect; it does not change CI5's result.

## New ordinary persistence evidence and copy-up boundary

The ownership fixture compiled against the source-built guest SDK, was signed
and staged, and ran as the ordinary guest user with real/effective UID and GID
1001. The recorded filesystem selection was **`overlayfs`**, with the upper
copy-up object absent before preparation. Build, mode selection, mode startup,
restart, CMake configuration and all three recorded shutdown stages returned 0.

The persistence case created a private directory and file, wrote and synchronized
the payload, linked and renamed the file, and selected a nonwritable mode. After
verified shutdown and restart it checked:

- Directory ownership **1001:1001**, mode **0700**.
- File ownership **1001:1001**, mode **0440**, exact bytes and length.
- Two names identifying the same live hard-linked object, with link count two.
- The old renamed path remaining absent and a new writable open failing with
  `EACCES`.

Preparation reported **27 checks, zero failures**; post-restart verification
reported **16 checks, zero failures**. This is a bounded ordinary-user result;
it does not establish guest root ownership, power-loss persistence, metadata
migration or concurrent ownership updates.

The separate lower-object receipt recorded native **0:0/0666**. Both guest
copy-up observations instead printed:

```text
Observed ownership/mode 1001:1001:0666; expected 0:0:0666
```

The C fixture returns after that failed precondition, before opening for write,
truncating or modifying the payload. Both stopped backing checks subsequently
failed because the expected upper file was absent. That absence follows from
the unattempted mutation; it is not independent evidence that an attempted
copy-up operation malfunctioned. The required combined ownership gate remains
failed, with CTest status 8 and aggregate status 1.

## Production PAM inventory

The system inventory accepted the staged **`/etc/pam.d/sudo`** service, mode
**0644**, SHA-256
`7a80831ab90d8f8cfac7fc979350fe87ba9cdbe7ba1f0f8e25d813175387c265`.
The configured service set was exactly `sudo`. The inspection bound the real
OpenDirectory authentication/account and utmpx session policy, the password
denial module, signed sudo images and their complete inspected dependency
closure to the system build. The inventory blocker list was empty.

`system-layout.status`, `delivery-inventory.status` and `delivery-files.status`
were all **0**. The production receipt nevertheless retained
`authentication_qualified: false` and `guest_execution: false`; the delivery
record retained `replacement_qualified: false`. The inventory result proves
build/stage completeness, not production authentication, native package
installation or normal-path replacement.

## Direct execution and cleanup

All four direct-prefix startup controls returned **0**: fresh initialization,
unmodified restart, policy profile and authenticated profile. The before/after
PAM input checks returned **0**, including the actual merged isolated
`sudo.conf` binding introduced for this candidate series. Native account owners
were preserved while intended guest owners remained mandatory assertions.

Guest metadata still reported 1001:1001 where root or the separate fixture
account owners were required. The unchanged sudo rejected its configuration
ownership and root-owned set-ID execution conditions. The raw-PAM driver failed
its sole privileged-entry check. Each of the five actual-sudo authentication
cases failed privileged entry while passing a check of the supplied distinct
numeric identity arguments. That check did not perform account lookup.
No password, account-decision or session-accounting body was qualified. The
seven command cases also failed before the intended sudo-command behavior.

The direct phase attempted all **11 policy + 1 raw PAM + 5 authentication +
7 command** cases. Negative cases still require their positive controls; an
ownership or startup failure cannot count as an expected rejection.

Shutdown checks and account restoration completed. `direct-runtime.status`
returned **0**, while the direct phase retained command status **1** for failed
behavioral tests. This isolated-prefix cleanup is separate from normal-path
system rollback and the independent milestone 1 lifecycle gate.

## Explicit blocked normal-path phase

The normal-path runner was actually invoked in this run. It found **14** earlier
failed or missing gates and wrote `blocked` to both
`results/delivery-runtime.status` and `results/delivery-restoration.status`.
The collector classified this as **not run**. No normal-path guest cases,
installation change or rollback result was produced. Its completed phase seal
retained command status 1 and the blocked evidence.

The five not-run gates were reviewed saved-ID transitions; active-policy
rejection; normal-path fresh/upgrade/persistence/rollback; native package-manager
install/upgrade/removal; and prefix lifecycle/shutdown. Active rejection lacked
the same-candidate direct positive result. The saved-ID diagnostic did run and
returned **2**, retaining its unresolved decision and false qualification flags;
it did not fill the separate saved-ID runtime gate.

The CLI package producer remains opt-in and prerequisite-gated. Actual native
archives and package-manager lifecycle execution are still unqualified; the
reserved `packages` runtime producer remains unwired. The dedicated milestone 1
lifecycle interface also still requires its own producer. See the
[integration handoff](INTEGRATION-HANDOFF-2-6.md) for the exact status, JUnit and
phase interfaces.

## Exact cohort and review boundary

The source/runtime receipt validated with SHA-256
`1cb64e5b7583eba9bbd93e21f743046e259c281aaa12f3470b3aa1032a6a04de`.
The build and system phase seals validated with command status 0; primitives,
direct and delivery-runtime seals validated while retaining command status 1.
Seal integrity preserves the recorded result and does not make a failed or
blocked behavioral gate pass.

All component gitlinks and `.gitmodules` remain unchanged from the starting
candidate. Milestone 1 remains in its separate implementation track. This
candidate supplies no reviewed general saved-ID rule, successful privileged
sudo/PAM execution, normal-path replacement or native package lifecycle pass.
Every required gate must qualify one exact candidate before upstream scope and
submission decisions. No upstream write or maintainer message occurred.
