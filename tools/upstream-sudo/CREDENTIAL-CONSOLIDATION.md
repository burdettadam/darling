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
