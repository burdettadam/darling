# Protected filesystem progress and next increment

## Current 4 December component results

The [typed EROFS implementation](EROFS-AUTHORITY-RESULTS-2026-12-04.md) now binds
the selected authored policy to fresh native EROFS FID objects and joins the
existing authority, path resolver, Process filesystem and open-description
layers. The actual Linux 7.3 run passed 307 positive-path assertions and 202
confinement-loss assertions. One root FD remains while idle; data descriptors
are opened on demand. All broader qualification fields remain false.

The [Composefs responsibility comparison](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
and subsequent [authority and capture/drop results](COMPOSEFS-AUTHORITY-RESULTS-2026-12-04.md)
also pass their separate Linux 7.3 profiles. The authority binds independently
selected image, guest policy and volume/generation to native FIDs and shares
the existing path and open-description layers. The private native transaction
reuses `native-generation-transition.hpp`: effective/filesystem IDs change and
the empty process becomes confined before protected inputs open, followed by
capture and the permanent real/saved-ID commit. Post-mutation failures terminate.
The earlier EROFS capture-before-ID-change fixture remains separate evidence.

## Earlier startup-owner continuation

The [fixed-instance startup continuation](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md)
implements the dormant typed `StartupComposefsGeneration` owner and its
parent-only validation before Server workers or sockets. The native component
fixture provides the populated-handoff test through the same private validation;
the live production slot remains empty. That earlier fixture launched and reaped
the fixed upstream mount helper, independently observed source-FD transport before
capture, and kept a launchd-like ordinary child waiting in the same existing
instance mount namespace. No second namespace transition follows capture.

The five-case lifecycle passes the corrected source-bound native profile:
normal retirement, helper refusal, terminal capture failure, parent SIGKILL
after readiness, and an external namespace descriptor retained after both
processes exit. The observed result includes upstream GC retaining the selected
image and unique data while the instance or namespace reference lives,
then collecting them after final retirement while preserving the other generation
and shared data. Each independently pinned case fixture and the shared outer
fixture retire through bounded cleanup. Closing the authority root alone does
not unmount the image.
Capture has already hashed regular payloads; the actor retains no data FD during
GC and reopens A-only afterward, without a cold-cache or first-access claim.
Local model/refusal checks and production-translation-unit syntax checks do not
qualify this native lifecycle, a full linked Darling build or guest startup.

## Next coherent implementation

The [source-FD helper continuation](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md)
closes the dependency-level fallback gap. Its fixed helper always requires the
original EROFS descriptor. The observed native profile preserves all three
injected errno values, refuses before fallback or attachment, releases image
locks and repeats the existing authority/capture/lifetime/cleanup controls.
The exact patched dependency and empty feature set are part of the build contract.

The [protected installed-helper coordinator](COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md)
is now implemented at the real parent-only startup point, using the existing
typed capture/drop owner. It binds protected fixed inputs, executes a dedicated
static helper, and owns helper retirement and the waiting child's readiness.
The complete native profile now passes all eleven cases, strict source-FD refusal
controls, five component joins and required cleanup on the exact recorded
Linux 7.3 source. It exercises real startup directory ownership and the recursive
slave operation, but does not reproduce a live shared-master topology or full
Server/launchd construction. Both earlier build/fixture failures remain preserved.
The production request remains empty. The broader investigation executable retains its caller
paths and authoring/GC commands outside this fixed helper interface.
Keep upstream `Repo::mount_digest`, image storage and GC responsible for mount
composition, the content store and collection.

The next implementation is trusted installation selection and complete real
startup through the existing coordinator. It must bind the independently selected
policy/image/volume identity to the installed helper, protected ancestry,
private instance exposure and attached-mount lifetime. Preserve image-writer
exclusion, ordinary sibling/guest denial and retirement through the last process
or external namespace reference. The empty-generation branch's dumpability-one
behavior must never be applied to a populated immutable handoff.

Then connect one actual guest open/read route through authenticated Process/Thread
selection, coherent credentials/groups/cwd/umask and exec/lifetime checks.
Development handles are not a guest FD ABI. Production activation, Darwin exec
and unchanged sudo remain separate gates; **unchanged upstream sudo remains
NOT_QUALIFIED**. The last full guest ledger remains **9 passed / 10 failed /
5 not run**.

The EROFS-lower OverlayFS investigation is separate: preserve the indexed-FID
recipe and measure identity, aliases, copy-up, native upper permissions and
remount behavior. It does not establish startup selection or guest authentication.
Do not expand per-entry descriptors or repeated whole-file read hashing into the
runtime. The following earlier design is historical context; its shared
responsibilities and guest acceptance boundaries still apply.

## Prior 4 December backing comparison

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

## Original 3 December candidate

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
