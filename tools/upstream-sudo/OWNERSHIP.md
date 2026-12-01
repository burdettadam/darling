# Ownership and privilege work for the fork integration

## Scope established by the existing failures

The rejected native-owner stat experiment demonstrated that file ownership
cannot be fixed in the conversion function alone. Mirrored writable directories
are owned by the invoking host user; reporting that native ownership makes
launchctl reject the guest's system directories before shellspawn starts. The
exact before/after evidence is recorded in [FINDINGS.md](FINDINGS.md).

Three additional boundaries matter when integrating the ownership work:

| Boundary | Current source | Consequence for unchanged sudo |
|---|---|---|
| Guest ownership | Stat conversion substitutes the caller's IDs; `fchown` and `fchownat` return success without changing ownership | Metadata depends on the caller and ownership changes cannot establish the requested object state |
| File access | `openat` and `faccessat` resolve a guest path and call Linux with the process's native IDs | Giving a process guest UID 0 cannot make a native root-owned `0440` sudoers file readable |
| Set-ID exec | `execve` recognizes Mach-O input and executes `mldr`; checkout sends an exec-status pipe and a managed-image flag | Linux executes the loader, not the original Mach-O file, so it cannot apply that original file's set-ID mode on Darling's behalf |

The source reviewed is XNU
[`721dad4`](https://github.com/darlinghq/darling-xnu/tree/721dad4c7d1d5f7b95ad7a74d7b7148deb97ea73/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl)
and darlingserver
[`b116ade`](https://github.com/darlinghq/darlingserver/tree/b116ade177273bb4edbf8d717cd234a8b87d1191).
Relevant files are `fcntl/openat.c`, `unistd/faccessat.c`, `unistd/fchown.c`,
`unistd/fchownat.c` and `process/execve.c` in XNU, and `src/darlingserver.cpp` and
`src/prefix-setup.cpp` in darlingserver. Server startup permanently drops both
launchd and the server to the invoking native user's IDs before guest execution.

The original eight-way PR outline is therefore a working decomposition, not a
limit. Guest access semantics and trusted set-ID execution deserve their own
development branches, alongside credentials, ownership, prefix setup and
authentication. They must be integrated together before claiming replacement.

## Compatibility target and host boundary

The proposed target is a guest root identity that can administer objects owned
by the guest while remaining an ordinary native host user. A native child must
retain that host user's IDs. Native host files retain Linux access restrictions;
guest UID 0 must not become authority to open arbitrary host-root files.

This does not make mutually untrusted guest programs isolated native security
principals. They currently run as the same native user, and the prefix belongs
to that user. A full multi-user isolation claim would require a separate design
and enforcement mechanism. Compatibility with sudo's public behavior must not
be described as providing that isolation.

Strict guest credential transitions also cannot be activated while an
unrestricted legacy identity RPC remains a way to acquire guest root. The
credential series and a general set-ID executable transition must define one
coherent guest authority model. No application name, sudo-specific return value,
skipped ownership check or unconditional authentication success is part of it.

## Requirements for a shared ownership model

The representation must describe an object, independently of the process asking
about it. Stat variants, `fstat`, `getattrlist`, ownership setters, object creation
and executable metadata must obtain the same logical UID/GID and mode.

Before public reporting switches to the new model, the implementation needs:

- System-image ownership seeded into mirrored writable directories, including
  directories already created by the launcher. Preserve the host user's ability
  to manage the private prefix.
- Explicit initialization/migration behavior for old prefixes. A host-owned
  directory whose name happens to match a system path is not automatically proof
  of guest-root ownership. Existing user-created content must retain its identity.
- Ownership updates visible through descriptors and every hard link, and stable
  across rename, unlink with an open descriptor, copy-up and restart.
- Creation semantics for regular files, directories, symlinks and special files;
  group inheritance must follow the public Darwin contract.
- Correct errors for missing paths, invalid descriptors, denied changes,
  unsupported storage and malformed metadata. A failing mutation must not report
  success or partly update the public state.
- Protection against guest xattr APIs forging or deleting internal ownership
  records. Host access by the prefix owner remains a separate boundary.
- Consistent handling of read-only lower objects, writable upper objects and
  `/Volumes/SystemRoot` objects. A host root-owned file outside the guest cannot
  acquire guest-root accessibility merely because it has the same numeric ID.

The [Linux OverlayFS documentation](https://docs.kernel.org/filesystems/overlayfs.html)
explains why native upper-directory metadata replaces lower metadata. A global
mapping from the invoking host UID to guest root would also relabel ordinary
user-created files and is not a valid substitute for object state.

## Reuse candidates, not a selected backend

Existing container filesystem components are worth testing before introducing
new persistent storage. The
[`fuse-overlayfs` manual](https://github.com/containers/fuse-overlayfs/blob/main/fuse-overlayfs.1.md)
documents dynamic UID/GID mappings; the
[`containers/storage` configuration reference](https://github.com/containers/storage/blob/main/docs/containers-storage.conf.5.md)
documents storing logical ownership/mode in `user.containers.override_stat`
when using a matching mount program. Darling already has a fuse-overlayfs mount
route, so this is a concrete reuse candidate.

However, neither a mount option nor a new xattr format automatically supplies
Darling's process-specific guest credentials to filesystem permission checks.
The host still sees the invoking native user. An evaluation must test metadata,
creation, copy-up, changes and access decisions, including the host boundary,
before selecting that route. A `squash_to_root` mapping would erase distinct
owners and cannot satisfy the ownership regression.

A private `user.*` xattr alone also has limits. The
[Linux xattr manual](https://man7.org/linux/man-pages/man7/xattr.7.html)
documents atomic whole-value updates, read/write permission requirements, and
support only on regular files and directories. Symlink ownership, unreadable
files, filesystems without xattr support and internal-record exposure need an
explicit solution. A path-indexed database is not an automatic fallback: hard
links, rename, inode reuse and open-but-unlinked descriptors must still work.

No metadata backend is implemented by this branch. Choosing a backend before
those tests would lock the rest of the series to an unqualified assumption.

The subsequent [backend evaluation](FILESYSTEM-BACKEND.md) pins the inspected
fuse-overlayfs source and identifies why its native credential checks cannot
serve as guest authorization. The [object-lifecycle contract](file-identity/README.md)
adds an independent ordinary-user regression for descriptor/path agreement,
links, rename, chmod, unlink, name reuse and rejected ownership changes.

## Trusted executable transition

[Apple's public execve contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html)
preserves real IDs, applies executable set-ID metadata to effective IDs and then
records effective IDs as saved IDs. The
[`issetugid` contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/issetugid.2.html)
also exposes privilege-transition state to libraries.

The integration design should bind a credential transition to the actual opened
executable object and commit it only at successful managed exec. A pathname
looked up twice or UID/mode values supplied by a client are insufficient: the
executable could have been replaced, and the server needs authoritative state.
Failed exec must leave all credentials unchanged. Fork inheritance and audit
tokens must observe a coherent snapshot.

Set-ID activation additionally needs loader-environment handling, native-child
behavior, script/interpreter rules, mount restrictions and executable replacement
races reviewed and tested. The existing checkout/checkin lifecycle provides a
place to coordinate the transition; it is not evidence that those requirements
already work. See [CREDENTIALS.md](CREDENTIALS.md) for the credential side.

## New diagnostic matrix and remaining gates

[contracts/README.md](contracts/README.md) describes four CTest-discoverable
set-ID/access cases. They run without the old sudo bootstrap and assert both
guest behavior and unchanged native host authority. The tests record concrete
failures before a backend or set-ID implementation is chosen.

The following still need to be added or activated alongside their implementation:

| Area | Required evidence |
|---|---|
| Shared ownership | Existing 168-check stat/getattrlist matrix plus hard links, descriptors, rename, unlink, copy-up, creation, chown errors and restart |
| Prefix initialization | Fresh-prefix startup and old-prefix upgrade, including launchd ownership guards and user-created content |
| Guest access | Owner/group/other cases, path search, real-ID access versus effective-ID open, and writable descriptor behavior |
| Process state | Full real/effective/saved IDs, supplementary groups, concurrent threads, fork and successful/failed exec |
| Set-ID execution | Executable identity races, loader environment, non-set-ID controls, scripts, native children and unsupported mount cases |
| Authentication and policy | Unmodified upstream sudo policy parsing, authorized and denied commands, actual authentication success/failure, terminal behavior and target command execution |

A green build or host CTest run cannot replace a fresh guest boot and the
end-to-end sudo checks. The previously rejected four-assignment native stat
patch remains withdrawn.

## Provenance

The design follows the linked public API manuals and filesystem documentation,
the project's existing source, and the recorded before/after CI experiment.
External container documentation identifies reuse candidates; no external
implementation is copied or imported here. No restricted Apple source or Apple
binary disassembly was used.
