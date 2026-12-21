# Main merge: focused local evidence and publication receipts

This directory preserves existing receipts and logs from the upstream-main
merges. Assembly copied the selected files byte for byte; it did not run tests,
builds, an installation census, or historical log validation. `copied-files.json`
records each copied source, size and SHA-256. The `server/` directory and final
composed normal-build evidence are maintained separately.

## Commit and publication scope

| Repository | Local merge | Recorded remote outcome |
| --- | --- | --- |
| XNU | `ed0b834e58c65e52dbff2aa3a2ff42980c0a5a10` | Published as `70339e50e7926448f75f7591e5b5723b8c06b8e5` on `burdettadam/darling-xnu`, branch `work/sudo-owner-denial`. |
| Libinfo | `9d8c2a9d465be2156ebb175157ad2628ec0f7a2e` | Published through the user-requested browser Sync fork UI as `0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8` on `burdettadam/darling-Libinfo`, branch `fix/cold-account-initialization`. The earlier API 403 is preserved. |

The local and published XNU commits have the identical tree
`1c30adf84330cf4dbd77559471f52abcb43aa319` and ordered parents
`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`, then
`ebcb58c17d188c896d9181e669fa0c4a1f13bea7`.
`publication/xnu/remote-commit.json` records the leased ref update and matching
remote readback. Its three prepared batches total 246,054 bytes. The earlier
`xnu/merge.json` remains an unchanged local-stage receipt; its
`remote_writes: false` predates that publication.

Libinfo's reviewed and published tree is
`fac7f995440453a2dfc1dfbaa5b2c1d1d9b0c202`.
Its local merge retains the existing account behavior and adds the two incoming
CMake dependency/comment lines in `libinfo/dependency.patch`. The first API
`create_tree` request returned HTTP 403, “Resource not accessible by integration,”
before the first batch acknowledgment. The later browser merge resolved the
publication blocker. GitHub commit and branch reads confirm the published SHA,
identical reviewed tree, and ordered parents
`52801f36331f16328d8c532684b207933196ff8a`, then
`7e9027281f09a74717e8a09b764cdbd6bac5c6d4`; see
`publication/libinfo/browser-merge.json`.

The original `publication/libinfo/prepared.json` and `first-refusal.json` remain
unchanged historical records. **The API plan is superseded and must not be
replayed.** Its journal still has `next: 0`; browser publication does not imply
that the API transfer or journal completed.

## Existing focused results

| Scope | Recorded result |
| --- | --- |
| Root loader transition/source controls | Resolved invocation exited 0; its initial failure is preserved. |
| Root resource producer hooks | Three selected actual-producer cases passed. |
| Installed-library producer integration | Three cases passed, including the real mDNSResponder install clause and root guest declaration. |
| Terminfo integration | Three cases passed, including source recheck and imported-core omission. |
| Merge-aware bounded publication | Eleven local tests passed, including actual Git merge graphs and injected connector-response failures. |
| RPM packaging | Nine text checks passed. Parsed packaging checks were unavailable because `rpmspec` was absent; the command exited 77. |
| XNU | Five focused groups passed: casefold index, retained ancestors, retained objects, Process-info, and paired credentials. |

The producer logs preserve the deleted dnssd-path failure, obsolete ncurses
delimiter failure, and the native-mode observation that followed their repair.
The upstream Bonjour install's native fixture mode is 0644; the authored guest
mode remains 0755. The tests keep those expectations separate.

## Source capture boundary

`root/root-scope.json` records the root resolution between first parent
`db8e943651d6d0407481b6401b5c73d8870c0de5` and upstream parent
`1afb443bc60b6fdcc67ec8afbbdad891d7226462`. Its original source hashes are
preserved. After that capture, `src/CMakeLists.txt` temporarily gained a guarded
Libinfo sibling-link bridge to `system_dnssd_firstpass` while API publication was
blocked. With the exact reviewed Libinfo tree now published, the final root
source uses that submodule dependency and removes the temporary bridge.
The earlier focused source scope has not been relabeled as testing that later
bridge, its removal, or the final composed root/server build.

## Exact dependency recovery

`libnetwork/receipt.json` records recovery of commit
`c49b1cac7422f5721cfd7a462e73dd31a8b273ce` and its exact second parent through
permitted connector reads after native fetching was blocked. Six missing Git
objects matched their expected hashes before import. The recovery left HEAD,
the working tree and refs unchanged. Only the receipt is included here; API
bodies, blob contents, commit payloads and tree-transfer payloads are omitted.

These are focused local controls and publication records. They do not establish
a full installation, a new metadata census, guest qualification, protected-root
operation, an uninterrupted privilege transition, or ARM64 qualification.
