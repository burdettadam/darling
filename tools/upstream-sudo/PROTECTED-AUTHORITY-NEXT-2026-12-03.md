# Next protected filesystem increment

**4 December continuation:** the [storage audit](ARCHITECTURE-BOUNDARIES-2026-12-04.md)
and [Linux 7.3 EROFS continuation](EROFS-LINUX73-RESULTS-2026-12-04.md) refine this
handoff's backing prescription. The protected readable directory and EROFS
projection passed lazy native access with one retained root FD; EROFS also
passed actual read-only enforcement and identity across same-image remount.
The Linux 7.3 VM removes the [earlier Linux 7.0 source-FD blocker](EROFS-BACKING-RESULTS-2026-12-04.md).
Advance EROFS to the next immutable-backing prototype, with explicit
guest-policy/object binding and confinement. Neither candidate is an admitted
production backing. Do not extend per-entry retained descriptors or whole-file
hashing into the runtime without resolving that backing design.
The shared authority/path/description responsibilities and guest acceptance
requirements below still apply. The 3 December capsule-based construction is a
candidate, not a directive to bypass the audit's backing comparison.

3 December 2026, America/Denver. This is an implementation handoff, not a claim
that the following backing or startup selection is implemented. It follows the
[passing fixed native capture/drop component](local-evidence/native-capture-qualified-2026-12-03/README.md)
at root `7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6` and server
`6cf95cf0b66e6ffee2af93402a830cd52e6af8b0`.

## Smallest coherent next implementation

Add a protected, read-only image backing within the existing
`FilesystemAuthority`. Consume a retained `ProtectedGeneration`, then exercise
the existing `PathContext`, `PathResolver` and `RegularOpenDescription` layers
after the actual native privilege drop. Reuse the existing permission and object
identity machinery. Leave live startup selection and guest request routing as
later consumers of this same backing.

The current private native projection is deliberately root-owned with `0700`
directories and `0600` files. The guest UID/GID/mode policy is carried separately
in the authenticated manifest. Ordinary native processes therefore cannot reopen
or execute paths from this tree after the drop. In
`src/external/darlingserver/src/darlingserver.cpp`, `mountOverlayfs()` still uses
`Config::libexecPath()` as its actual lower, and startup's retained lower/prefix
pair does not authenticate that lower as this generation. Pointing the legacy
lower or loader path at the private publication does not supply the missing
guest authorization or native execute permissions.

## Shared mechanisms to join

All server paths below are relative to `src/external/darlingserver`.

| Existing source | Reuse | Required connection |
| --- | --- | --- |
| `src/image-generation.cpp`, `internal-include/darlingserver/image-generation.hpp` | Validated manifest/topology, retained object/read descriptors, confinement and lifetime | Typed access for the authority to the captured immutable graph |
| `src/filesystem-records.cpp`, `internal-include/darlingserver/filesystem-records.hpp` | Generation/volume identity, opaque `Key`, `Snapshot`, `Record`, `Edge`, identity-only native handle profile | Bind each authenticated record and alias to the exact retained generation object |
| `src/filesystem-authority.cpp` | Metadata and shared permission engine, object references, logical links and read/write grants | Protected immutable backing alongside the existing ordinary development backing |
| `src/filesystem-path-context.cpp`, `src/filesystem-path-resolver.cpp` | Retained root/cwd, component search, links and final-object selection | Resolve against the same authenticated graph and authority |
| `src/filesystem-open-description.cpp` | Offsets, independent opens, duplication and retained grants | Read grant backed by captured descriptors |
| `src/process-filesystem.cpp` | Process/task credentials and groups, Thread lifetime, cwd and handle selection | Later production attachment and authenticated public admission |

The existing read-only development constructor is insufficient for protected
input. `privateDirectory()` requires native ownership by `geteuid()`; `scan()`
and `resolve()` reopen names; `retainedDirectory()` and `accessNode()` use native
`faccessat2`; and `openNode()` reopens the data path. Those checks must continue
to apply to ordinary development input. They cannot reopen the protected
root-owned projection after the drop.

A typed protected constructor should build the existing snapshot/edge graph
from the authenticated declarations, bind records to exact retained objects and
generation, retain the capsule and confinement checks for the full authority
lifetime, use the shared guest permission engine, and consume captured read
descriptors internally. Mutations must return `EROFS`. A closed backing
distinction can share metadata, permission, path and open-description behavior;
`readOnly` alone, an arbitrary root FD or a development marker is not proof of
protected input. The immutable image already has an authenticated complete graph
and does not need an ordinary writable record-store checkpoint to manufacture
trust. Mutable upper/copy-up/persistent mutation records remain a later join.

Native FID capture supplies object identity, not access. Verify the selected
identity-only request against actual protected retained descriptors after the
drop. An unsupported/refused request stays a failure; do not substitute inode
numbers, change profiles silently or use an open-by-handle access shortcut.

## Focused validation for the implementation

Extend the existing actual production publication and `captureAndDrop` fixture
to construct the protected authority and use the shared path/description APIs.
Required controls should establish:

- Explicit guest metadata is returned while native private ownership/modes stay unchanged.
- Authorized reads pass through the authority while direct ordinary native opens remain denied.
- A guest identity lacking the declared permission is refused by the shared permission engine.
- Declared aliases share one object key and logical-link relationship; literal symlinks use the shared resolver.
- Independent opens and duplicate descriptions retain their established offset behavior.
- Writes, create, chmod, chown, rename and removal refuse without changing the source.
- Wrong generation/digest, changed confinement and stale retained input prevent use.
- Closing descriptions, references and the authority retires every retained descriptor.

The local ordinary/refusal controls remain useful; positive protected backing
must be measured on the actual supported native host. Do not add a test-only
constructor that manufactures a successful protected capsule.

## Selector and live startup after the backing bridge

The production publisher already returns `generation_id` and `manifest_sha256`;
`ProtectedGenerationSelection` consumes those two independent values. A trusted
installer-owned atomic selector can bind them and derive the fixed
`generation-<id>` path inside one configured protected store. Ordinary CLI or
environment paths cannot become selection authority.

The current publisher permits only recognized generation and pending-generation
directories in its store. Keep an atomic selection record beside that store,
or deliberately extend the shared store schema; silently adding a `current.json`
file or link inside it would make later publication refuse. Read and freeze the
trusted selector under native-root protection, then use `captureAndDrop` in the
appropriate startup phase. Join the retained image to the actual supported
runtime backing before claiming that startup's directory binding and protected
image describe the same installed tree.

Complete installation authoring, full-image descriptor capacity, startup signal
discipline, authenticated guest routing, native fork/exec, saved-ID controls and
unchanged sudo/package acceptance remain separate requirements. Keep work on the
user's forks and preserve the protected integration/PR refs and held drafts.
