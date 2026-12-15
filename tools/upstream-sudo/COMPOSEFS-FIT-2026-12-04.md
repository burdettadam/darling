# Composefs fit after the EROFS authority join

4 December 2026, America/Denver. Read-only architecture and pinned-source
investigation; no Composefs native qualification is claimed.

**Follow-up:** the user-authorized
[native responsibility comparison](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
has now completed at root `8a1dc9e1269e57ef82175270bcb02c698be31890`.
All five gates passed on the fixed Linux 7.3 VM. This document retains the
pre-experiment assessment; use the results report for measured storage, actual
GC/integrity behavior and the required generation-scoped identity binding.

## Decision

**Evaluate Composefs now, before fixing the image-store and startup-mount design.**
Use the passing plain-EROFS implementation as the control. Composefs is a credible
way to adopt shared image content, verified reads and repository lifetime
mechanisms instead of extending custom code for those responsibilities. It must
preserve the existing guest-policy, object-identity and confinement boundaries
before becoming a supported backing.

The [EROFS authority checkpoint](EROFS-AUTHORITY-RESULTS-2026-12-04.md) remains the
completed implementation: root `c7e93bc14734533b999d3bd2baec26f1147a1db1`, server
`133749c3c826f4f7bf3ecfb66e77ad9553aa4e34`, with actual Linux 7.3 results. This
assessment changes the priority of the next comparison; it changes none of those
94 tested inputs and does not activate a different filesystem.

## Current upstream basis

The project identifies **composefs-rs** as its primary reference implementation,
succeeding the C implementation. The release checked here is **v0.10.1**, published
1 December 2026, at commit `9e20e108876790b34500e24607a76ff2e5377fc5`.
The repository format is declared stable from 0.8, including generated V1 EROFS
images; the Rust and Varlink interfaces are explicitly not declared stable.
That supports a pinned upstream tool or small investigation adapter, with a narrow
boundary, before embedding an evolving API into the server.
Sources: [project](https://github.com/composefs/composefs-rs),
[release](https://github.com/composefs/composefs-rs/releases/tag/v0.10.1),
[repository format](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/repository_format.rs),
[API status](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/lib.rs).

Composefs combines EROFS metadata with content-addressed file objects and an
OverlayFS view. Small files may remain inline; larger payloads can be shared
across images and their page cache. Optional fs-verity supplies verified reads.
This is a composition of existing kernel mechanisms, not a replacement kernel
filesystem. See the [upstream design](https://github.com/composefs/composefs-rs).

## Where it fits

| Responsibility | Current direction | Composefs contribution or retained boundary |
| --- | --- | --- |
| Archive/resource installation | Libarchive and the shared installer | Retain them; archive mechanics and producer selection still have their own job |
| Installed guest UID/GID/mode | Explicit producer declarations | Retain the declarations and bind them to the selected composed objects |
| Immutable native representation | One EROFS image | EROFS metadata plus shared payload objects, exposed through OverlayFS |
| Guest paths, permissions and open descriptions | Existing Darling authority | Reuse the same implementation; Composefs does not authenticate a Darwin caller |
| Content reuse between generations | Not a production repository yet | Candidate upstream content store and reference/GC mechanisms |
| Ongoing read integrity | Not qualified by the readonly-image test | Candidate fs-verity enforcement, anchored in independently trusted selection |
| Startup and shutdown | Dormant capture/drop pieces | Still requires an owner for namespaces, mounting, confinement and retirement |
| Writable guest data | Separate OverlayFS/record work | Requires its own copy-up, identity, permission and persistence qualification |

Proposed division of responsibilities:

```mermaid
flowchart TB
    P["Producer declarations"] --> G["Explicit guest policy"]
    P --> M["EROFS native metadata"]
    M --> O["Composefs OverlayFS view"]
    B["Shared verified content"] --> O
    O --> A["Existing Darling authority"]
    G --> A
    C["Authenticated guest caller"] --> A
    A --> R["Existing paths and open descriptions"]
```

The Composefs branch and authenticated guest attachment in this diagram are
proposed joins. The current successful fixture uses plain EROFS and bounded
Process/Thread scaffolding.

The strongest reason to investigate now is timing: shared image storage,
continuous verification and reference retirement are still ahead of us. A
standard implementation could remove future custom work before that work
becomes a permanent compatibility obligation. The benefit should be measured
with multiple generations; a tiny single-image fixture cannot establish useful
storage or update savings. If read integrity is the only needed improvement,
a plain EROFS image protected by fs-verity is a useful simpler comparison too;
that combination has not been qualified here.

## Assumptions that must be tested again

### The mounted object type and identity change

Pinned `composefs_fsmount()` builds an OverlayFS view using `metacopy=on` and
`redirect_dir=on`, with EROFS supplying metadata and separate data directories.
Our current `ErofsGeneration` deliberately accepts actual EROFS; it cannot accept
this merged mount unchanged. The earlier indexed OverlayFS recipe used
`metacopy=off`. This is a changed profile, not evidence that index itself is
categorically incompatible. Linux permits metadata, object identity and payload
data to come from different layers. We therefore need actual identity-only FID,
alias and remount observations on the composed view.
Sources: [pinned mount implementation](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/mount.rs),
[Linux OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html).

Content deduplication must preserve separate guest objects that happen to have
equal bytes. The existing true-hardlink pair and independent equal-byte file
are useful controls. Their guest metadata must remain selected policy, independent
of the native projection and content-store inode metadata. Any eventual composed
backing needs a distinct closed typed binding while reusing shared authority and
path behavior; loosening the EROFS type to accept arbitrary mounts would erase
its meaning.

### Verified contents need independently trusted selection

For this investigation, require explicit secure repository policy, an
independently selected expected image fs-verity digest and required content
verity. In the pinned source, `Repository::set_integrity_policy` plus
`mount_digest` supplies that explicit route. Automatic policy detection trusts
repository metadata, and generic named references do not by themselves establish
our independently chosen image identity. `VerityRequirement::Try` is a different,
best-effort policy. A test must refuse attempted downgrade to unverified access.
Source: [pinned repository implementation](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/repository.rs).

An fs-verity digest hashes a descriptor that includes the Merkle-tree root;
it is not the raw whole-file SHA-256 already stored in our selection type.
Keep those identifiers distinct and pin algorithm/block-size parameters.
fs-verity verifies data on use, including mmap reads, but the trusted expected
root and distribution/rollback policy remain separate responsibilities.
Source: [Linux fs-verity](https://docs.kernel.org/filesystems/fsverity.html).

### Mount and garbage-collection lifetime are a real upstream mechanism

In v0.10.1, the image is shared-flocked before source-FD mounting. The mount keeps
that file description and its lock alive. Repository GC treats locked registered
images as roots and retains their referenced objects. An open repository handle
also excludes GC with its shared repository lock. This is a substantive mechanism
to adopt and validate, rather than duplicate.
Sources: [mount.rs](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/mount.rs)
and [repository.rs](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/repository.rs).

A generic root FD is not automatically a lifetime guarantee for every lazily
opened CAS object. The actual source-FD path, registered image accounting and
upstream GC protocol must remain intact. The current mount code also has a
runtime source-FD-to-proc-path compatibility fallback. Its `pre-6.15` and `rhel9`
compatibility paths are separately controlled by build features. The investigation
must record the build features, observe the selected path and require the intended
final readonly/nosuid/nodev attributes.
Source: [pinned compatibility implementation](https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/mountcompat.rs)
and `mount.rs` above.

## Bounded next investigation

1. **Use the existing Linux 7.3 VM and plain-EROFS control.** Pin the release,
   source commit, V1 image format and integrity parameters. Check actual kernel
   and backing-filesystem fs-verity/OverlayFS capability; the release number
   alone does not prove support. Keep existing cost and execution boundaries.

2. **Create two generations from the same authored projection.** Include a
   shared external payload, an A-only payload, the real hardlink pair,
   independent equal bytes, guest mode-zero policy and literal links. Make the
   external payloads large enough to exercise object storage rather than only
   inline EROFS contents. Record input membership and exact expected semantics.

3. **Measure the composed identity and access profile.** Capture actual FIDs
   before designing a typed constructor. Check aliases, independent equal bytes,
   private-path and same-UID sibling denial, lazy reads and mmap, descriptor use,
   selected image identity and normal retirement. Use existing guest permission
   and open-description mechanisms for the subsequent join.

4. **Exercise strict integrity and live GC.** Refuse a wrong image digest,
   missing/unverified or substituted data objects, and repository-policy
   downgrade. Mount A, close userspace repository/image handles, remove A's
   mutable ref through supported operations, and run GC separately. An A-only
   external file never previously opened must still be readable. After releasing
   A's mount/root/open-description lifetime, A-only content should be collectible
   while B/shared content remains. Preserve registered image accounting; do not
   mask the test with a long-lived userspace repository lock or preopened blobs.

5. **Compare value before adoption.** Measure bytes stored for both generations,
   changed-generation cost, mounting cost and retained resources. Adopt only if
   identity/access/retirement controls pass and the storage, integrity or reduced
   maintenance work justifies the new contract. Writable upper/copy-up tests
   remain a separate next profile, with no inherited qualification.

## Development ordering

Complete and retain the current EROFS authority checkpoint. Perform this Composefs
comparison before freezing the startup owner's backing-specific responsibilities
or adding a custom content store. The next coherent implementation remains a
dormant startup owner plus a capture/drop transaction that preserves confinement
through effective/filesystem ID changes. Composefs can supply storage and mount
mechanisms, but cannot make that transaction or authenticated guest attachment
correct by itself. Libarchive, shared Darling authority and all existing
qualification boundaries remain in place.
