# Normal-path runtime qualification

This is a prepared execution phase, not a record of successful guest testing.
The workflow owner remains the sole guest executor. Missing earlier gates keep
the phase blocked before guest startup or installation changes. Neither this
runner nor its host controls implement the milestone 1 ownership/lifecycle
backend or fill a missing guest result.

## Invocation and prerequisites

The fork workflow supplies the same explicit source, installed runtime, input
manifest and GitHub run/attempt environment used by the earlier phases:

```sh
python3 tools/upstream-sudo/run-phase.py --phase delivery-runtime \
  --work "$SUDO_DARLING_EXPERIMENT" --source-sha "$GITHUB_SHA" \
  --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" -- \
  python3 tools/upstream-sudo/run-delivery-runtime.py
```

The inner runner accepts no override to omit prerequisites. It requires the
ordinary invoking user on the public `burdettadam/darling` GitHub-hosted runner,
the canonical overall experiment below `RUNNER_TEMP`, the installed `/usr`
runtime, and the exact candidate source. Every earlier gate must pass, including
the independent milestone 1 lifecycle gate. Only this normal-path gate and the
later package-manager lifecycle gate are excluded to avoid circularity.
Preparation and application of the system transaction repeat the sealed
prerequisite and live source/runtime checks.

If any prerequisite is absent, failed or unresolved, the runner writes
`results/delivery-runtime.status` and `results/delivery-restoration.status` as
`blocked`, with a structured report listing the missing gates. It does not
create a guest suite or prefix. The existing phase wrapper seals that outcome
against the exact source, run/attempt and runtime receipt. A later retry needs a
new experiment; completed evidence is never overwritten.

## Actual execution order once prerequisites pass

An existing prefix is initialized under the recorded original installation.
An ordinary guest creates a private state file; its contents, owner/group, mode,
size and modification time are retained. After shutdown, a distinct existing
configuration fixture is recorded. The stopped system transaction then backs
up original objects and installs the exact signed system stage. A second,
previously absent prefix is initialized only after that installation.

Each prefix receives disposable accounts through the existing stopped-prefix
installer. Existing native account owners remain preserved and new storage uses
the invoking prefix owner. Requested guest root/fixture identities and private
modes remain mandatory assertions. The account stage deliberately omits the
temporary `sudo` service alias: both raw PAM and actual sudo authentication use
the inspected production `sudo` service.

The same 24 real CTests run for each scenario:

| Scenario | Prefix origin | Required contracts |
|---|---|---|
| `fresh` | Created after system installation | 11 policy, 7 command, 1 raw PAM, 5 actual-sudo authentication |
| `existing` | Created before system installation | The same 24 cases, plus comparison with its pre-upgrade state |
| `restarted` | The same existing prefix after completed shutdown | The same 24 cases and repeated state comparison |

The policy/command profile and the password-required authentication profile use
separate transactions and guest sessions. Profile changes occur only after
bounded shutdown and a successful global no-survivors check. Actual-sudo cases
cover correct and wrong passwords, unknown and locked callers, and real session
closure. The raw PAM case still independently exercises its complete account
matrix and real session-accounting module.

All guest commands use the existing launcher/guest-status-preserving wrapper,
with standard input closed and bounded timeouts. CTest runs serially. A startup
or shutdown failure is latched; a later successful cleanup cannot erase it.
The guest stat check includes the policy include directory /etc/sudoers.d.
Its owner, group and mode must match the CLI declaration (0:0, directory 0750)
even when the policy file itself passes. This check leaves existing settings intact.
Missing or failed metadata prevents authentication from being counted as
qualified. Actual failed/skipped guest nodes are retained in the aggregate.

## Exact input and restoration evidence

`support.py` is a separate stopped-runner helper. Its normal-path input receipt
does not call the isolated-only signed-sudo verifier. Instead, it checks the
canonical system build/stage against the sealed inventory and the applied
system transaction, then resolves the actual merged prefix/runtime namespace.
It requires signed `/usr/bin/sudo`, `/usr/sbin/visudo` and the normal sudoers
plugin, the configured production PAM services, their complete Mach-O dependency
closure, and the same helper image hashes that passed the earlier direct phase.

The actual guest-visible `/etc/sudo.conf` bytes and mode must equal the reviewed
staged default configuration. Its resolved layer/path/hash is recorded before
and after each profile. An overlay selecting another plugin or plugin options
therefore fails, even if the unused normal plugin is still present. Active
policy bytes are bound to the applicable stopped policy transaction. Separate
guest `stat` observations require the intended owners and modes for account
data, homes, normal executables, production PAM profiles, `sudo.conf` and the
fixture entry programs.

The results report compares the complete guest `stat` output byte for byte.
On failure, it reports a row count mismatch, a missing final newline, or
the first differing row and its affected fields. Malformed rows are flagged
without echoing their contents. Row numbers start at one and follow the
order in the scenario's `metadata-expected.txt`.

Cleanup first stops and verifies the runtime, then restores the profile
transactions, accounts and original system objects. It continues independent
restoration attempts after a test failure and preserves an intervening writer's
changed object instead of overwriting it. Prepared transactions with no effects
remain recoverable. No guest command removes files. New runtime-created state
is retained for the owner to inspect or discard from the host after shutdown.

System receipts compare original object identity, bytes, native IDs, mode,
modification time and extended attributes before installation and after restore.
After successful restoration, the original existing prefix starts again and
its retained guest state is checked before the final bounded shutdown. This
asserts restored objects and restored-prefix viability. It does not rerun the
old sudo authentication policy or assert native package-manager rollback.

`results.py` derives seven summary assertions from those observations and copies
the original 72 guest case nodes with unique scenario-qualified names. The
collector requires all 79 names, all raw outputs, matching predecessor phase
seals, exact before/after inputs and restoration evidence. It recomputes the
result read-only; a standalone zero status, passed summary or invented case
count cannot fill this gate. The `system`, `delivery-runtime` and future
`packages` phases have independent immutable output inventories.

Private account stages and transaction journals contain credential data or
hashes. Keep them private; do not print or upload them. Public receipts contain
only aggregate account-manifest digests, image/configuration evidence, statuses
and qualification boundaries.

## Remaining independent gates

Actual guest execution remains blocked until the saved-ID review, credential,
ownership, real-PAM and milestone 1 prerequisites pass for the same candidate.
This phase supplies no substitute implementation for those contracts. Native
Debian/RPM install, upgrade, removal and package rollback remain separate future
runtime evidence; archive inspection or these file transactions cannot satisfy
that gate.

The registered host controls use temporary synthetic trees and command
executors. They check result completeness, failure preservation, configuration
overlays, bounded serial lifecycle calls and restoration integrity. They never
start a guest, execute sudo or provide guest acceptance evidence. Implementation
uses the existing recipe contracts and public receipt formats, with no
restricted source or copied external implementation.
