# Native ownership and namespace qualification

The existing protected writer is still the active development ownership
implementation. Native ownership is not authorized for production merely by
passing these experiments. No native host uid 0 may be assigned to guest root.
No Apple private code or reverse-engineered implementation is used.

Both native probes use `subordinate_ids.py` to choose a free block of 65,536
IDs in a disposable runner. The selector excludes existing subordinate UID
and GID ranges, account UIDs, primary GIDs and group IDs. Invalid records,
failed lookups and exhaustion stop the probe. The scan does not reserve IDs
for concurrent users. Each probe runs alone in its own job.

## Independently falsifiable gates

1. Native ownership: a root-owned, private ext4 image is mounted with
   nodev,nosuid,noexec inside a disposable runner's private mount namespace.
   A retained user namespace maps guest IDs 0..65535 into the selected block.
   The test proves owner, group, hard-link inode and link count, stat/fstat,
   ordinary-user access denial, saved IDs and supplementary groups. It
   detaches and remounts the image before checking a separate process and new
   mapping. The native backing inode's persisted IDs must also match.
2. Container lifecycle uses liblxc to mount a disposable writable ext4
   volume under /state in the mapped app container. The host allocates a
   private range for the job and keeps the underlying data owned by shifted
   IDs. A second container must recover the hard links and owners after
   unmount and remount. The supervisor authenticates the same kernel task
   at mapped root, after the ordinary ID drop, after saved ID restoration,
   and after an ordinary Linux exec discards the saved IDs. The protected
   DarlingServer supervisor also pins its standard descriptor observations
   to the kernel peer pidfd. These checks do not activate Darwin set-ID
   execution or attach the test volume to the Darling account paths.
3. Mount discovery: libmount parses the real mountinfo table and reports
   the root mount's device and mount ID, agreeing with native stat. DarlingServer
   now uses libmount for its production device-collision check; the former
   handwritten parser is removed. The byte/entry limits and fail-closed
   malformed-table controls remain. Install util-linux libmount development
   headers and library when building DarlingServer.
4. Immutable and writable volumes share one retained path context. Only
   an empty directory in the read-only base can host a writable volume.
   The resolver uses object identity across mount boundaries, preserves the
   selected authority for open descriptors and rejects cross-volume links
   and renames with EXDEV. The protected writer test checks an open alias
   across chown and reopens both stores in a fresh server process. The live
   guest still needs a trusted mount plan and matching user namespace.
5. Privileged Mach-O execution: Linux ELF/namespace credential transitions
   are not proof of Darling's Mach-O semantics. Separate authenticated
   retirement/admission, retained pidfd, and actual guest real/effective/saved
   ID and group tests are required. Keep host privilege isolation intact.
6. OpenPAM: validate installed guest service configuration, password handling,
   denial and successful authentication under real mapped guest identities.
7. Remove legacy storage/routing code only after replacement covers persistent
   hard links, restart, permission denial, and exact guest ABI stat/fstat. No
   flag to silently fall back to native host ownership. Existing writer and
   qualification controls remain until the replacement is independently proven.
8. Run full unmodified sudo acceptance on the exact integrated head; the
   native experiments and ordinary host controls cannot satisfy this gate.

The tests are selected with `[ci native-ownership]` and run only on standard
GitHub-hosted runners of the public fork. Package or kernel feature
unavailability is a failure, not a skipped pass. No paid runner is introduced.

## Protected server enrollment

The original CLI build must already include held descriptor metadata or
managed stat. Check its configuration locally before staging an image with
`python3 -IB tools/upstream-sudo/sudo_evidence/build_profile.py /path/to/CMakeCache.txt`.
The image declaration option alone leaves guest lookups unchanged. Relinking
the server preserves the configured route and cannot update an installed
`libsystem_kernel`. A matching cache still requires live guest verification.

The ordinary three-argument `build-generation-server.sh` invocation expects
a build without supervisor enrollment. For a separately supervised run,
append `--require-supervisor` to build both `darlingserver` and
`dserver_external_supervisor`. Build the independent listener with that
library and the generated `darlingserver/protected-legacy.hpp` from the
same build directory. Start the listener before launching Darling.
Use separate build directories. Reusing an enrolled cache for an
ordinary run fails before linking. Enrollment grants no guest credentials.

## Native guest data volume

In Root mode on kernel OverlayFS with the ordinary startup profile, an
administrator can attach a writable filesystem at /Volumes/DarlingData.
Prepare an empty Volumes/DarlingData directory in a stopped prefix. In the
private launcher mount namespace, provision /run/darling-volumes as root
with mode 0700. The registration name is UID-DEV-INO using the caller's
decimal UID and the stopped prefix directory's decimal device and inode.
Keep the prefix pinned through shutdown and remove the registration before
replacing the prefix. The source must be a mount root owned by the caller's
mapped UID and GID, mode 0700, rw,nodev,nosuid,noexec. Use a dedicated
volume per prefix. No source path is taken from the guest.

The server clones the mount without submounts and attaches it before launchd.
The Linux VFS translates owners and enforces access. An absent registration
leaves startup unchanged. A selected but invalid mount aborts startup.
The installed guest check uses this path for two boots with an intervening
ext4 remount. It leaves account databases and the system image untouched.

## Per-prefix homes and PAM services

The same registration name with a .homes, .pam or .accounts suffix selects a separate
root-owned mount (0700, rw,nodev,nosuid,noexec). Each registration works
independently. Only a native administrator can provision the source tree.
Use dedicated mounts with no untrusted aliases. No owner mapping grants the
guest native root privileges.

* Each .homes child must be a non-root-owned directory with mode 0700 and
  nonzero group. It mounts over an empty caller-owned Users/<name> directory.
  Provision mapped IDs and reserve the corresponding native identities before
  enabling a production home.
* Each .pam child must be a nonempty, single-link regular file owned by
  root:root with mode 0644. It mounts over a caller-owned, single-link regular
  file in private/etc/pam.d. The slot must be empty or contain an identical
  public service (0644, at most 64 KiB). Different policies are refused.
  The administrator updates the service. The launcher cannot edit it.
* The .accounts tree accepts only passwd and group. Each public file must
  match the existing nonempty 0644 slot byte for byte. The installer checks
  the held inode and digest against its private receipt before publishing.
  No private input or master.passwd belongs in this tree.

The disposable check uses a deny-only service and a separate private home.
It checks service stat/fstat, home ownership and ordinary open denial on
both starts. This does not migrate passwd, master.passwd or group, or
establish successful authentication.

On the sudo development branch the hosted direct profile also registers
three test homes, both pinned PAM services and the two public account
databases on private tmpfs mounts.
They survive launcher restart and are released after verified shutdown.
The account transaction still checks and restores the original files.
The separate ext4 test covers persistence across filesystem remount.

The direct profile also installs master.passwd and the two disposable PAM
inputs as native root-owned files with mode 0600. The transaction uses the
original prefix owner for unselected paths and restores replaced objects on
shutdown. Both starts must deny ordinary opens on the three private files
and three homes. A refusal leaves descriptor metadata unavailable. Reading
private inputs from a privileged guest and authenticating remain separate
acceptance requirements.
