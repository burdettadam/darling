# Milestones 2–6: independent qualification work

**Replacement remains NOT QUALIFIED.** Current combined milestone 1–6 execution
and remaining work are tracked in
[CONTINUATION-2026-12-02.md](CONTINUATION-2026-12-02.md).

The recovered pre-continuation candidate is
`9aa282ff908d92fd0134ac85f9d697834c6ee7fe`, with **7 passed, 11 failed and
6 not-run gates** in [run 46903583888](https://github.com/burdettadam/darling/actions/runs/46903583888).
All 128 baseline host tests, both 29-test sudo recipes and all 28 early native
controller controls passed. Eight ordinary-account cases passed 185 checks
through real Libinfo, OpenDirectory and account-only PAM. The new fork fixture
compiled and ran, but rejected its effective-root entry prerequisite before
tracing. Credential completion likewise stopped before its new `E2BIG` body.
Ordinary persistence passed; copy-up and the existing 24 direct cases retained
ownership or privilege failures. Delivery and archive preparation recorded
explicit blocked preflights. See
[EIGHTH-CANDIDATE-RESULTS.md](EIGHTH-CANDIDATE-RESULTS.md) and the
[integration handoff](INTEGRATION-HANDOFF-2-6.md).

## Architecture-aligned continuation

The [working architecture](ARCHITECTURE.md) now makes the initial scope explicit:
x86_64, Root launcher startup and ordinary guest entry. Launcher mode needs its
own runtime observation; an overlay selection is not that evidence. Rootless and
NonRoot remain separate qualification rows. Keep the existing storage path as
the next experimental baseline, server `Process` credential authority, and the
existing Libinfo → OpenDirectory → PAM account path.

The credential review corrected the malformed-exec fixture to use a binary
header, while preserving the original failed-exec assertions. It also separated
the existing child-independence/exec-result checks from two missing architectural
proofs. A fork-only native controller now implements the controlled experiment,
with separately sealed partial outputs; the full gate remains not-run until
both actual fork-boundary snapshot and managed-exec transaction evidence exist.
The valid-image `E2BIG` lane adds returned-call state checks without claiming a
preparation/commit witness. Neither host models nor the milestone 1 prefix
lifecycle cases fill the full gate.
See [the boundary contract](credential-completion/TRANSITION-BOUNDARIES.md).

The account increment retains six independent ordinary guest cases: account
lookup/enumeration, group discovery without installed-group mutation,
OpenDirectory consistency, same-user PAM account acceptance, denied shell and
unknown-account rejection. It has a separate acceptance gate bound to the real
fixture/module inputs and complete cleanup. Two additional required cases cover
concurrent reentrant lookups and bounded insufficient-buffer handling; both
passed in the eighth candidate. The existing password, privileged
metadata, credential/session and actual-sudo gates remain unchanged. See
[account-contracts/README.md](account-contracts/README.md).

Debian archive preparation now has its own immutable `package-artifacts` phase.
It requires every earlier guest/runtime gate before copying sources or building
packages, and inspects the finished archive against the qualified CLI payload.
It now selects the existing combined binary recipe, requires the native amd64
package and derives the CLI dependency subset from finished metadata. Its
complete runtime-file projection records rebuilt bytes separately from the
immutable original receipt and does not inherit prior guest qualification.
It supplies no `guest-packages.*` cases and cannot fill the native package
lifecycle gate. See [PACKAGE-ARTIFACTS.md](PACKAGE-ARTIFACTS.md).

The eighth candidate records the pre-continuation build and runtime evidence for these
additions. The separate Libinfo and current-Process observer reviews identify
general component follow-ups without claiming runtime defects or completed
fixes in that recorded candidate. The user's subsequent 2 December instruction
includes milestone 1 ownership and lifecycle implementation in this
continuation; see [CONTINUATION-2026-12-02.md](CONTINUATION-2026-12-02.md) for the
new component work and its separate evidence. No general saved-ID rule is inferred.

## Recorded candidate history

The first milestones 2–6 candidate,
`1606a92479866d6150acde744772a6918703cc12`, completed
[run 46824432301](https://github.com/burdettadam/darling/actions/runs/46824432301)
with 5 passed, 8 failed and 8 not-run gates. Its full CLI and both sudo layouts
built, but ownership/privilege failures blocked direct sudo qualification and
the system inventory lacked `/etc/pam.d/sudo`. See
[FIRST-CANDIDATE-RESULTS.md](FIRST-CANDIDATE-RESULTS.md) for the observed results.
The later reports preserve their own observed improvements and failures.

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

The fifth candidate, `29b5fc8ded60ff8fcbdac53c1f1213403df113ad`, recorded
2 passed, 9 failed and 11 not-run gates. All 128 baseline host tests and the
isolated sudo build passed, but a Python 3.14 module-name collision failed the
recipe aggregate and ownership preparation. Independent guest failures remained;
system and direct execution were not reached. The saved-ID review emitted its
explicit unresolved receipt. See [FIFTH-CANDIDATE-RESULTS.md](FIFTH-CANDIDATE-RESULTS.md).

The sixth candidate, `ca6624f4c3b700360692e80464c5b279180dedb5`, recorded
6 passed, 11 failed and 5 not-run gates. All 128 host tests and both 26-test
recipes passed. Ordinary persistence passed across restart; copy-up and direct
sudo retained ownership/privilege failures. Normal delivery recorded an explicit
blocked preflight. See [SIXTH-CANDIDATE-RESULTS.md](SIXTH-CANDIDATE-RESULTS.md).
The seventh candidate adds one passed ordinary-account gate and one absent
transition-boundary gate; its 24-gate total is distinct from the sixth's 22.

The eighth candidate, `9aa282ff908d92fd0134ac85f9d697834c6ee7fe`, retains
7 passed, 11 failed and 6 not-run gates while expanding the required account
cases to eight and recipe cases to 29. Its account suite passed 185 checks;
the new partial fork producer built and recorded failed privileged entry.
Its report also preserves the preceding early-control failure and correction.
See [EIGHTH-CANDIDATE-RESULTS.md](EIGHTH-CANDIDATE-RESULTS.md).

The ninth candidate, `a1734f509880b0b3599b2d3a79573ba413b0631a`, records
7 passed, 12 failed and 5 not-run gates. Full compilation and installation
succeeded; 132/133 host tests and both 30-case sudo recipes passed. The new Root
lifecycle gate passed all four cases, and the expanded ordinary-account suite
passed all eight cases and 189 checks. The one failing host control and the
remaining ownership/privilege prerequisites are recorded separately in
[NINTH-CANDIDATE-RESULTS.md](NINTH-CANDIDATE-RESULTS.md).

Milestone 1 ownership and prefix-lifecycle work now belongs to this combined
continuation, as explicitly requested by the user on 2 December. Its
qualification remains independently required. The original milestones 2–6
continuation started at candidate
`c5a461469684328fa5fb47a4b9c9c4e192cbf0ba`, whose recorded
[integration run](https://github.com/burdettadam/darling/actions/runs/46808696358)
built successfully but did not qualify replacement. The recorded eighth
candidate retained its component pins. New component work must be composed by
exact gitlinks into a fresh fork candidate; the existing integration branch
and the branch behind upstream PR #2831 remain excluded from these updates.

## Components and acceptance boundaries

The following table preserves the recovered eighth candidate's acceptance
boundary. Later implementation and actual execution are recorded in the linked
continuation and candidate reports, without rewriting this historical evidence.

| Milestone | Implemented preparation and test machinery | Actual acceptance boundary |
|---|---|---|
| 2: independent guest contracts | IPC, attribute, groups, file-object, privilege, paired-ID and concurrent/fork/exec suites; a separate controlled fork-only producer and valid-image `E2BIG` checks; ordinary ownership persistence and overlay copy-up producer with stopped backing observations. Saved-ID review emits an explicit unresolved receipt; the full fork/managed-exec boundary gate still lacks its exec witness. | Eighth candidate retained four passing IPC cases, 2,773 attribute checks, 22 ordinary-group checks and 27/16-check ordinary persistence. Copy-up still stopped before mutation at wrong lower ownership. The new fork fixture built and reported failed effective-root entry before tracing; credential completion stopped before its new argument-limit body. Full boundary and saved-ID gates remain unqualified. |
| 3: direct sudo and policy | Eleven direct sudo/visudo cases and three separately reseeded active-policy profiles. Negative checks require the expected diagnostic/status and a same-candidate positive control. The isolated plugin configuration is bound to the produced build receipt. | Eighth candidate built unchanged sudo and attempted all eleven direct cases. Their common positive prerequisite failed at ownership/privileged entry. Unsafe active-policy profiles remain blocked. |
| 4: PAM and command behavior | Eight ordinary-account/directory/account-only PAM cases, including concurrent reentrant storage and insufficient-buffer checks; disposable accounts, stopped-prefix installation/restoration, private/public before/after input checks, raw-PAM account/session contracts, five actual-sudo authentication cases and seven command/terminal cases. | Eighth candidate passed all eight ordinary cases with 185 checks, matching real input receipts, four successful startups and completed cleanup. Existing metadata and privileged-entry failures remain. Passwords, credential/session behavior and intended sudo command bodies are unqualified. |
| 5: delivery and upgrade | Unchanged-source system build, real production PAM service and dependency/signing inspection; gated normal-path transactions and 24 cases per fresh/existing/restarted scenario; opt-in x86_64 producer in the existing CLI package with Debian/RPM recipe integration; gated native Debian artifact generation and finished-archive inspection. | Eighth candidate passed both 29-test recipes, production PAM inventory and host file rehearsal. Normal delivery blocked on 15 prerequisites and archive preparation on 16. Its artifact report explicitly records no build commands or installation change. Genuine package archives and install/upgrade/remove/rollback remain unqualified; native lifecycle still lacks a producer. |
| 6: one candidate and PR series | Exact source/runtime receipts, immutable phase seals, required original case sets, recomputed delivery evidence and a fail-closed acceptance ledger; separately reviewable fork commits. | Eighth candidate retained 128/128 baseline host regressions and valid seals for all six invoked phases, with failed/blocked command statuses intact. All 24 required gates must pass on one exact candidate before final scope/review decisions. |

## Newly implemented PAM and delivery preparation

The [account producer](pam-contracts/ACCOUNT-FIXTURE.md) prepares disposable valid,
locked-password, denied-shell and reserved-unknown identities through the existing
guest account format and authentication backend. It stages a real OpenDirectory
auth/account profile with `pam_uwtmp` terminal-session accounting. An explicit
absent-only option adds the same profile as the disposable prefix's `sudo`
service. Production system staging uses the separately bound policy described
below.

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

The [production PAM service](PRODUCTION-PAM.md) uses the real OpenDirectory
authentication/account and utmpx session modules. Its source and configured
service selection are bound to the system build and sealed inventory. The
[normal-path runner](delivery-runtime/README.md) preserves the original 24 guest
cases for each of three scenarios and checks original-object restoration and
retained guest state. It records an explicit blocked result before mutation if
any earlier gate is missing.

The [CLI package producer](PACKAGE-PRODUCER.md) keeps the shim as the default.
Its opt-in selection requires every earlier sealed gate, exact live sources and
runtime, and the canonical system inventory. Only then does the existing CLI
component become the sole producer of the staged upstream payload. Native
package archives and package-manager lifecycle behavior remain separate required
evidence; host staging and conffile metadata do not supply those results.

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
