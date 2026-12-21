# Filesystem authority: read-only assessment and next implementation unit

Prepared for the integration owner on 3 December 2026. This is a source and public-documentation review, not a mounted-backend or guest result. No production source, filesystem actor, mount, native privilege, or package state was changed. The separately blocked libkqueue and native StackPool follow-on were not retried or reviewed.

## Recommendation

Keep the existing libsystem_kernel/vchroot entry points and darlingserver credential authority. Add one server-owned **managed-volume authority** that resolves, authorizes, reports metadata, and performs operations against the same retained objects. Keep the kernel responsible for names, links, directory enumeration and data storage. Avoid creating a second pathname database or a FUSE credential service in this first implementation.

The first supported storage candidate should be a **fresh, explicitly admitted kernel OverlayFS volume with an immutable lower generation and indexed object identity**. Existing copied, FUSE, and legacy overlay prefixes do not acquire authority through an automatic upgrade. This is an engineering choice for development; the proposed configuration still requires the bounded native identity control below before its persistent-key format is frozen.

The next coherent implementation is the volume authority engine and its real file-operation controls, with production activation withheld until admission and all adapters join it. It must include mutation and orderly-restart persistence, not merely declaration lookup or changed stat fields. A lookup-only partial policy must never become the public owner source.

## What the current source establishes

| Existing component | Useful foundation | Missing authority |
| --- | --- | --- |
| Filesystem Object and MountDomain | Retained native descriptors; statx observations; bounded openat2 lookup within a held mount | Mount membership is not managed-image provenance; native metadata is not guest metadata; mount IDs are not persistent keys |
| StartupDirectories | Holds the actual lower and merged directories from successful Root/kernel-OverlayFS startup | No registered origin for pre-created upper directories, no legacy-prefix admission, no persistent volume identity |
| InstallationDeclarations and CapturedPayload | Exact catalog set; explicit uid/gid/mode; protected lower membership; verified sealed bytes when given an already readable FD | Partial coverage; no immutable whole image; no merged/upper identity; no permission grant or native readability upgrade |
| Process::credentialSnapshot | Coherent real/effective/saved IDs and supplementary groups, with task/lifetime handling | Filesystem operations do not consume that snapshot |
| XNU Darling adapters | Existing guest namespace behavior and several held-target native operations | Stat substitutes the caller's IDs; open/access use native credentials; allowed chown requests can return success without changing object ownership |

The relevant sources are listed at the end. The explicit limitations in their headers are correct and should remain intact; a new admitted-volume type should carry the additional guarantees.

## Persistent identity: supported design, unmeasured configuration

Use a store key containing an independently created volume identifier, the admitted immutable-image identifier, and the **opaque kernel handle type and complete handle bytes**. Keep a held mount root for live membership checks. Store the full key inside each record even if a digest names the record file. Never parse an OverlayFS handle to invent an origin, persist a numerical mount ID, or fall back to pathname, content hash, native owner or bare device/inode equality.

The kernel documents that indexed copied-up objects encode their lower-origin handle, while pure upper objects encode an upper handle. It also documents that disabling indexing breaks lower hard links, and that indexed lower trees cannot be modified offline. Thus the current index=off request and in-place installed lower are unsuitable for this candidate. A different immutable lower also requires a deliberate volume migration; reusing an indexed upper with a replacement lower can fail its origin check. These are documented properties, not measurements of Darling's proposed mount. [Linux OverlayFS documentation](https://docs.kernel.org/filesystems/overlayfs.html)

Linux documents opaque handles as usable for identity comparison across time and names. Their mount-ID output is not persistent, deleted objects can become stale, and opening by handle requires CAP_DAC_READ_SEARCH. Consequently the proposed engine should obtain handles from already retained descriptors and must not use open_by_handle_at as an unprivileged data-access shortcut. [Linux name_to_handle_at/open_by_handle_at manual](https://man7.org/linux/man-pages/man2/open_by_handle_at.2.html)

**Unlink requires a separate live-lifetime rule.** Preserve an admitted object and its saved record while an issued open object remains alive. A later metadata query on that open object cannot require a successful pathname lookup or reopen of a stale handle. Native descriptor numbers are reusable and are not object identities. Duplication, fork inheritance, close and fileport/native-FD adoption need an explicit reference-registration contract. After restart there are no surviving process FDs; stale records must not attach to newly allocated inodes. Do not claim this works until the exact held-FD control passes.

Candidate backend requirements are indexed copy-up, NFS-export handle support, persistent overlay UUID, full-data copy-up for the initial scope, and a single immutable lower generation. Exact options and kernel support must be observed and tested; a requested option string is insufficient. Directory redirects and lower-directory rename must either be implemented with a measured supported configuration or return a documented unsupported error. There is no silent fallback to the current index-disabled path.

## Authority admission and native capability are separate gates

1. **Explicit metadata coverage.** Every exposed managed object and every searched managed ancestor needs an explicit installation declaration or a record produced by guest creation. Current partial catalogs do not meet this requirement. Unknown existing entries never receive an inferred root owner.
2. **Immutable image generation.** Publish a complete, versioned image from trusted installation inputs; retain old generations while their volumes use them. A read-only bind of an installation that another path can still rewrite is insufficient. The present payload manifest is a completion/content observation, not this generation protocol. Package updates must publish another generation, then perform an explicit stopped-volume migration rather than modify an indexed lower in place.
3. **Construction provenance.** During creation of a fresh volume, bind actual merged handles to the declared lower members and explicitly created upper directories. Retain the construction receipt and exact root/generation identities. This is evidence from controlled construction, not a later rule that a matching pathname or equal bytes imply installed ownership. Reject conflicting aliases and nonempty unregistered upper state.
4. **Native backing capability.** The existing lower-map experiment proves a bounded owner-permission arrangement. It leaves mode-zero and unmapped-owner cases denied. It cannot be called a complete guest-root DAC implementation. A later backing-access provider must grant only explicitly admitted managed-image/prefix operations; arbitrary host exports must continue through native constraints. The current O_PATH reader cannot manufacture readable or writable rights.

I recommend keeping the multithreaded server under its existing ordinary native credentials. First exercise the engine only where native access already exists. For complete guest-root support, choose a separately reviewed, explicit managed backing projection or bounded startup-created capabilities, and prove the full required mode/type matrix. Do not introduce per-request host setuid/setfsuid or a generic privileged opener. The backing provider is still an unresolved implementation dependency, not a reason to grant ownership early.

The compatibility boundary in OWNERSHIP.md remains appropriate: this is not native isolation between mutually hostile programs that share the host UID. Internal records nevertheless must be inaccessible to guest xattr setters and ordinary guest namespace mutation, including access through host-export aliases. A user-owned sidecar is not protection against the native prefix owner; do not claim otherwise.

## Concrete first unit

Add an internal VolumeIdentity/MetadataStore/Authority implementation with the following complete operation surface for a test-owned admitted volume:

- Read the authoritative object record; evaluate owner/group/other and ancestor search from one server credential snapshot. access uses the public real-ID rule; normal open uses effective IDs. Supplementary groups, final-link flags, guest absolute symlinks, case lookup, cwd/root and explicitly registered host exports must retain their existing meanings.
- Perform open/stat/access on the same retained object. Return an actual opened data FD only after authorization and native success. Generated RPC already supports bidirectional descriptor transfer. A client-expanded pathname or a client-supplied UID/GID tuple is not sufficient authority.
- Implement regular-file, directory and symlink creation, chown/chmod, hard link, rename and unlink against one record model. Include umask/group inheritance, parent write/search checks, sticky rules and read-only volume errors. Do not report a successful ownership change without publishing the new persistent state.
- Persist complete metadata records by bounded, no-follow atomic replacement. Stage newly created objects privately, record their identity and metadata before publishing the public name, and clean up failed publication. Hard links share one record; rename changes a name, not its ownership key. An unlinked open object keeps its record. Unknown or indeterminate I/O state withdraws the volume from authority until reconciliation; do not promise power-loss recovery from orderly-restart controls.
- Keep native backing mode separate from guest mode. Changing guest mode to 0000 cannot destroy the only backing capability needed to implement a later legitimate guest-root operation. Preserve or explicitly defer write/truncate/mmap set-ID clearing and executable-content invalidation; trusted set-ID execution cannot activate before that contract joins the same object state.

Serialize each volume's namespace/metadata decisions with an operation lock and define credentials as sampled at admission. Obtain Process state before that lock; never wait for task credentials while holding native Process or volume locks. Root/cwd and object references belong to the admitted operation. The implementation must explicitly handle two-directory rename locking and failed I/O without exposing a half-updated record.

This is larger than a stat converter change but bounded: retain kernel namespace operations, add object records and permission policy, and test actual operations. Its first result can honestly be **component implementation with persistent test-volume behavior**. Production ownership, set-ID and guest qualification stay false until the complete admission and adapter integration is exercised.

## Required discriminators and stop conditions

| Control | What it must establish | Present status |
| --- | --- | --- |
| Indexed identity lifecycle | Opaque handle equality for lower aliases before/after writable copy-up; renamed alias; held read/open-unlinked object; distinct handle after name reuse; same admitted identities after unmount/remount; directory and symlink cases | Proposed configuration not executed |
| Negative backend | Current index-disabled recipe still exposes the retained alias divergence; unsupported handles/features refuse admission; no path/inode fallback | Existing divergence recorded; new admission controls required |
| Generation replacement | Replacing a lower generation cannot silently reuse the old upper/records; original lower remains unchanged; explicit new-volume/migration path only | Not implemented |
| Source authority | Catalog/payload/source mismatch, partial coverage, substituted upper, copied marker, conflicting aliases, remounted different roots, unknown entry all reject; copied bytes alone never admit | Existing lower-reader controls are useful but insufficient |
| Permission/operation | Two unequal guest callers, supplementary groups, real access versus effective open, denied ancestor, symlink and host-export escape, simultaneous permission/name changes, failed native open/mutation | New engine controls required |
| Persistent operations | Create/change/link/rename/unlink/open-FD/name-reuse agreement through stat and getattrlist; restart; rejected mutation leaves no successful record; malformed store and I/O failure refuse | New engine controls plus unchanged guest suites required |
| Native backing access | Managed restrictive and mode-zero cases under the selected capability provider; unchanged restrictive native-host controls; no capability leaks to native child | Existing mapped-lower experiment covers only a subset |

The first native discriminator should be a new bounded test-owned fixture, preserving the old ownership-backend actors and their negative evidence. It must record actual mount/handle results before and after copy-up and remount, and return unavailable/failure when required capabilities are absent. No such fixture or mount was executed during this assessment. Its source-only expectation is not a passed backend gate.

## Exact affected paths

### Immediate component implementation, proposed new files

- src/external/darlingserver/internal-include/darlingserver/filesystem-authority.hpp
- src/external/darlingserver/src/filesystem-authority.cpp
- src/external/darlingserver/internal-include/darlingserver/filesystem-records.hpp
- src/external/darlingserver/src/filesystem-records.cpp
- src/external/darlingserver/tests/host/filesystem_authority_test.cpp
- src/external/darlingserver/tests/host/filesystem_records_test.cpp
- tools/upstream-sudo/managed-volume-backend/ (new bounded discriminator, separate from existing actors)

Existing component files to extend only as necessary: filesystem-object.hpp/.cpp for bounded opaque-handle capture, guest-metadata.hpp/.cpp for explicit admission inputs without weakening existing types, and server tests/CMakeLists.txt and tests/run-host.sh for registrations. Their full locations are in the source manifest accompanying this report.

### Later joined activation, not covered by the first component claim

Server: src/darlingserver.cpp and startup-directories.hpp/.cpp for registered immutable-generation construction; server.hpp/.cpp for volume ownership; process.hpp/.cpp for retained guest root/cwd/umask state; scripts/generate-rpc-wrappers.py, include/darlingserver/rpc-supplement.h and src/call.cpp for authenticated operation requests and returned descriptors. These paths are under src/external/darlingserver/.

XNU integration root is src/external/xnu/darling/src/libsystem_kernel/emulation/src/. Affected exact paths under that root are linux_premigration/vchroot_userspace.c, conversion/stat/common.c, xnu_syscall/bsd/helper/misc/file_metadata.c, xnu_syscall/bsd/helper/misc/ownership.c, and xnu_syscall/bsd/impl/{fcntl/openat.c,fcntl/fcntl.c,stat/fstat.c,stat/fstatat.c,stat/mkdirat.c,stat/rmdir.c,unistd/faccessat.c,unistd/fchmod.c,unistd/fchmodat.c,unistd/fchown.c,unistd/fchownat.c,unistd/linkat.c,unistd/renameat.c,unistd/unlinkat.c,unistd/symlinkat.c,unistd/chdir.c,unistd/fchdir.c,unistd/umask.c,unistd/dup.c,unistd/dup2.c,unistd/close.c,unistd/ftruncate.c,dirent/getdirentries.c}. Shared getattrlist/setattrlist and xattr routes must consume or protect the same records; they cannot remain alternate authority paths. Executable-image handoff must consume the same admitted object before any set-ID activation.

Root installer integration: cmake/guest-metadata-payloads.py, cmake/darling_guest_metadata.cmake, tools/debian/finalize-guest-metadata.py and the Debian lifecycle scripts, plus a new versioned-image publisher. The present package completion records must retain their current limited meaning until image-generation publication is implemented.

## Sources and reviewed evidence

The accompanying [source inventory](local-evidence/filesystem-authority-design-2026-12-03/sources.json) records exact inspected paths, file SHA-256 values and repository HEADs. It is review provenance, not a build manifest or native measurement.

Primary project references: filesystem-object.hpp/.cpp; guest-metadata.hpp and tests/guest-metadata.md; startup-directories.hpp and tests/startup-directories.md; Process::credentialSnapshot; the listed Darling XNU adapter sources; tools/upstream-sudo/{ARCHITECTURE.md,OWNERSHIP.md,FILESYSTEM-BACKEND.md,OWNERSHIP-BACKEND-RESULTS.md,NATIVE-BACKING-ACCESS-RESULTS-2026-12-02.md}; ownership-persistence/README.md and backing.py; cmake/guest-metadata.md and guest-metadata-payloads.py.

Primary public API references: [Apple access](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/access.2.html), [Apple chown](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/chown.2.html), [Linux openat2](https://man7.org/linux/man-pages/man2/openat2.2.html), [Linux opaque file handles](https://man7.org/linux/man-pages/man2/open_by_handle_at.2.html), and [Linux OverlayFS](https://docs.kernel.org/filesystems/overlayfs.html). Only public interface documentation and this project's own source informed the design. No restricted Apple implementation material or binary instruction inspection was used.
