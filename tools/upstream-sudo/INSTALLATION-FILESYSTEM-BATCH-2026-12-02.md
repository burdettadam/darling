# Installation, filesystem and check-in development batch

This continues the recovered milestones under the user's instruction to proceed
with larger changes and short local checks. The accepted metadata source remains
**explicit installation-supplied guest UID/GID/mode**.

**All twelve composed local drivers passed in 17.873 seconds.** The installation
reader also passed 197 ASan/UBSan checks. This batch makes production changes to
installation verification, shared filesystem adapters and legacy fork check-in.
It does not activate guest ownership/set-ID policy or replace the latest full
guest qualification result.

## Composed source

| Component | Published commit | Tree |
|---|---|---|
| darlingserver | [32965c9cfba4bb11ce6ad562119355622b7e70fd](https://github.com/burdettadam/darlingserver/commit/32965c9cfba4bb11ce6ad562119355622b7e70fd) | `620af720febbb74344ed95a1edfcf49adba87c4e` |
| XNU adapter | [e39b5e105585acce056704e99ab84028bd4790b5](https://github.com/burdettadam/darling-xnu/commit/e39b5e105585acce056704e99ab84028bd4790b5) | `efca41ab8e8b3ac46f6a68ca8fa3dcd86a7f800d` |

The root base is `04ef8e2855da40cc5789fe09136da9a0f4ceaa54`. Server and XNU
parents are respectively `e33db46bc39b24a2bba6ff68b34412c5b8a2e9ed` and
`188465085ecb5ec10b94e9cafe28b8f2baba1006`. Both new component commits were
fetched and checked against their exact parent, tree, changed-file set, bytes
and modes. The server increment contains 13 files; XNU contains 20.

Libinfo and unchanged upstream sudo source selections are unchanged. Work stays
on the user's public forks. The preserved integration and PR #2831 branches
are outside this increment.

## 1. Exact declaration generations at installation

The ordinary CMake producer writes a deterministic `generation.manifest` with
SHA-256 digests of every configured component catalog. The format is bounded,
uses exact JSON bytes and sorts complete filenames. Only a full, unselected
install publishes this manifest. A selected-component install, including the
default component, cannot claim to have published a complete generation.

Focused update controls exposed CMake's same-timestamp copy optimization:
different catalog or manifest bytes could be reported as up to date. The small
metadata installs now explicitly copy their generated data, restore the
caller's copy settings, and read back the configured digest. Native payload
install rules remain unchanged. Runtime prefix relocation and `DESTDIR` still
apply. A generated catalog/manifest replaced by a same-byte symlink is rejected;
a digest alone cannot distinguish that invalid file kind.

The manifest names a declaration content snapshot. It supplies no payload-byte
digest, monotonic installation epoch or rollback prevention. Extra retired
catalogs are not silently deleted; the snapshot reader rejects them. The
installer therefore does not disguise an incomplete or mixed catalog set as
a current admitted installation.

See [the producer contract](../../cmake/guest-metadata.md).

## 2. Protected declarations and retained object membership

The production server's startup consumer now has a distinct `ProtectedSnapshot`
state. It requires the exact manifest/catalog set, verifies the supported native
protection facts, and eagerly retains each declared physical object before
publishing the complete snapshot. One invalid object, conflicting hard-link
declaration or descriptor-allocation failure rejects the candidate; the old
output is preserved.

Protection is deliberately narrower than arbitrary native storage. It requires
full native UID/GID identity maps; permanently ordinary IDs; matching filesystem
and effective IDs; zero effective/permitted/inheritable capabilities; supported
ext-family backing; exact held-mount facts with no mount ID mapping; root-owned
inputs; and protected traversal parents. Missing facts fail without a weaker
fallback. Native ownership constrains input protection and never fills in guest
UID/GID/mode.

Review caught two distinctions that visible ownership checks alone miss:
a user-controlled filesystem can supply its own visible inode metadata, and
mount ID mapping is independent of the process's UID/GID maps. The implementation
therefore checks the native filesystem type and the same held object's unique
mount identity. These checks assume trusted host-administrator backing, not
arbitrary raw-storage authenticity.

Final root-owned symlinks and directory nodes have explicit treatment.
Ordinary installation's `private/tmp` and `private/var/tmp` are native `1777`
directories. Their protected parents and root owner control the directory node;
writable contents do not make them acceptable lower roots, catalog roots or
traversal parents. No directory entry, user xattr or timestamp protection is
claimed by that final-node exception.

Untrusted `loadAt` and `snapshotAt` remain separate entry points. Snapshot binding
duplicates a retained member instead of resolving its old name again. Rename,
replacement and unlink cannot attach an existing declaration to a different
inode. Conflicting declared aliases reject publication.

`protectedInput()` records checks at capture. It does not certify current mutable
bytes, authorize an operation or establish a merged-prefix object's lower
origin. See [the server contract](../../src/external/darlingserver/tests/guest-metadata.md).

## 3. Shared filesystem operations

`vchroot_prepare` now checks NULL and the existing pathname buffer bound before
copying for stat, open, access, chmod and getattrlist. It leaves failed output
untouched and preserves each operation's existing final-link policy.

The access adapter previously passed a flags argument to the three-argument raw
Linux `faccessat` syscall, while the common converter discarded `AT_EACCESS`.
Effective-ID and final no-follow requests now use `faccessat2`; unsupported
restrictions are refused and required-but-unavailable functionality reports
`ENOTSUP`. The operation still submits a pathname so native ancestor-search
checks remain present.

Getattrlist path requests resolve once and descriptor requests pin once. Native
inode fields, birth time, BSD flags, effective user access, directory counts,
FinderInfo, resource-fork length and full-path observations use that owned
reference. Native statfs fields and the device portion of the filesystem ID
also come from the descriptor. Existing mount/volume naming remains path based.

Controls force rename, replacement, unlink and borrowed-descriptor reuse at
specific points in the actual production query. They verify that later fields
remain attached to the originally selected object and an independent new lookup
observes the replacement. They also cover bounded inputs, allocation/error
cleanup, symlink xattrs and native ancestor denials.

This repairs actual shared adapters without changing guest owner conversion.
Intermediate compatibility traversal is still not an atomic pinned ancestor
walk; mutable metadata is not an atomic multi-field snapshot. See
[shared operations](../../src/external/xnu/darling/tests/shared-path-operations/README.md)
and [getattrlist controls](../../src/external/xnu/darling/tests/getattrlist-basic-metadata/README.md).

## 4. Legacy fork check-in

The Process constructor now records its legacy fork-child classification. Only
its main thread may consume the pending fork check-in, once. Repeated or
simultaneous main-thread arrivals do not emit another parent notification or
leave a semaphore signal for a later fork. Worker and ordinary-Process fork
announcements are refused. Managed image replacement retires that classification.

The child's image path and UUID are copied under the constructor's existing
parent-state lock. A later check-in no longer substitutes the parent's image
description from an intervening exec. The child lock is released before parent
notification; no native lock was added around RPC or native fork waits.

This remains registration-time selection. It does not authenticate the
client-supplied parent relation, capture the actual kernel birth boundary or
make the existing parent semaphore operation-specific. Earlier child callbacks
or signals that issue RPC before the explicit fork check-in are not qualified
by these host controls. Notification delivery remains at-most-once and is not
transactionally replayed after an exception.

See [the lifecycle contract](../../src/external/darlingserver/tests/fork-checkin-lifecycle.md).

## Focused local execution

The combined run used GCC/G++ 14.2.0 and CMake 4.5.1 on Linux 6.18.64, with two
drivers at a time. It ran from 22:19:43 to 22:20:01 MST on 2 December
2026 (05:19:43–05:20:01 UTC on 3 December), taking **17.872682 seconds**.

| Direct driver | Observed controls | Seconds |
|---|---:|---:|
| Installation declarations | 41 passed | 9.175 |
| Server declaration snapshots | 197 passed | 7.705 |
| Startup directory references | 78 passed | 1.770 |
| Filesystem objects | 46 passed | 0.616 |
| Vchroot object metadata | 335 passed | 0.967 |
| Shared pathname/access and held statfs | 110 + 6 passed | 0.820 |
| Getattrlist scalar/native/continuity | 42 + 2,779 + 54 passed | 1.169 |
| Process attempts/check-in | 146 passed | 4.655 |
| Process constructor | 20 passed | 2.099 |
| Generated wire and request construction | 96 + 57 passed | 3.728 |
| XNU exec caller | 142 passed | 0.817 |
| Loader transition and image | 61 + 28 passed | 0.966 |

The before/after source records are identical and contain 836 scoped source
objects. They record the prepublication parent HEADs and the actual changed
bytes that ran; publication verifies those bytes separately. They are not a
claim that a parent's old implementation passed the new tests.

Additional controls passed: 71 acceptance-ledger tests, 197 installation
ASan/UBSan checks, 146 Process ASan/UBSan checks, and the new standalone CTest
registration. The changed shared-path/getattrlist drivers also passed ASan/UBSan;
their output was observed in the tool transcript but not retained as separate
files. Leak detection was disabled for those sanitizer runs.

The unchanged server parent fails the new lifecycle fixtures with 12 failed
exec assertions and two constructor assertions. These include consequences
of preceding failures, not fourteen independent bugs. The failing logs remain
in the evidence bundle.

Future complete compositions require **148 unique host test names**, adding
`xnu_shared_path_operations` without replacing an earlier case. That is a future
gate requirement; this local run did not execute the entire 148-test cohort.

## Evidence and bounded hosted control

The committed [local evidence index](local-evidence/installation-filesystem-2026-12-02/index.json)
binds the direct logs, report, source manifests, retained sanitizer/regression
logs and registration evidence. Report SHA-256:
`b029e1579485c18ffa4dab071903720ae868d465d3faa1aee16ac422f432ce58`.
Both source-manifest SHA-256 values:
`11a60a93d9acad08866b6a075421bd04ba89cad02d9ff75c49e256c0d4f69295`.

The local namespace cannot establish positive host-root installation protection;
that case remains explicitly not run in the local reader controls. The separate
[native installation control](installation-protection/README.md) is prepared
for the existing public-fork `ci-approval`/`ubuntu-26.04` environment. It links
actual production reader and startup mount helpers, uses a real disposable
kernel overlay, and drops reader children to ordinary native credentials.
It has fixed inputs, short independent bounds, source/result binding and
fixed-name cleanup. Its hosted outcome must be recorded separately against
the exact published candidate. Merely compiling or adding it is not a positive
native or guest result.

The first bounded hosted attempt, [run 47044381461, attempt 1](https://github.com/burdettadam/darling/actions/runs/47044381461),
used source `22e354ef2d5fc3c941ce6c200439eaf19838367f`. Checkout and the pinned
server fetch passed, but the controller stopped before building or creating a
native fixture because `/usr/bin/cmake` was absent. No protected-installation
measurement ran. Its [metadata](native-installation-evidence/attempt-1.json)
and [log](native-installation-evidence/attempt-1.log) are retained.

The follow-up discovers the existing CMake once from the original hosted PATH,
records its resolved absolute path/version/hash under the same native-file
protection checks, and uses that exact executable for build and both inventories.
Seven focused discovery controls, strict actual-source compilation, seven
ordinary probe refusals and the nonhost controller refusal passed locally.
The [local record](native-installation-evidence/cmake-discovery-local.json)
preserves their source hashes and commands. No privileged operation ran locally;
the new hosted result must be recorded against its own source commit.

The second bounded attempt, [run 47045438751, attempt 1](https://github.com/burdettadam/darling/actions/runs/47045438751),
used source `b4b633a10aeef6716cd9da4d4e4845dad0b79254`. It correctly found
`/usr/local/bin/cmake`, but that file failed the existing native dependency
protection check before the build or fixture began. Its
[metadata](native-installation-evidence/attempt-2.json) and
[log](native-installation-evidence/attempt-2.log) remain separate. The next setup
uses Ubuntu's ordinary CMake package under `/usr/bin`, installed with bounded
apt commands on the same disposable runner. The controller's protection and
qualification requirements are unchanged.

The third bounded attempt, [run 47045883061, attempt 1](https://github.com/burdettadam/darling/actions/runs/47045883061),
used source `e1ec4393d337343c35a4644b733cf47b2246559f`. Tool setup and the actual
producer passed. Strict compilation then rejected an ignored pipe-read return
in the native fixture, so native execution remained `NOT_RUN`. Its
[report](native-installation-evidence/attempt-3-report.json), raw log, source/tool
inventories and build output are retained separately. The corrected namespace
release handshake requires EOF, retries interrupted reads and rejects data or
other errors. Fortified strict local compilation and seven ordinary refusals
passed in 6.171 seconds; the [record](native-installation-evidence/fortified-local.json)
binds exact production-source hashes and the executable. Native protection
criteria remain unchanged.

The fourth attempt, [run 47046407297, attempt 1](https://github.com/burdettadam/darling/actions/runs/47046407297),
used source `e0f76d8b6dbedfd2ec041c5e3163b1878ca1e874`. Compilation and tool/source
inventories passed. The executable entered its private mount namespace but
refused the `/opt` parent prerequisite before creating the fixture. The old
combined check did not identify which owner/mode/filesystem condition failed;
no protected snapshot was observed. The [report](native-installation-evidence/attempt-4-report.json)
and its exact output hashes preserve that failure. The next fixture uses the
normal system-library parent `/usr/lib`, records its observed native facts,
and retains all original protection requirements. It cannot produce a positive
result if the new parent or any held ancestor fails those requirements.

The later composed root `11c9d069a30a6fcc364b5cbef4974bfd1331ff64` supplied the
first [successful bounded native execution](NATIVE-INSTALLATION-PROTECTION-RESULTS-2026-12-02.md):
protected snapshot/membership, mandatory refusals, actual ID-mapped detection
and cleanup passed. That result belongs to the later server `50b8925b` and root
composition, not retroactively to this batch's original `22e354ef` source.

## Remaining work and qualification

No full Darling build or guest CI was launched for this local increment.
Candidate 18 remains the latest full execution: **9 passed, 10 failed, 5 not-run
gates; NOT_QUALIFIED**. Its 146 host and two 32-case unchanged-sudo recipe results
belong to that exact older source. See
[the candidate report](EIGHTEENTH-CANDIDATE-RESULTS.md).

The remaining implementation contracts are payload-generation/origin admission,
existing-prefix migration, stable identity through copy-up and aliases,
coherent guest credentials plus object/ancestor decisions across filesystem
operations, native backing access, and authenticated fork-boundary inheritance.
The declaration source decision is settled; those mechanics do not require
the user to choose it again.

Paired saved-ID behavior still needs the permitted behavioral contract and
explicit maintainer approval required by repository AGENTS.md sections 3 and
10. The previously automatically rejected libkqueue receipt-repair action
remains paused; it was not retried or routed through this batch. End-to-end
ordinary-caller sudo, native-host isolation, delivery and package qualification
still depend on their unchanged independent gates.

No upstream submission, restricted Apple implementation, new guessed saved-ID
rule or test-only privileged guest bootstrap was introduced. Public API
contracts and the project's own source/standalone controls inform this work.
