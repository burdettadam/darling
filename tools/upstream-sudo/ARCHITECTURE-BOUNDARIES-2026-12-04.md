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
  The Composefs comparison observed reused mount IDs and identical opaque FIDs
  across distinct images. Scope object keys to the validated image, explicit
  guest policy and logical volume/generation. A live mount ID is not a persistent
  generation identifier. The authority join now verifies stale cross-generation
  key refusal; preserve it in every later handoff.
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
The [Composefs responsibility comparison](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
now passes its separate native profile: image-local identity, strict integrity,
source-FD mounting, attached-mount live GC and the plain-EROFS control. The
subsequent [Composefs authority join](COMPOSEFS-AUTHORITY-RESULTS-2026-12-04.md)
passes its separate two-image Linux profile: explicit guest permission denial,
actual repeated-FID isolation, alternate policy over the same image and retained
open-description lifetime. It uses the pinned upstream repository, image, mount
and collection mechanisms. It does not inherit the older writable
OverlayFS profile's qualification. Keep the passing plain-EROFS control and
explicit guest-policy/object boundaries; keep the supported format/version and
integrity parameters explicit.

Prefer SQLite for eventual production mutable metadata persistence. Its
database transaction does not include native filesystem mutations; preserve
interruption refusal until reconciliation/recovery is deliberately designed.
The measured Composefs route supplies the prospective immutable repository;
avoid building a second CAS or collector. Revisit a broader deployment framework
such as libostree only for concrete requirements outside that route. Use an
established authenticated-update implementation such as TUF when distribution
enters scope. These choices are independent of the next read-only guest slice.

## Evidence and next joins

An inert Linux executable can test native mapping and descriptor retirement,
but cannot qualify Darwin exec. A mounted native fixture cannot qualify guest
authorization, saved-ID behavior or unchanged upstream sudo.

With both immutable authority joins qualified in their fixed component profiles,
the private path-based Composefs capture/drop adapter now passes its own native
profile: 273 assertions, final ordinary IDs, one retained root, restored signal
mask and terminal wrong-image refusal. Its exact source and receipts are in the
[authority and capture/drop results](COMPOSEFS-AUTHORITY-RESULTS-2026-12-04.md).
The earlier capture-before-ID-change fixture remains separate evidence.

The [startup continuation](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md) implements the
dormant typed owner and its parent-only validation before Server workers/socket
startup. Its fixed native fixture keeps one selected generation in the existing
instance mount namespace while a launchd-like ordinary child waits. The helper
is reaped and temporary source descriptors close before capture. That earlier
fixture's independent observer gated capture on the source-FD trace and measured image lock, registered
image and payload retention through process and namespace-reference retirement.
The corrected native profile passes all five lifecycle cases and required
fixture retirement. The linked report preserves both earlier failed attempts
and the exact successful source and receipts.

The [source-FD continuation](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md) adds and
requires an opt-in policy in the exact pinned upstream dependency. It preserves
the original image descriptor and returns rejected EROFS source-FD calls before
mount creation or a proc-path retry. The native run verifies exact injected
`EINVAL`, `EOPNOTSUPP` and `EIO`, descriptor and image-lock retirement, and all five
existing lifetimes with the strict helper. The full upstream-plus-patch inventory
and Cargo path resolution are bound to the executed binary.

The [protected coordinator continuation](COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md)
implements the fixed helper, protected ancestry/code ownership and waiting-child
handoff at the actual parent-only startup point. It executes a separately bound
static helper with a digest and two directory descriptors, requires strict
acknowledgment and retirement, then invokes the existing capture/drop owner.
The complete native profile now passes all eleven lifecycle cases and all five
component joins, including required cleanup, strict source-FD refusals and
selected-image GC lifetime. Source, helper, consumer and transport bindings are
verified. Both earlier build/fixture failures remain preserved. The successful
coordinator lifecycle is atomic and untraced; source-FD syscall evidence comes
from the separate dedicated-helper refusal controls. Trusted policy/image
selection and production admission remain absent.

Namespace lifetime extends through the last process
or external reference; closing the authority root alone is not an early-GC grant.
A second namespace transition would require preserving or rebinding existing
mount identity provenance. A persistent privileged supervisor needs a concrete
retirement requirement. Neither follows from the component fixture.

The populated typed transfer remains a Linux fixture, without full Server or
actual launchd construction. The new fixture retains the actual startup directory
pair and performs main's `MS_SLAVE | MS_REC` operation, but its outer supervisor
first makes the test mounts recursively private. This does not qualify a live
shared-master/slave topology. Capture has already
hashed regular payloads; the post-GC read proves reopening without a retained
data FD, not first-ever access or full-image scale. Production startup and one
authenticated guest open/read route remain separate joins; development handles
are not a guest FD ABI. Darwin exec remains a later join. Keep writable OverlayFS
identity/copy-up work as a separate comparison.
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
