# Guest ownership authority: remaining source contract

The connected exec handoff retains the opened main-image source. The shared
filesystem slice retains a resolved object through metadata queries. Neither
operation establishes the object's guest owner. This assessment identifies the
existing inputs and the decisions still needed before privileged entry can use
them. It does not select a persistent format or activate ownership projection.

## Accepted metadata source

The user selected **installation-supplied explicit guest UID/GID/mode** on
2 December 2026. Native installed IDs and modes are not the guest ownership
authority. The ordinary-image producer declares explicit values for 28 core
directories/symlinks and now covers framework helper payloads and selected
executable installation paths. A strict server reader binds declared physical
names to held lower objects. The subsequent
[installation/filesystem batch](INSTALLATION-FILESYSTEM-BATCH-2026-12-02.md)
adds manifest-bound declaration snapshots and restricted protected-input
verification. Payload-generation admission and shared operation authority
remain unfinished.
Storage encoding is an engineering choice within this contract, not an
unanswered user preference. The [local batch](LOCAL-BATCH-2026-12-02.md)
records the added coverage, actual implementation and verification limits.

This decision does not convert existing receipts or code-trust records into
ownership metadata. Existing-prefix admission, installation-generation binding,
alias/copy-up behavior and shared access/mutation remain necessary. The held
startup and operation references establish inputs and lifetimes, not those
remaining authorities by themselves.

## Existing inputs

| Mechanism | Established input | Missing authority |
|---|---|---|
| [Object and MountDomain](../../src/external/darlingserver/internal-include/darlingserver/filesystem-object.hpp) | Held native object, native metadata and actual mount membership while references remain open. | Guest ownership, trusted installation origin and persistent object identity. |
| [ReadableObject](../../src/external/darlingserver/internal-include/darlingserver/readable-object.hpp) | Read-only opened regular source with descriptor-bound comparison and positioned reads. | Immutable bytes, a guest owner or permission to honor set-ID metadata. |
| [Root mode selection](../../src/external/darlingserver/src/run-mode.cpp) | The compiled installed-lower path; Root mode ignores the environment override. | A complete installation generation or a merged-object-to-lower-origin binding. |
| [Signed TrustStore](../../src/external/darlingserver/internal-include/darlingserver/trust-store.hpp) | CDHash membership and its existing code-trust generation. | UID/GID/mode, installed object origin and filesystem-generation semantics. |
| [Delivery inventory](delivery.py) and [package selection](package_producer.py) | Payload destinations, kinds, modes, content and build/qualification receipts. | Guest UID/GID metadata consumed by darlingserver as runtime ownership authority. |
| [Ordinary-install declarations](../../cmake/guest-metadata.md) | Explicit intended UID/GID/mode and literal object kind/name/target for base entries, framework helper payloads and selected executables; exact catalog-set SHA-256 manifest published only by a full install. | Complete needed coverage, immutable payload-generation binding, freshness and runtime ownership authority. |
| [Server declaration reader](../../src/external/darlingserver/tests/guest-metadata.md) | Strict parsed-set publication, optional eager retained-object membership, conflicting alias metadata rejection, and production capture-time host-control checks on supported native inputs. | Live or immutable payload-generation continuity, merged-prefix provenance, persistent alias/copy-up behavior and operation authority. |

The trust-cache flags word cannot silently become an ownership record. Matching
executable contents would not establish where an object was installed. Likewise,
a packaging receipt binds its stated build or runtime evidence; it is not a
server metadata database. PackageKit's `PKInstallManifest` is currently a
[forwarding stub](../../src/private-frameworks/PackageKit/src/PKInstallManifest.m).

## Implementation that does not choose ownership policy

The first operation repair retains the native descriptor produced by shared
resolution instead of discarding it and performing metadata queries through a
mutable diagnostic pathname. It preserves the current owner conversion and
guest path rules. Its result is object continuity after binding, with the
compatibility walk's intermediate-resolution limitations kept explicit. It does
not make the existing stat, attribute, access and mutation ownership views agree.

The subsequent [startup registration](STARTUP-DIRECTORIES-2026-12-02.md) retains
the actual installed-lower and assembled-prefix references for Root/kernel
OverlayFS, separately from client-supplied vchroot roots and host exports.
It binds the lower descriptor used by the mount helper and transfers the pair
into Server after the existing permanent privilege drop. Other routes and
optional binding/capture failures have explicit unavailable states; they gain
no admission claim. This uses Object references and does not broaden
`MountDomain::capture()`: an installed subdirectory need not be a mount root.

Those are useful implementation boundaries. Registration alone cannot classify
an existing merged OverlayFS entry as trusted lower content. In particular,
[mirrorBelow](../../src/external/darlingserver/src/prefix-setup.cpp) creates upper
directories without an origin record and leaves pre-existing entries in place.

## Remaining contracts and implementation before ownership activation

| Requirement | Required concrete implementation or contract |
|---|---|
| Installed metadata producer and admission | The source choice is settled. Base/framework/selected executable declarations, digest manifests and protected declaration snapshots are connected. Complete required coverage and bind/admit actual payload origins for operation authority. Native IDs remain backing-protection observations, never substitute guest values. |
| Installation generation | Declaration content identity and retained membership now exist. Payload-byte updates, rollback, runtime admission, restart and already-open object policy still require a complete installed-generation contract. A declaration digest, live reference and code-trust generation are different facts. |
| Existing prefixes and copy-up | Define admission/migration for pre-existing entries and genuine setup-created upper directories. Bind copied objects to their intended metadata without inferring origin from a pathname or matching content. |
| Persistent object semantics | Cover hard links, rename, open unlinked objects, copy-up, symlinks, restart, inode reuse and interrupted updates. The measured existing backend can split alias contents after copy-up; an inode number or pathname alone is not the contract. |
| Guest and native access | The separate native lower-map experiment measures restrictive owner-bit access and copy-up while retaining its native host controls. It does not establish general root/DAC override or coherent guest authorization. Complete that operation contract and the provisional host group/unmapped-owner projection separately. |

These choices define compatibility and authority. Selecting a JSON, database or
xattr encoding before those answers would not resolve them. The existing
[architecture](ARCHITECTURE.md) and [backend observations](FILESYSTEM-BACKEND.md)
remain the working constraints; no overlay option is changed by this assessment.
The JSON declaration artifact and digest manifest version only declarations.
They do not select runtime persistence or make manifest presence a freshness
proof. Stale catalogs can survive direct uninstall or component changes; the
snapshot path now rejects an extra/missing catalog or a digest mismatch. Its
protected state is capture-time evidence under the documented native backing
constraints, without turning a declaration into current ownership authority.

The [native backing-access result](NATIVE-BACKING-ACCESS-RESULTS-2026-12-02.md)
records a successful fixed experiment on ext4/kernel `7.0.0-1020-azure`.
Mapping only a read-only lower clone from native root to the ordinary caller
enabled its measured reads, directory search and write/copy-up. The original
lower and separate native host paths remained restricted; mode-zero and another
unmapped owner stayed denied. That resolves the experiment's capability question
for this runner, not the complete backing-access or guest ownership contract.
The mapped/native IDs still do not supply intended guest metadata, and no
production option changed.

The first activation must use the same authority and resolved object across
stat/attribute queries, access/open checks, owner/group/mode changes and
creation/namespace operations. A stat-only root-owner projection would leave
authorization inconsistent and would not satisfy the unchanged guest gates.

## Relation to saved IDs and native fork

The unresolved paired `setreuid`/`setregid` saved-ID rule has its own
[review ledger](credential-pairs/SAVED-ID-REVIEW.md). It does not block retaining
objects or observing current credentials. Trusted executable ownership,
native-boundary ordering and authenticated child installation are separate
requirements for activating privilege transitions. Their component controls
cannot be substituted for independent runtime qualification.

## Provenance

This assessment reads the linked project interfaces, startup, packaging and
working architecture. It introduces no new compatibility expectation, backend,
host projection or dependency. No restricted source or binary inspection was
used.
