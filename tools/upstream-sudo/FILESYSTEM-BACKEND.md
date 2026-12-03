# Ownership backend evaluation

## Decision

Retain the invoking user's native credentials and implement guest file authority
through the existing shared libsystem_kernel and vchroot operation paths, using
a common metadata/object interface and credentials obtained from darlingserver.
This requirement does not select a new daemon or duplicate the server's process
authority. A mount-wide UID mapping alone is insufficient. Do not activate a new
public ownership report until queries, mutations and access decisions share this
authority. See the current [working architecture](ARCHITECTURE.md).

Continue the next experiment on the existing storage path whose sixth-candidate
selection was `overlayfs`. Ordinary persistence passed across an orderly restart;
copy-up stopped at the trusted lower object's initial guest-owner assertion,
before mutation. Keep that assertion and passing persistence regression intact.
The selection receipt alone does not identify the mounted implementation or
establish copy-up behavior. See [the actual results](SIXTH-CANDIDATE-RESULTS.md).

Stock fuse-overlayfs remains an alternative for a demonstrated storage/copy-up
requirement, not a complete guest authorization backend. No production backend
or persistent metadata format is selected or enabled by this branch. The
[file object lifecycle contract](file-identity/README.md) and
[persistence/copy-up contract](ownership-persistence/README.md) are reusable tests
for evaluating that choice.

## Measured native backing-access capability

The [separate fixed experiment](NATIVE-BACKING-ACCESS-RESULTS-2026-12-02.md)
at root `d6183d1d1288fbda947c9d11813c08fcc0e58a84` completed both native lanes
on ext4, kernel `7.0.0-1020-azure`, with an independently observed ordinary
UID/GID `1001:1001`. The baseline used an unmapped read-only lower clone. The
second lane added a one-entry map on that lower clone only; upper/work ownership
remained ordinary and the merged overlay was not mapped.

| Measured property | Unmapped baseline | Mapped lower |
|---|---|---|
| Root-owned `0400` file and `0700` directory search | Denied | Read/search succeeded |
| Root-owned `0600` file through OverlayFS | Write denied | Copy-up/write/readback succeeded; stopped upper was `1001:1001`, mode `0600` |
| Existing ordinary upper and public controls | Readable | Readable |
| Mode `0000`, another unmapped owner, original lower and restrictive native host control | Denied | Denied |
| Direct write through lower clone | Denied | `EROFS` |
| Original lower and native host inventories | Unchanged | Unchanged |

All 13 baseline and 11 mapped-lane controls passed; the mapped lane observed
all eight feature booleans. Both lifetimes and cleanup completed. This result
demonstrates only the tested owner-permission arrangement. It supplies neither
general native DAC override nor authorization distinguishing guest processes
that share a native identity. The host controls use separate native fixtures,
not actual guest `/Volumes/SystemRoot` routing.

No production mount option, guest owner projection, persistent format or
backend choice changed. This experiment did not test or establish a repair of
the separately measured hard-link divergence, or establish trusted origin,
generations, symlink metadata or migration. Installation-supplied guest metadata
remains the accepted source;
all twelve guest/authority/installation qualification fields in the native
report remain false.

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

## Required shared operation and metadata interface

These are design requirements, not new implemented RPCs or a requirement for a
separate service:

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

No FUSE mount was run in this local executor: `/dev/fuse` is unavailable. The
cost-limited public runner has now exercised ordinary persistence on the
existing selected overlay path; its precise limits are recorded above. Continue
there before introducing another backend. Any further disposable experiment
must preserve the native boundary and leave failures as failures. Until the
shared authority and object contracts pass, switching stat to native ownership
or forcing all ownership to root remains rejected.
