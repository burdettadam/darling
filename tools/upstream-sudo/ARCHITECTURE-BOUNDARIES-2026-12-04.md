# Architecture boundaries following the storage audit

4 December 2026, America/Denver. The user approved the EROFS investigation and
asked that the audit's boundaries govern subsequent development. This records
that direction; it is neither production activation nor upstream approval.
The audit baseline was root 856d80a07849f8b0615cc91b8f05851219f880c7 and server
6cf95cf0b66e6ffee2af93402a830cd52e6af8b0.

## Responsibilities to preserve

- Producers author one resource selection and explicit guest UID/GID/mode.
  Libarchive owns archive mechanics; the shared adapter verifies membership
  and supplies an independently chosen native installation projection.
- Guest credentials and filesystem decisions stay in the shared Darling
  authority and existing syscall/path layers. Linux UID mappings, package
  metadata, an image filesystem and FUSE request credentials cannot replace
  the authenticated guest caller and its real/effective/saved IDs and groups.
- Published, selected and runtime-admitted images remain distinct states.
  A generated archive or catalog is not an admission capability.
- Guest root does not grant access to arbitrary native host-root objects.
  Any backing made readable for the ordinary server must remain unreachable
  to an ordinary sibling or guest without the intended retained capability.
  Current server/launchd startup does not create separate mount namespaces
  automatically; protecting a new view needs an explicit confinement design.
- Permissions, paths, aliases and open descriptions must agree about the same
  resolved object. Preserve grants and object lifetime across existing open
  descriptions; a new path open and a read through an existing grant differ.
- Content deduplication must not turn independent equal-content guest files
  into aliases. Preserve explicit hardlink groups and literal symlinks.
- Native file handles establish object identity, not read or reopen authority.
  Do not replace a refused required handle with an inode-number fallback.
- Image integrity, trusted selection and access authorization are separate.
  A read-only filesystem and a measured digest do not provide authenticated
  distribution or continuous verification against privileged backing writes.
- A production capture/drop transaction must preserve confinement through the
  transition, including effective/filesystem ID changes that can reset native
  dumpability. Observing an ordinary nondumpable process after capture and drop
  does not qualify the interval before that observation.

## Storage direction

Keep libarchive and the established kernel OverlayFS direction. Compare a
standard immutable image before expanding per-entry retained descriptors and
whole-file hashing on bounded reads into a general runtime strategy.
The comparison may retain the existing directory backing if that is simpler.

The [first investigation](EROFS-BACKING-RESULTS-2026-12-04.md) established
lazy native access through one retained root descriptor for the separate
readable directory projection. That projection is not a read-only filesystem.
The fixed direct-source-FD EROFS mount was refused on the approved Linux 7.0
runner before mounted checks; file-backed support alone did not imply support
for that newer parameter type. The user-authorized
[Linux 7.3 VM continuation](EROFS-LINUX73-RESULTS-2026-12-04.md) then passed the
unchanged native source-FD, access, identity and same-image remount profile, with
all outer validation and cleanup checks passing. It used the existing public
runner and no new paid infrastructure. The subsequent
[typed EROFS authority join](EROFS-AUTHORITY-RESULTS-2026-12-04.md) passed its actual
Linux 7.3 component run: fresh FID bindings to explicit policy, shared authority,
paths and open descriptions, constant idle root-FD use, readonly refusal and
permanent withdrawal after confinement loss. Keep support conditional on the
exact measured capability profile and keep image format separate from native
permissions. Retain the directory control. Neither backing is admitted by these
results.

The first [EROFS investigation](erofs-backing/README.md) separates permission
projection from filesystem format using three controls: the production private
directory, a fixed readable native projection under protected ancestry, and an
EROFS image of that projection. It is an isolated read-only native comparison.
The existing private-tree reader and publisher retain their ext4/type/permission
checks. Converting a tree to EROFS creates new native objects. The new typed
investigation capture validates a fresh image/guest-policy/object binding using
the shared policy reader; it does not reuse the private tree's native identities
or supply a production selector.

The existing 27-result indexed-FID OverlayFS profile stays unchanged:

    index=on,nfs_export=off,uuid=on,metacopy=off,redirect_dir=on,xino=on

A changed lower filesystem needs a separate identity/copy-up comparison.
The readable immutable fixture does not establish writable native permissions.
The [current Composefs assessment](COMPOSEFS-FIT-2026-12-04.md) recommends it as
the next bounded comparison before fixing startup backing and repository design.
It does not inherit this profile's qualification. Require a concrete reduction
in custom code and a supported format/version policy before adoption; retain the
passing plain-EROFS control and explicit guest-policy/object boundaries.

Prefer SQLite for eventual production mutable metadata persistence. Its
database transaction does not include native filesystem mutations; preserve
interruption refusal until reconciliation/recovery is deliberately designed.
Evaluate libostree before extending a custom image repository. Use an
established authenticated-update implementation such as TUF when distribution
enters scope. These choices are independent of the next read-only guest slice.

## Evidence and next joins

An inert Linux executable can test native mapping and descriptor retirement,
but cannot qualify Darwin exec. A mounted native fixture cannot qualify guest
authorization, saved-ID behavior or unchanged upstream sudo.

With the readonly component join implemented, the next coherent increment is a
dormant startup owner plus a private EROFS capture/drop adapter using the
existing transition sequencing. It must own source-FD mounting, private exposure,
image protection, confinement and mount retirement together. Then place a typed
handoff before Server workers/socket startup and connect one authenticated guest
open/read route; the current development handles are not a guest FD ABI. Darwin
exec remains a later join. Keep EROFS-backed OverlayFS identity/copy-up work as a
separate comparison.
Retain exact source and mount profiles and preserve failures. Keep experiments
bounded on the public fork's existing approved GitHub runner, with ordinary
actors independently observed after native privilege drop. No production
selection, new persistent format or guest privilege transition follows from
an experiment's passing status alone.

Public mechanisms considered in the audit:

- https://libarchive.org/
- https://docs.kernel.org/filesystems/erofs.html
- https://docs.kernel.org/filesystems/overlayfs.html
- https://docs.kernel.org/filesystems/fsverity.html
- https://github.com/composefs/composefs-rs
- https://sqlite.org/atomiccommit.html
- https://ostreedev.github.io/ostree/introduction/
- https://theupdateframework.io/docs/overview/
