# Installer-owned Composefs startup selection

`select-composefs-installation.py` publishes one explicit selection for an
already prepared protected installation. It binds the authored generation and
manifest to an independently selected Composefs image, logical volume, installed
helper and permitted native launcher UID/GID. It does not construct an image,
install code, mount a filesystem, start Darling, or change guest ownership.

The runtime reads the fixed `selection.json` name beneath its build-configured
installation root. An empty configured root keeps the legacy startup path. A
configured root requires a valid record; absence or rejection does not fall back
to legacy startup. The installation pathname is not a runtime environment,
command-line or guest RPC selection input.

## Record and fixed layout

The record is bounded to 4,096 bytes and contains exactly these fields:

| Field | Explicit meaning |
| --- | --- |
| `format` | Integer `1` |
| `kind` | `darling-composefs-startup-selection` |
| `generation_id` | 32 lowercase hexadecimal digits identifying the published guest policy generation |
| `manifest_sha256` | Nonzero SHA-256 of the exact `generation/generation.json` bytes |
| `image_fsverity_sha256` | Nonzero kernel fs-verity SHA-256 digest, not a raw hash of the image bytes |
| `volume_id` | Nonzero 16-byte logical volume identity, written as 32 lowercase hexadecimal digits |
| `helper_sha256` | Nonzero SHA-256 of the exact installed `code/darling-composefs-mount` bytes |
| `launcher_uid`, `launcher_gid` | Explicit installer authorization constraints, integers from 1 through 4,294,967,294 |
| `guest_activation` | Boolean `false` |

The runtime compares the permitted IDs with the independently captured current
launcher identity. Its final native IDs and supplementary groups come from that
runtime identity, never from arbitrary credentials in a record. The selector
contains no group list and no guest UID, GID or mode. Guest metadata remains in
the independently authored and hash-bound policy.

The fresh installation root must contain exactly `code`, `generation`, `mount`
and `repo`. The writer adds `selection.json` alongside those directories.
`generation` holds the selected published policy inputs; `repo` is the maintained
Composefs repository. It must not be confused with the separate strict store
whose entries are `generation-<id>` and `.pending-<id>`. The selector writer refuses
that store layout and does not insert files into it.

## Production invocation

Install this script and its sibling `publish-image-generation.py` as protected
native-root code first. The installer must finish and synchronize the existing
helper, generation inputs and Composefs publication before selecting them, and
must stop writing those inputs. Supply independently chosen values; discovering
an owner or a digest in a directory does not authorize selecting it.

```sh
python3 -I -B /usr/libexec/darling/install/select-composefs-installation.py \
  --installation /var/lib/darling/installations/user-1000 \
  --generation-id "$GENERATION_ID" \
  --manifest-sha256 "$MANIFEST_SHA256" \
  --image-fsverity-sha256 "$IMAGE_FSVERITY_SHA256" \
  --volume-id "$VOLUME_ID" \
  --helper-sha256 "$HELPER_SHA256" \
  --launcher-uid 1000 --launcher-gid 1000
```

These are installer inputs, not variables consumed by the Darling runtime.
The command requires real/effective/saved and filesystem native IDs zero,
isolated Python with bytecode writing disabled, full identity UID/GID maps and
the shared publisher's native user-namespace checks. It refuses ordinary
execution before accessing the selected installation path. Program and input
ancestry must be root-controlled on the supported unmapped ext-family backing;
the installation root is private `0700`.

The implementation imports the existing publisher's descriptor-bound directory,
metadata-read, identity, native-mount and no-replace publication helpers. Fixed
children remain on the installation mount and are held through publication.
The manifest must match both its explicit ID and exact digest, and retain its
installed-generation provenance. The helper must match its explicit digest,
be executable, single-link and have no set-ID bits or file capabilities.
The coordinator independently validates its supported static ELF contract before
execution; the writer does not add a second ELF parser.

The registered image must be the expected symlink
`repo/images/<digest>` to `../objects/<first2>/<remaining62>`, and the regular
image object remains held independently. Production publication measures its
actual digest using `FS_IOC_MEASURE_VERITY`; an absent/unsupported measurement
or a different digest refuses publication. The existing helper and capture
layers still validate repository format, fs-verity profile, mounted image,
authored policy and runtime confinement.

The writer uses a nonblocking advisory lock on the installation directory to
serialize cooperating installers. This is not a mandatory lock against an
administrator changing files. It rechecks the held input objects, named paths,
exact root membership, empty target and kernel image measurement before and
after publication. Source changes fail the operation.

## Atomic publication and failure behavior

The writer creates one unpredictable `.selection-pending-<id>` file with
exclusive creation and no symlink following, writes the bounded canonical JSON,
sets `0600`, and synchronizes the file. After repeating the input checks, it uses
the existing `renameat2(RENAME_NOREPLACE)` helper to publish `selection.json`,
synchronizes the installation directory and reads back the exact bytes and held
object identity. An existing selector or leftover pending entry is an error.
There is no silent replacement, weaker rename fallback or automatic recovery.

Before rename is attempted, failure cleanup removes only this writer's pinned
pending file if its name and directory are still verifiable. Substituted paths
are retained. Once rename is attempted, both possible outputs are retained: an
ambiguous acknowledgment reports `selection_published: null`; a successful rename
followed by synchronization or verification failure reports
`selection_published: true` with an overall failed status. An installer must
inspect that failure before retrying. The tool does not remove the published
record or change an earlier selection.

The success status is `selection-published-unadmitted`. File/directory syncs are
implemented, but ordinary file tests do not qualify power-loss recovery or make
the other installation inputs part of a single database/filesystem transaction.
The receipt keeps runtime, guest execution, package lifecycle and qualification
flags false. Mutable SQLite state and cross-store recovery remain separate work.

## Focused ordinary controls

```sh
python3 -I -B tests/composefs-installation-selection.py
```

The controls exercise real filesystem publication, ownership and byte readback,
nonblocking lock contention, existing-selector and wrong-store refusal,
manifest/helper mismatches, symlink/hardlink and writable-code refusal, image
registration and target checks, changed input and pending-name refusal,
post-rename failure, ambiguous rename acknowledgment, the public ioctl ABI, and
actual refusal to measure a non-verity ordinary file.

Positive host controls call the separate ordinary-only
`publish_development_component()` Python API. It emits the permanent on-disk kind
`darling-development-composefs-selection`, which the runtime parser refuses.
Its fixture image is not verity-enabled; `image_fsverity_measured` and native-root
protection remain false. There is no development CLI switch and no mocked root
or successful native fs-verity condition. Hashing fixture bytes does not qualify
the static mount helper, native startup, Darwin guest execution or sudo.

## Public mechanisms

- [Existing installation-generation publisher](image-generation.md)
- [Linux fs-verity API and distinction between digest and authorization](https://docs.kernel.org/filesystems/fsverity.html)
- [Python descriptor-relative filesystem operations](https://docs.python.org/3/library/os.html)
- [Linux no-replace rename](https://man7.org/linux/man-pages/man2/rename.2.html)
- [Linux file and directory synchronization](https://man7.org/linux/man-pages/man2/fsync.2.html)

The small ioctl binding uses the public Linux `linux/fsverity.h` contract, with
its constant, structure size and SHA-256 identifier checked against the installed
UAPI header. No external implementation or restricted source was copied.

## Optional format 2: explicit read-only stat reporting

The four arguments `--guest-device`, `--guest-stat-source backing-observation`,
`--guest-stat-flags`, and `--guest-stat-generation` must be supplied together.
The device is a positive signed 32-bit integer; flags and generation are explicit
uint32 values (zero is allowed). Format 1 has none of these fields and remains
unassigned. Format 2 requires all four, rejects unknown or partial values, and
keeps `guest_activation: false`. The publisher does not allocate a native device,
assert namespace-wide uniqueness, infer a timestamp policy from the image, or
restore native privileges. The protected startup coordinator carries the exact
reporting selection to its immutable authority before issuing any reference.
Public stat/statfs/getattrlist routing and collision-free device allocation remain
separate gates; the private metadata policy is not permission or activation.
