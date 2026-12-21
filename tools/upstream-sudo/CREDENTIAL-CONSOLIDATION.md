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
