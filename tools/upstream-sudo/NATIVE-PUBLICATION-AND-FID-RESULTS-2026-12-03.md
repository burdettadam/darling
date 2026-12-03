# Native production publication and identity-only FID results

**Both bounded native controls passed.** The actual production publisher passed
all **18** required observations. The explicit identity-only OverlayFS profile
passed all **27** original requirements, including the two native metadata
requirements that failed with the earlier export profile.

This supplies two previously missing native observations. It does not admit a
complete Darling installation or qualify the unchanged-upstream-sudo replacement.
The last complete guest ledger remains candidate 18: **9 passed / 10 failed /
5 not run — NOT_QUALIFIED**.

## Exact source and execution

| Item | Recorded value |
| --- | --- |
| Root source | [`2ca800ab181e1a83ee18d3f817f53e11f1acf917`](https://github.com/burdettadam/darling/commit/2ca800ab181e1a83ee18d3f817f53e11f1acf917) |
| Root tree | `ce8499991a3900c8fbf8bca5a819bc1265f58b8e` |
| Server gitlink | `d1862bba016dc796f13343f98f78fb45390ae612` |
| XNU gitlink | `59c72a5cbc6a9e666aa321ad0177ed15878c06eb` |
| Workflow | `Native image generation and identity` |
| Fork and branch | `burdettadam/darling:test/sudo-generation-fid` |
| Run / attempt | [`47134019353:1`](https://github.com/burdettadam/darling/actions/runs/47134019353) |
| Publication job | [`144351093111`](https://github.com/burdettadam/darling/actions/runs/47134019353/job/144351093111) — success |
| FID job | [`144351094392`](https://github.com/burdettadam/darling/actions/runs/47134019353/job/144351094392) — success |
| Completion | 3 December 2026, **08:04:09 MST** / 15:04:09 UTC |
| Native system | Ubuntu 26.04.1, Linux `7.0.0-1020-azure`, x86-64, ext4 backing |

The jobs used distinct hosted worker identities in different Azure regions.
They shared the exact candidate commit, not a publication or mounted backing
tree. Each used the existing `ci-approval` environment and a standard public
Ubuntu runner. The workflow has no cache, artifact-upload or package-install
step. No full Darling build, guest execution or upstream communication occurred.

## Actual production publisher: 18 of 18

The helper ran the actual envelope and production-publisher CLIs from protected
copies of the exact committed programs. It completed two explicitly authored
stages and published two distinct generations while retaining the first. Both
generation receipts report protected native-root context and
`development_untrusted: false`; neither generation was selected.

The observations establish, for this fixture:

- Program-copy hashes match the committed inputs before and after execution.
- A writable program and writable staging ancestor are refused before any
  generation appears.
- Explicit guest owners and modes survive independently of native backing
  owners and modes.
- Published files use fresh native inodes, declared regular aliases remain
  linked, literal symlink targets remain literal, and native set-ID bits are
  absent from the private backing projection.
- Publication does not modify the input. Later mutation of that input leaves
  the first generation unchanged, and a second publication retains it.
- Published input and metadata bytes match their staged inputs.

The real ordinary actor was observed with real/effective/saved/filesystem UID
and GID **1001**, no supplementary groups, zero effective/permitted/inheritable/
ambient capabilities, and `no_new_privileges: 1`. Its source and generation
read/write attempts returned **EACCES**. Its separate actual production CLI
invocation refused the nonzero native identity.

These denials cover the actual protected hierarchy, including `/root`; they
do not isolate the leaf mode from ancestor protection. The fixed fixture is
not a complete Darling image. All six recorded parent-controlled CLI invocations
have their expected terminal results. Child reaping and removal of the private
fixture are confirmed.

The [native receipt](local-evidence/native-generation-fid-2026-12-03/publisher/native.json)
has SHA-256 `24596cef3768292d7f9aa45f1d47305ac0357e62fcf661941ac8d300d79ddf81`.
The [controller report](local-evidence/native-generation-fid-2026-12-03/publisher/report.json)
has SHA-256 `26970ae6243097396d77a4813fcdc73bf0e945bd86c52ff0333820aaf29b426e`.
All nine bound source files and the native tools remained unchanged.

## Identity-only OverlayFS profile: 27 of 27

The profile made one fixed mount request per cycle:

```text
index=on,nfs_export=off,uuid=on,metacopy=off,redirect_dir=on,xino=on
```

Every actual handle capture used exactly **4608**,
`AT_EMPTY_PATH | AT_HANDLE_FID`, with the same bounded 128-byte ABI request.
All **31 captures** succeeded with opaque type **248** and **32-byte** handles.
The original **29 required handle observations** passed, and both optional
held-unlinked re-encodings succeeded and matched their earlier keys.

All 61 native protocol records are present and in the required order. The
unchanged evaluator confirms the original alias, object-identity, copied-data,
pre-copy descriptor, rename, retained-unlink, replacement-name, metadata,
stopped-upper and normal-remount requirements. No arbitrary options, retries,
fallbacks or weaker success rule were added.

The decisive metadata comparison is:

| Profile and historical execution | Initial symlink links | After rename | After remount | Required results |
| --- | ---: | ---: | ---: | --- |
| Earlier `indexed-export`, run `47093639026:1` | 1 | 1 | 2 | 25 passed, 2 failed |
| Current `indexed-fid`, run `47134019353:1` | 1 | 1 | 1 | 27 passed, 0 failed |

The literal target, UID, GID and mode remain unchanged in the FID observations.
All lower snapshots have the same digest. Sources, tools, outer mounts and
package inputs remain unchanged. The native supervisor's terminal observation,
namespace teardown, child reaping, bounded cleanup and private-root removal
are confirmed.

The [exact native records](local-evidence/native-generation-fid-2026-12-03/fid_identity/native.jsonl)
have SHA-256 `4faeb6f064320361bce00fb6327a8a6f67323a59f0bf76eaa477fd7387e948c0`.
The [controller report](local-evidence/native-generation-fid-2026-12-03/fid_identity/report.json)
has SHA-256 `f3fe22ec20ba2084dcb5846d2611d205db1f8b79773cc364fb1426d76e7b674f`.
All six bound source files match the exact published Git objects.

The earlier export failure remains intact. Independent replay still returns
its same two failed features, and all 24 historical evidence files retain their
original hashes. This change neither patches the runner kernel nor retroactively
passes the old profile. The Linux maintainers' public
[indexed non-directory link-count explanation](https://lists.openwall.net/linux-cve-announce/2026/11/19/89)
describes a matching mechanism. That connection remains an inference from the
signature; this work does not claim proof of that runner's complete patch
inventory or of unrelated effects discussed in the announcement.

## Independent verification and architecture consequence

The [independent review](local-evidence/native-generation-fid-2026-12-03/independent-review.json)
matched all seven publication and nine FID output groups to the decoded job
logs byte for byte after timestamp-prefix removal. It independently invoked
the committed receipt validators and verified the source/run joins, cleanup
evidence and unchanged historical export result. The
[root replay](local-evidence/native-generation-fid-2026-12-03/root-replay-verification.json)
reaches the same result without executing a native operation.

The [evidence index](local-evidence/native-generation-fid-2026-12-03/index.json)
binds **28 payloads totaling 655,260 bytes**, SHA-256
`31365fdd36beb6e9728b5fc6757fc4c6cbbdea816b63ac42b90ba2cb032f0c25`.
It also preserves the exact root publication, final composition review and
source-bound saved-ID development decision. That decision returns exit zero,
with development approval true and runtime/native-target qualification false.

This measured FID result permits the next explicit handle-profile component:
tag the identity domain in records and snapshots, preserve legacy Export
semantics and bytes, and reject cross-profile resume before requesting handles.
It does not authorize silent reinterpretation of existing records or make a
profile tag a certificate for a mount recipe.

The end-to-end published-generation → managed mount → authenticated server
operation → guest execution path remains unjoined. No result here establishes
opening by handle, native inode-number reuse, arbitrary kernels or backing
filesystems, reboot or power-loss recovery, complete package lifecycle,
guest-root authority, migration, or runtime admission. Every broader
qualification field remains false.
