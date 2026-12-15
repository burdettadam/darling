# EROFS joined to the shared filesystem authority

4 December 2026, America/Denver.

This increment implements a dormant, typed read-only EROFS backing inside
the existing filesystem authority. It binds the original explicit guest policy
to the new image's actual native objects, and reuses the existing pathname and
regular open-description layers. **The actual Linux 7.3 component run passed:**
307 positive-path assertions and 202 confinement-loss assertions, with complete
source/output reconciliation and cleanup.
Production admission and unchanged upstream sudo remain **NOT_QUALIFIED**.

This follows the [passing Linux 7.3 backing investigation](EROFS-LINUX73-RESULTS-2026-12-04.md)
and preserves the [architecture boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md).

## Exact source and validation scope

| Item | Source or evidence |
| --- | --- |
| Server implementation and C++ fixture | [`133749c3c826f4f7bf3ecfb66e77ad9553aa4e34`](https://github.com/burdettadam/darlingserver/commit/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34) |
| Root integration source | [`c7e93bc14734533b999d3bd2baec26f1147a1db1`](https://github.com/burdettadam/darling/commit/c7e93bc14734533b999d3bd2baec26f1147a1db1) |
| Native workflow rerun | [47347721013](https://github.com/burdettadam/darling/actions/runs/47347721013), job `145091691180` |
| Server compilation inputs | 75 committed source, generator, header and fixture files |
| Authority source digest | `a0fef055c9052e256a5f4d1ed181c3d89065fe16ae9184186db296bee6402441` |
| Executed C++ consumer SHA-256 | `737acee8f07d806ebfe3a8d114fe2de68d9dfb710696512b2e5b86ca04ea61b8` |
| Native receipts | [Successful attempt 2](local-evidence/erofs-authority-2026-12-04/attempt-2/verification.json) and [evidence guide](local-evidence/erofs-authority-2026-12-04/README.md) |
| Local evidence | [Validation receipt](local-evidence/erofs-authority-2026-12-04/local/validation.json) |

The C++ consumer links the production authority, path, Process filesystem, task
credential and regular open-description translation units. The existing bounded
Process/Thread fixture supplies task lifetime and the credential mutex. Native
filesystem calls and FID results are not replaced. This is Linux component
evidence; it is not a running Darling container or authenticated guest syscall
attachment.

## What changed

### One policy parser, distinct native objects

`ErofsGeneration::captureInvestigationAt` receives a mounted root, the protected
image descriptor, the original publisher directory and an independent
selection. The selection binds the original generation identifier and exact
manifest digest, the EROFS image digest, an explicit volume identifier and the
intended final native UID/GID/groups.

The private-tree and EROFS readers share `readGenerationPolicyAt`. It validates
the existing manifest, installation envelope, exact catalog set, explicit root
and object metadata, payload digests and declared regular-file alias groups.
EROFS conversion does not inherit the original tree's native inode identities.
Capture obtains new `IdentityOnly` FID keys from the mounted image and compares
its complete membership, types, payload hashes, literal links and alias
partition with that same authored policy.

The supported native profile remains explicit: a root-owned, mode `0600`,
single-link image on protected unmapped ext4; an unmapped EROFS mount with
`readonly`, `nosuid` and `nodev`; root-owned `0555` directories, `0444` or `0555`
regular files, and literal `0777` symlinks. Native readability is a backing
projection. Guest owners, groups and mode bits come only from the selected
declarations.

```mermaid
flowchart TB
    P["Selected guest policy"] --> C["Typed image capture"]
    I["Selected image bytes"] --> C
    M["Mounted EROFS objects"] --> C
    C --> A["Shared filesystem authority"]
    G["Operation credentials"] --> A
    R["Existing path resolver"] --> A
    A --> D["Existing open descriptions"]
    D --> F["Authorized data reads"]
```

### Shared authority with one retained root

Capture builds an in-memory `Records::Snapshot` and the existing edge graph.
It keeps one mounted-root descriptor and compact object observations. The
metadata, source-image and namespace descriptors used during capture close
before success. There is no record Store, writable staging area, persistent
format or mutable-volume resume path for this investigation type.

After the selected permanent native privilege drop,
`FilesystemAuthority::constructErofsInvestigation` consumes the typed capsule
only on success. Every refusal preserves its inputs. A closed private adapter
supplies operation-local native descriptors while the existing authority keeps
permission checks, logical link accounting and reference ownership.

Path resolution still checks the actual selected directory edge. Its temporary
native object must match the expected full FID key and mount. Directory
traversal, status, literal link reads and access checks use temporary
descriptors. A successful regular open retains one data descriptor for that
open description. Read-only guards stop data, metadata and namespace mutations
before the mutable backing paths can run.

```mermaid
flowchart TB
    H1["First handle"] --> D1["Description A: shared cursor"]
    H2["Duplicate handle"] --> D1
    H3["Independent alias open"] --> D2["Description B: separate cursor"]
    D1 --> O["Same EROFS object key"]
    D2 --> O
```

Each description retains one data FD. Duplicate handles share the description
and its cursor; an independent open of a hardlink gets a new description.
Path references do not add one native FD per object. Closing with outstanding
references returns `EBUSY`; successful immutable close retires the shared root
without publishing a mutable record checkpoint.

### Confinement and trust boundaries

Capture requires single-threaded native root with dumpability zero. The typed
join and every authority operation require the same capture process and user,
mount and PID namespaces; the selected ordinary real/effective/saved/filesystem
UID/GID and groups; zero effective/permitted/inheritable/ambient capabilities;
`no_new_privileges=1`; and dumpability zero. Failed confinement withdraws the
authority. Restoring the observed process state does not revive a poisoned
instance.

The trusted investigation caller owns the source-FD mount operation, private
pathname ancestry, exclusion of alternate exposure and continuing protection of
the image bytes. Two supplied descriptors do not attest that the kernel mounted
one from the other. A read-only mount also does not prevent a privileged actor
from changing the underlying image through another permitted route. The new
type records these limits and does not present itself as a production selector,
authenticated update system or continuous integrity mechanism.

The fixture's capture/drop ordering is also a boundary. It captures while all
native IDs are root, then changes effective/filesystem IDs and restores
dumpability zero afterward. Linux can reset dumpability during those ID changes
to the current `fs.suid_dumpable` policy. Post-drop observation does not prove
uninterrupted confinement through that transition. The existing private-tree
`captureWithNativeTransition` avoids that ordering: it establishes final
effective/filesystem identities before opening protected inputs, confines the
still-empty process, captures, then commits only real/saved UID. The current
all-root EROFS factory cannot simply substitute into that private adapter.
See the [Linux dumpability contract](https://man7.org/linux/man-pages/man2/PR_SET_DUMPABLE.2const.html).

## Focused local results

| Suite | Result |
| --- | --- |
| Authority, records, link accounting and path bounds | 240 controls passed before and after the authority changes |
| Path context and resolver | 157 controls passed before and after |
| Regular open descriptions | 218 controls passed |
| Published generation to authority | 57 Python cases passed, including the existing detailed C++ controls |
| Protected-generation refusal and retained-reader controls | 28 controls passed with Clang 19 |
| New EROFS consumer | Strict GCC build passed; actual ordinary capture refusal passed |
| VM input, receipt and ordinary procfs controls | 11 cases passed |
| Sparse checkpoint publication | 12 cases passed, including a real partial clone with an unavailable promisor remote |

Two compiler failures are retained. The baseline open-description build exposed
an existing GCC warning caused by using `decltype(&closedir)` as a template
deleter. The narrow concrete function-pointer fix preserves strict warning
flags. The protected-generation fixture includes private implementation code;
GCC refused its anonymous-namespace subobject linkage. That failure remains
recorded, and the unchanged strict fixture passed with privately extracted,
authenticated Debian Clang 19 packages. No system packages or test expectations
were changed for that rerun.

Publication from the restored partial checkout also exposed unnecessary reads
of unchanged promised blobs. Tree enumeration now avoids requesting every blob
size, and replay allows those already-published parent blobs to remain absent.
New content is still SHA-verified and the reconstructed tree must match exactly.
The first regression failure at tree replay is preserved. Its passing test
compares the complete plan, payloads and initial journal with a full checkout,
leaves missing objects absent and records no fetch.

## Native results

The [successful rerun](https://github.com/burdettadam/darling/actions/runs/47347721013)
executed the real C++ consumer on `7.3.7-070307-generic` inside the existing KVM
recipe. The public runner host remained `7.0.0-1020-azure`. All 94 bound inputs
matched the exact commits: 75 server compilation inputs, 11 shared native inputs
and eight VM recipe inputs. All seven extracted guest files matched their exact
recorded byte counts and SHA-256 digests; native stdout/stderr matched both outer
receipts. Host and guest source/tool inventories and boot artifacts remained
stable. The guest had no network or host directory shares.

| Observation | Actual result |
| --- | --- |
| Typed capture and shared authority/path/description operations | 307 assertions passed |
| Actual confinement loss and permanent withdrawal | 202 assertions passed |
| Independently observed ordinary actors | UID/GID and supplementary group `1001`; effective/permitted/inheritable/ambient capabilities zero; no-new-privileges one |
| Idle backing descriptors | One retained root descriptor; no per-object pins |
| Same-UID sibling attempts | Four `EACCES` denials for each actor; both siblings reaped before actor release |
| Private procfs | New mount ID, PID 1 agreement and required flags verified; inherited mount restored after normal unmount |
| Retirement | EROFS unmounted; actors, siblings, namespace supervisor and VM reaped; private fixture removed |
| Outer state | Native and host mount inventories unchanged; image bytes unchanged |
| Wider admission and qualifications | All ten fields remain false |

The first [native attempt](https://github.com/burdettadam/darling/actions/runs/47344704253)
booted Linux 7.3.7 and mounted EROFS through `FSCONFIG_SET_FD`, but initial C++
capture returned `-ENOTSUP` before the ready handshake. No downstream authority
assertions ran. Its source bindings, exact output bytes and cleanup observations
are preserved in [attempt 1](local-evidence/erofs-authority-2026-12-04/attempt-1/verification.json).

Review found two independent defects. The new EROFS helper guarded a nonexistent
`EROFS_SUPER_MAGIC` name; Linux's actual UAPI name is `EROFS_SUPER_MAGIC_V1`.
The wrong guard compiled an unconditional refusal. Separately, the authority
supervisor entered a new PID namespace while retaining the ancestor's procfs
mount. The existing single-thread check requires `/proc/thread-self` to agree
with `getpid()`, so that inherited view supplied an earlier refusal path. The
original error alone cannot localize which check returned it.

The product correction changes only the UAPI identifier. The harness correction
mounts fresh readonly/nosuid/nodev/noexec procfs after entering the private PID
and mount namespaces, checks its new mount ID and PID agreement, and normally
unmounts it after actor and EROFS cleanup. Native, guest and host validators all
require both its verified view and restoration of the inherited mount. Existing
product confinement checks remain unchanged. The compiled helper's actual
before/after invalid-descriptor and wrong-filesystem controls and all eleven
ordinary VM controls passed before the rerun.

The passing fixture ran two separate children on one source-FD-mounted EROFS
image. The positive case checked explicit guest
metadata, guest denial versus native readability, hardlinks, literal and
resolved symlinks, independent and shared offsets, mutation refusals, constant
idle descriptor use and confirmed retirement.

The second child deliberately set dumpability to one for a single read attempt
after the supervisor had completed and reaped its sibling isolation controls.
That read failed with `EPERM` without changing its output, and access remained
withdrawn with `EUCLEAN` after dumpability was restored for cleanup. This tests
withdrawal and destruction; it makes no confidentiality claim for the
deliberately unconfined interval.

The executed server and VM inputs are frozen at the passing source. The following
root checkpoint adds reports and compact evidence plus the separately tested
partial-checkout publication fix; it does not change the 94 native-run inputs.

## Next architectural boundary

Keep libarchive for producer-selected archive mechanics and the shared
installation adapter. EROFS now has a typed route into the existing component
authority; it does not replace packaging or guest credential semantics.

The [Composefs assessment](COMPOSEFS-FIT-2026-12-04.md) recommends a bounded
comparison now, using this passing plain-EROFS implementation as the control,
before fixing the startup owner's backing-specific design or adding custom
shared-content storage. Its mounted view and integrity/lifetime contract need
their own native qualification; this checkpoint supplies no Composefs result.

The next coherent implementation is a dormant startup owner and a capture/drop
transaction for the selected backing, using the existing transition sequencing mechanism.
Together they must own the selected image, source-FD mount relationship, private
namespace and ancestry, continuing exclusion of writers and alternate access,
and deterministic mount retirement. Closing the authority's root FD does not
unmount a filesystem. The transaction must complete effective/filesystem ID
changes before acquiring protected capabilities and preserve confinement through
the final permanent drop, including its signal and failure boundaries.

After that transaction is qualified, add the typed Server handoff at the existing
parent-only initialization point before workers and the client socket start.
The live path currently has an empty protected-generation slot and restores
dumpability one after its legacy drop. A future EROFS branch must explicitly own
that branch selection. It cannot populate a different owner and fall through
the old empty-slot behavior.

The subsequent guest open/read slice must use the existing authenticated
Process/Thread machinery, coherent task credentials and groups, cwd/umask and
exec sequence checks. The present development handles are not a guest FD ABI;
a client cannot supply its own `OperationCredentials` or native descriptor to
gain authority. Darwin exec remains a further join.

A writable overlay needs a separate EROFS-lower identity, alias, copy-up,
upper-permission and remount comparison using the existing managed-volume
investigation. Preserve its indexed-FID recipe. The earlier OverlayFS result
does not transfer merely because the new lower image is read-only, and that
comparison does not supply startup ownership or authenticate a guest caller.

Darwin execution, guest-root and saved-ID behavior, writable-volume persistence,
package lifecycle, interrupted-update recovery, authenticated distribution and
unchanged upstream sudo each retain their existing separate qualification
requirements. No public guest syscall interface or production activation is
enabled by this checkpoint.
