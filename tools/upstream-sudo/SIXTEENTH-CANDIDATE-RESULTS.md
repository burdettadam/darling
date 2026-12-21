# Sixteenth milestones 1–6 candidate: NOT QUALIFIED

Candidate: [`3aedc87309e25b563370b1513d1cbcccee21e3b4`](https://github.com/burdettadam/darling/commit/3aedc87309e25b563370b1513d1cbcccee21e3b4),
tree `b97189ba203a1ad1be718e942f83ee57995b9dc1`.
Evidence: [public fork run 46993310878](https://github.com/burdettadam/darling/actions/runs/46993310878),
[job 143865865571](https://github.com/burdettadam/darling/actions/runs/46993310878/job/143865865571),
attempt 1, completed 2 December 2026 at 23:54:27 UTC with workflow conclusion
**failure**.

**The complete source build and installation, both 32-test unchanged-sudo
recipe suites and the actual native isolation prerequisite passed. The host
suite passed 142 of 143 cases: the new metadata control failed before compilation
because its integrated registration supplied an empty compiler command.
Qualification remains `NOT_QUALIFIED`: 8 gates passed, 11 failed and 5 were not
run.** Existing privileged-entry and trusted guest ownership prerequisites also
still fail.

This exact composition carries the held-object metadata implementation and the
correction for candidate 15's Clang transport-driver failure. That transport
registration now passes. The metadata fixture's prior local 335-check results
are separate evidence; this CI invocation did not execute those checks. Later
startup-directory work and its additional host registration are outside this
143-case composition.

## Exact candidate and receipt

| Record | Exact value |
|---|---|
| Root commit | `3aedc87309e25b563370b1513d1cbcccee21e3b4` |
| Root tree | `b97189ba203a1ad1be718e942f83ee57995b9dc1` |
| Root parent | `769fb7ec53f695f84de32f4bc176f64e457ff788` |
| darlingserver gitlink | `514e05890d8881adbbbdbfc4d29fb07c65b0513d` |
| XNU gitlink | `bcf98d81d4448ff867017d0b255425fbf9101a22` |
| Libinfo gitlink | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| Source branch | `test/sudo-milestones-2-6` |
| Run / attempt / job | `46993310878:1` / `143865865571` |
| Source/runtime receipt SHA-256 | `42171fe9dfd497300a7bc8ad1078261e0e1247ffb0182ddc2a86c37ea6e48075` |
| Complete decoded job-log SHA-256 | `69f9a01bae86fb773f67f70ca66cf89dbb32d23693ba24d6c835e2af2c51968d` |

The saved UTF-8 log is 845,407 bytes. The receipt validates the exact source,
recursive gitlinks and installed runtime. The existing `ci-approval` environment
and free public `ubuntu-26.04` runner were used, without Actions caches or
artifact uploads.

## Source and host results, including the new failure

The complete matched server/XNU/loader source build and installation succeeded.
Both unchanged-sudo recipe suites passed **32/32**. The core CTest execution
finished in 12.17 seconds, passing **142/143** named cases. The combined build
phase returns status 1 because its required host suite failed; installation and
successful later recipe execution do not clear that gate.

`darlingserver_exec_protocol_transport` passed in 4.61 seconds. Its corrected
driver applies the close-wrapper option during final linking. The actual
Process/exec attempt, readable-object, fork-completion, original Message and
loader/XNU transition controls also pass. Candidate 15's failed receiving-fixture
compilation remains recorded in the
[fifteenth result](FIFTEENTH-CANDIDATE-RESULTS.md); the successful execution here
belongs only to this later composition.

The new `xnu_vchroot_object_metadata` registration failed in 0.09 seconds with:

```text
FAIL: vchroot metadata driver: [Errno 2] No such file or directory: '-D_GNU_SOURCE'
```

The integrated CMake registration passes `--cc "${HOST_CC}"`. In this execution
the compiler selection was empty; `shlex.split(args.cc)` produced no compiler
arguments, and the driver attempted to execute its first compiler flag as the
program. The native fixture was not compiled or executed. This is a registration
and driver invocation failure, not a recorded assertion failure in the metadata
implementation. It still fails the required host gate.

The follow-up must supply a native compiler for an empty optional selection and
verify the integrated invocation, retaining all 335 controls and the named
registration. No such correction is counted as executed in candidate 16. The
[metadata implementation record](RESOLVED-METADATA-2026-12-02.md) preserves the
earlier local compiler, sanitizer, baseline and standalone CTest evidence and
the distinction between object continuity and guest ownership authority.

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

The passing controls establish only their scoped component behavior. They do
not replace an independent guest credential-boundary result or the metadata
fixture that failed before compilation. Passing ordinary launch and lifecycle
also does not establish privileged entry. The separate five-case native
fork-admission experiment was not executed by this workflow and supplies no
guest qualification result here.

## Actual native isolation prerequisite

The native probe reached stage **12 (`COMPLETE`)**, with child errno zero and
command status zero. The runner actually executed the namespace child.

| Observation `(device, inode)` | Outer | Private child |
|---|---|---|
| Mount namespace | `(5, 4026531832)` | `(5, 4026532211)` |
| PID namespace | `(5, 4026531836)` | `(5, 4026532213)` |
| User namespace | `(5, 4026531837)` | Same user namespace |
| `/etc` | `(2049, 44)` | `(2049, 8564247)` |
| `/usr` | `(2049, 1707)` | `(2049, 8564245)` |
| Package database | `(2049, 97999)` | `(2049, 8564250)` |

The private root was `(2049, 8564244)`. Namespace PID 1 was host PID 2612;
the detached worker was namespace PID 3, host PID 2614. The probe observed five
inherited pipe descriptors, two processes in private proc and a fixed private
empty-database `dpkg-query` with status zero and zero output bytes. Both retained
lifetimes were live before SIGKILL (9); cleanup and private-root removal were
observed.

Outer observations were equal before and after, including all **5,225 database
objects**, namespace and directory identities, and absent canaries. Database
entries SHA-256 was
`bf49871be038a3fee4d2edae35e934f42a673ebe31fa8075f2b561ba60b80cfc`;
mount-table SHA-256 was
`18f1dd63aa9979a341f680d742ca4e31c4d98d1775206b119de34e487611c321`.
Both inventory outputs had SHA-256
`83af4003c8d3d0788e68b8547ee9929d9890fed4d8ad150424dde4511e375a3d`.

Separation, unchanged outer inputs, cleanup and private-root removal are true;
there are no reported isolation problems. This early control observed no
source-installed runtime. Guest execution, package installation, package-manager,
runtime, rollback, original-runtime restoration and general sandbox qualification
all remain **false**.

## Remaining failures and unreached work

Apart from the host-driver invocation failure above, the guest prerequisite
failures match the fifteenth candidate.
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
| Complete CLI and host regressions | failed | 143 |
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
| build | 1 | `65efb05fc58f036272031a48e8112b9dcdfebcdafa257114de6cbf3fd4fe0e16` |
| system | 0 | `03e27ddf819c8ac97d1d55ceb7e478443a6ce11d69e45d1591bab89e4c1f6964` |
| primitives | 1 | `740904449369ccb63d87c1b4f359b446313468a99041aac8e1dd99a9fa5a6ea2` |
| direct | 1 | `45eb9c1c5c2d9545e9ebb2e9a61c6e80fe15a3b0f9f49ce2659e0ba9817b2009` |
| delivery-runtime | 1 | `eeaaa75f144c720020c54e073ea0fe42571cd7e723ade6dc7d6ca84c94f26b8d` |
| package-artifacts | 1 | `6bfc346221613172426165945c6c6f127539550128fcb9056d791119db2f83e6` |
