# Unapplied server credential checkpoint

This temporarily preserves the reviewed server work while GitHub's account/MFA
confirmation blocks granting the connector write access to the new
`burdettadam/darlingserver` fork. It is not another proposed upstream PR.

**These changes are not applied to integration.** This checkpoint branch,
`checkpoint/sudo-credential-state`, starts at root integration commit
`8f0112a19369409b0d25276254be8a324b5de50b`. Its `src/external/darlingserver`
gitlink still points to the base below. The patches are passive files; no build
or workflow imports them. A baseline integration run does not test this work.

## Exact source and patch records

Source repository: `darlingserver`; component branch:
`feature/guest-credential-state`.

| Object | Full Git object ID |
|---|---|
| Required base commit | `b116ade177273bb4edbf8d717cd234a8b87d1191` |
| Credential preparation commit | `f544b05b07ba5d74716d8e8d9ee04e3ecf9f933e` |
| Parent-task lifetime commit / reviewed tip | `5eb8de0982c62643e2b694f53ad192a3ddbfcdae` |
| Resulting source tree | `a68053149ed88f0f981b26e622f87ecc32dea716` |

Apply the [credential preparation patch](0001-darlingserver-prepare-authoritative-guest-credential.patch)
before the [parent-task lifetime patch](0002-process-retain-the-parent-task-during-inheritance-sk.patch).
They were exported from the base-to-tip range using
`git format-patch --no-signature --full-index --binary`.
The exact SHA-256 hashes of both patch files are in [SHA256SUMS](SHA256SUMS).

## Manual import and validation

Run this in a clean, separate `darlingserver` checkout with the required base
commit available. Set `checkpoint` to this directory in the root repository.
The destination branch must not already exist.

```sh
checkpoint=/absolute/path/to/darling/tools/upstream-sudo/checkpoints/server-credentials
(cd "$checkpoint" && sha256sum -c SHA256SUMS)
test -z "$(git status --porcelain --untracked-files=normal)"
git switch -c feature/guest-credential-state b116ade177273bb4edbf8d717cd234a8b87d1191
git am "$checkpoint/0001-darlingserver-prepare-authoritative-guest-credential.patch" \
    "$checkpoint/0002-process-retain-the-parent-task-during-inheritance-sk.patch"
test "$(git rev-parse HEAD^{tree})" = a68053149ed88f0f981b26e622f87ecc32dea716
test -z "$(git status --porcelain --untracked-files=normal)"
```

`git am` can produce different commit IDs because committer metadata changes;
the recorded tree is the source-content check. If import fails, `git am --abort`
returns to the starting state. These instructions do not publish a branch or
change the root repository's gitlink.

Checkpoint validation imported both patches onto the exact base in a disposable
worktree, produced the recorded tree, and left that worktree clean. The reviewed
lifetime fix also passed all 17 constructor-test assertions under ASan/UBSan;
LeakSanitizer was disabled because that executor used ptrace. The same regression
fixture rejected the pre-fix constructor's retired parent task. These host checks
run the real constructor with teardown and scheduler stand-ins. No full matched
guest build is claimed for these unapplied changes.

## Activation limits

- Preparation preserves the legacy permissive `uidgid` RPC, collapsed identity
  updates and existing Mach token behavior. Typed operations, matching client
  changes and token/authorization activation remain coordinated follow-up work.
- Retention protects the selected task's lifetime; it does not reserve the
  parent's credentials at guest fork time. A dead or taskless selected parent
  throws `ESRCH` through `std::system_error`; the existing registration handler
  consumes that error and drops the check-in without replying. This is not a
  completed orphan/fork failure protocol.
- Set-ID execution, guest ownership/access enforcement and authentication are
  not implemented by this checkpoint. The replacement remains unqualified.

The patches contain `tests/task-credentials.md` with the behavioral scope,
CTest/standalone commands and deliberately pending token test. Read that file
after import for the detailed review and validation boundary. The root
[series plan](../../SERIES.md) defines the remaining integration gates. After
the component branch is published and explicitly selected for a matched run,
this temporary checkpoint can be removed.
