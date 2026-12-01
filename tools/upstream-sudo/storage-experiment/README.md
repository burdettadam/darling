# Disposable storage experiment

This standalone Linux fixture evaluates whether stock fuse-overlayfs can provide
the object and metadata storage needed by the
[filesystem backend requirements](../FILESYSTEM-BACKEND.md). It does not implement
guest authorization, modify Darling, or choose a production storage format. A
successful result would still leave the credential broker and trusted image
installation unresolved. A failing result remains a failing CTest.

[First mounted observations](OBSERVATIONS.md) record the exact distribution
binary, original fixture source, failures and preserved native access boundary.

## Three independent lanes

| CTest | Storage | Purpose |
|---|---|---|
| `sudo-storage.native` | Ordinary unmounted temporary directory | Positive control for fixture logic and object lifetime; no root or FUSE required. |
| `sudo-storage.default` | Fresh lower/upper/work directories with default fuse-overlayfs metadata | Observe native ownership, hard links, copy-up and persistence. |
| `sudo-storage.override-stat` | Another fresh tree, `xattr_permissions=2`, independently prepared `user.containers.override_stat` records | Evaluate separate logical metadata and backing permissions, including exposure through generic xattr calls. |

The native lane uses its current UID/GID. Its chown calls therefore exercise
same-owner success, not arbitrary ownership changes. Mounted lanes use the
runner's existing native sudo access solely for isolated setup and fixture
mutations: regular files/directories change to UID 501/GID 20 and symlinks to
UID 502/GID 21. These are storage inputs, not claimed Darwin credentials or an
authorization decision. No Darling process or native host identity is changed.

Each mounted lane runs in a new mount namespace with private propagation. Its
foreground daemon is a tracked child, with bounded waits and termination. Normal
unmount is verified and the child is reaped before deleting the private tree.
There is no lazy-unmount success, broad process killing, host fuse.conf change,
or mount outside that tree. If cleanup cannot be verified, the lane fails and
retains the tree for disposal with the hosted runner. A hard outer timeout also
bounds the namespace process group. The two mounts share no fixture state.

## Assertions and interpretation

The fixture creates two pairs of lower hard links. One pair keeps a descriptor
open while chown/chmod causes copy-up, links are added and renamed, all names are
removed, and the original pathname is reused. Stat/fstat identity, link counts,
ownership and contents must refer to one object throughout that lifetime. The
other pair survives an unmount and a new daemon process; metadata, data, alias
identity and whiteouts must persist. A directory and a symlink undergo ownership
changes and rename. Distinct symlink and target owners catch accidental symlink
following in mounted lanes. Restart does not require inode numbers to remain
identical across mounts, only agreement between aliases in the new mount.

These are requirements for the proposed Darling backend. Some overlay
implementations deliberately provide weaker lower-hard-link or open-descriptor
semantics. A failure identifies a gap to account for before reuse; it is not a
claim that the external filesystem violates its own documented contract.

In the override lane, regular files and directories initially belong to the
native runner and have native `0600`/`0700` backing modes. Xattrs separately
describe logical ownership and modes. Symlinks receive no invented xattr
representation: Linux does not support `user.*` attributes on symlinks. After
each unmount the fixture records actual upper owners/modes/xattrs and requires
copied-up regular files/directories to remain manageable by the native runner.
Symlink backing ownership is recorded without claiming that problem is solved.
All backing inspection happens while unmounted; no lower-layer object is
modified while its overlay is mounted.

The ordinary native runner, with supplementary groups cleared, also probes:

- A logical root-owned `0400` file in the merged view must remain unreadable by
  that native user. This confirms the existing native DAC boundary and records
  why a guest-root credential bridge is still needed. No `default_permissions`
  removal or allow-all permission handler is used.
- In the override lane the native runner must be able to read that file's raw
  prepared backing object. The default lane expects native denial there too.
- A separate native-root-owned `0400` file outside the managed lower/upper tree
  must remain unreadable. Its parent is traversable, so denial is at the file.
- The override record must not be exposed or writable/removable through ordinary
  merged-view xattr operations. Separate world-writable logical probe files keep
  one successful metadata forge from masking another operation's result. A
  visible or mutable record fails the candidate's private-metadata requirement.

## Run and provenance

```sh
cmake -S tools/upstream-sudo/storage-experiment -B /tmp/sudo-storage-build
cmake --build /tmp/sudo-storage-build
cd /tmp/sudo-storage-build
ctest -R sudo-storage.native --verbose
# On a disposable Linux runner with /dev/fuse and existing sudo access:
ctest --verbose --output-on-failure --parallel 1
```

All tests are CTest discoverable. An absent `/dev/fuse`, unsupported option or
missing dependency fails the mounted lane; none is converted into a skip/pass.
Each fixture process is limited to 90 seconds, each mounted lane has a 250-second
outer limit, and CTest has a 300-second limit per lane. CTest runs both mounted
configurations even if one fails.

The fork-only workflow is restricted to public `burdettadam/darling`, branch
`feature/sudo-storage-experiment`, standard `ubuntu-26.04`, the existing
`ci-approval` environment and a 15-minute job. It reuses installed distribution
packages where available and records dpkg binary/source names and versions, apt
origin, the resolved executable SHA-256, version output, kernel, native IDs and
actual mount options. It does not upload caches or artifacts. Publication and
execution are separate review steps; adding this fixture does not claim a
mounted result. `/dev/fuse` is absent in the development executor.

The fixture and supervisor were written independently from public contracts. No
external implementation or test fixture was copied, and no restricted Apple
material was used. Relevant public sources are:

- [Linux FUSE documentation](https://docs.kernel.org/filesystems/fuse/fuse.html)
  for native `default_permissions` and `allow_other` behavior.
- [Linux overlay documentation](https://docs.kernel.org/filesystems/overlayfs.html)
  for copy-up, hard-link caveats, inode reporting and the prohibition on modifying
  backing layers while mounted.
- [Linux xattr manual](https://man7.org/linux/man-pages/man7/xattr.7.html) for
  supported object types and native access checks.
- [Container storage configuration](https://github.com/containers/storage/blob/main/docs/containers-storage.conf.5.md)
  for the separate ownership/mode record; the actual distribution package is the
  executable under test, not the inspected
  [fuse-overlayfs `9afb0e4` source tree](https://github.com/containers/fuse-overlayfs/tree/9afb0e41dae1d5ea782ff1aa2806729f746d60fc).
