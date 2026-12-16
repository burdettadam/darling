# Independent installation-generation publisher

`publish-image-generation.py` constructs and publishes a complete installation
image from a private, completed staging input. Publication is append-only and
does not activate a generation. This unit adds no CMake install hook, Debian
maintainer-script hook, launcher selection, metadata admission, migration,
current-generation selector, or garbage collector.

Existing [partial declaration catalogs](../../cmake/guest-metadata.md) and
[payload completion records](../../cmake/guest-metadata-payloads.md) retain their
formats and meanings. The publisher requires an additional complete-image
envelope; it cannot promote a partial installed namespace by copying only its
declared subset. The current normal installation has not supplied that envelope
or complete coverage.

## Two deliberately distinct entry points

The production CLI is:

```sh
python3 -I -B tools/install/publish-image-generation.py \
  --staging /absolute/private/completed-stage \
  --store /absolute/private/generation-store
```

Before accessing either caller-selected directory, it requires actual native
real/effective/saved UID and GID zero and filesystem IDs zero, isolated Python
execution, full identity UID/GID maps, and the same user namespace as the procfs
PID 1 observation. The program/parser and directory hierarchies must be
root-controlled. Directory hierarchies, source/store backing, and code files
are restricted to observed, non-ID-mapped ext-family mounts. Production source,
metadata and output objects require native UID/GID `0:0`.

The protection observation uses the public Linux x86_64 `statx` unique-mount-ID
and `statmount` basic interfaces. Unknown architecture, missing syscall support,
missing result masks, ID mapping, other filesystem types, or denied observations
refuse native trust. This is an intentionally restricted supported source,
not a general filesystem-owner attestation. The current ordinary-owned source
checkout and ordinary test process cannot pass production preconditions.

The separately named Python function `publish_development_component()` executes
the real copy, namespace verification, synchronization and no-replace publication
under equal nonzero native IDs. It produces the distinct on-disk kind
`darling-development-image-generation`, with
`development_untrusted: true` and `native_root_protection_observed: false`.
Those markers remain in both the generation and the returned receipt. There
is no CLI option, environment switch, or successful mocked root precondition
that selects this component. Changing the native owner of such an output later
does not turn its embedded development record into a production generation.

The production process, interpreter and system libraries are trusted installer
inputs. This component does not attest an entire native software stack or defend
against a native administrator deliberately changing that stack or its storage.

## Completed staging input

The installer must construct a fresh private staging directory, finish all
payload transformations, close its writable handles, and cease writing before
invocation. This publisher does not capture a live package tree or stop other
installers. Its nonblocking locks on the actual staging and store directories
serialize cooperating publishers; they are not mandatory locks against arbitrary
writers. Source checks detect observed changes and bind copied bytes to the
explicit manifests.

The staging directory must be owned by the executing native account and have
mode `0700`, with exactly:

| Name | Required input |
| --- | --- |
| `tree/` | The complete physical image namespace, rooted at a private `0700` directory |
| `metadata/` | A private `0700` directory containing the exact selected component catalogs, `generation.manifest`, and `payloads.manifest` |
| `image.json` | The new explicit complete-image envelope |

All three belong to the same retained native mount as the staging root.
Metadata files must be single-link, regular, no-follow inputs, owned by the
publisher and not group/other writable. No unexpected directory entry is
removed or silently ignored.

The envelope has exactly these fields; digest strings in this schematic example
stand for the exact 64 lowercase SHA-256 digits of the existing manifest bytes:

```json
{
  "format": 1,
  "kind": "darling-complete-image-input",
  "coverage": "complete",
  "installation_complete": true,
  "runtime_admitted": false,
  "staging_id": "0123456789abcdef0123456789abcdef",
  "root": {"uid": 0, "gid": 0, "mode": "0755"},
  "components": ["cli", "core"],
  "declarations_sha256": "<exact generation.manifest SHA-256>",
  "payloads_sha256": "<exact payloads.manifest SHA-256>",
  "regular_aliases": [["bin/tool", "bin/tool-alias"]]
}
```

The staging identifier is explicit provenance supplied by the installer. A
separate random 128-bit generation identifier is created by each publication;
neither identifier is inferred from a filename, host inode, declaration digest,
or payload content. The publisher cannot prove the historical freshness of a
staging directory merely from its identifier. Fresh construction remains the
trusted installer's responsibility; it is not an automatic legacy importer.

Components are a sorted unique list of valid component names. The existing
generation manifest must contain exactly those catalogs and their exact hashes.
Catalogs still say `coverage: partial`; the new envelope and exact namespace
verification supply a separate whole-image claim. The original producer's
strict parser is reused without altering it. The payload file set must exactly
match the union of regular-file declarations.

Every entry and searched physical ancestor must be explicitly declared. The
root has its own explicit UID/GID/mode tuple because the existing catalog API
does not represent the empty root path. No guest value is derived from native
ownership, permissions, package names, or system-looking paths. Source native
fields bind actual observations and alias topology only.

## Namespace and alias checks

The publisher inventories the entire source through held directories and
no-follow leaf descriptors. The inventory must equal the declaration union plus
the separately declared root. It refuses missing or additional entries, implicit
ancestors, unexpected native owners, mount crossings, directory revisits,
unsupported types, changed metadata/bytes, or changed named leaves.

The supported object types are directories, regular files and symlinks.
Symlink target text is copied literally; absolute or parent-relative text does
not authorize following it or importing a target outside the image. A symlink
with multiple native links is unsupported and rejected.

Every regular hard-link group must be explicitly listed as a sorted set of at
least two paths. Groups must be disjoint and deterministically ordered. All
members must have identical declared UID/GID/mode and payload size/hash. Actual
source identity and native link count must match the declared group exactly;
extra links outside the image, undeclared aliases, and falsely declared aliases
are refusals. Identical bytes alone never create an alias group.

All regular data is copied into new destination inodes, without source hard
links, reflinks, or native ownership copying. Declared aliases are then linked
only within that new destination. Destination and source inode sets must be
disjoint. Separate publications also never reuse the earlier generation's
payload inodes. The source is inventoried again before publication and must
still match its earlier complete observation and bound manifests.

## Fixed native backing projection

Intended guest metadata is preserved in the generation manifest. Native output
metadata is a separate, fixed private construction policy:

| Object | Production native metadata |
| --- | --- |
| Generation root and every directory | UID/GID `0:0`, mode `0700` |
| Every regular payload or metadata file | UID/GID `0:0`, mode `0600` |
| Symlink | Native creator ownership and exact literal target; no target traversal |

No native set-ID or execute bits are applied from a guest declaration. For the
ordinary component, the same private modes use that ordinary account's native
UID/GID and the output remains explicitly untrusted.

This projection is input to a later reviewed backing arrangement. It does not
make the current ordinary server able to traverse or execute the production
image. Owner mapping, read-only presentation, mode-zero behavior, guest access
decisions and native executable routes remain separate work.

## Publication and retained generations

The store must already exist as a private directory, independent of the staging
directory's physical ancestry. It can contain only recognized private generation
or pending-generation directories. Existing contents are preserved; an unknown
entry causes refusal rather than cleanup.

Construction uses a fresh `.pending-<generation-id>` directory. The finished
bundle contains `tree/`, exact original `metadata/` bytes, the original envelope
as `input.json`, and `generation.json`. The new manifest records explicit root
and entry metadata, aliases, all input hashes, the independent generation ID,
the native backing policy and the permanently false runtime/qualification flags.

Before publication the producer verifies complete destination coverage, payload
hashes, type/link topology, fixed private modes, copied input bytes and source
independence. It closes writable payload descriptors and synchronizes regular
files and directories in child-before-parent order. Symlinks are no-follow
leaves whose actual parent directory is synchronized.

Every created object retains an independent `O_PATH` lifetime reference, and
the generation container retains a read-only directory reference until final
verification or cleanup ends. Opening those pins happens while the original
creation descriptor is still alive. None is a retained writable payload FD.
The staging `tree` name is also rechecked against its original live directory
descriptor immediately before publication, so a detached old tree cannot stand
in for a replacement staging namespace.

One `renameat2(RENAME_NOREPLACE)` publishes the complete directory under
`generation-<generation-id>`. There is no replacement fallback. The store
directory is synchronized and the published root, exact copied input bytes,
manifest, payloads and topology are read back. No old generation is opened for
writing, selected, migrated, or garbage-collected.

The original lower remains an independently copied, private tree. A later
read-only bind alone would not establish these properties: it cannot eliminate
a writable source hard link, an outstanding writable descriptor, or a writable
alternate pathname. This implementation closes its writable descriptors and
creates no such source links. Root-controlled storage plus an append-only
trusted installer protocol provides the stated protection; there is no claim
of kernel-enforced immutability against a native administrator.

## Failure and recovery behavior

Before the publication call is attempted, cleanup first requires the exact
pinned pending root and complete equality with the writer's created-object
ledger. It then removes only those descriptor-relative objects. A substituted
root, changed object, mount crossing or unknown entry leaves the pending tree
in place. The publisher never recursively deletes a caller-selected input or
another generation.

The ledger is backed by the live nonwritable descriptors through the failure
boundary, rather than bare device/inode numbers that could be reused. Failed
pin allocation makes cleanup ineligible and retains pending output. All pins
are closed in a final cleanup scope. Before creating a pending directory the
publisher checks the process's soft descriptor limit against the live descriptor
count, required pins and traversal workspace. An insufficient limit leaves the
store untouched. The publisher reports the required capacity and never changes
process limits. A later allocation failure still follows the same pin and
retention rules.

Once publication is attempted, errors retain the unselected output. A failure
after the actual rename never withdraws the generation. An ambiguous rename
result records `published: null`; a known successful rename followed by failed
synchronization/readback records `published: true` and an overall failed result.
No pointer selects either result. A successful receipt says
`published-unselected`, not runtime admitted.

`generation_container_identity` describes the containing generation directory;
`image_tree_root_observation` separately describes its image root. Their native
device/inode and mount observations are live verification data, never durable
guest object keys or substituted installation metadata.

Process interruption can leave an incomplete pending directory or a complete
unselected generation. The code provides no automatic crash scavenger. Pending
names are never generation names, and old generations remain untouched. The
synchronization order is implemented, but power-cut recovery and filesystem
durability are not qualified by the ordinary tests.

## Bounds and focused controls

The bounded scope permits 1–16,384 image entries, 128 catalogs, 64 image path
components, and 4,095-byte printable ASCII physical paths. Metadata bytes are
bounded to 64 MiB for the catalog set, envelope and generated manifest
individually; the existing declaration manifest remains bounded to 32 KiB.
Regular files are bounded to 1 GiB and the declared regular-file total to
16 GiB, counting explicitly declared aliases. A store holds at most 4,096
recognized names for this bounded implementation. Unsupported sizes fail;
these bounds are not evidence that the current complete Darwin image fits.

Run the focused ordinary controls with:

```sh
timeout -s KILL 60 python3 -I -B tests/image-generation.py
```

The suite performs actual ordinary file copying, hard-link creation, symlink
preservation, synchronization, no-replace publication/collision, and production
CLI refusal. It checks full coverage and missing ancestors, metadata separation,
alias conflicts and external links, byte/depth bounds, source independence,
retained earlier generations, input/output substitution, and failures before,
during and after publication. Injected I/O errors are confined to ordinary host
controls. A compiled public-header control verifies the native observer's ABI
sizes, offsets, masks and syscall number without making a privileged call.

Missing required tools, skipped tests or an empty test suite cannot produce a
passing result. No test mocks a root success, executes a root publisher,
mounts a filesystem, runs a Darling guest, or installs a package. All wider
qualification fields stay false.

## Provenance and unresolved integration

The implementation uses this project's authored declaration/payload contracts,
the existing descriptor-based installation readers, and public interfaces:

- [Python descriptor-relative filesystem operations](https://docs.python.org/3/library/os.html)
- [Linux rename and no-replace publication](https://man7.org/linux/man-pages/man2/rename.2.html)
- [Linux file and directory synchronization](https://man7.org/linux/man-pages/man2/fsync.2.html)
- [Linux advisory locking](https://man7.org/linux/man-pages/man2/flock.2.html)
- [Linux mount observations](https://man7.org/linux/man-pages/man2/statmount.2.html)

Native ABI declarations were checked against public local Linux UAPI headers;
no external implementation or restricted Apple material was used.

Remaining production inputs include complete authored installation metadata,
actual private full-image staging, supported native-root publication evidence,
generation-aware startup/admission and a reviewed native backing provider.
Existing indexed-overlay symlink metadata failures remain failures. This
publisher does not weaken them, activate guest set-ID, or reuse an indexed
upper against a replacement lower. Existing-volume migration and retention
reclamation require separate implementations.
