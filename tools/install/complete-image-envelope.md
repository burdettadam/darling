# Authored complete-image envelope producer

`complete-image-envelope.py` fills the input-authoring gap between the existing
partial installation catalogs and the standalone image publisher. Given a
finished, private stage in the publisher's fixed layout, it verifies every
physical path, declared payload byte, and regular-file hard-link group before
adding `image.json`. It derives no guest UID, GID, or mode from native metadata.

The [December 3 coverage review](complete-image-coverage-2026-12-03.md) records
earlier gaps. Every new installation still needs an independent coverage check.
Generating declarations neither publishes a generation nor enables filesystem
authority.

## Build the CLI plan

For a full Mach-O CLI build, configure with `-DCOMPONENTS=cli` and
`-DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS=ON`. The option defaults to off.
It writes `guest-image/declarations.json` in the build directory after checking
the seven catalogs from this configuration. The CLI plan specifies guest root
UID 0, GID 0 and mode 0755 independently of the native staging directory.

The normal install includes the Command Line Tools SDK. For a runtime image,
also configure with `-DDARLING_SEPARATE_CLT_SDK=ON`. This keeps the SDK and
its version alias together in a separate install component. Use a fresh
destination for each tree. An SDK left in the runtime prefix from a previous
install will fail the complete-namespace check.

```sh
DESTDIR="$runtime" cmake --install "$build"
DESTDIR="$sdk" cmake --install "$build" --component clt_sdk
```

Use only the runtime prefix for the image plan below. The SDK remains
available for development installations. Runtime verification does not cover
the SDK or authorize mounting it in a protected guest.

## Stage an ordinary installation

After a full install with prefix `/usr`, stop all writers. Use an empty
private directory outside the installed prefix and the plan from that build.
For example, with absolute paths and a fresh 32-digit lowercase hexadecimal
staging ID, run

```sh
mkdir -m 700 "$stage" &&
python3 -I -B tools/install/complete-image-envelope.py \
  --from-prefix "$DESTDIR/usr" --staging "$stage" \
  --declarations "$build/guest-image/declarations.json" --staging-id "$staging_id"
```

This optional path requires equal nonzero real, effective and saved native
IDs for each of user and group. The source tree and catalogs must be on
the prefix mount. It checks the complete installation, copies independent
files and declared hard-link groups, preserves literal symlinks and rechecks
both inputs. It uses private native modes for the copies. Guest owners and
modes remain in the catalogs. A component install cannot supply full payload
receipts. On failure, retain the partial stage for inspection and start any
retry in a new empty directory. No source file is moved or replaced.

## Stage a protected native installation

`--native-installed-prefix` is a separate production-input copy path, not an
ordinary-mode trust override. It requires actual equal real/effective/saved
root IDs, native filesystem IDs, the initial identity-mapped user namespace,
and root-controlled copies of the envelope, publisher and declaration parser.
Run the installed programs with `python3 -I -B` from a protected hierarchy.
The prefix, plan and private empty stage must have root-protected ancestry and
the selected installation must be quiescent:

```sh
sudo /usr/bin/python3 -I -B "$protected_tools/tools/install/complete-image-envelope.py" \
  --native-installed-prefix /usr --staging "$private_stage" \
  --declarations "$protected_plan" --staging-id "$staging_id"
```

The source walk refuses any non-root-owned or cross-mount input and writable
native files or directories before opening their data or descending. The only
exception is a root-owned native mode-1777 directory that is explicitly
authored as an empty guest mode-1777 leaf: no declared descendants, no
observed children, and no child opened. This copies the directory into the
private stage without treating its writable contents as trusted. Any
unexpected child refuses the input. It handles the explicitly authored
temporary-directory leaves without relaxing the public runtime-lower
projection, which still requires protected native modes.

The full existing manifest, payload and alias checks remain mandatory.
The result records `native_installed_prefix_checked` independently of
`native_root_protection_observed` (which remains false for the input
producer), publication, selection and runtime admission. A separate call to
the production publisher must verify the completed stage again. Failure
retains any copied stage for inspection; do not retry into it.

For an already prepared stage, omit `--from-prefix`. Its `tree` and
`metadata` directories correspond to the contents of `libexec/darling` and
`share/darling/guest-metadata` under the installed prefix.

## Inputs and output

The caller supplies an absolute, canonical path to each input. The initial stage
contains exactly these two private directories:

```text
stage/tree/
stage/metadata/<each explicitly selected component>.json
stage/metadata/generation.manifest
stage/metadata/payloads.manifest
```

`stage`, `tree`, and `metadata` must be mode `0700`, owned by the caller's equal
real/effective native UID and GID, and on the same observed mount. Every physical
object below `tree` must have that native owner; every metadata file is a
single-link regular file with that owner and without group or other write
permission. No path component is followed through a symlink. The separately
supplied authored declaration file follows the same regular-file rule.

The caller must finish the installation and stop all other writers before
invocation. The producer takes a nonblocking advisory lock on the retained stage
directory and checks source identities and contents repeatedly. This is a
cooperating-installer protocol; it does not prove that no previously opened
writable descriptor exists, prevent a malicious same-owner writer, or replace
the protected native-root hierarchy required by the production publisher.

The metadata files retain their existing formats and meanings:

- Component JSON catalogs still say `coverage: partial` and
  `runtime_admitted: false`; they contain explicit intended guest values.
- `generation.manifest` binds the exact selected catalog files and their bytes.
- `payloads.manifest` binds that generation and the bytes of every declared
  regular file. A partial payload receipt alone does not cover an entire tree.

The new authored input has exactly this schema (the digest shown here is a
placeholder for the SHA-256 of the exact selected generation manifest):

```json
{
  "format": 1,
  "kind": "darling-complete-image-declarations",
  "coverage": "unverified",
  "installation_complete": false,
  "runtime_admitted": false,
  "root": {"uid": 501, "gid": 502, "mode": "0755"},
  "components": ["cli", "core"],
  "declarations_sha256": "<64 lowercase hexadecimal digits>",
  "regular_aliases": [["bin/tool", "bin/tool-alias"]]
}
```

Root metadata is mandatory because the partial catalog's path language excludes
the empty root name. IDs are explicit integers in `0..4294967294`; all-ones is
not a persisted identity. Modes are exactly four octal digits. Components and
alias groups must be sorted and distinct. Every alias group has at least two
regular-file members, and groups cannot overlap. An empty `regular_aliases`
array explicitly requires every regular object to have exactly one tree name.

Successful completion adds only `stage/image.json`, mode `0600`, with the
existing publisher's `darling-complete-image-input` schema. Its root,
components, aliases, and declaration digest come directly from the authored
input; its payload digest comes from the exact observed manifest. It sets
`coverage: complete` and `installation_complete: true` only after comparing the
whole observed physical namespace with the declarations. `runtime_admitted`
remains false. Existing catalogs, manifests, native ownership, modes, and
payload bytes are left in place.

## Author the plan with CMake

The new opt-in module is `cmake/darling_complete_image.cmake`. It includes the
existing partial-declaration module and supplies these two additional functions:

```cmake
include("${DARLING_SOURCE}/cmake/darling_complete_image.cmake")

# Existing explicit declarations for every physical image entry go here.
darling_declare_guest_metadata(PATH bin TYPE directory
    UID 0 GID 0 MODE 0755 COMPONENT core)
darling_declare_guest_metadata(PATH bin/tool TYPE file
    UID 123 GID 456 MODE 6755 COMPONENT core)
darling_declare_guest_metadata(PATH bin/tool-alias TYPE file
    UID 123 GID 456 MODE 6755 COMPONENT cli)

darling_install_guest_metadata_declarations()
darling_declare_guest_image_alias("bin/tool" "bin/tool-alias")
darling_generate_guest_image_declarations(
    ROOT_UID 501 ROOT_GID 502 ROOT_MODE 0755
    COMPONENT core COMPONENT cli)

# Retain the existing payload completion rule after the actual install rules.
darling_install_guest_metadata_payloads()
```

Each alias call authors one group. Its literal path arguments, including
semicolons, remain data. Calls must be ordered by their first member; members
within a group must also be ordered. A second finalization or late alias
declaration is rejected. `COMPONENT` is repeated for each selected component;
omitting root metadata, inventing a component without a generated catalog, or
selecting a child without its explicitly declared directory ancestors fails at
configure time.

The module writes `${CMAKE_BINARY_DIR}/guest-image/declarations.json`, separate
from `${CMAKE_BINARY_DIR}/guest-metadata`. It does not install an additional JSON
file into the partial-catalog directory. It hashes the selected catalog set
using the existing generation-manifest ordering and grammar. If a caller selects
only some components, the stage must contain the matching selected generation
and payload receipts; this function does not manufacture a component-install
completion receipt. Configure-time output remains unverified until the actual
finished stage is checked.

## Invoke the producer

```sh
python3 -I -B tools/install/complete-image-envelope.py \
  --staging /absolute/private-stage \
  --declarations /absolute/build/guest-image/declarations.json \
  --staging-id 0123456789abcdef0123456789abcdef
```

The staging ID is an explicitly selected 32-digit lowercase hexadecimal value.
The CLI requires isolated Python with bytecode writing disabled. The Python API
is `complete(stage_path, declaration_path, staging_id, *, fault=None)`; `fault`
is a per-invocation control callback, has no CLI switch, and changes no trust or
admission rule.

The success receipt has `status: completed-unadmitted`, `completed: true`, the
image and input digests, entry counts, and publication observations. It always
reports `native_root_protection_observed: false`, `selected: false`, and all the
existing publisher qualification flags as false. An ordinary-ID success cannot
be converted to native-root publication evidence by changing a mode argument;
there is no such argument.

The producer imports the existing sibling `publish-image-generation.py` and its
fixed `cmake/guest-metadata-payloads.py` parser. It uses their actual descriptor
binding, namespace inventory, payload checks, and strict input contract. The
finished stage is parsed again through the unchanged publisher parser. The
publisher independently repeats input checks and applies its own protection,
publication, and output rules. The ordinary host controls use only
`publish_development_component`, whose result is permanently untrusted.

## Coverage, alias, and boundedness checks

Every observed directory, regular file, and symlink below `tree` must have one
explicit declaration of its actual type, and every declaration must have an
observed object. All intermediate physical directories must be explicit too.
Unknown paths, missing paths, unsupported object kinds, changed bytes, literal
symlink-target changes, unexpected components, and stale receipt digests refuse
completion. No glob, recursive permission rule, implicit directory default, or
native stat translation supplies missing metadata.

The producer compares actual retained native `(device, inode)` observations only
to verify the topology of this finished staging tree. These observations are
not managed-volume persistent object keys. Actual regular aliases must exactly
match the authored groups, and their declared UID/GID/mode and payload bytes
must agree. Native link counts must equal the observed in-tree group size;
external hard links and symlink hard links are refused. These checks preserve
the existing publisher contract and do not reinterpret the separate indexed
OverlayFS observations or their still-failing symlink-link-count requirements.

Inherited limits are 128 catalogs, 16,384 nonroot entries, 64 path components,
4,095 printable-ASCII relative-path characters, 1 GiB per regular file, 16 GiB
of declared regular bytes, and the publisher's aggregate metadata limit. The
CMake alias declarations additionally cap the total membership at 16,384 and
the number of groups at 8,192. Source contents are reread around publication;
the implementation favors a bounded explicit check over an incremental cache.

## Publication and failure semantics

The writer holds its newly created exclusive pending regular file open. It
writes and synchronizes those bytes, revalidates the complete input and pending
object, then uses actual `renameat2(RENAME_NOREPLACE)` to install `image.json`.
There is no weaker rename fallback. It synchronizes the stage directory,
revalidates the source, and reads/parses the resulting envelope before reporting
completion. Source payload synchronization and generation publication remain
the publisher's responsibility; these envelope syncs are not a power-loss
qualification.

Before a publication attempt, failure removes the pending name only when that
name still identifies the retained object created by this invocation. A
substituted or unverified name is preserved. An old envelope, an unexplained
pending file, or any other initial stage entry causes refusal before writing.

Once rename has been attempted, failure does not delete either possible output.
`publication_attempted` is true; `envelope_written` is null until rename returns
success and true afterward. The receipt remains failed, never completed. A
post-rename synchronization or acknowledgement failure can leave an intact
envelope and does not establish a successful durable close. The caller must
retain that receipt, inspect the stage, and obtain independently revalidated
input for any later publisher attempt. This tool has no automatic recovery,
generation-selection, old-generation deletion, package-lifecycle, guest
execution, or runtime-admission path.

## Build a read-only CLI image offline

Use a private, quiescent stage and the `image_sha256` from its completion
receipt. The ordinary-user stream reads one file at a time, preserving
literal symlinks and declared hard links. It uses the same native modes as
the verifier below. The original catalogs retain the guest UID, GID and
mode. The image contains only the physical tree.

For Composefs, use `--all-root` at image creation. The server's
`immutableProjection` check requires native UID and GID zero on the backing
objects, including directories and symlinks. Without this flag the tar
import preserves the ordinary builder's IDs. The flag affects only the image.
Keep the staging tree user-owned and retain the authored guest metadata.

This example uses Bash and erofs-utils 1.7.1. Run it from the repository
root with absolute paths. Use the tar stream only as image builder input.
The tree can include absolute guest symlinks.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
extracted_tree="$work/extracted"
python3 -I -B tools/install/stream-image-projection.py \
  --staging "$stage" --image-sha256 "$image_sha256" |
  mkfs.erofs --all-root --tar=f -b 4096 -T 0 -x -1 "$work/cli.erofs"
fsck.erofs --extract="$extracted_tree" --no-preserve-owner --preserve-perms "$work/cli.erofs"
python3 -I -B tools/install/verify-image-projection.py \
  --staging "$stage" --projection "$extracted_tree" --image-sha256 "$image_sha256"
```

Keep `pipefail` enabled. Rechecking the stage can fail after streaming has
started. Reject the output if any step fails. Extract directly into a fresh
location because the resulting directory is read-only. This rehearsal
does not publish or select a generation, mount the image or admit guest
ownership. Since extraction uses `--no-preserve-owner`, verify the native
owners independently on the read-only mounted image. Compare the mounted
Composefs tree to that same image before startup qualification.

## Check a read-only copy offline

Keep the completed stage and the original receipt. From a private ordinary-user
workspace, compare an independent backing tree or a filesystem extraction with
the stage. Supply the receipt's `image_sha256` for the input envelope. A raw
filesystem image digest or a kernel fs-verity digest has a different meaning.

```sh
python3 -I -B tools/install/verify-image-projection.py \
  --staging "$stage" --projection "$extracted_tree" --image-sha256 "$image_sha256"
```

This check uses the installer's full-image limits and checks both trees against
the authored payloads, literal links and alias groups. The rehearsal uses the
ordinary caller's native IDs, mode 0555 for directories and files with any guest
execute bit, 0444 for other files and 0777 for symlinks. Guest permissions and
ownership remain in the catalogs. Keep both trees quiescent during comparison.
The verifier writes neither tree. A match establishes agreement at inspection
time only. It grants no native protection, mounting rights or runtime authority.

## Focused controls

`tests/complete-image-envelope.py` configures and installs a real CMake fixture,
preserves actual internal hard links into a fresh ordinary-owned private stage,
completes the envelope, and passes it to the actual development publisher. The
authored root and file metadata deliberately differ from native ownership and
mode. Negative controls perform actual tree/metadata substitution, symlink and
hard-link operations, content changes, advisory locking, pending-file
substitution, and bounded per-invocation I/O failures. Missing native CMake,
root execution, unequal native IDs, skipped controls, or zero controls are
reported as blocked rather than successful.

```sh
CMAKE=/absolute/native/cmake python3 -I -B tests/complete-image-envelope.py
```

These are installer-input and ordinary native-file controls. They make no claim
about a complete normal image, a native-root publication, a mount, an installed
package transaction, or guest execution.

## Qualify the actual installed CLI on the active fork

The explicit full integration marker `[ci native-legacy-plan]` alongside
`[ci full-acceptance]` enables the existing CLI declaration generator in
the matched fresh build. If configuration cannot author the complete plan,
the candidate fails without silently selecting an ordinary substitute.
After installation, before guest fixtures modify the installed tree,
`tools/upstream-sudo/qualify-native-cli-image.sh` observes actual coverage,
copies the committed tools and the generated plan into a private root
directory, and runs the production envelope and publisher. It retains
the coverage, completion and publication receipts in the workflow logs.
The generation is deliberately unselected and removed with the disposable
test directory; a subsequent runtime gate must qualify a separately retained
generation, public lower projection and exact startup binding before
activating protected legacy ownership. The normal guest gates are unchanged.
