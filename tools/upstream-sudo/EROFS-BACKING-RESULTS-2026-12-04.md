# EROFS backing investigation: results and development decision

4 December 2026, America/Denver.

**Later continuation:** the user authorized a bounded Linux 7.3 VM on the same
public runner. The [complete follow-up passed](EROFS-LINUX73-RESULTS-2026-12-04.md)
with the original native probe unchanged. This report preserves the Linux 7.0
observations below; its host-kernel blocker is not a claim that the newer tested
profile is blocked. Production admission and guest qualification remain false.

**Keep EROFS as an immutable-image candidate; do not adopt the tested direct
source-FD profile on the current supported runner.** Both hosted attempts built
and checked the image, then stopped before mounting. The diagnostic attempt
identified an unsupported source parameter type on Linux 7.0, rather than a
failure of the later read, mapping, identity or execution checks.

The useful completed architecture result is independent of the image format:
a separate native-readable directory projection behind protected ancestry
allowed post-drop lazy access through one retained directory descriptor. The
strict private directory control did not. This removes the assumption that
lazy access requires EROFS or a retained descriptor for every image entry.
It does not yet establish an immutable production backing or guest admission.

This investigation follows the [storage-audit boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md).
Its complete compact receipts are in the [evidence directory](local-evidence/erofs-backing-2026-12-04/README.md).
Unchanged upstream sudo remains **NOT_QUALIFIED**.

## Exact source and execution

| Attempt | Published source | Hosted run and job | Result |
| --- | --- | --- | --- |
| Initial comparison | `7f023225c3f5a2f0c0a66202259ca3bb1eb162e6` | [47302942957](https://github.com/burdettadam/darling/actions/runs/47302942957), job `144938744134` | Native comparison blocked; workflow failed. Mount error was generic syscall 431 / `EINVAL`. |
| Diagnostic comparison | `ce979c8b2045280715424b7e2c823fb409e74aff` | [47304125564](https://github.com/burdettadam/darling/actions/runs/47304125564), job `144942697537` | Native comparison blocked; workflow failed. Exact failure was setting the source FD. |

The second source changes diagnostic reporting, records the actual kernel's
EROFS configuration, and narrows irrelevant formatter-help output. It leaves
the image format, mount API calls, permission projection and qualification
requirements unchanged. Both runs used the public fork's existing
`ci-approval` environment and `ubuntu-26.04` runner. The observed kernel was
`7.0.0-1020-azure`, x86_64; the installed erofs-utils package was `1.9.1-1`.
The formatter's own banner reports `1.9`.

The root baseline before this work was
`856d80a07849f8b0615cc91b8f05851219f880c7`. The server remains
`6cf95cf0b66e6ffee2af93402a830cd52e6af8b0`; no runtime or server implementation
was changed. The final results checkpoint adds documentation and receipts to
the diagnostic source. All eleven source-bound investigation inputs remain
byte-identical to that tested source.

## What was compared

The fixture has nine authored entries plus its root: five regular-file names,
four directories including the root, and one literal symlink. It includes a
declared hardlink pair, a separate file with identical bytes and guest metadata,
a guest mode-zero file, and a deterministic 4 MiB file. The executable is a
small inert Linux fixture, not Darwin code or upstream sudo.

The actual complete-image-envelope producer and production publisher authored
the strict private control. They returned `completed-unadmitted` and
`published-unselected`. Explicit guest metadata stayed in the guest policy.
The separate projection copied bytes into distinct native inodes and recreated
only the declared hardlink relationship. Native ownership remained `0:0`.

| Property | Private published directory | Separate directory projection | EROFS of the projection |
| --- | --- | --- | --- |
| Native layout | Directories `0700`, files `0600` | Directories `0555`, data `0444`, declared inert executables `0555` | Image built from the same projection; mounted metadata not observed |
| Protected ancestry | Root-owned private ancestors | Root-owned private ancestors | Root-owned private image and target |
| Retained backing descriptors between operations | Root and one preopened control file | One root directory | Not reached |
| Post-drop lazy file open | Refused with `EACCES` | Passed | Not reached |
| Existing captured file read | Passed | Lazy sampled reads passed | Not reached |
| Mapping and inert native exec | Outside this control's scope | Passed | Not reached |
| Full FID alias partition and reopen stability | Outside this control's scope | Passed | Not reached |
| Same-UID sibling direct/proc access | All four attempts refused | All four attempts refused | Not reached |
| Read-only filesystem enforcement | Not provided by this control | Not provided by this control | Not reached |

```mermaid
flowchart TB
    A["Explicit guest fixture"] --> B["Published private tree"]
    B --> C["Preopened read passed; lazy open refused"]
    B --> D["Separate readable native projection"]
    D --> E["Directory access and identity checks passed"]
    D --> F["EROFS build and checker passed"]
    F --> G["Source-FD mount refused on kernel 7.0"]
    G -.-> H["Mounted EROFS checks not reached"]
```

## The exact EROFS blocker

The second run successfully opened an EROFS filesystem context, then called:

    fsconfig(context, FSCONFIG_SET_FD, "source", NULL, image_fd)

It returned `EINVAL` (22) at `fsconfig-set-source-fd`. The filesystem-context
error queue reported `e Non-string source`. This was before
`FSCONFIG_CMD_CREATE`, `fsmount` or `move_mount`.

The observed kernel configuration includes `CONFIG_EROFS_FS=m` and
`CONFIG_EROFS_FS_BACKED_BY_FILE=y`. File-backed support alone is therefore not
sufficient for this profile. Upstream Linux 7.0's EROFS implementation accepts
its backing source by pathname, while support for an already-opened source FD
was added by [commit 058884d234889bac5f71f77bc317adf7868a0f6d](https://github.com/torvalds/linux/commit/058884d234889bac5f71f77bc317adf7868a0f6d)
and merged with [erofs-for-7.3-rc1](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/8f421dfec2347c67f5f8c261fbfdee407ac5e20f).
The current kernel documentation describes that newer capability.

The observed refusal agrees with that source history. Kernel release alone
must not become a production admission rule: a vendor backport or different
configuration still needs the exact feature check. Conversely, a generic
EROFS or file-backed capability check must not be mistaken for source-FD
support.

The wrong-digest control used the same verification-and-mount function and
refused before `fsopen`, with unchanged mount information. No loop device,
path-source substitution, alternate mount recipe or inode-number fallback was
attempted. A deliberately evaluated compatibility profile would be separate
work, with its own source identity and confinement proof; it is not a passing
fallback in these receipts.

## Completed observations

### Image construction

For each hosted invocation, two builds with identical source, options, timestamp
and UUID produced byte-identical image files. `fsck.erofs --extract` and both
superblock/statistics inspector commands returned zero. The image used 4096-byte
blocks, disabled xattrs, explicit native root ownership and no compression.
It contained 1,033 blocks, totaling 4,231,168 bytes, and reported nine inodes.

The diagnostic image SHA-256 was
`7984199c066d9e75e54db6eb9504f27b4c3549c8b4e2d64eedef63bc7c89cd65`;
UUID `4c6df270-1b36-5546-84db-ceb58ec46383`. The policy digest, original
generation ID and generation-manifest digest are separately recorded in the
native receipt. The UUID includes the private invocation identity, so the two
hosted attempts are not expected to produce identical images. This is a
within-invocation repeat-build observation, not a cross-host reproducibility
or performance benchmark.

The inspector's object counts are consistent with the authored alias topology.
They do not substitute for the unreached mounted EROFS object/FID checks.

### Native access and isolation

The private control retained its root descriptor and one preopened executable
descriptor. After the actual privilege transition, hashing the preopened file
succeeded, while opening that file lazily through the private root failed with
`EACCES`.

The projection actor retained one root descriptor between operations and
opened each object as needed. Sampled reads matched expected bytes at the
start, page boundary, middle, tail and EOF. Read-only data mapping and a
read/execute mapping of the inert native executable passed. Its separate exec
child closed private directory capabilities, executed through a close-on-exec
file descriptor, and the payload confirmed that no descriptor above standard
input/output/error survived exec. The fixture did not hash the entire file
for each sampled read. This is an access/lifetime result, not continuous
integrity or a throughput measurement.

The projection obtained identity-only handles for all ten paths using the
fixed `AT_EMPTY_PATH | AT_HANDLE_FID` request. Handles were stable across
close/reopen and formed exactly nine groups: only the declared hardlink pair
shared one group. The equal-content independent file remained a separate
object. No open-by-handle operation was used.

The directory actors and their independently observed sibling processes had
real, effective, saved and filesystem UID/GID `1001`, supplementary group
`1001`, zero effective/permitted/inheritable/ambient capabilities,
`no_new_privileges=1` and non-dumpable status. The capability bounding set was
not zero. This differs from the earlier C++ factory fixture's
`no_new_privileges=0` and does not change or inherit its production proof.

For each completed directory case, the sibling lacked the retained directory
capability and received `EACCES` for direct tree access, direct payload access,
the broker's proc-FD path and its proc-root path. Native root reacquisition
attempts were refused. Descriptor retirement, child and namespace reaping,
private fixture removal and unchanged outer mount state were observed. There
was no successful EROFS mount/unmount cycle to report.

### Evidence integrity

Both runs reported identical before/after source and tool inventories. The
diagnostic run's retrieved native stdout and stderr match the hashes recorded
by the ordinary controller; every source hash matches the exact Git commit.
Independent review confirmed the result scope.

The initial log transport redacted part of an unrelated literal OCI
authentication example in formatter help. Its retrieved native JSON is
preserved as delivered, but its whole-output hash cannot be reconciled with
the original controller hash. No masked text was reconstructed. The second
run retains only the help lines actually used plus the help output hashes and
byte counts; its receipt is fully reconciled. The first attempt remains in the
evidence rather than being replaced by the diagnostic result.

## Development decision and next work

1. **Keep libarchive for archive mechanics.** This investigation changes no
   packaging producer or shared installer decision. An image filesystem is
   a backing candidate with different responsibilities.
2. **Keep a directory candidate in the backing decision.** Its completed
   access controls show that per-entry retained descriptors are not the only
   possible design. The tested projection itself is not a read-only
   filesystem. A production directory candidate still needs a deliberate
   immutability/confinement design and binding to authenticated guest policy.
3. **Keep EROFS conditional on a supported, measured mount profile.** The
   current direct-FD profile is blocked on the approved runner. Revisit it
   when that host exposes the required feature, or deliberately design and
   review a separate compatibility profile. Do not upgrade infrastructure or
   widen the production ext4/private-tree checks merely to make this probe
   pass.
4. **The next runtime join still belongs in the existing authority.** Once
   backing selection and confinement are resolved, connect a narrow actual
   guest open/read/exec slice through the existing metadata, path and
   open-description layers. Bind the image's new objects to the explicit
   guest graph. A generated image does not inherit the publisher's native
   inode bindings.

The native broker deliberately read `private/config` through mode `0444` while
its authored guest mode remained `0000`. That is the separation being tested;
the shared guest permission engine must enforce guest refusal in the later
join. The passing native executable does not test a guest set-ID transition.

The existing indexed-FID OverlayFS profile and its earlier 27 results remain
unchanged. The readable projection does not qualify writable upper permissions,
copy-up, replacement or remount identity. EROFS remount/FID checks remain in the
fixed probe but were never reached. Trusted selection remains empty;
production activation remains `EOPNOTSUPP`. Guest authority, Darwin execution,
saved-ID behavior, unchanged upstream sudo, continuous integrity, delivery,
package lifecycle, migration and crash recovery remain unqualified.

All work stays on the user's forks. The protected integration/PR refs and held
drafts remain untouched. Only the two bounded native jobs above were added;
no broad guest build, historical ledger replay or additional infrastructure
was used.

## Primary mechanism sources

- [Linux 7.0 EROFS implementation](https://github.com/torvalds/linux/blob/v7.0/fs/erofs/super.c)
- [Linux 7.0 filesystem context handling](https://github.com/torvalds/linux/blob/v7.0/fs/fs_context.c)
- [Current EROFS documentation](https://docs.kernel.org/filesystems/erofs.html)
- [Linux mount API](https://docs.kernel.org/filesystems/mount_api.html)
- [Source-FD implementation commit](https://github.com/torvalds/linux/commit/058884d234889bac5f71f77bc317adf7868a0f6d)
- [Linux 7.3 EROFS merge](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/8f421dfec2347c67f5f8c261fbfdee407ac5e20f)
