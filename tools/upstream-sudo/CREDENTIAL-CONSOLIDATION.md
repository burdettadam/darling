# Credential consolidation — first implementation

21 December 2026. Development only; privilege activation and guest qualification are unchanged.

Base: Darling `755afd7a56c53f0949d27b5b3d04a23551119971` (active sudo swap at branch creation); DarlingServer `ed1f611475295a5c5370e5df075c05d71b33a8f1`. This branch pins DarlingServer `5ffc8fee37335501e95a1ba1e2254a5a54eacda2`.

## Scope

- Reuse one numeric six-ID comparison for task credential changes and the existing startup baseline check. Keep taint and installed group checks explicit; do not change authorization, exec completion, or notification conditions.
- Share a bounded, read-only ID/group projection between Process information and filesystem selection. The caller retains lock ownership, selection, admission, liveness, output shape, and retry decisions. Fork still uses its existing separate captured state. No extra store, cache, or ABI change.
- Keep existing independent test expectations; add eight equality and four projection checks.

## Local evidence

Rebuilt the existing host tests from the pinned source subset and candidate changed files with GCC/G++ and the existing stubs/extracted production methods. Fourteen selected invocations succeeded (task credentials, operations, taint, exec plans, readers, pairs, tokens; process credentials, groups, taint query, guest UID, legacy interface, process information; fork snapshot). Credential pairs reported 650 checks; process information reported 44 checks (previously 40). All prior PASS lines in the fourteen local logs were retained. Process information and fork snapshot each passed twenty additional repeat runs. The complete component build and combined guest qualification were not run here. No paid runners or workflow dispatches were requested.

## Qualification and follow-up

The previous saved-ID development decision binds the exact earlier `duct-tape/src/task-credentials.c` digest. This refactor changes that file, even though the numeric comparison is equivalent. The reviewed digest is deliberately not rewritten; any source-bound evidence must be re-reviewed and regenerated through the existing decision workflow before acceptance. No approval or release status is inferred from this change.

Before merge: complete a full component build, test the filesystem-selection integration and current guest lifecycle on one matching cohort, re-review the source-bound decision, and obtain the existing acceptance evidence. Continue diagnosing initial ordinary guest identity/history and direct policy/PAM entry separately; the refactor does not fix those failures by itself.

Provenance: existing public Darling/DarlingServer code and host tests. No private Apple code was used.

## Follow-up (21 December 2026)

Synced the branch with sudo-swap `8c62355acf99d5dd04ea0a7f56a91905a607ffc1`. The XNU self-process query update retains all eleven reviewed XNU source digests. Twenty-three of 24 saved-ID inputs were unchanged, and the only changed bound component input was the numeric comparison refactor. A delegated development-only review refreshes its digest, without granting runtime qualification or native qualification. The underlying required guest gates are unchanged.

PAM packaging and fixture input code now share the ordered unique module inventory of the existing reviewed stack. Both keep actual installed module and dependency verification, with independent expected module lists in tests. The policy stack and guest routes are unchanged. Local host-only policy (11), receipt input (28), PAM driver (34), and acceptance ledger (79) controls passed (152 total). No guest credential or actual authentication result is inferred.

The existing full integration workflow now accepts an explicit full-acceptance marker on this one development branch, still using its existing public-repository check, standard GitHub-hosted runner and environment approval. Do not merge on the strength of host controls alone.

## Follow-up qualification candidate

Synced with sudo-swap `56a92730fdfd7dd2e81efebdf7e6b28641d28565`; none
of the intervening changes modifies the reviewed source inputs or DarlingServer
pin. The first integrated run 50827299917 stopped at the build script's
explicit branch guard, before compiling. The narrow branch allowlist was
updated while retaining the existing repository, hosted-runner, OS, and
source checks. Retry 50827767318 advanced through the pre-build controls
and entered the matched source build on the earlier candidate.

The composed existing Process filesystem host control compiled with its
existing stubs and strict warnings and passed all 819 controls against the
actual ordinary published development-generation fixture. A rebuilt
pre-consolidation baseline produced identical output. A separate local
extracted-method control compared the real startup credential comparison
before and after the refactor: all 12 checks passed identically. These are
host-only comparisons, not completed guest execution.

Because the comparison moved to `credentials.h`, the approved-development
producer now also requires that header's exact digest. The existing
decision test suite adds a check that omission or drift of its new binding
is rejected. All 17 synthetic decision/input controls and 79 acceptance
ledger controls passed after the update. No native-target, runtime or
production qualification was granted. A full candidate run is required
again on these exact inputs before merge.


## Integrated qualification #136 (21 December 2026)

Candidate `df64735bdadc0669727e974a456bcef07dcdda3f` completed
[run 50828844018](https://github.com/burdettadam/darling/actions/runs/50828844018).
The complete source build and all 367 registered native/host CTests passed;
35 unchanged upstream sudo recipe tests passed. Staging, ordinary IPC,
file attribute/object contracts, ordinary account checks, package rehearsal,
and prefix lifecycle passed. The sealed ledger reported NOT_QUALIFIED
(8 passed, 12 failed, 4 not run).

The host ledger gate rejected four retired ASTC decoder-internal case names
despite the successful CTest run. The active branch subsequently corrected
this inventory for its Arm astcenc migration while retaining five public
texturecodec cases, including the expanded mandatory reference vectors.
With that correction, a name comparison against the 367 observed test names
found all 183 current required host cases; all 79 local synthetic ledger
controls passed on the corrected inventory. This is not a retroactive
amendment to run #136 or evidence of a new sealed build.

Comparison with historical run 50570625126 confirms the unresolved guest
entry, group, paired-ID, saved-ID, fork/exec, policy/PAM, command and copy-up
failures predate this consolidation. PAM authentication and command execution
are downstream of the unsuccessful entry contract. No new permission or
runtime qualification is inferred. The fork-boundary diagnostic printed
errno 0 while its structured record used EINVAL for a failed assertion;
normalize the printed and recorded error without editing the checks or
protocol. An extracted host control using the real failure-report function
verified both zero-errno and existing-nonzero-errno cases under strict
compiler warnings; this is not guest validation.

Sync the development branch with active sudo swap
`85e10ebbbcf4da4c066ab3678639180da6fbb734`, including the existing ASTC correction.
The integrated test result belongs to the earlier source cohort. Keep
credential activation/release selection unchanged and do not merge into the
active branch until the existing guest gates and same-cohort full acceptance
pass. No additional full run was requested for the unchanged known failing
guest prerequisites; no paid runners were used.


## Continued ordinary lifecycle consolidation (21 December 2026)

[Active integration run 143](https://github.com/burdettadam/darling/actions/runs/50837706738)
on `992909df` passed all 367 host regressions and all 35 sudo recipe
tests. Its final ledger records 9 passed, 11 failed and 4 not run:
the ASTC gate was fixed on the active branch, while the guest entry,
ownership and dependent policy/authentication failures remain. The normal
fixture's four scalar IDs match and its history is already unexpected at
entry; rejection of later operations preserves the observed history. This
does not qualify clean initial entry or completed set-ID execution.
[Run 387](https://github.com/burdettadam/darling/actions/runs/50838588916)
passed the ordinary returning exec profile including stable process start time.
The active [execution identity review](EXECUTION-IDENTITY-REVIEW-20261221.md)
requires an independently reviewed ownership and completion contract;
nothing here selects a privileged executable policy.

- Pin DarlingServer `9925a22b07d6531a2fad4b692b6d12e4afa5ddcf`. The planned completion
  path and the legacy completion path now share the same private saved-ID
  value transformation. No change to trust selection, admission, history,
  lock ownership, task publication or host credentials. Fourteen local
  selected host invocations passed (650 paired-ID checks, 44 process-info
  checks, and 59 exec-plan checks, including 24 new independent parity
  assertions). The expanded exec-plan suite was byte-identical when linked
  against the previous production implementation; twenty repeats passed.
- On the existing guest privilege fixture, log the six-ID public process
  projection, group count and history at stable scalar-ID checks. Require
  the self-process result to identify the same process and agree with its
  scalar IDs, independently check saved-ID entry and preservation after
  failed exec, fork and rejected changes. A missing, short or inconsistent
  snapshot cannot supply a saved-ID observation. Existing expected identity,
  taint, access, denial and host-isolation assertions remain. The extracted
  real observation function passed strict host mock controls for success,
  short/oversized results, wrong PID, scalar mismatches, saved-ID changes
  and missing baselines. The complete fixture passed a strict syntax check
  using mock Darwin declarations; actual Mach-O compilation and guest
  execution are still required.
- Sync the active branch at `e0f7fba52a15ccaca4294611e2266e479e4369a0`, including its newer
  XNU process observations. Twenty-three of the 25 previously bound source
  inputs retain their digests. Only the reviewed development document and
  the Server task credential source change. All 25 candidate source bindings
  were checked locally, all 17 decision controls and 79 ledger controls
  passed, and both qualification flags remain false.

Run a single matching full guest candidate on the standard free hosted runner
to capture the new observations. Do not merge based on the host controls or
the unrelated active run. No private Apple code was used.


## Shared installed-group observations (21 December 2026)

[Full candidate run 146](https://github.com/burdettadam/darling/actions/runs/50852996284)
at `a52eb75c9761ce4e57d6196ff8459d255b3f005e` completed the source build,
all 367 host CTests and all 35 sudo recipe tests. Its integrated ledger
still reports NOT_QUALIFIED (9 passed, 11 failed, 4 not run). The ordinary
guest public process snapshots identify the observed process and agree
with all four scalar ID readers. The observed saved IDs and history
survive fork, failed exec and rejected operations, but the ordinary entry
history is already set and the expected set-ID entry does not occur.
The normalized fork diagnostic agrees with its structured error.

The earlier observation of twelve groups in the privilege fixture versus
zero installed groups in the separate strict-POSIX fixture was a comparison
of different public group interfaces. Compile the existing strict-POSIX
installed-group adapter once and link it into both credential fixtures.
Observe the actual installed count and compare the complete multiset at
existing stable barriers, independently of the saved-ID projection.
Retain every existing assertion; an unreadable group list is a failure.
No authorization, startup behavior, trust selection, credential
mutation or acceptance policy is changed.

Local protocol/source checks passed (10/10), including the separately
compiled reader and rejection of both incompatible feature macros.
The complete guest fixture passed a strict host syntax check with
mock Darwin declarations; eight extracted observation controls passed
(including reordered groups, modified membership/count, invalid
observations and independent saved-ID changes). The nineteen native
controller cases could not execute in the local sandbox (Unix socket
creation is prohibited); actual guest execution and native controller
qualification remain required. The decision tests (17), all 25 exact
source bindings and the ledger tests (79) passed. Both qualification
flags remain false.

Synchronize the active sudo swap at `3aea4d5319ee63cbcc4ce7be68d9ae94dce04a4d` (four disk image
qualification files; no overlapping credential paths, unchanged XNU pin).
Keep the independently reviewed execution-identity prerequisite and all
guest gates mandatory. Request one full matching candidate on the
standard public GitHub-hosted runner; do not merge until qualification
actually passes. No paid runners or private Apple code were used.

## Next credential/authentication maintenance candidate (21 December 2026)

[Full candidate run 148](https://github.com/burdettadam/darling/actions/runs/50863528709)
at `9fc4c7b3480c1e04bbbf52ab923d429ef9daee3b` has passed its native
pre-build fork, lifecycle and package-isolation control steps and is still
building at the time of this checkpoint. Do not infer its runtime verdict
or cancel it by updating its branch. Keep this follow-up on a separate
staging ref until its result can be evaluated.

The ordinary account fixture now uses the same strict POSIX installed-group
reader as the privilege and fork fixtures. Its allocation, sorting, count
limits and before/after assertions remain unchanged. The ordinary case
suite checks the same full process group list around account and PAM
account-only calls. The separate group contract still independently calls
the public core API to measure group behavior.

Replace the local OpenDirectory comparison loop with the existing
`timingsafe_bcmp` from the selected
[Libc source](https://github.com/burdettadam/darling-Libc/blob/5271e83b47c4fa3bee59986bf2f2a3c7ed41e17d/string/FreeBSD/timingsafe_bcmp.c).
The wrapper still requires identical lengths and exact equality. The
existing password lookup, crypt implementation, locking, status and
authentication policy are unchanged. The selected Libc header declares
the routine and its build includes the implementation. No dependency
or private Apple code was added.

All 18 native account controls passed; this includes the actual revised
comparison wrapper linked with the selected Libc implementation and
synthetic matching and differing inputs. All eight direct runner controls
passed and its shell syntax check passed. This is host-level and source
evidence only: run 148 covers the preceding candidate, not this change.
The actual guest framework and account fixture must be built against the
matched SDK in a subsequent qualification.

No privileges are enabled, no gate criteria or release default changes,
and no paid runners were used. The independent execution-identity review
and same-cohort full acceptance remain prerequisites.

## Completed run 148 and review handoff (21 December 2026)

Run 148 completed NOT_QUALIFIED: all 367 host regressions, 35 sudo recipe
tests and all eight ordinary guest account cases passed. The sealed ledger
is unchanged at 9 passed, 11 failed, 4 not run. All observed installed-group
reads and stable-barrier multiset comparisons in the new privilege fixture
passed; the strict reader reports the same installed-list interpretation
as the existing group fixture. This establishes the read-only
consolidation on the preceding source cohort, not a privileged transition.

The outstanding prerequisite failures are guest initial entry, the complete
fork/exec transaction evidence, reviewed saved-ID behavior in the actual
guest, and persistent ownership. The PAM fixture's guest metadata checks
also remain failed; ordinary PAM account validation passed, but real PAM
authentication/session and sudo policy/command qualification did not.
Do not change expected ownership, credential transitions, or acceptance
criteria to match the incomplete runtime.

Review handoff: the existing [execution identity decision](EXECUTION-IDENTITY-REVIEW-20261221.md)
remains controlling. Before changing privileged activation, a maintainer
independent of the implementing agent must record a reviewed answer for
each of the following:

- The existing installer-declared guest metadata source and the evidence
  connecting it to the selected runtime's resolved object.
- How the proposed lifecycle establishes completed image replacement and
  rejects missing, cancelled, stale or inconsistent evidence.
- How the guest model preserves host isolation and refuses unauthorized
  operations, with independent negative and restart controls.
- Same-cohort actual guest ownership, credential and transition results,
  followed by policy, PAM, commands and delivery/rollback. Host-only or
  cross-cohort passes do not satisfy these requirements.

These are review requirements, not an approval or a new source-of-truth
decision. Keep the current refusal behavior and qualification flags
unchanged. Integrate the preceding staging commit
`10dca437a87aa548bc7033e79f09ed1e5d46ab09` on the credential development
branch with the latest active sudo swap baseline
`4cb8657204f928ac2aeec8188e1ec4ba1951764d`. The new account and OpenDirectory maintenance
changes need an actual matched source-SDK guest run; start one full
candidate using the standard public hosted workflow. No paid runners.

## Run 155 and persistent record-store maintenance (21 December 2026)

[Full acceptance 155](https://github.com/burdettadam/darling/actions/runs/50874640336)
at `3b4584b3fed2153684cce2afac005699e2cd92f6` completed the matched
source build, 367/367 host regressions, 35/35 sudo recipe tests, and 8/8
ordinary guest account cases. This validates the staged account fixture
build and its ordinary guest observations, but not privileged authentication.
The complete ledger retains 9 passed, 11 failed, and 4 not run, including
persistent guest ownership, completed identity transitions, and downstream
PAM and command requirements. Neither the ordinary account result nor the
local libc comparison control establishes a positive password transaction.

A native persistent record-store maintenance change now shares the existing
private-file metadata checks between reading and publication, and verifies
the complete stored metadata and alias graph across orderly close/reopen.
The expanded native fixture reproduced four failing assertions on its
preceding implementation and passes all 93 with the correction; the same
93 pass under UBSan. The actual-native filesystem authority fixture passes
188/188 plus its independent resume check. The active branch's newer
ownership fixtures pass 68/68 and build-diagnostic controls pass 6/6
locally against the reconciled inputs. These tests establish the measured
native storage behavior, not guest ownership or production activation.

Pin DarlingServer `30f4ca9d9c359f34d0cffd59c7d45de65e909b05`, which combines the
credential component with the active native observation fixture and the
record-store correction. Synchronize the active sudo swap at
`75faae148eb40aabf4b020944d86723dddb33293`, which already includes the preceding credential commits, as well as native observation,
ownership and build-diagnostics changes. The active workflow and build checks are preserved; the candidate adds only
its own explicit public-runner scheduling and branch allowlist. The server
merge preserves the exact locally tested tree and both component histories. The
saved-ID source inputs are unchanged, and no qualification flag or
execution policy is modified.

The independent execution-identity decision remains open. Do not substitute
this native storage result for actual guest ownership or change the
reviewed acceptance criteria. Requalify the combined candidate on the
standard public runner before considering any merge. No paid runners or
private Apple code were used.

## Runs 162 and 163: entry versus persistence evidence (21 December 2026)

[Run 162](https://github.com/burdettadam/darling/actions/runs/50885148208)
and [run 163](https://github.com/burdettadam/darling/actions/runs/50885923394)
both tested `6fd54833bfbfb35fa3feca5fa4be05c0b436bd03`. Each passed
367 host regressions, 35 sudo recipe tests and eight ordinary guest account
cases. Each final acceptance ledger is nine passed, eleven failed and four
not run. Neither qualifies the runtime.

The hard-link preparation reported both original names present but rejected
the independent parent metadata before attempting the writable open. The
subsequent missing renamed name is a failed verification, not evidence that a
successfully copied and renamed link disappeared across restart. The ordinary
fixture now reports explicit progress checkpoints without relaxing any
precondition, assertion or result. The PAM metadata and positive command
prerequisites also remain failed; the password fixtures did not reach a real
authentication transaction.

The fork controller previously reported a connection stage even when it had
received an explicit fixture entry rejection. Report the actual rejection stage
and distinguish assertion failure from API error, while retaining failure or
not-reached status, the same failed JUnit case and existing cleanup. Invalid
error records remain failures. The expanded 13 protocol/source controls and
all 68 ownership controls pass locally. The native socket/fork controls could
not execute in the restricted local workspace; the public hosted qualification
must run those. No saved-ID source binding, ownership expectation,
privileged activation, authentication policy or acceptance gate has changed.

The separate indexed-overlay and ordinary-fork validation work remains on the
active branch. Its results cannot substitute for a complete integrated cohort.
The existing execution-identity review requirements remain controlling.

## Active-branch cleanup (21 December 2026)

Credential consolidation is already in `work/sudo-managed-exec`; the
credential branch tip `6fd54833bfbfb35fa3feca5fa4be05c0b436bd03` is an
ancestor of the current active branch. Preserve later concurrent commits.
[Run 168](https://github.com/burdettadam/darling/actions/runs/50897301944)
stopped before the source build because controller cleanup replaced the
original mutation rejection stage with an exit event. The active commit
`695da71ebc87d5008ce045e386af32431f1cc6c5` already preserves the execution
stage across cleanup; all 14 local protocol/source controls pass. The
hosted [run 169](https://github.com/burdettadam/darling/actions/runs/50899058661)
is the separate validation of that earlier commit.

Removed the duplicate pathname validation implementation from the PAM
fixture receipt producer. Both production profile staging and fixture
receipt inspection now use one relative-path helper retaining each
previous check: normalized relative names, existing directory roots, and
no symbolic-link traversal. Guest-visible filesystem alias resolution
remains separate and unchanged. Local synthetic stage/receipt controls
pass 13/13 and 29/29, including rejection of malformed paths and aliases
to otherwise identical fixture data. This cleanup does not change real
PAM modules, credential mutation, policy, or any qualification flag.

The legacy guest runtime paths still serve the incomplete selected
authority and identity work; they are not superseded by a qualified
replacement. Retain those paths, the independent refusal tests and the
same acceptance gates. No paid runners or private Apple code were used.
