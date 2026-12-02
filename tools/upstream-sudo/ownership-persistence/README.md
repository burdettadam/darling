# Ownership persistence and copy-up contracts

This independent fixture supplies the `Persistent ownership and copy-up`
milestone 2 gate. It changes no ownership backend, lifecycle implementation or
credential rule. Its ordinary executable must enter with the invoking guest
user's real and effective UID/GID; neither the sudo shim nor a set-ID image is
used. Native host controls are separate from guest acceptance.

## Guest cases

`guest-files.persistence` prepares a new private directory, selects the caller's
own group, writes and synchronizes a regular file, creates a hard link, renames
the first name and sets mode `0440`. The runner stops the guest, checks for
surviving processes, restarts that same prefix and runs the verification case.
The restarted guest must observe the same owner, group, mode and bytes, two
names for one file object, the absent old name, and `EACCES` on a new writable
open. The test compares device/inode identity between the two live aliases; it
does not assume that a mount's device number stays constant across restart.

`guest-files.copy-up` starts from a dedicated runtime file with expected guest
owner/group `0:0`, mode `0666` and fixed public test bytes. An ordinary guest
opens and changes it, synchronizes the descriptor, and must still observe the
original owner/group/mode. After restart those metadata and changed bytes must
remain. The CMake entry point fixes the expected lower-file UID/GID to `0:0`.
The program's explicit lower-owner arguments also allow ordinary native fixture
controls without silently substituting native IDs in the guest runner.

The world-writable lower file is solely an inert payload in the disposable
test runtime's dedicated `/opt/darling-ownership-contracts` directory. It is not
a policy, executable, authentication input or product installation change.

## Backing-store and lifecycle evidence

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

`run-privilege-contracts.sh` owns the sequence. Preparation failures remain
failures even if later verification passes. No host prefix inspection or new
startup follows an unverified shutdown. Failed startup leaves final cleanup
armed. CTest or receipt failure still leads to bounded shutdown and survivor
checks, and the final aggregate status requires every stage to pass. A skipped
CTest after configuration failure is recorded as `not-run`. Receipts and stage
statuses belong to the same immutable primitives phase as the final JUnit.

These cases establish orderly stop/restart behavior in the selected prefix
mode. They do not establish power-loss recovery, metadata migration from an
older backend, ACL behavior, symlink ownership rules, privileged `chown`, or
concurrent ownership mutation. The other independent suites and milestone 1
remain required.

## Build and validation

The root integration runner compiles this source through the matched source SDK
with strict C11 warnings, links the installed guest runtime, signs the result and
installs it as an ordinary `0755` image. It prepares the lower payload only
while the runtime is stopped. The standalone CMake project registers exactly the
two verification cases above, with the bounded guest runner, required zero-
failure output and failure-marker rejection.

`python3 tools/upstream-sudo/ownership-persistence/tests.py` runs 28 host controls.
They compile the actual C source and execute native file operations as an
ordinary process, reject missing preparation, wrong identity, changed bytes or
modes, split hard links and symlink substitution, and validate lower/upper
receipt integrity. Native shell doubles exercise the real orchestration's
ordering, override clearing and failure retention. No native result is written
to a guest ledger.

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
