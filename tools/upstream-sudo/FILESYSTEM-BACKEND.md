# Ownership backend evaluation

## Decision

Retain the invoking user's native credentials and implement guest file authority
at a broker that obtains process credentials from darlingserver. A mount-wide UID
mapping alone is insufficient. Do not activate a new public ownership report
until queries, mutations and access decisions share this authority.

Reuse the existing overlay machinery for storage where possible. Stock
fuse-overlayfs is a candidate for storage and copy-up, but it is not a complete
guest authorization backend. No production backend or persistent metadata format
is selected or enabled by this branch. The new
[file object lifecycle contract](file-identity/README.md) is the first reusable
test for evaluating that choice.

## What the source establishes

The reviewed fuse-overlayfs source is
[`9afb0e41dae1d5ea782ff1aa2806729f746d60fc`](https://github.com/containers/fuse-overlayfs/tree/9afb0e41dae1d5ea782ff1aa2806729f746d60fc).
Its package declares GPL-2.0-or-later. It was inspected for behavior; none of its
implementation or test fixtures is copied into Darling.

| Candidate | Evidence | Consequence |
|---|---|---|
| Dynamic UID/GID mapping | The [manual](https://github.com/containers/fuse-overlayfs/blob/9afb0e41dae1d5ea782ff1aa2806729f746d60fc/fuse-overlayfs.1.md) describes mount-wide ID translations; [creation operations](https://github.com/containers/fuse-overlayfs/blob/9afb0e41dae1d5ea782ff1aa2806729f746d60fc/src/overlay.rs) receive request UID/GID from FUSE. | Two guest processes sharing a native UID are not two distinguishable permission principals. Squashing to root also discards distinct object owners. |
| Kernel FUSE permission checks | [Option setup](https://github.com/containers/fuse-overlayfs/blob/9afb0e41dae1d5ea782ff1aa2806729f746d60fc/src/config.rs) enables `default_permissions`; its `access` handler relies on that checking. The [kernel documentation](https://docs.kernel.org/filesystems/fuse/fuse.html) describes that option. | Linux credentials govern those checks. Enabling an ownership xattr does not convey darlingserver's effective or real guest identity. |
| Ownership/mode xattrs | [Layer detection](https://github.com/containers/fuse-overlayfs/blob/9afb0e41dae1d5ea782ff1aa2806729f746d60fc/src/direct.rs), [copy-up](https://github.com/containers/fuse-overlayfs/blob/9afb0e41dae1d5ea782ff1aa2806729f746d60fc/src/copyup.rs) and the [container storage configuration](https://github.com/containers/storage/blob/main/docs/containers-storage.conf.5.md) provide an existing metadata representation with separate backing permissions. | This can preserve logical metadata while the native owner manages backing regular files/directories. It does not independently solve authorization, symlink metadata or old-prefix migration. |
| Private `user.*` attributes | The [Linux xattr manual](https://man7.org/linux/man-pages/man7/xattr.7.html) restricts these attributes to regular files and directories and applies native read/write checks. | A private xattr on every native object is not a general solution. Unreadable backing objects and symlinks need an explicit design. |

Darling's pinned
[`mountFuseOverlayfs`](https://github.com/darlinghq/darlingserver/blob/b116ade177273bb4edbf8d717cd234a8b87d1191/src/darlingserver.cpp)
already starts fuse-overlayfs as native root during mount setup. The server and
guest then drop to the invoking native user. Retaining that existing daemon does
not automatically make its authorization suitable for guest IDs. Any proposed
credential bridge must be reviewed as a change to that privileged boundary.

There is also a source/version distinction: the inspected fuse-overlayfs tree
declares version 2.0.0 and uses Rust. The distribution package on a CI runner may
be an older implementation. An eventual mounted-backend test must record the
actual executable version/hash and its source pin. A passing source inspection
is not a claim about that installed package.

## Required broker interface

These are design requirements, not implemented RPCs:

1. Resolve an operation against pinned directory/file descriptors and a known
   mount domain. Classify guest-managed versus native-host objects from that
   resolution, not a user-supplied owner or a textual path prefix.
2. Obtain one server-authoritative credential snapshot for the operation. Normal
   opens use effective identity; `access` uses its documented real-identity
   policy. Supplementary groups and path-component search checks belong here.
3. Keep metadata and access decisions attached to the same object, including
   hard links, rename, open-but-unlinked descriptors and copy-up. An inode-number
   map without generation/lifetime handling or a pathname database is insufficient.
4. Perform the authorized operation through that same descriptor resolution.
   Separate client `stat` and `open` requests cannot establish race-free authority.
   Do not send a client-supplied complete credential/ownership tuple as proof.
5. Preserve Linux access restrictions for native-host objects. Guest root may
   administer the guest image and prefix; it gains no authority over arbitrary
   host-root files through `/Volumes/SystemRoot`.

If a FUSE bridge is chosen, it must also prove which guest thread issued a
request, how credentials remain consistent with it, and how filesystem requests
from the server avoid a reentrant dependency on the same server request loop.
Kernel permission caching cannot retain a result across virtual credential
changes without an invalidation protocol.

## Required storage and migration experiments

Before choosing a metadata format, run the existing stat/getattrlist matrix and
the new object-lifecycle case against the mounted candidate. Add regular-file,
directory and symlink ownership mutation; lower-to-upper copy-up; restart; and
internal-xattr visibility/tampering cases. Keep guest creation and trusted image
installation separate: an existing user file with a system-looking pathname must
not be relabeled as guest root.

No FUSE mount was run in this executor: `/dev/fuse` is unavailable. The same
cost-limited public runner used for fork CI can host a separate disposable
backend experiment. It must use a private mount namespace and leave failures as
failures. Until that evidence and a credential bridge exist, switching stat to
native ownership or forcing all ownership to root remains rejected.
