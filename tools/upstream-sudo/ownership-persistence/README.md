# Ownership persistence and copy-up contracts

This independent fixture supplies the `Persistent ownership and copy-up`
milestone 2 gate. It changes no ownership backend, lifecycle implementation or
credential rule. Its ordinary executable must enter with the invoking guest
user's real and effective UID/GID; neither the sudo shim nor a set-ID image is
used. Native host controls are separate from guest acceptance.

Run `python3 -IB development-declarations.py` as an ordinary Linux user on a
filesystem supporting opaque handles. This local control compares the CMake
producer receipt with Server's eager declaration snapshot on an independent
private tree. The caller supplies all expected metadata and retained objects.
The snapshot can reject mismatches. It cannot authorize a guest operation.
The control closes and resumes the store in one process without remounting.

## Guest cases

`guest-files.persistence` prepares a new private directory, selects the caller's
own group, writes and synchronizes a regular file, creates a hard link, renames
the first name and sets mode `0440`. The runner stops the guest, checks for
surviving processes, restarts that same prefix and runs the verification case.
The restarted guest must observe the same owner, group, mode and bytes, two
names for one file object, the absent old name, and `EACCES` on a new writable
open. Before and after restart, Darwin
`fgetattrlist` on the open file and `getattrlistat` on both names must agree
with `fstat` on ownership, permissions, device, file ID and link count.
Absolute `getattrlist` calls check both names too. The SDK's legacy `stat`
and `fstat` must agree on their 32-bit inode and match the modern descriptor's
owner, group, mode, device, size and link count.
The test compares device/inode identity between the two live aliases. It
does not assume that a mount's device number stays constant across restart.

`guest-files.copy-up` starts from a dedicated runtime file with expected guest
owner/group `0:0`, mode `0666` and fixed public test bytes. An ordinary guest
opens and changes it, synchronizes the descriptor, and must still observe the
original owner/group/mode. After restart those metadata and changed bytes must
remain. The CMake entry point fixes the expected lower-file UID/GID to `0:0`.
The program's explicit lower-owner arguments also allow ordinary native fixture
controls without silently substituting native IDs in the guest runner.

Before any writable open, the pathname and a read-only, no-follow descriptor
must agree on device, inode, ownership, mode and hard-link count. In Darling
the fixture checks the same fields with `getattrlist` and `fgetattrlist`. It uses
`getattrlistat` relative to the open directory for hard links. The fixed
attribute layout follows the existing public directory test in
[`policy/command.c`](../policy/command.c). Linux native controls exercise
the stat checks only. On mismatch, `COPY_UP_OBJECT` reports the individual
observations or errors. Compare identifiers within the same mount and phase.
Agreement between the APIs cannot replace the independent owner requirement.

Read-only inspection checks the exact lower payload before opening for
write. The first descriptor remains open while the second hard-link name
and descriptor are checked. The probe closes both before requesting a
writable descriptor and repeats the byte check on that descriptor.

Opening for write can itself trigger copy-up. Before changing the bytes, the
fixture checks the writable descriptor against the current name and checks
both names again for a linked file. It repeats these checks after the write
and requires the alias to return the new bytes before rename. This compares
live objects at each step without assuming that copy-up retains a lower inode
number. The native test simulates a changed mode on the writable descriptor
and requires the original bytes and both names to survive.

`guest-files.copy-up-links` adds two already hard-linked trusted lower files in
the dedicated `links` directory. Both must report guest owner/group `0:0`, mode
`0666`, link count two and one live device/inode pair before the first writable
open. The ordinary guest writes one name, requires the other name to observe
the same changed bytes and object, then renames that second name. After restart,
the original and renamed names must still agree and the old alias must be absent.
The original two cases and their lower-owner precondition remain required.

The isolated linked-file parent is deliberately `0:0:0777`. Ordinary rename
therefore follows public directory permissions. The existing single-file case
keeps its original parent and does not acquire a new rename requirement.

The world-writable lower file is solely an inert payload in the disposable
test runtime's dedicated `/opt/darling-ownership-contracts` directory. It is not
a policy, executable, authentication input or product installation change.

## Backing-store and lifecycle evidence

Before startup the runner uses the installation metadata producer to declare
the fixture root (0:0, mode 0755), three inert files and writable link directory
in a temporary catalog. The signed probe runs from the separate
`/opt/darling-ownership-probe` directory. The image publisher's inventory
checks the complete data subtree against the declarations and explicit
hard-link group, including the absence of external aliases.
The lower link receipt derives its parent and alias observations from that
same bounded inventory rather than reopening the fixture names. All native
fixture modes are checked against the explicit declarations, and the two
aliases must agree across their complete native observations within the
inventory. This is a stopped-prefix observation, not an atomic filesystem
snapshot or an independent guest ownership qualification.
The hard-link receipt includes the catalog, generation and payload hashes.
Selection and verification reproduce these records from the lower tree.
The catalog remains outside the installed runtime and carries no runtime
authority. Native link identity and independent guest checks remain required.

The runner snapshots the lower file's native identity, ownership, mode, link
count, size, modification time and complete-file hash before guest startup.
After the preceding ordinary API suites, the runner stops the initialized
prefix before ownership preparation. It selects `overlayfs` explicitly if the
mode preference is absent, or preserves an existing `overlayfs` or
`fuse-overlayfs` selection, and requires the upper file to be absent. An existing
`copy` preference is rejected without changing it. The runner clears
`DARLING_NOOVERLAYFS` and the nonroot/rootless overrides before every startup.
A mode marker alone is therefore never treated as evidence of copy-up.

After verified shutdown the receipt requires the lower object to remain
unchanged and a distinct regular upper object to contain the modified bytes.
The prefix's selection must still match the recorded pre-preparation selection;
a launcher fallback changing it fails this candidate's gate. Symlink aliases,
lower-object replacement and an upper
hard link to the lower object are rejected. These native observations establish
where the write went. Guest ownership is asserted separately by the guest C
fixture; the native receipt always reports `guest_ownership_qualified: false`.

The linked case has separate lower, initial-upper-absence and prepared/verified
backing receipts. They require the original lower pair to remain unchanged and
the two surviving upper names to be hard links to one distinct modified object.
Two independent copies of identical bytes fail. Native upper ownership is
recorded as observation; it is not substituted for the guest's required `0:0`.
Native upper link count may exceed two because a backend can retain internal
index links. The immutable lower pair and public guest view still require
exactly two links.
Guest lookup proves old-name absence without choosing a backend's whiteout
representation.

Both ownership starts also run the existing independent native mode observer
with its optional `--mount-info` argument. It retains the mounted prefix's
descriptor, reads its conventional mount ID and matches the pinned server's
actual mountinfo record. Numeric filesystem type, filesystem name, source,
per-mount options and superblock options are recorded separately from selection.
For kernel OverlayFS the verifier compares the observed `index`, `nfs_export`,
`uuid`, `metacopy`, `redirect_dir` and `xino` values across both starts. An
omission remains unknown. A change in value or visibility fails verification.
Older receipts are checked directly against their recorded mount options. A FUSE type does not identify the daemon implementation or its
version. The collector binds both observations to the exact source/run/runtime
receipt, compiled observer hash, command arguments and original output logs.

`run-privilege-contracts.sh` owns the sequence. Preparation failures remain
failures even if later verification passes. No backing-tree inspection or new
startup follows an unverified shutdown. Failed startup leaves final cleanup
armed. CTest or receipt failure still leads to bounded shutdown and survivor
checks, and the final aggregate status requires every stage to pass. A skipped
CTest after configuration failure is recorded as `not-run`. Receipts and stage
statuses belong to the same immutable primitives phase as the final JUnit.
An unavailable mount observation remains a failed control while the independent
guest assertions and cleanup still run. No mount option, storage backend,
ownership policy or persistent metadata representation changes in this extension.

The kernel's [overlay documentation](https://docs.kernel.org/filesystems/overlayfs.html)
describes lower hard-link breakup when indexing is disabled. The current
launcher first requests `index=off`; configuration alone does not establish the
effective mounted options or observed behavior. This case measures that
requirement before any backend or option change.

These cases establish orderly stop/restart behavior in the selected prefix
mode. They do not establish power-loss recovery, metadata migration from an
older backend, ACL behavior, symlink ownership rules, privileged `chown`, or
concurrent ownership mutation. The other independent suites and milestone 1
remain required.

## Qualification follow-up (21 December 2026)

[Integrated run 149](https://github.com/burdettadam/darling/actions/runs/50863704071)
passed ordinary persistence and single-file copy-up. The hard-link fixture's
parent failed its identity precondition, despite both lower file names
identifying one live object. The guest probe correctly returned before its
writable open and rename. The subsequent absent upper names therefore do not
establish that a successful copy-up was lost on restart.

The pinned server (`ed1f61147529`) still calls the eager directory mirror in
its startup path. Its separate fresh/resume overlay directory helpers have
a physical read-only lower mount prerequisite; they are not called by that
startup path. Do not treat an OverlayFS lower layer as proof of the underlying
mount's read-only flag or substitute a different fixture owner to pass the
guest assertion.

The stopped-prefix helper now emits the lower mount's observed read-only flag
alongside the existing upper-parent observation. This is diagnostic output
only: the receipt schema, independent guest preconditions, lower tree
integrity and distinct upper-pair requirements remain unchanged. The new
native controls check that either parent observation preserves the selection
and that a bad parent precondition stops before a write.

A supported production directory ownership policy and its matched
fresh-prefix, restart and alias-mutation results remain required. Do not
promote execution identity or the ownership gate from this diagnostic.

## Build and validation

The root integration runner compiles this source through the matched source SDK
with strict C11 warnings, links the installed guest runtime, signs the result and
installs it as an ordinary `0755` image. It prepares the lower payload only
while the runtime is stopped. The standalone CMake project registers exactly the
three verification cases above, with the bounded guest runner, required zero-
failure output and failure-marker rejection.

`python3 tools/upstream-sudo/ownership-persistence/tests.py` runs 51 host controls.
They compile the actual C source and execute native file operations as an
ordinary process, reject missing preparation, wrong identity, changed bytes or
modes, split hard links and symlink substitution, and validate lower/upper
receipt integrity. Native shell doubles exercise the real orchestration's
ordering, override clearing and failure retention. No native result is written
to a guest ledger.

The extension's before state passed all 30 existing ownership host controls.
Afterward all 51 passed, the lifecycle observer controls passed 26 tests, and the
acceptance controls passed 71 tests. The observer parser control reads a real
held native mount; the backing controls create explicit native fixture trees.
Neither performs a mounted Darling copy-up. The next exact candidate must build
and execute all three guest cases before alias preservation can be qualified.
Existing guest owner failures stay failures, and a failure before the writable
open supplies no copy-up observation.

The 15 native C-fixture controls and three native lifecycle fixture/observer
controls also passed ASan/UBSan with leak checking disabled in this executor.
CMake discovery retained the original cases and registered exactly the new
third case, with lower-owner arguments fixed at `0:0` for all guest invocations.

## Native remount control

The default `development-declarations.py` run includes destructive rejection
checks on a separate private tree. For a disposable Linux VM, the same C++
fixture also supports two ordinary-user invocations across an external remount.

* Prepare the same metadata and private tree as the Python control. Use an
  indexed OverlayFS mount at `private` with a read-only lower, a sibling
  `private/stage` outside the fixture subtree and a separate persistent
  `store`. Stage and store must be empty caller-owned directories with mode 0700.
* Run `check --mounted-seed GENERATION_SHA256 PAYLOADS_SHA256` with the
  two manifest digests. Require success and save the emitted `FIRST_INODE`.
  Verify the original lower bytes and links, the edited upper link pair and
  absence of the old alias in the merged tree.
* Remount with the same lower, upper, work directory and options. Run
  `check --mounted-resume FIRST_INODE` with the saved decimal value.
  This process opens fresh pins for the renamed tree and checks the clean
  store. The original catalog describes the pre-edit installation only.

The fixture performs no mounts. This tests native Server persistence only.
Darling guest ownership and command execution require separate validation.

## Provenance

The fixture was independently written from Apple's public API manuals for
[open](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html),
[stat](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/stat.2.html),
[link](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/link.2.html),
[fsync](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fsync.2.html)
and the existing repository's public file-identity contracts. The prefix-mode
record is the existing `src/startup/darling.c` interface. Only orderly shutdown
is tested; `fsync` is not presented as a power-loss guarantee. No external
implementation, restricted Apple material or instruction-level inspection was
used.


## 21 December: native receipt consolidation and the remaining runtime boundary

Runs [162](https://github.com/burdettadam/darling/actions/runs/50885148208)
and [163](https://github.com/burdettadam/darling/actions/runs/50885923394)
reported the mismatched upper directory before the independent writable-file
probe. The initial fixture files were absent from the upper layer, but its
parent already existed with the invoking user's native ownership. The guest
path and descriptor subsequently agreed with one another, not with the
independent installation expectation. The lower mount was not independently
read-only in that run.

The pinned Server's legacy prefix initialization deliberately mirrors lower
directories as the ordinary user. Its separate conservative overlay leaf
helper is not selected by that legacy startup route. This explains why the
normal prefix does not establish the required guest directory metadata.
Changing directory ownership or selecting a different execution policy
requires reviewed general storage and execution contracts; do not rewrite
the fixture's expected IDs or infer successful persistence from this failure.

Native backing-receipt observation now reuses the installation publisher's
bounded descriptor hash and held-object/name comparison. The result's
metadata and payload digest come from the same held regular file; a changed
object, replaced name, nonregular object or oversized fixture cannot be used
as evidence. The receipt format and all independent guest assertions remain
unchanged. The public full-integration workflow runs these native controls
before compiling the source. Locally the original 68 controls and all 72
candidate controls passed; this is not a guest ownership or runtime pass.

Integrated run 176 found that the separate acceptance-ledger test fixture
did not explicitly set every native mode required by that inventory. The
native ownership and acceptance-ledger Python controls now construct their
inert lower tree through the same test-only helper, including explicit file
and directory modes under a restrictive umask. The independently declared
installer catalog, runtime fixture preparation, guest assertions and
post-build recipe checks remain unchanged. The pre-build ledger controls
catch any such fixture drift before compiling the matched source tree.

The integrated contract runner also records the native lower and upper
hard-link parent immediately before and immediately after the first ordinary
startup, before any file-contract suite runs. The observation holds and
revalidates the physical directory chain, handles an as-yet-uncreated prefix
without creating anything, and reports the actual lower mount read-only flag.
These diagnostic observations distinguish startup mirroring from subsequent
guest writes; they never substitute for the independent guest ownership gate.

[Integrated run 187](https://github.com/burdettadam/darling/actions/runs/50915067512)
confirmed the timing: before the first ordinary startup the prefix was absent
and its lower link parent reported native owner/group `0:0`, mode `0777`, and
a writable physical mount. Immediately after startup, the same lower directory
retained its metadata, but a new upper parent reported the runner's owner/group
`1001:1001`. The subsequent guest pathname and descriptor agreed with that
upper owner rather than the independent installation expectation. No linked
fixture write took place. The failure is therefore at fresh prefix directory
initialization, not proof of lost data after restart.

The development source-binding failure in the same run is separate from that
ownership result. The full-build script now runs the existing exact root and
component decision checker just after source checkout and before compilation.
The subsequent recipe CTest and all guest acceptance requirements remain
unchanged; an early success qualifies source inputs only.

Provenance: existing Darling installation and qualification code. No private
Apple code was used.
