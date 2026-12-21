# Native ownership-backend experiment results

The corrected native experiment completed and measured **divergence between
the two merged hard-link names after copy-up**. The written name contained the
new bytes; its alias retained the original bytes. Rename and remount preserved
that split. The lower backing pair remained unchanged, the stopped upper
contained two distinct regular files, and verified cleanup completed.

These are fixed-data native observations. They do not qualify guest ownership,
change a guest precondition, select a backend or metadata format, or establish
equivalence to Darling's installed lower tree, prefix placement or `MS_MOVE`.

## Exact runs

Both runs used the separate `test/sudo-ownership-backend` branch, public fork,
existing `ci-approval` environment and standard `ubuntu-26.04` runner on
2026-12-02. No main guest acceptance requirement was changed.

| Attempt | Source commit | Run / job | Actual result |
| --- | --- | --- | --- |
| First | [`64e9bc919795aa5630b5cd3cfa7d9b0aa5a43c73`](https://github.com/burdettadam/darling/commit/64e9bc919795aa5630b5cd3cfa7d9b0aa5a43c73) | [46951523767 / 143713860431](https://github.com/burdettadam/darling/actions/runs/46951523767/job/143713860431) | First mount succeeded; independent credential observation failed before write. Measurement incomplete; all 13 feature fields `null`. |
| Corrected | [`2c842249b9caa5b856a592f65de8fead6e6cdf08`](https://github.com/burdettadam/darling/commit/2c842249b9caa5b856a592f65de8fead6e6cdf08) | [46952938423 / 143719090743](https://github.com/burdettadam/darling/actions/runs/46952938423/job/143719090743) | Job succeeded; `measurement_completed: true`; six alias-coherence observations false and seven remount/backing comparisons true. No reported problems. |

The [probe contract](ownership-backend/README.md) records the fixed operations,
source and tool binding, credential drop, observation bounds, and cleanup.
Its reviewed server mount recipe is pinned to
`4c6c93b349caae7735fd8b05c3daeb99193137f8`; that component was not downloaded,
built or executed by this independent native experiment.

## First attempt and bounded observer repair

The first actor reported real/effective/saved/filesystem UIDs and GIDs all
`1001`, zero supplementary groups and capabilities, no-new-privileges, and
parent-death signal `SIGKILL`. Its parent PID matched namespace init. The
independent observer nevertheless rejected it: stage 6, `EPROTO` (71), with
`drop_observed_before_open: false`. No write, rename or remount occurred.

The observer required the exact bytes `Groups:\t\n`. A real ordinary local
`/proc` status with zero supplementary groups instead contained
`Groups:\t \n`. The unchanged published `process_status` interface rejected
that observed zero-group, zero-capability, no-new-privileges context; the
repaired interface accepted it. The repair permits only spaces and tabs in
one complete, anchored `Groups:` field. Group tokens, including `0`, duplicate
or missing fields, vertical whitespace and missing newlines remain rejected.
Credential, namespace, lifetime and writable-open requirements are unchanged.

The corrected workflow passed 31 ordinary unittest cases, including 34 checks
of the actual compiled native helpers and parser. Its ordinary runner process
had five supplementary groups and was correctly rejected by the observer
control; the two fully dropped experiment actors were independently accepted
before their operations. These are distinct controls.

Even the first failed attempt verified init termination by `SIGKILL`, reaping,
no remaining children, unchanged outer inputs and removal of the private
fixture. That cleanup result did not turn the incomplete measurement into a
feature result.

## Actual kernel and backing topology

Both runs reported x86_64 Linux `7.0.0-1020-azure`, build
`#21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026`. Each used one ext4
`/dev/root` mount for its disposable lower, upper and work directories, but the
numeric identities differed between runs:

| Observation | First run | Corrected run |
| --- | --- | --- |
| Backing device in mountinfo / `st_dev` | `8:1` / `2049` | `259:1` / `66305` |
| Backing mount ID | `241` | `190` |
| Overlay mount ID / device | `416` / `0:56` | `299` / `0:54` in both cycles |
| Successful intended mount/unmount cycles | No completed cycle | Two |

Every attempted initial mount requested `index=off` and succeeded; no
EINVAL fallback was used. Actual overlay mountinfo reported `rw,relatime` and
`nouserxattr`; the corrected first mount also reported `uuid=on`, while its
second omitted that option. None exposed an index value, so `observed_index`
remained `null`. Unreported defaults or capabilities are not inferred.

The corrected run reused the raw overlay mount ID, filesystem ID and reported
device values after unmount/remount. Numeric equality does not establish a
durable identity key or prove that two mount lifetimes are the same. Likewise,
equal device numbers in a separate guest run would not establish matching
backing topology or runtime equivalence.

## Corrected copy-up, rename and remount observations

The deliberately constructed lower files were native `0:0`, mode `0666`,
with two hard links under a `0:0`, mode `0777` directory. Those public native
permissions allow the ordinary writer; they are not a guest-root authority
claim. Both actors had all four UID/GID fields `1001`, no groups or capabilities,
no-new-privileges and the required parent-death signal before release.

All regular-file observations below retained native owner `0:0` and mode
`0666`. The merged device was `54`; inode numbers are raw observations in
this run only. Link counts are returned `st_nlink` values; they do not
independently enumerate visible merged names.

| Merged phase | `source` | Other visible name |
| --- | --- | --- |
| Before write | Inode `8564237`, 2 links, original 31 bytes | `alias`: same inode, 2 links, same bytes |
| After successful write/fsync | Inode `8564240`, 1 link, modified 34 bytes | `alias`: inode `8564237`, 2 links, original bytes |
| After successful rename | Inode `8564240`, 1 link, modified bytes | `renamed`: inode `8564214`, 1 link, original bytes; `alias` absent |
| After remount | Same recorded source values | Same recorded renamed values; `alias` absent |

The original bytes were `Darling copy-up lower payload.\n`; the written bytes
were `Darling copy-up modified payload.\n`. The native write and rename returned
success, both actors exited successfully, and both non-lazy unmounts succeeded.

Stopped backing inspection independently found the modified source at
`(66305, 8564240)` and the renamed original content at `(66305, 8564214)`, each
with one native link. The lower pair remained at `(66305, 8564237)` with two
links. All recorded lower bytes and metadata, including mtime and ctime, were
unchanged across the three snapshots; only read-atime was excluded. The entire
recorded stopped upper snapshot was equal before and after remount. Raw upper
and merged bytes agreed for the inspected names in this run; this does not
establish a general metacopy setting.

Thus all three post-write alias checks and all three renamed-alias checks
(content sharing, raw device/inode equality, and reported link counts equal to
two) were false.
The three merged remount comparisons, three upper/merged byte comparisons and
the complete stopped-upper comparison were true. Successful persistence
preserved the divergent visible files.

## Cleanup, provenance and qualification limits

The corrected receipt observed init's `SIGKILL` wait status, reaped it, found no
remaining children, verified unchanged recorded outer mount/package/source/tool inputs,
and removed 12 fixture objects through the bounded descriptor-relative walker.
The ordinary controller then removed the verified empty fixture. Both
`outer_inputs_unchanged` and `private_root_removed` were true.

The corrected receipt binds probe SHA-256
`25bcf18c140e248e083caece25f8333fcf66c6a9d873111f3b061aba36c27a1c`
and native-log SHA-256
`5e93387ee8f029ee614e900bca3bac97318af64479890b3c77bf5cd1ed55d060`,
alongside the exact source, run attempt, arguments, tools, loader closure,
kernel and mount observations in the linked job log.

All seven qualification fields remain false: guest execution, guest-root
authority, ownership projection, filesystem replacement, persistent ownership
policy, package lifecycle and general security sandbox. The measured storage
behavior must be accounted for before a shared ownership implementation can
promise coherent lower aliases. This experiment makes no production backend,
mount-option, provenance-format or persistent-metadata decision, and leaves
the original guest assertions intact.
