# Native ownership and namespace qualification

The existing protected writer is still the active development ownership
implementation. Native ownership is not authorized for production merely by
passing these experiments. No native host uid 0 may be assigned to guest root.
No Apple private code or reverse-engineered implementation is used.

## Independently falsifiable gates

1. Native ownership: a root-owned, private ext4 image is mounted with
   nodev,nosuid,noexec inside a disposable runner's private mount namespace.
   A retained user namespace maps guest IDs 0..65535 to native 200000..265535.
   The test proves owner, group, hard-link inode and link count, stat/fstat,
   ordinary-user access denial, saved IDs and supplementary groups. It
   detaches and remounts the image before checking a separate process and new
   mapping. The native backing inode's persisted IDs must also match.
2. Container lifecycle: liblxc must launch a real static Linux payload in a
   networkless mapped user namespace, with no host directory bind mount. The
   guest uses a non-overlapping subordinate UID/GID range provisioned solely
   for the disposable runner test using private read-only bind mounts of the
   subordinate-ID files; the host files are not modified. The guest writes
   a receipt and the host checks the actual underlying native
   owner, group and hard links. The host supervisor also authenticates the
   mapped root and ordinary peer via SO_PEERCRED, retains their exact
   SO_PEERPIDFD lifetime, and confirms both refer to the same live process
   before observing its exit. This exercises the readiness boundary needed by
   production startup; a successful config parse is not a pass.
3. Mount discovery: libmount parses the real mountinfo table and reports
   the root mount's device and mount ID, agreeing with native stat. DarlingServer
   now uses libmount for its production device-collision check; the former
   handwritten parser is removed. The byte/entry limits and fail-closed
   malformed-table controls remain. Install util-linux libmount development
   headers and library when building DarlingServer.
4. Immutable/writable topology: the server now supports distinct device leases
   in one process-owned mount namespace. It still needs a typed namespace
   router that selects each authority by retained root/mount identity, handles
   mount crossings and returns EXDEV across volumes. No activation from a
   pathname or untrusted PID. Preserve the validated protected writer when
   native ownership cannot represent guest identity.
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
