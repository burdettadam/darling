# Stopped-prefix PAM fixture transaction

`install-account.py` applies an existing `prepare-account.py` stage to its
initialized, stopped disposable prefix. The runner continues to own all guest
startup, shutdown, bounded execution and guest ownership validation. This helper
does not implement a credential backend, change a host account, start a guest,
or qualify authentication. Its CLI is restricted to the public
`burdettadam/darling` GitHub-hosted runner under host sudo.

The explicit `--work` and `SUDO_DARLING_EXPERIMENT` must identify the **same
overall experiment**. Prefix, stage and transaction are separate children of
that experiment; the direct runner uses these paths:

```sh
root_work="$SUDO_DARLING_EXPERIMENT"
work="$root_work/direct-contracts"
DPREFIX="$work/prefix"

# After initializing DPREFIX, shut down and verify the runtime has stopped.
# Preparation is separate; --include-sudo-service explicitly opts into the
# absent-only /etc/pam.d/sudo copy of the same real PAM profile.
python3 "$recipe/pam-contracts/prepare-account.py" \
  --prefix "$DPREFIX" --output "$work/account-stage" \
  --uid 60010 --gid 60020 --include-sudo-service

sudo -n env \
  GITHUB_ACTIONS="$GITHUB_ACTIONS" RUNNER_ENVIRONMENT="$RUNNER_ENVIRONMENT" \
  GITHUB_REPOSITORY="$GITHUB_REPOSITORY" RUNNER_TEMP="$RUNNER_TEMP" \
  SUDO_DARLING_EXPERIMENT="$root_work" \
  DARLING_SRC="$DARLING_SRC" SUDO_SRC="$SUDO_SRC" \
  DARLING_PREFIX="$DARLING_PREFIX" INPUT_MANIFEST="$INPUT_MANIFEST" \
  python3 "$recipe/pam-contracts/install-account.py" apply \
  --work "$root_work" --prefix "$DPREFIX" \
  --stage "$work/account-stage" --transaction "$work/account-transaction" \
  --source-sha "$GITHUB_SHA" --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"
```

Normal host sudo records the invoking ordinary `SUDO_UID`/`SUDO_GID`. Live source
and installed-runtime verification uses that user and its normal Git
configuration. `INPUT_MANIFEST` must be the overall experiment's
`runtime-inputs.json`; the matched installed prefix remains `/usr`.

Application checks the producer manifest's exact prefix, expected file set,
private modes, content hashes, requested IDs, real PAM profile and optional
alias. It checks every reserved destination is still absent, rejects symbolic
link parents, and compares all three original account-file hashes and native
metadata immediately before writing. The three originals are moved into the
private transaction on the same filesystem, preserving their original inode,
hardlinks, mode, IDs, modification time and extended attributes. Reads and
renames can change access/change timestamps; those timestamps are excluded from
the restoration receipt. Payload copies are validated while still temporary,
before they replace a destination.

Each file and home directory receives the manifest's requested UID/GID as
**native staging metadata**. Implicit new parent directories use native 0:0.
This is not guest ownership evidence. The result always records
`guest_ownership_qualified=false` and `authentication_qualified=false`; the
actual guest tests must check the guest view and enter through the validated
credential path. Staging is a prerequisite for those tests, so it does not
require their results first.

## Restore after success or failure

After bounded shutdown and a successful runtime-stopped check, cleanup calls
the same command environment with `restore`, omitting `--stage`:

```sh
python3 "$recipe/pam-contracts/install-account.py" restore \
  --work "$root_work" --prefix "$DPREFIX" \
  --transaction "$work/account-transaction" \
  --source-sha "$GITHUB_SHA" --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"
```

The restore command also requires host sudo and the runner/experiment variables
shown above. It intentionally does not require successful PAM tests or a live
source verification: a failed test or changed source must not prevent restoring
the unchanged installed objects. The journal is still bound to the exact
candidate, run/attempt and original prefix device/inode.

Cleanup may call restore whenever `account-transaction/state.json` exists. A
`prepared` transaction has made no prefix changes and restores as an explicit
successful no-op. An `applying` transaction supports partial-copy recovery;
`installed` restores the completed transaction. Restoration verifies all
installed files and original backup objects before overwriting any destination.
It refuses an intervening writer's changed installed file or a directory
redirected through a symbolic link. New guest state in created directories is
retained, not recursively deleted. An empty directory whose identity, owner,
mode or extended attributes changed is also retained. The parent runner may
later discard the entire owned prefix after shutdown.

Only a redacted summary is printed: status, service selection, account count,
qualification flags and retained-directory count. `plan.json`, `state.json`,
`objects/`, account-stage `manifest.json` and password files contain private
fixture data or hashes; keep them private and do not print or upload them.
The separate PAM input receipt helper owns public image/profile evidence.

`python3 tools/upstream-sudo/pam-contracts/test-install.py` checks staging,
collision/source drift rejection, native owner plans, exact original-object
restoration, partial failure recovery, changed-input refusal, no-effects cleanup
and redacted output using synthetic host trees. The existing transaction
controls additionally cover mtime-only stage drift and corrupt temporary copies.
These controls neither install a real prefix nor certify guest behavior.

This helper uses the existing repository stage format and transaction engine.
No module, authentication implementation or restricted source was copied or
changed; the producer's public account/PAM provenance remains documented in
[ACCOUNT-FIXTURE.md](ACCOUNT-FIXTURE.md).
