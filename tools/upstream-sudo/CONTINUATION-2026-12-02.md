# Recovered sudo replacement continuation — 2 December 2026

This continuation recovers the work, plan and architecture from **Branch ·
Integration Result Review** and includes the user's final instruction to
implement milestone 1 here. The other conversation supplied proposed maintainer
questions and answers; it was not a separate owner of the remaining milestone 1
code. Milestones 1–6 now continue together with separately reviewable component
changes and independent acceptance gates.

**Replacement remains NOT QUALIFIED.** The first recovered continuation
candidate completed its full source build and guest execution: 7 gates passed,
12 failed and 5 were not run. Its new Root lifecycle gate and expanded ordinary
account cases passed. The follow-up composition below repairs its one failing
host control, adds the reviewed cold account initialization fixes, and extends
the ownership and historical-package evidence. That composition still requires
its own complete execution.

## Recovered evidence and source boundary

| Record | Exact value |
|---|---|
| Latest executed candidate recovered from the prior conversation | `9aa282ff908d92fd0134ac85f9d697834c6ee7fe` |
| Executed tree | `dec67acc87216fa50af68a4ae863118beb79a0ce` |
| Run / attempt | [46903583888, attempt 1](https://github.com/burdettadam/darling/actions/runs/46903583888) |
| Job | [143539505817](https://github.com/burdettadam/darling/actions/runs/46903583888/job/143539505817) |
| Result | 7 passed, 11 failed, 6 not-run gates; NOT_QUALIFIED |
| Recovered review-branch base | `924a307e03619988e73b8007e649327b7d637e9e` |
| Unchanged upstream sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |
| First recovered continuation candidate | `a1734f509880b0b3599b2d3a79573ba413b0631a`, tree `849d35fa826a9b0ed732a90cebee21b9ac713cc4` |
| First continuation execution | [46926279803, attempt 1](https://github.com/burdettadam/darling/actions/runs/46926279803), job `143621909542`; 7 passed, 12 failed, 5 not-run gates |

The [eighth-candidate report](EIGHTH-CANDIDATE-RESULTS.md) remains a historical
record. Its eight ordinary-account cases passed 185 checks, both unchanged-sudo
recipes passed 29/29 CTests, and the baseline host suite passed 128/128. Its
privileged-entry, ownership and direct-sudo failures remain failures. The fork
controller and credential-transition bodies stopped at their entry requirements;
they did not establish actual fork ordering or managed-exec transaction behavior.

The [ninth-candidate report](NINTH-CANDIDATE-RESULTS.md) records the first
continuation execution separately. Full source compilation and installation
succeeded, with 132/133 host tests and 30/30 unchanged-sudo recipe tests in each
layout. The new lifecycle cases passed, and the eight ordinary-account cases
passed 189 checks. The host failure was reproduced as a declaration-removal
test problem with the runner's newer libc headers and repaired without changing
production behavior or expected errors. Privileged entry and trusted-lower
ownership still failed; direct sudo, actual credential transitions and package
delivery remain unqualified.

The following are the recovered executed candidate's **actual gitlinks**, read
from its Git tree, rather than inferred from current branch names:

| Component path | Recovered baseline gitlink |
|---|---|
| `src/external/darlingserver` | `27efd2912b7300b735f766d66019c5d5d1beea86` |
| `src/external/xnu` | `e61ed455cde64a992715ccc09afd2657d1eb9211` |
| `src/external/Libinfo` | `7e923de22d29cc300302a2ec8b6a1c64b8a76014` |

These pins identify the before state; they do not claim to include the changes
below. The next root candidate must record the newly published component
revisions in its own gitlinks and rebuild that exact composition. Resolve its
pins with `git ls-tree <full-candidate-sha> src/external/darlingserver
src/external/xnu src/external/Libinfo`. A report commit, working-tree edit or
passing local control cannot stand in for those published source revisions.

The follow-up candidate composes these published component revisions, verified
against the reviewed local source before pinning:

| Component | Fork branch | Published revision |
|---|---|---|
| darlingserver | `burdettadam/darlingserver:work/sudo-runtime-foundations` | `fdcbd48853a260be5430dffa69ef49f07d647c17` |
| XNU | `burdettadam/darling-xnu:work/sudo-process-observer` | `8812a76705edf71298b5679425a93811e4e9dc58` |
| Libinfo | `burdettadam/darling-Libinfo:fix/cold-account-initialization` | `275ece46d597351456ab4bf400b20ef5d3737518` |

The server history separates the pinned-filesystem foundation from the process
observer. Libinfo uses an explicit public fork URL in `.gitmodules`.

## Working architecture carried forward

The recovered inputs are the newer
`Darling_Sudo_Architecture_Proposals_2026-12-02.md` and the user's subsequent
integration reconciliation (`Pasted text(1).txt`). The older uploaded proposal
copy suffixed `(1)` remains historical where the reconciliation changes its
proposed backend sequence.

The first target remains x86_64 **Root launcher mode with an ordinary guest
caller**. Root describes setup, not guest-root entry or a native-root test run.
Rootless and NonRoot retain independent qualification rows and prefixes.

Use the existing selected overlay path for the next ownership experiment. The
newer architecture reconciliation supersedes the older uploaded copy's proposal
to try fuse-overlayfs first. Filesystem selection, actual launcher mode and
observed mounted filesystem are distinct evidence.

Keep shared filesystem operations in the libsystem_kernel/vchroot paths, with
server-authoritative process credentials and one ownership view per resolved
object. Keep ordinary account lookup in Libinfo, OpenDirectory as its framework
facade, and PAM as a consumer. Preserve native host ownership/access boundaries.
No persistent metadata format, host group projection or undocumented saved-ID
formula is selected by this continuation.

## New implementation

### Milestone 1 prefix lifecycle producer

The [lifecycle producer](lifecycle/README.md) now runs inside the existing
`primitives` command before its outputs are sealed. It uses a separate
disposable prefix and the same exact installed runtime. The signed ordinary
guest fixture creates and verifies an exclusive marker with expected IDs,
owner, mode and bytes, then verifies it after orderly shutdown and restart.

The native observer reuses the production launcher's server mount-namespace
checks. It pins the actual server process, verifies executable/prefix and native
IDs, and distinguishes Root mode using user/mount namespace relationships. It
records numeric mounted filesystem type separately; that value does not identify
a particular FUSE implementation or qualify ownership behavior.

Required outputs remain `results/lifecycle.status` and
`lifecycle/results/ctest.xml`, with exactly the fresh, existing, shutdown and
no-survivors cases. Build status, ordered observations and command logs are also
sealed. Acceptance recomputes the outcomes, validates command arguments and
log hashes, and binds observations to the candidate, run/attempt and runtime
receipt. An unverified shutdown prevents restart. Cleanup retries cannot erase
the original failure, and the outer runner independently checks for survivors
before another prefix starts.

The ninth candidate passed all four guest lifecycle cases and their receipt
checks in Root mode. Other launcher modes remain separately unqualified.

### Server-authoritative current process observations

`Process::credentialSnapshot` provides one coherent current view of real,
effective and saved UID/GID, installed supplementary groups, architecture and
eternal process identity. It retains the selected task, uses the existing task
credential lock with the Process state lock, and waits outside the native
Process lock before retrying selection. It reselects after task replacement;
process exit and unrepresentable group counts return explicit errors instead of
a partial view.

The lifetime checks use the existing pidfd or legacy lifetime pipe without
consuming it. Legacy lifetime-pipe behavior across native and managed exec has
its own native controls. The new internal RPC only observes a registered guest
process and writes through the caller's existing memory interface.

The paired XNU adapters use this view for the public process-info and process
sysctl credential fields. They recheck eternal identity around native procfs
collection, expose the correct effective/real/saved fields and complete supported
group representation, and retain errors rather than substituting the querying
caller's IDs. The paired server/client revisions must be composed together.

This is a current-state observer. It does **not** prove that fork capture occurs
at the actual boundary or supply an attempt-bound managed-exec preparation,
commit or cancellation witness. It changes no saved-ID transition rule.

### Internal pinned-object foundation

The internal darlingserver filesystem helper owns close-on-exec object
descriptors, obtains native metadata from those same references, and captures a
mount domain only when the kernel identifies a real mount root. Constrained
descriptor-relative opens reject directory escapes, magic-link following and
mount crossings without falling back to weaker resolution.

References survive caller descriptor reuse, rename and last unlink. Native
denials remain denials. Missing syscall numbers or required metadata/resolution
declarations return explicit errors; old headers do not silently select a
pathname approximation. Same-mount membership does not confer guest-managed
status or access authority.

The component is built into darlingserver but has **no activated filesystem
RPC, ownership report or guest authorization path**. It holds no guest
credentials, owner projection or persistent object records. A future operation
broker must combine the shared resolution path with the authoritative Process
snapshot and keep query, mutation and access decisions on the same object.
The original ownership/copy-up assertions remain required. The follow-up adds
the independent lower hard-link experiment described below.

### Libinfo reentrant result storage and guest assertions

The Libinfo component preserves `size_t` capacity through reentrant passwd and
group copying and plans all required storage before writes. Checked addition
and vector multiplication account for string terminators and the member-vector
terminator. The group vector is aligned within any valid caller byte buffer;
strings follow it. Existing null versus empty member-list representation and
public error propagation are retained.

The independent guest account buffer case now checks every base-alignment
offset and requires an aligned, bounded member vector. Its negative controls
include a deliberately unaligned returned vector. The earlier short-buffer,
guard, retry and concurrent-retention assertions remain. All eight expanded
ordinary-account guest cases passed on the ninth candidate.

### Cold account initialization follow-up

The next Libinfo revision removes unsynchronized search-provider pointer caches
and sends built-in module access through the providers' existing once factories.
The cache factory initializes each category mutex once, rolls back only locks
that were successfully initialized, and publishes its private storage only
after complete success. Failed initialization leaves a disabled cache so
existing backend fallback can continue without partial storage.

Eight native controls exercise actual production initialization and public
reentrant lookup code. The original revision failed all eight under ThreadSanitizer;
the repaired revision passes all eight under ThreadSanitizer and ASan/UBSan.
The harness substitutes a native once wrapper for the guest dispatch wrapper;
this is not a claim that guest cold initialization has run. The required host
case is `libinfo_cold_initialization`; missing sanitizer support remains a
failure, with no global host ASLR change.

### Mounted ownership and hard-link copy-up experiment

The follow-up adds required `guest-files.copy-up-links` alongside persistence
and the existing single-file copy-up case. Two trusted lower names start as
hard links to one root-owned file. The guest must satisfy the original owner
and alias preconditions before any writable open, modify one name, observe the
same bytes and identity through the other, rename that alias, and retain the
relationship after shutdown and restart.

Stopped-prefix inspection requires the lower pair to remain unchanged and the
upper names to identify one distinct modified object. Guest-visible link count
is exactly two. Native backing inspection allows additional internal index
links and excludes only that native count from the across-restart equality;
identity, owner, mode, size, modification time and bytes must still agree.

Both starts also record the actual mounted filesystem and options, using a
held prefix descriptor's mount ID matched to the pinned server's mountinfo.
Those observations are separate from the configured mode and bound to the
candidate, run, runtime receipt, observer and exact commands. An absent index
option remains unknown. No backend switch, ownership projection or mount-option
change is introduced. Guest execution of the new experiment remains pending.

### Authentic historical package baseline

The fixed [historical baseline](PACKAGE-BASELINE.md) pins the official
`v0.1.20260608` release ZIP, all 21 native archive hashes, and the actual control
and runtime-anchor inventory for its five-package CLI subset. The archive's
actual Debian version is `0.1.20260609~noble`, which matters for upgrade order.
The old packages place native files in `darling-core` and have no separate
`darling-core-native` package.

The bounded inspector passed on the actual downloaded official ZIP and passes
23 native fixture controls. It never installs packages or executes maintainer
scripts. Reviewed release/tag metadata is retained; independent source-to-binary
proof and release-asset binding to a specific historical workflow remain
unverified. Installation, dependency resolution, runtime, migration and rollback
qualification all remain false. A genuine native package transaction producer
is still required.

## Local validation and limits

| Check | Recorded local result | What it establishes |
|---|---:|---|
| Server current-Process observer | 39 checks passed | Actual snapshot/RPC code exercised with native lifetime, task-lock and registry controls; no guest qualification. |
| XNU process-info/sysctl adapters | 24 checks passed | Selected production adapters consume coherent target credentials and preserve relevant errors in a native fixture. |
| Libinfo caller-storage controls | 4,196 checks passed | Actual copy routines, alignment, real bounded capacities, guards and numerical limits; original component recorded 56 failed alignment assertions. |
| Pinned filesystem objects | 46 assertions passed | Real native descriptor, alias, escape, mount, permission and lifetime behavior as an ordinary user. |
| Missing filesystem declarations | 5 controls passed | Actual source compiles with selected syscall/UAPI declarations absent and returns required errors without replacing outputs. |
| Cold account initialization | 8 controls passed | Actual production initialization/public lookup fixture under ThreadSanitizer and ASan/UBSan; guest once implementation still requires composed execution. |
| Lifecycle producer/receipt controls | 26 tests passed | Ordered events, independent observations, preserved failures, mount-record parsing and exact provenance checks. |
| Ownership producer/receipt controls | 51 tests passed | Required single-file and hard-link backing, mounted observation and preserved-precondition controls. |
| Historical package baseline | 23 tests passed; official archive inspected | Actual archive/control identity and bounded failure paths; no package installation or lifecycle pass. |
| Acceptance collector controls | 71 tests passed | Required evidence and seal validation, including rejection of fabricated lifecycle, hard-link or mount success. |

Relevant component controls also passed ASan/UBSan where recorded in their
component documentation. LeakSanitizer was unavailable in this executor and
disabled for those executions; no leak-freedom claim follows. The new filesystem
fixture's before state was an absent component/build failure, not an executed
behavioral baseline. Do not treat its introduction as a reproduced guest fix.

These counts describe different fixtures and are not a replacement acceptance
total. None changes the eighth candidate's 7/11/6 or ninth candidate's 7/12/5
ledger. A fresh full build must compile the real matched sources, run all 134
required host cases and 31 unchanged-sudo recipe cases in each layout, then
execute all guest phases with new matching receipts.

## Outstanding work in order

1. Run the follow-up component gitlinks through the existing public fork
   workflow using `ci-approval`. Confirm the reproduced host-control repair,
   cold initialization controls, continued lifecycle/account results and new
   actual mount observations before claiming those gates for that composition.
2. Integrate the complete shared filesystem operation authority. Establish
   trusted lower-image ownership through the general interface, preserve the
   existing owner precondition, and exercise ordinary write/copy-up with changed
   upper, unchanged lower, aliases and restart persistence. No stat-only remap
   substitutes for coherent query/mutation/access behavior.
3. Complete legitimate privileged entry and independent ID/group execution.
   Implement and qualify actual fork-boundary snapshot installation and the
   managed-exec transaction witness through existing Process lifecycle hooks.
4. Resolve the separate reviewed saved-ID target contract with the required
   permitted evidence. Preserve the unresolved diagnostic and missing guest
   gate until that decision and its independent runtime test exist.
5. Run direct unchanged sudo, policy, PAM password/account/credential/session
   and command/terminal cases after their actual prerequisites pass. Positive
   controls remain mandatory for rejection cases.
6. Complete normal-path delivery and genuine package-manager install, upgrade,
   removal and rollback using the newly pinned authentic prior baseline.
   Existing archive inspection, host staging and file restoration do not
   establish native package lifecycle.
7. Require all gates on one exact candidate before preparing upstream PRs or
   treating the replacement as complete.

All development, review and CI remain on the user's public forks. Preserve the
existing integration branch and the branch backing upstream PR #2831. Use only
the existing approval environment and standard public GitHub-hosted runners,
without paid infrastructure, Actions caches or artifact uploads. No upstream
message or submission is part of this continuation.
