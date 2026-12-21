# Sudo replacement | Credential architecture review

21 December 2026 · [Darling e1da7c0154bb](https://github.com/burdettadam/darling/commit/e1da7c0154bbd9d59209dfc1e9b157f27be9d3c7) · **NOT_QUALIFIED**

**Decision.** Keep one guest credential authority in darlingserver. Consolidate how
it captures state for readers and compares state across lifecycle boundaries.
Keep the existing guest PAM stack. The full guest run stopped before password
verification. Changing PAM would leave that earlier failure unresolved.

This review makes no change to runtime behavior, production selection,
privilege activation, host identity or acceptance criteria. The
[execution identity review](LATEST-CHECKPOINT.md) remains open.

## 1. Credential ownership and consolidation

[Server source](https://github.com/burdettadam/darlingserver/tree/ed1f611475295a5c5370e5df075c05d71b33a8f1)
is pinned to `ed1f611475295a5c5370e5df075c05d71b33a8f1`. The [parent checkout](https://github.com/burdettadam/darling/actions/runs/50817344531/job/156830667306)
recorded this gitlink. The [only change through the review base](https://github.com/burdettadam/darling/compare/d44908a615232751412196fafcb0b90b7dd9dd14...e1da7c0154bbd9d59209dfc1e9b157f27be9d3c7)
is the ordinary replacement probe in [policy/command.c](policy/command.c#L1807).
The parent job timed out during dependency preparation, before guest testing.

| State | Owner and consumers at the pinned revision | Disposition |
|---|---|---|
| Real, effective and saved UIDs/GIDs, plus credential history (`issetugid`) | [Task credential operations](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/duct-tape/src/task-credentials.c#L61) prepare a value under the task lock. [Process](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process.cpp#L2693) selects the task and coordinates publication. | Keep the tuple and history together. Derive token identity fields once, preserving unrelated audit fields. |
| Installed supplementary groups | [Process group storage](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process.cpp#L3329) and the selected task form one logical state. | Preserve installed order and count. Directory membership lookup does not install groups. |
| Public process information | [Process::credentialSnapshot](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process.cpp#L2736) reads six IDs and groups together. [ProcessInfo](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/call.cpp#L2816) consumes it. | Reuse for observability. It omits the history flag, tokens and image context. Never use this public projection as an execution decision. |
| Child inheritance | [Fork capture](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process-fork.cpp#L7) retains the parent context, group vector and [task snapshot](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/duct-tape/src/task-fork-credentials.c#L5). [Child installation](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process-filesystem.cpp#L454) consumes the capture. | Preserve the immutable snapshot and its ownership. A fresh parent query at child registration has different timing. |
| Image replacement | [Startup comparison](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process.cpp#L1508), [completion](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process.cpp#L1095) and [task plan](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/duct-tape/include/darlingserver/duct-tape/credentials.h#L66) are distinct. | Keep preparation, cancellation and confirmed completion separate. Neither guest file attributes nor a live process proves completion. |
| Filesystem operations | [Operation credentials](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process-filesystem.cpp#L579) project selected IDs, groups and mask into a specific operation. | Keep a bounded projection tied to its operation. Do not create a persistent identity cache. |

### First change worth prototyping

The duplication is in **reading and comparing fields**. A wholesale move of
all fields into another store would introduce another synchronization problem.

1. Reuse a private, allocation-free six-ID value comparison in place of the
   field lists in [credentials_differ](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/duct-tape/src/task-credentials.c#L6)
   and the startup comparison. Keep history, groups, image and lifetime checks
   explicit at their existing call sites. Test each field independently.
2. Share the locked, read-only projection used by process information and
   filesystem selection where their inputs coincide. Keep per-caller error
   handling, output shape and lock ownership. Preserve both lifetime checks,
   no partial output, and re-selection after a contended wait. Keep the
   nonblocking fork path separate from retrying readers.
3. Compare old and new outputs on identical ordinary fixtures before deleting
   duplicated code. Reject differences in IDs, groups, errors, token coherence,
   history, or stale/dead-target handling. Avoid a new wire format or cache.

[Linux copy-and-replace](https://docs.kernel.org/security/credentials.html)
is a useful design reference. The existing task code already stages values
and the fork path already retains a const snapshot. Porting kernel credential
internals would duplicate those mechanisms and change the compatibility boundary.

## 2. Native process lifetime

[Process construction](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/process.cpp#L80) already accepts a lifetime
descriptor or opens a pidfd. The [monitor](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/server.cpp#L1060) handles
exit notifications. [processLifetimeStatus](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/internal-include/darlingserver/process-lifetime.hpp#L11)
checks for termination without consuming the event. The [launcher](../../src/startup/darling.c#L153)
also uses pidfds for shutdown.

Reuse that helper for equivalent polling. Keep the distinction between a real
[pidfd](https://man7.org/linux/man-pages/man2/pidfd_open.2.html) and a supplied
pipe, especially in code requiring pidfd-specific operations. A process can
survive image replacement. Keep lifetime, process identity and image generation
as independent observations. The local process-info test exercised both kinds
of descriptor, including a pipe surviving exec and an exit before notification.

## 3. Namespace alternatives

The [Rootless launcher](../../src/startup/darling.c#L1698) already creates user,
mount and UTS namespaces. Its single UID/GID mapping and disabled group changes
cannot model the guest's multi-account and supplementary-group contract.
[User namespaces](https://man7.org/linux/man-pages/man7/user_namespaces.7.html)
remain appropriate for isolation. Do not map guest authority onto host accounts.

Keep the [three launcher modes](ARCHITECTURE.md#L149) separate. Root is the
first x86_64 launcher target, with an ordinary guest caller. Rootless needs its
own mapping and group evidence. NonRoot needs its own copied-image and restart
evidence. A success in one mode cannot qualify another.

## 4. Account providers and duplication

[CFOpenDirectory's build](../../src/frameworks/OpenDirectory/CFOpenDirectory/CMakeLists.txt#L29)
selects [CFOpenDirectoryLocal.c](../../src/frameworks/OpenDirectory/CFOpenDirectory/src/CFOpenDirectoryLocal.c#L448).
It uses the existing [Libinfo provider](https://github.com/burdettadam/darling-Libinfo/blob/fdfd66f7a230069b5997b5e3513ed1ba9fe9b60a/lookup.subproj/libinfo.c)
for local records. Keep provider choice and enumeration in Libinfo, record
semantics in CFOpenDirectory and session policy in guest PAM. A second NSS,
SSSD or host account path would add a second source of truth.

One concrete duplication is [pam_policy.STACK](pam_policy.py#L19) and the
[receipt module inventory](pam-contracts/inputs.py#L27). Their three unique
module paths match at this revision. Derive the packaging inventory once from
the reviewed stack. Keep an independent exact-order policy test, service-specific
receipts and verification of the actual installed modules. A receipt derived
only from expected inputs would lose that independence.

## 5. Authentication and session reuse

Keep guest OpenPAM `5e6f8a52898c3f656d935c633936576e076e3897` with the [reviewed service](pam.d/sudo).
The selected [pam_opendirectory](https://github.com/darlinghq/darling-pam_modules/blob/46e4605a42f1323be70d4214e18fae8958caab21/modules/pam_opendirectory/pam_opendirectory.m#L266)
delegates password verification to OpenDirectory. Its `pam_sm_setcred` returns
success without installing process IDs. The password-change facility denies
changes. [pam_uwtmp](https://github.com/darlinghq/darling-pam_modules/blob/46e4605a42f1323be70d4214e18fae8958caab21/modules/pam_uwtmp/pam_uwtmp.c#L104)
provides terminal accounting, with no general launchd session guarantee.

The [ordinary PAM probe](account-contracts/account-pam.c#L52) checks account
management. The [extended fixture](pam-contracts/pam-contract.c#L302) exits on
failed entry before its authentication transaction. Keep independent evidence
for password acceptance and rejection, account restrictions, session open and
close, cleanup and installed identity. No host PAM or host password data was used.

## 6. Filesystem metadata

Keep [explicit installer declarations](../../cmake/darling_guest_metadata.cmake#L142)
and guest ownership, mode, alias and link semantics. The [Composefs experiment](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
supports reusing immutable image construction, sharing and collection.
[OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html) supplies native
copy-up. Neither establishes guest execution identity.

The independent storage candidate is [Records::Store](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/filesystem-records.cpp#L338),
which publishes a pending file through rename. Compare [SQLite transactions](https://www.sqlite.org/atomiccommit.html)
for mutable records and indexing only, separate from the package receipt database.
The [authority](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/src/filesystem-authority.cpp#L560) still needs reconciliation
between native filesystem operations and database commits. Require fault and
reopen parity, stable aliases and measurable cost improvement before migration.
Keep this off the critical path.

**Correction to older evidence.** In the full run, persistence passed 25 verification
checks and basic copy-up passed 19. The hard-link case failed two of 12.
The parent directory reported `1001:1001` instead of `0:0` with mode 0777, and
the [second-name assertion](ownership-persistence/ownership-persistence.c#L325)
failed. That assertion combines lookup and type. It cannot distinguish a missing
name from a wrong type. Record the two observations separately on the next run.
Do not generalize the [earlier pre-write failure](ARCHITECTURE.md#L278) to all copy-up.

## 7. Validation and release decision

### Local checks on the review base

Linux x86_64, GCC/G++ 14.2, Python 3.12.16 and CMake 4.4.5. Compiled
the selected [host targets](https://github.com/burdettadam/darlingserver/blob/ed1f611475295a5c5370e5df075c05d71b33a8f1/tests/CMakeLists.txt)
directly from pinned sources with their existing stubs, extracted methods and
generated RPC headers where required. GCC ignored the Clang-specific `flag_enum`
attribute. No linked guest, installed PAM service, live password or privileged
guest execution was involved. No new Actions runs were requested.

| Local evidence | Result |
|---|---|
| Task credentials, operations, taint, exec plans, token readers, pairs and token coherence | 7/7 invocations passed, including 650 pair checks |
| Process credentials, installed groups, taint query, guest UID, legacy interface and process information | 6/6 passed, including 40 process-info checks |
| Fork snapshot, fork completion, inert pipe, exec admission | 4/4 passed, including 44 fork-completion and 122 admission checks |
| Native filesystem object, records and authority | 3/3 passed with 46, 88 and 188 checks respectively |
| Additional repetition | Process information, fork snapshot and fork completion each passed 20 additional runs |
| [Policy staging](tests/pam-policy.py), [receipt input](pam-contracts/test-inputs.py) and [stand-in PAM driver](pam-contracts/tests.py) | 10/10, 27/27 and 34/34 passed |
| [Synthetic ledger controls](tests/acceptance.py) | 79/79 passed |

To repeat in a matching checkout, use a built host test tree with the optional
credential token test enabled. Confirm all 20 names are registered. The commands
below select the corresponding existing targets and Python suites.

```sh
pattern='^darlingserver_(task_credentials|credential_operations|credential_taint|credential_exec_plans|credential_token_readers|credential_pairs|task_credential_tokens|process_credentials|supplementary_groups|credential_taint_query|guest_uid|legacy_uidgid|process_info|fork_snapshot|fork_completion|inert_pipe|exec_admission|filesystem_object|filesystem_records|filesystem_authority)$'
ctest --test-dir "$BUILD" -N -R "$pattern"
ctest --test-dir "$BUILD" --output-on-failure -R "$pattern"
cd tools/upstream-sudo
python3 tests/pam-policy.py
python3 pam-contracts/test-inputs.py
python3 pam-contracts/tests.py
python3 tests/acceptance.py
```

### Guest evidence, kept separate by revision

The [full run](https://github.com/burdettadam/darling/actions/runs/50570625126/job/156041521720)
used Darling `11a588695ab6` and server `f5a3aafafaf5`. All 24 reported gate
names matched [REQUIREMENTS](acceptance.py#L287) in order. This is a comparison
of coverage only. The results below belong to that older run and cannot qualify
the review base.

| Historical result | Count | Gates |
|---|---:|---|
| passed | 9 | Complete CLI and host regressions · Unchanged sudo build · Ordinary IPC · File attribute formats · File object contracts · Ordinary account, directory and PAM account checks · System layout build · Package inventory and file rehearsal · Prefix lifecycle and shutdown |
| failed | 11 | Supplementary groups · Independent set-ID and access · Documented paired IDs · Independent guest run completion · Credential visibility, child independence and exec results · Reviewed saved-ID transition rules · Persistent ownership and copy-up · Direct sudo and policy · Real PAM and account/session · Sudo authentication and account rejection · Arguments, environment, PTY, signals, status |
| not run | 4 | Credential fork and exec transition boundaries · Active policy rejection · Normal-path fresh/upgrade/persistence/rollback · Package-manager install, upgrade and removal |

**Diagnostic priority.** The normal privilege fixture's four IDs matched. Its
`issetugid()` value was already 1 at entry (expected 0) and stayed 1 across the
failed exec and rejected UID/GID operations. The [old fixture](https://github.com/burdettadam/darling/blob/11a588695ab6f8ef71ce84c859eea7bf09fd47fd/tools/upstream-sudo/contracts/guest-privileges.c)
compared each result with the expected value. Those messages do not establish
three additional state mutations. The [current fixture](contracts/guest-privileges.c#L50)
separately checks the expected value and preservation of the observed baseline.
The [ordinary user replacement probe](policy/command.c#L1828) expects a different
history after launcher ID setup. Preserve both assertions and distinguish their
starting conditions. A history flag cannot establish the effective UID.

The [returning exec run](https://github.com/burdettadam/darling/actions/runs/50578162952)
covered ordinary cancellation and retry. The [ordinary guest run](https://github.com/burdettadam/darling/actions/runs/50762499547)
verified refusal and visudo handling. Neither supplies both required transition
observations. The full run recorded a nonzero effective UID before direct policy
evaluation. It does not identify which lifecycle stage caused it or demonstrate
a password backend failure.

### What would change the decision

1. On one matching build, record the initial ordinary identity, history and
   group list at existing launcher and replacement barriers. Separate wrong
   initial state from changes after rejection. Compare public process information
   with the individual getters only at stable barriers.
2. Require both [guest fork and exec boundary cases](credential-completion/TRANSITION-BOUNDARIES.md),
   all independent group, access, paired-ID, saved-ID and visibility checks,
   and all three persistence cases. Track the hard-link results separately.
3. Keep the [maintainer decision](LATEST-CHECKPOINT.md) on trustworthy ownership
   and completed image replacement separate from these tests. Keep activation
   disabled. Do not use a special sudo path, substitute host accounts or weaken
   denial checks.
4. Require direct policy, rejection, PAM, command, package, restart and rollback
   evidence in the same sealed acceptance run. Revisit the account backend only
   if a real transaction reaches it and produces a provider-specific failure.

Evidence comes from the public fork sources, existing Actions logs and local
host controls listed above. No private Apple code was used.
