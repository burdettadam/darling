# First milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`1606a92479866d6150acde744772a6918703cc12`](https://github.com/burdettadam/darling/commit/1606a92479866d6150acde744772a6918703cc12).
Evidence: [public fork run 46824432301](https://github.com/burdettadam/darling/actions/runs/46824432301),
attempt 1; execution identity `46824432301:1`. The run's source/runtime receipt
passed validation. Its recorded acceptance ledger concluded **NOT_QUALIFIED**:
**5 passed, 8 failed and 8 not-run gates**. Those counts describe this candidate's
21-gate ledger, not later additions to the qualification matrix.

## Observed results

| Area | Result in this run | Meaning |
|---|---|---|
| Complete CLI and existing host regressions | 128/128 CTests passed. | The selected source cohort built and retained the recorded host coverage. |
| Unchanged upstream sudo, isolated layout | 13/13 recipe CTests passed. | Build/staging passed for the pinned sudo source. |
| Unchanged upstream sudo, system layout | 13/13 recipe CTests passed. | A normal-path build exists; guest replacement was not qualified. |
| Ordinary IPC | 4/4 guest CTests passed. | The independent ordinary IPC gate passed. |
| File attributes | One guest CTest passed: 2,773 checks, zero failures. | The requested attribute-format coverage passed. |
| Supplementary groups | Ordinary lane: 22 checks, zero failures. The setuid, setgid and combined set-ID lanes failed. | The complete groups gate failed despite the ordinary-lane pass. |
| File-object contracts | 98 checks, two failures. | Ownership-operation rejection semantics failed. |
| Independent set-ID/access and paired IDs | All four privilege CTests and the paired-ID CTest failed; the independent run-completion status was nonzero. | Credential/privilege completion remained unqualified. |
| Direct sudo policy and commands | All eleven policy CTests and all seven command CTests failed. | Their intended positive/negative behaviors were blocked by the direct execution boundary. |
| Delivery inventory and rehearsal | Host file rehearsal passed; inventory failed because `/etc/pam.d/sudo` was missing. | The combined package inventory/rehearsal gate failed. No normal-path replacement was accepted. |

The two file-object failures were ordinary-owner attempts to transfer a file to
another UID: once through its descriptor and once through another name for the
same object. Both returned `0` with `errno=0`, instead of `-1` with `EPERM`.
The checks that metadata remained unchanged passed. The failure therefore
records incorrect successful return behavior; it does not establish that an
ownership transfer actually occurred.

Direct sudo reported its configuration as guest UID 1001 rather than UID 0 and
rejected the sudo executable's ownership/set-ID prerequisites. These failures
do not demonstrate correct policy denial or command behavior.

## Missing evidence and subsequent preparation

Eight gates did not run: credential activation/exec completion; ownership
persistence/copy-up; active-policy rejection; raw PAM account/session behavior;
actual sudo authentication; normal-path fresh/upgrade/persistence/rollback;
package-manager lifecycle; and the separate milestone 1 prefix-lifecycle suite.
The active-policy cases had no passing direct positive control. Raw PAM remained
blocked, with no guest PAM JUnit result.

The PAM fixture also failed to compile against the source Darwin SDK because
`O_NOFOLLOW` was undeclared. A subsequent fixture source fix enables
`_DARWIN_C_SOURCE` before the Darwin headers. This fixes the declaration setup;
it does not retroactively change this run or establish guest authentication.

Since this candidate, real disposable PAM account/profile preparation,
stopped-prefix install/restore, before/after input receipts and actual unchanged
sudo authentication/session fixtures have been implemented. Their host controls
and transaction checks are preparation, with guest qualification still pending.
The optional disposable `sudo` PAM profile does not resolve the missing normal
system package service. See [MILESTONES-2-6.md](MILESTONES-2-6.md) for the current
tooling and acceptance boundaries.

The other chat owns milestone 1's ownership and process-lifecycle work. These
results preserve its dependency without substituting a host metadata operation
or shim bootstrap for a passing guest contract. Development and CI remain in
the public forks under the existing `ci-approval` environment and standard
GitHub-hosted runner, without caches, artifact uploads or paid infrastructure.
No upstream publication or normal guest sudo replacement is established by this
checkpoint.
