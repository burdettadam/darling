# Milestones 2–6: independent qualification work

**Replacement remains NOT QUALIFIED.** The first milestones 2–6 candidate,
`1606a92479866d6150acde744772a6918703cc12`, completed
[run 46824432301](https://github.com/burdettadam/darling/actions/runs/46824432301)
with 5 passed, 8 failed and 8 not-run gates. Its full CLI and both sudo layouts
built, but ownership/privilege failures blocked direct sudo qualification and
the system inventory lacked `/etc/pam.d/sudo`. See
[FIRST-CANDIDATE-RESULTS.md](FIRST-CANDIDATE-RESULTS.md) for the observed results.
Subsequent fixture and transaction work below has not yet supplied passing guest
acceptance evidence.

The second candidate, `20cc8b5480cfc96bfc2733ec74b4d9eba04208e0`, recorded
5 passed, 11 failed and 6 not-run gates. Both layouts passed 21/21 recipe tests;
account preparation/install/restore completed, but direct guest suites were not
reached. The post-install restart timed out, with cause unresolved. See
[SECOND-CANDIDATE-RESULTS.md](SECOND-CANDIDATE-RESULTS.md) for the preserved
results, confirmed fixture fixes and remaining evidence.

The third candidate, `6c4d0770f561b1d4f303e8194bc6075456255579`, also recorded
5 passed, 11 failed and 6 not-run gates. Both real-PAM and authenticated-sudo
fixtures compiled, and the unmodified prefix restarted successfully. After
account installation, input collection failed on a universal Foundation image
and startup timed out; the timeout's cause remains unresolved. No direct guest
suite was reached. See [THIRD-CANDIDATE-RESULTS.md](THIRD-CANDIDATE-RESULTS.md).
Later native ownership and image-parser corrections belong to the fourth
candidate and do not change these results.

The fourth candidate, `6c4c8b1aca5713b2ae54981507d726ac526e2828`, recorded
5 passed, 11 failed and 6 not-run gates. All four direct-prefix startups and
the before/after PAM input checks passed. All 24 direct CTests were attempted,
but guest ownership and privileged-entry failures prevented the intended sudo,
authentication and session behavior. Cleanup completed without waiving those
failures. See [FOURTH-CANDIDATE-RESULTS.md](FOURTH-CANDIDATE-RESULTS.md).

Milestone 1 (ownership backend and process-lifecycle boundaries) belongs to the
other chat. Its implementation and qualification remain prerequisites; this
track does not replace that work. The continuation starts at candidate
`c5a461469684328fa5fb47a4b9c9c4e192cbf0ba`, whose recorded
[integration run](https://github.com/burdettadam/darling/actions/runs/46808696358)
built successfully but did not qualify replacement. Component pins remain
unchanged. The isolated `test/sudo-milestones-2-6` fork branch prevents this work
from moving `integration/sudo-replacement` while milestone 1 is in progress.

## Components and acceptance boundaries

| Milestone | Implemented preparation and test machinery | Actual acceptance boundary |
|---|---|---|
| 2: independent guest contracts | IPC, attribute, groups, file-object, privilege and paired-ID suites; additional concurrent credential, fork-activation and exec-transition fixtures. Saved-ID semantics retain a separate review gate. | First candidate passed four IPC CTests, 2,773 attribute checks and 22 ordinary-group checks. File ownership, set-ID/access, privileged group lanes and paired IDs failed. Concurrent/fork/exec completion, reviewed saved-ID rules, persistent ownership and copy-up still need their own evidence. |
| 3: direct sudo and policy | Eleven direct sudo/visudo cases and three separately reseeded active-policy profiles. Negative checks require the expected diagnostic and status, and a positive direct-execution control from the same candidate. | All eleven direct cases failed in the first candidate; the unsafe active-policy profiles did not run. Passing normal guest ownership/privilege and direct positive execution are still required. |
| 4: PAM and command behavior | Disposable account/profile preparation, stopped-prefix installation/restoration, before/after input receipts, the raw-PAM account/session fixture, five actual-sudo authentication cases, and seven command/terminal cases. | The first candidate reached no real-PAM or authenticated-sudo result; all seven command cases failed at the direct execution boundary. The new machinery still needs matched guest execution, real password/account decisions and observable session cleanup. |
| 5: delivery and upgrade | Separate unchanged-source system build, dependency/signing inspection, host file-preservation rehearsal, gated normal-path transactions and a reusable runtime-suite entry point. | System recipe 13/13 and host file rehearsal passed, but the package inventory failed for the missing system PAM service. Normal `/usr/bin/sudo` execution, fresh/existing-prefix upgrade/restart/persistence, runtime rollback and real Debian/RPM package-manager operations remain unqualified. |
| 6: one candidate and PR series | Exact source/runtime receipts, per-phase execution seals, explicit required cases and a fail-closed acceptance ledger; component changes remain separately reviewable. | First candidate preserved 128/128 host regressions. The complete guest and delivery matrix must pass on one exact candidate before final scope/review decisions. Host success does not complete this milestone. |

## Newly implemented PAM and delivery preparation

The [account producer](pam-contracts/ACCOUNT-FIXTURE.md) prepares disposable valid,
locked-password, denied-shell and reserved-unknown identities through the existing
guest account format and authentication backend. It stages a real OpenDirectory
auth/account profile with `pam_uwtmp` terminal-session accounting. An explicit
absent-only option adds the same profile as the disposable prefix's `sudo`
service; it does not supply the missing production system package service.

The [account installer](pam-contracts/INSTALL-ACCOUNT.md) operates only on an
owned, initialized, stopped experiment prefix. It checks source hashes and
absent destinations, preserves original native objects by move, and supports
restoration after partial installation or failed tests. Native ownership follows
the initialized prefix and preserves existing file owners. Requested guest
UID/GID values remain separate mandatory assertions.
Its host controls do not qualify ownership, set-ID execution or PAM.

The [input receipt](pam-contracts/INPUTS.md) privately checks the installed account
and password files, and records public profile/module/image hashes before and
after testing. It binds the unchanged signed sudo images, including the dynamic
policy plugin, and the selected fixture images to the source/runtime receipt.
Private password/account hashes and contents are excluded from public output.

The [actual sudo authentication suite](sudo-authentication/README.md) exercises
correct and wrong passwords, an absent invoking account, a locked-password
account and session closure. Each rejection requires a positive authenticated
command first. Its driver must enter through the independently validated guest
privilege path and permanently drop the child to its ordinary caller before
executing unchanged sudo. Raw PAM transactions and these direct sudo cases are
separate gates. The session fixture covers a real PTY and observed utmpx state;
it does not establish non-terminal session support or directory lockout policy.

The [normal-path delivery transaction](DELIVERY.md) remains gated on the earlier
guest and inventory prerequisites. Its restore path stays available after a
failed run. Host file rehearsal and a transaction implementation are preparation;
they do not constitute package-manager installation, upgrade or removal evidence.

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
prefix, direct policy/command/PAM prefix and unsafe-policy prefixes each retain
separate results. Account installation and authenticated-policy changes happen
only after verified shutdown. Startup, preparation, shutdown and restoration
failures remain visible, including a failed shutdown followed by a successful
cleanup retry. No fixture mutation or new startup follows an unverified stop.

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
