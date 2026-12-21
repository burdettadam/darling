# Composefs responsibility investigation: native results

4 December 2026, America/Denver.

## Decision

**Use pinned composefs-rs as the candidate immutable-image implementation for
the next Darling authority join.** The actual Linux 7.3 comparison passed all
five required gates. Upstream image construction, content sharing, strict
verification, mount composition and mounted-image garbage collection supplied
the required behavior without a Darling implementation of those algorithms.
This is a demonstrated opportunity to avoid prospective management code;
there was no production Darling CAS or collector to remove in this change.

The result supports the next closed, dormant Composefs binding. It does not
activate a production filesystem or transfer guest permissions to Composefs.
SQLite retains its planned role for mutable guest records. Libarchive and the
shared installer retain archive mechanics and producer selection.

The first native attempt passed:

- [Run 47369252062](https://github.com/burdettadam/darling/actions/runs/47369252062),
  job `145167379569`.
- Exact tested root:
  [`8a1dc9e1269e57ef82175270bcb02c698be31890`](https://github.com/burdettadam/darling/commit/8a1dc9e1269e57ef82175270bcb02c698be31890).
- Pinned composefs-rs v0.10.1,
  `9e20e108876790b34500e24607a76ff2e5377fc5`, without optional features.
- Actual guest kernel `7.3.7-070307-generic`; ext4 with fs-verity enabled.
- All 32 native source inputs bound to SHA-256
  `a87ae03cbebb16243120dfc993c918f83db33ee30322ea4dfaf1b7cdefebba80`.
- Actual executed helper SHA-256
  `d77ef13534c8f5b2629d46bff0b77bab963680f35430082edf86153aab93bd26`.

The [evidence index](local-evidence/composefs-2026-12-04/README.md) preserves the
complete decoded job log, source and build bindings, exact guest outputs and
post-run reviews. The previous plain-EROFS authority source/server and its test
branch remain unchanged. Results documentation is outside the 32 frozen inputs.

## What was implemented and run

The isolated [investigation](composefs-backing/README.md) consists of a small
[Rust upstream adapter](composefs-backing/probe/CLI.md), two authored generations,
ordinary native reader/identity controls, disposable integrity negatives, and a
VM wrapper reusing the existing pinned Linux 7.3 setup. It does not link the
production Darling authority or run a Darling guest.

The helper uses upstream directory import with tracked hardlinks, V1 EROFS
image creation, the upstream repository layout and object naming, explicit
secure digest selection, upstream mounting and upstream GC. It has no custom
CAS, image format, mount-composition algorithm or collector. Rust 1.100.1 and the
committed lockfile built the actual helper. The run copied and hash-bound eight
runtime files: the dynamic loader and seven libraries.

Two generations share a deterministic 4 MiB payload and the executable's bytes.
A has an additional 3,149,824-byte payload; B has a 131,072-byte payload. Each
contains a real executable hardlink pair, an independent file with equal
executable bytes, literal symlinks and an explicit guest mode-zero declaration.
Both metadata images are 16,384 bytes. There are three external objects per
image and four distinct external objects across the two images.

The helper measured the actual fs-verity descriptor: SHA-256, version 1,
4096-byte blocks and no salt. The observed OverlayFS view had
`ro,nosuid,nodev,redirect_dir=on,metacopy=on,verity=require`. Traces observed the
EROFS `FSCONFIG_SET_FD` source path for A, A's remount and B, without the proc-path
fallback. The kernel configuration's disabled default metacopy setting did not
prevent the explicitly requested and observed `metacopy=on` mount.

The fixed public runner supplied a disposable KVM VM with two virtual CPUs,
2 GiB RAM, no guest network and no host directory share. The experiment changed
neither the runner host kernel nor production startup. Host, guest and native
execution completed; before/after source, tool and runtime bindings and normal
cleanup passed.

## Native results

| Required gate | Actual result |
| --- | --- |
| Object identity | Identity-only FIDs succeeded for all 11 paths in A, A's remount and B. Close/reopen and same-image remount identities were stable. True hardlinks shared identity; the independent equal-byte file remained distinct. Live FID mount IDs matched opened descriptors. |
| Source-FD mounting | All three positive composed mounts used the intended EROFS source-FD path; no path fallback was accepted. |
| Strict integrity | All five fresh-repository negative cases refused at the required point and were cleaned up. |
| Mounted lifetime and GC | Removing A's reference and running independent upstream GC retained its unopened unique payload while A was mounted. After retirement, GC collected A's image and unique payload while retaining B and shared content. |
| Plain-EROFS control | Both separate EROFS images passed the same ordinary-reader identity controls. |

The native receipt reports `status: completed`, `candidate_status: supported`,
`adoption_eligible: true` and an empty `blocked_gates` array. These names describe
this experiment's required profile, not production admission. See the
[exact native receipt](local-evidence/composefs-2026-12-04/attempt-1/guest/native.json).

Eight ordinary primary actors and eight same-UID siblings were independently
observed and reaped. The primary actors held only standard I/O and one backing
root descriptor at readiness, with UID/GID/filesystem IDs 1001, zero active and
ambient capabilities, no-new-privileges and nondumpability. All 32 sibling
access attempts returned `EACCES`. The
[independent review](local-evidence/composefs-2026-12-04/attempt-1/independent-review.json)
recomputed every gate from the observations and reconciled all compacted command
outputs; its 154 checks passed.

### Content sharing preserved object identity within each image

The executable hardlink pair had matching handles and native link counts of
two. The independent equal-byte executable had a different handle and link
count of one. Both could refer to shared content without becoming the same
native filesystem object. Exact directory membership, native file types, literal symlinks,
sampled bounded reads, mmap and descriptor retirement passed.

**The handles are generation-local.** A and B reused the same numeric mount ID,
and their common paths reused opaque FID bytes. Even A-only and B-only payloads
had equal handle type/bytes despite different contents. Those observations are
compatible with the passing per-image identity test; they prohibit a global
cache keyed only by FID or mount ID.

The next typed object binding must include the validated image selection,
explicit guest-policy identity and logical volume/generation. The expected
fs-verity image digest differs between A and B. A live mount ID is an observation
used to check a descriptor's present mount, not a durable generation identifier.
Add a cross-generation stale-key refusal to the next authority join.

The fixture makes the policy distinction concrete. `private/config` has the
same bytes and native `0444` projection in both images. Its declared guest mode
is `0000`, with owner `999:888` in A and `1000:889` in B. Both ordinary native
actors could read the projection; their `guest_policy_authority_joined` remains false. This
establishes a useful native representation and policy separation. Enforcing
guest denial is the next Darling authority test.

### Upstream GC retained unopened content

The relevant sequence was:

1. An independent helper found no conflicting lock on unmounted A.
2. Upstream mounted A; that helper exited after closing its userspace repository,
   image and mount descriptors.
3. The ordinary actor stopped at readiness with only standard I/O and one root
   directory descriptor. The parent observed those descriptors independently.
   No A-only payload descriptor was open, and the sibling probe had exited.
4. Another helper observed the image lock. The adapter removed only named ref
   `a`; registered image accounting remained intact. A separate invocation of
   upstream GC removed zero objects.
5. A metadata-only presence check found A-only content intact. The actor then
   opened that payload for the first time and read it successfully.
6. After actor retirement, normal unmount and the same-image remount control,
   the final mount retired. The image lock was absent. Upstream GC pruned one
   image and removed two objects totaling 3,166,208 logical bytes: A's metadata
   image and its unique payload. B and shared contents remained usable.

This is evidence for an **attached composed mount plus the retained root
descriptor**, with userspace repository/image handles closed. It does not prove
that a root descriptor alone, after detached/unmounted exposure, is an
independent pin for all future content. The production owner must preserve the
upstream mount/GC lifetime contract.

### Integrity failures were specific

| Fresh negative fixture | Observed refusal |
| --- | --- |
| A-only payload removed | Ordinary open returned `EIO` |
| Same payload bytes replaced by an unverified inode | Missing verity was measured; ordinary open returned `EIO` |
| A payload name replaced with a different valid-verity object | Different verity digest was measured; ordinary open returned `EIO` |
| A's image slot replaced by existing verified image B | Both verification and mounting refused the expected-versus-actual image digest mismatch |
| Repository metadata and image replaced by unverified copies | Explicit downgrade was refused; verification and mounting refused missing image verity |

The image-substitution test could not pass by accidentally mounting B and then
failing to find A's path. Both image cases required selection refusal before
mounting. Payload permission errors were not counted as integrity protection.
The pinned upstream typed missing-verity error has no errno; the receipt retains
that exact reason instead of inventing one.

These cases establish the selected profile's strict verification and substitution
refusal. They do not qualify signed distribution, rollback policy, arbitrary
raw-block corruption after mounting, reboot recovery or all continuous-integrity
failure modes. The wider `continuous_integrity_qualified` field remains false.

## Storage result and its limits

Allocated bytes below count each regular-file inode once. Repository metadata,
images and payload files are included; directory allocation is excluded.

| Stored generations | Separate plain EROFS | Composefs repository |
| --- | ---: | ---: |
| A only | 7,380,992 bytes | 7,483,392 bytes |
| A and B together | 11,743,232 bytes | 7,647,232 bytes |
| Increment to add B while retaining A | 4,362,240 bytes | 163,840 bytes |

For this fixture, Composefs used **100 KiB more** for one generation, then
**4,096,000 fewer bytes (34.9%)** with both generations retained. The added B
cost was **160 KiB rather than 4.16 MiB**, a 96.2% reduction in incremental
allocated storage. Logical totals were 7,524,595 and 11,743,232 bytes respectively
for Composefs and separate images.

This deliberately shared, largely incompressible fixture demonstrates the
mechanism. It is not a whole-Darling size estimate, a network-delta measurement,
or a comparison against every EROFS compression option. The plain control did
not also enable fs-verity. Directory allocation, device-level deduplication,
page-cache reuse and memory costs were not measured. Timing fields use different
instrumentation and are retained as observations, not a speed ranking.

The [provenance review](local-evidence/composefs-2026-12-04/attempt-1/provenance-review.json)
records exact calculations and transport/source reconciliation.

## Responsibilities we can delegate

| Responsibility | Implementation used in this experiment | Remaining Darling obligation |
| --- | --- | --- |
| Import and construct immutable images | Upstream tracked-hardlink importer and V1 EROFS writer | Supply the authored native projection and explicit guest declarations |
| Name and share immutable contents | Upstream repository and object store | Select the repository location and supported format/profile |
| Select and verify an image | Upstream explicit secure policy and `open_digest` | Supply an independently trusted expected digest; preserve its distinction from raw-file SHA-256 |
| Build the read-only composed mount | Upstream `mount_digest` and kernel EROFS/OverlayFS | Own private exposure and final readonly/nosuid/nodev attributes |
| Retain live images and collect retired contents | Upstream image locking and transitive GC | Preserve mounted lifetime, reference changes and orderly retirement |
| Remove a named reference | Fixed `a`/`b` unlink through the upstream repository descriptor under its lock, followed by upstream sync | A small adapter remains because the pinned public API has no named-reference removal method |
| Authenticate a guest and enforce its permissions | Existing Darling credential and filesystem authority | Bind the new generation to the existing paths and open descriptions |
| Persist mutable guest records | Planned SQLite backend | Design native-file/database reconciliation; Composefs does not supply this transaction |

Upstream APIs are pinned behind the narrow helper. The repository format is
declared stable, while the Rust/Varlink API is not. The build adds a Rust
dependency graph and runtime dependencies; adopting upstream mechanisms reduces
the code we must implement and maintain, but does not remove dependency or
integration ownership. This experiment does not add another custom repository
or store file payloads in SQLite.

## Darling and sudo: intended join

Solid storage arrows below describe the tested native mechanism. Dotted arrows
into the new binding and from guest execution are subsequent joins.

```mermaid
flowchart TB
    S["Guest sudo and Darwin applications"] -. "guest syscall route" .-> P["Darling Process and Thread credentials"]
    P --> A["FilesystemAuthority, paths and open descriptions"]
    G["Explicit guest UID, GID and mode"] -.-> J["Typed Composefs generation binding"]
    T["Selected image digest and volume"] -.-> J
    J -. "next authority join" .-> A
    C["composefs-rs repository and GC"] --> E["EROFS metadata and shared objects"]
    E --> O["OverlayFS view with required fs-verity"]
    O -. "private retained root" .-> J
    Q["Planned SQLite mutable records"] -.-> A
```

Composefs does not grant guest root native root privileges. The ordinary native
reader remains confined, and the Darling authority remains responsible for
guest policy. SQLite stores mutable structured records; Composefs manages
immutable images and their shared file objects. Their responsibilities are
complementary.

## Next coherent development

1. Add a distinct dormant Composefs generation type with validated image,
   policy, logical-volume and native-FID bindings. Do not widen `ErofsGeneration`
   to accept arbitrary OverlayFS mounts or add an inode-number fallback.
2. Join it to the existing shared authority, path resolver and regular open
   descriptions. Reuse the passing EROFS component controls, adding explicit
   cross-generation identity isolation, guest mode-zero denial and old-grant
   lifetime across selected-generation changes.
3. Then complete the dormant startup owner and capture/drop transaction for
   the selected backing. It must preserve confinement throughout ID changes,
   own the attached mount/ref/GC lifetime, and hand off before workers and the
   server socket start.

Writable upper/copy-up behavior, a real authenticated Darwin caller, native
filesystem/SQLite recovery and Darwin exec remain separate work. The production
startup transition and unchanged upstream sudo remain unqualified. All ten wider
qualification fields remain false across preparation, host, guest, native and
namespace receipts. The existing working EROFS control remains available.

## Primary implementation references

- [Pinned upstream repository](https://github.com/composefs/composefs-rs/blob/9e20e108876790b34500e24607a76ff2e5377fc5/crates/composefs/src/repository.rs)
- [Pinned upstream mount composition](https://github.com/composefs/composefs-rs/blob/9e20e108876790b34500e24607a76ff2e5377fc5/crates/composefs/src/mount.rs)
- [Repository-format contract](https://github.com/composefs/composefs-rs/blob/9e20e108876790b34500e24607a76ff2e5377fc5/crates/composefs/src/repository_format.rs)
- [Upstream API status](https://github.com/composefs/composefs-rs/blob/9e20e108876790b34500e24607a76ff2e5377fc5/crates/composefs/src/lib.rs)
- [Linux OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html)
- [Linux fs-verity](https://docs.kernel.org/filesystems/fsverity.html)
