# Milestones 2–6: independent qualification work

Milestone 1 (ownership backend and process-lifecycle boundaries) is being handled
separately. This work starts at candidate
`c5a461469684328fa5fb47a4b9c9c4e192cbf0ba`, whose recorded
[integration run](https://github.com/burdettadam/darling/actions/runs/46808696358)
built successfully but did not qualify replacement. Component pins remain
unchanged. The isolated `test/sudo-milestones-2-6` fork branch prevents this work
from moving `integration/sudo-replacement` while milestone 1 is in progress.

## Components and acceptance boundaries

| Milestone | Implemented qualification work | Evidence still required |
|---|---|---|
| 2: independent guest contracts | Reuses the published 30-case paired-ID fixture without changing its source or approving saved-ID observations; runs it directly as a separately recorded guest CTest alongside existing groups, file, IPC and privilege suites. | Passing ownership/set-ID primitives; reviewed saved-ID semantics; coherent concurrent/fork/exec state; persistent ownership and copy-up. |
| 3: direct sudo and policy | Eleven direct sudo/visudo cases, plus three separately reseeded active-policy profiles. Negative checks require the expected diagnostic and status, and a positive direct-execution control from the same candidate. | All cases must execute successfully in the actual guest with its general privilege and ownership APIs. |
| 4: PAM and command behavior | Recovers and improves the real-PAM transaction fixture; adds seven direct command cases for arguments, environment, pipes, PTY, signals and exit status. | Disposable guest password accounts, a complete real PAM auth/account/session service, correct-password and wrong-password results, locked/unknown accounts, and real command execution. |
| 5: delivery and upgrade | Builds unchanged sudo again with normal system paths; inspects staged signed files and transitive runtime/PAM dependencies; rehearses file preservation and rollback in new host temporary trees. | Normal `/usr/bin/sudo` guest execution, fresh/existing-prefix upgrade/restart/persistence, complete Debian/RPM package integration, and runtime rollback. |
| 6: one candidate and PR series | Exact source/runtime receipt, per-phase result receipts and a fail-closed acceptance ledger; component changes remain separately reviewable. | All required cases on the same candidate, followed by review of the complete dependency order and upstream submission scope. |

The policy-only profile disables authentication solely to isolate authorization
and command behavior. It is confined to a separate disposable prefix and restored
after verified shutdown. It never counts as PAM authentication. The old
shim-bootstrap diagnostics are preserved independently and do not fill any
direct-execution gate. Host harness and native parser controls validate test
machinery, not the guest implementation.

## Execution

The fork workflow builds the complete matched CLI and runs all existing host
tests. It then builds both isolated and system sudo layouts from pinned upstream
commit `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, without source patches. System
staging does not replace the installed guest sudo.

Guest execution is serial. The independent API prefix, existing diagnostic
prefix, direct policy/command prefix and unsafe-policy prefixes each retain
separate results. Startup, test preparation and shutdown failures remain visible.
A failed shutdown prevents subsequent fixture mutation or guest startup.

The existing `ci-approval` environment and standard public GitHub-hosted runner
remain selected. There are no Actions caches, artifact uploads or paid services.
All source changes and CI remain in the public forks. The branch backing
upstream PR #2831 is excluded.

## Proposed review order

1. Independent guest test registration and result handling.
2. General guest credential, ownership and execution components supplied by the
   implementation tracks, with their before/after contract results.
3. Direct policy tests and real PAM/account/session components.
4. Command/terminal compatibility components revealed by their independent cases.
5. Unchanged-source build recipe, normal-path packaging and upgrade/rollback.
6. Full integration receipt and final scope review.

This is a fork review plan, not an upstream PR or architecture message. No
upstream submission is authorized by a host pass or by a partial ledger. Each
future implementation component must keep its own provenance and validation;
the integration branch only composes their exact revisions.
