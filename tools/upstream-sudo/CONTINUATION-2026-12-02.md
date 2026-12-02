# Recovered sudo replacement continuation — 2 December 2026

This continuation recovers the work, plan and architecture from **Branch ·
Integration Result Review** and includes the user's final instruction to
implement milestone 1 here. The other conversation supplied proposed maintainer
questions and answers; it was not a separate owner of the remaining milestone 1
code. Milestones 1–6 now continue together with separately reviewable component
changes and independent acceptance gates.

**Replacement remains NOT QUALIFIED. The next composed candidate's full build
and guest execution are pending.** The local checks below do not change any
earlier guest result or fill a missing acceptance gate.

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
| New composed candidate / execution | Component publication complete; fresh composed execution pending; no result is asserted here |

The [eighth-candidate report](EIGHTH-CANDIDATE-RESULTS.md) remains a historical
record. Its eight ordinary-account cases passed 185 checks, both unchanged-sudo
recipes passed 29/29 CTests, and the baseline host suite passed 128/128. Its
privileged-entry, ownership and direct-sudo failures remain failures. The fork
controller and credential-transition bodies stopped at their entry requirements;
they did not establish actual fork ordering or managed-exec transaction behavior.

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

The next candidate composes these published component revisions, verified
against the reviewed local source before pinning:

| Component | Fork branch | Published revision |
|---|---|---|
| darlingserver | `burdettadam/darlingserver:work/sudo-runtime-foundations` | `14d0a7d7702dc79409ab5c8b9d275830d97609d2` |
| XNU | `burdettadam/darling-xnu:work/sudo-process-observer` | `8812a76705edf71298b5679425a93811e4e9dc58` |
| Libinfo | `burdettadam/darling-Libinfo:fix/reentrant-storage-bounds` | `a13e682ac4ea66347ed3c75ca1e71496756fcef6` |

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

The producer exists; **actual guest lifecycle qualification is pending**.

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
The existing ownership/copy-up assertions are unchanged.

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
guard, retry and concurrent-retention assertions remain. Cold provider
publication and cache initialization remain separate work.

## Local validation and limits

| Check | Recorded local result | What it establishes |
|---|---:|---|
| Server current-Process observer | 39 checks passed | Actual snapshot/RPC code exercised with native lifetime, task-lock and registry controls; no guest qualification. |
| XNU process-info/sysctl adapters | 24 checks passed | Selected production adapters consume coherent target credentials and preserve relevant errors in a native fixture. |
| Libinfo caller-storage controls | 4,196 checks passed | Actual copy routines, alignment, real bounded capacities, guards and numerical limits; original component recorded 56 failed alignment assertions. |
| Pinned filesystem objects | 46 assertions passed | Real native descriptor, alias, escape, mount, permission and lifetime behavior as an ordinary user. |
| Missing filesystem declarations | 5 controls passed | Actual source compiles with selected syscall/UAPI declarations absent and returns required errors without replacing outputs. |
| Lifecycle producer/receipt controls | 25 tests passed | Ordered events, independent observations, preserved failures and exact provenance checks; no lifecycle guest pass. |
| Acceptance collector controls | 64 tests passed | Required evidence and seal validation, including rejection of fabricated or mismatched lifecycle success. |

Relevant component controls also passed ASan/UBSan where recorded in their
component documentation. LeakSanitizer was unavailable in this executor and
disabled for those executions; no leak-freedom claim follows. The new filesystem
fixture's before state was an absent component/build failure, not an executed
behavioral baseline. Do not treat its introduction as a reproduced guest fix.

These counts describe different fixtures and are not a replacement acceptance
total. None changes the eighth candidate's 7/11/6 ledger. A fresh full build
must compile the real matched sources, run existing regressions and unchanged
sudo recipes, then execute all guest phases with new matching receipts.

## Outstanding work in order

1. Run the composed, published component gitlinks through the existing public
   fork workflow using
   `ci-approval`. Review the fresh build, lifecycle observations, public process
   identity behavior and expanded account results before claiming those gates.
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
   removal and rollback with an authentic prior baseline. Existing host staging
   and file restoration do not establish native package lifecycle.
7. Require all gates on one exact candidate before preparing upstream PRs or
   treating the replacement as complete.

All development, review and CI remain on the user's public forks. Preserve the
existing integration branch and the branch backing upstream PR #2831. Use only
the existing approval environment and standard public GitHub-hosted runners,
without paid infrastructure, Actions caches or artifact uploads. No upstream
message or submission is part of this continuation.
