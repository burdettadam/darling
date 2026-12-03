# Installed payload observations

The ordinary full install now calls `darling_install_guest_metadata_payloads()`
after its payload and declaration rules. This records the contents of every
regular file named in the explicit guest metadata catalogs. The existing
`darling_install_guest_metadata_declarations()` API remains usable on its own:
declaration-only fixtures and component installs do not claim to have observed
installed file contents.

The new install-time helper uses host Python 3.7 or newer and its standard
library. Full payload finalization requires CMake 3.14 and its `CMP0082 NEW`
install ordering. The root minimum is raised from 3.13 to 3.14; the
declaration-only module remains usable with CMake 3.13. The existing full direct
install shutdown hook uses the runtime installation prefix and runs first.
The root base-image directories and aliases follow, before `add_subdirectory(src)`
installs component files through aliases such as `etc` and `var`. The payload
finalizer follows all payload and catalog rules. Staged installs still skip shutdown. This avoids both reading old
subdirectory bytes and stopping containers only after their files were replaced.
It needs no third-party Python package or new runtime service. Normal
Darling runtime loading remains in darlingserver. The declared guest UID, GID
and mode are never inferred from the installed native files.

## Format and source binding

`share/darling/guest-metadata/payloads.manifest` contains strict JSON:

```json
{
  "format": 1,
  "kind": "darling-guest-payloads",
  "declarations": "<SHA-256 of the exact generation.manifest bytes>",
  "files": [
    {
      "path": "physical/lower/name",
      "size": "1234",
      "sha256": "<SHA-256 of the installed regular-file bytes>"
    }
  ]
}
```

Digests use 64 lowercase hexadecimal characters. Size is a canonical unsigned
decimal **string**, including `"0"` for an empty file. A string preserves the
full integer range across JSON implementations. The server parser accepts
uint64 sizes; capture is separately bounded to 1 GiB. Directory and symbolic-link
declarations remain in the declaration generation. They do not receive content
records or recursively include undeclared children. The `.manifest` name avoids
colliding with the valid component catalog `payloads.json`.

The file set must equal the regular-file declaration set, with no missing,
duplicate or extra paths. Output uses a deterministic ordering of the existing
SHA-256 literal-path keys. Those configure-time ordering keys are neither object
identities nor proof of origin; they are not emitted. The server accepts any
unique array order and hashes the exact manifest bytes as a separate content
identity. Changing payload bytes can therefore change the payload identity while
leaving the explicit metadata declaration generation unchanged.

The producer receives the configured declaration-generation digest. It checks
the installed generation against that value, verifies the exact catalog names
and each catalog's digest, then parses the same bounded explicit schema. It
rejects duplicate fields, invalid physical paths, noncanonical numeric values,
unknown fields, conflicting paths and declared non-directory ancestors. A
retired extra catalog remains a refusal; this feature does not silently remove
old or administrator-created files.

## Native reads and publication

For each regular declaration the producer walks its physical parent components
using held directory descriptors and no-follow opens. It opens the final file
read-only, close-on-exec and nonblocking, verifies that it is regular, and hashes
the bytes through that descriptor. FIFOs, symbolic links, directories and missing
payloads fail instead of being read as regular files. This path implements
installation names; it does not implement guest path resolution or establish
guest access rights.

The producer compares native size, mode, owner/group, modification/change times
and device/inode before and after reading, and checks the final leaf still names
the observed file. It then rechecks declaration bytes and the catalog filename
set. These checks detect observed changes; they do not prove that all files were
observed at one instant or make native payload bytes immutable.

Metadata input and output are bounded to 64 MiB, declaration manifests to 32 KiB,
catalogs to 128 and declarations to 16,384. The producer hashes at most 1 GiB per
regular file and 16 GiB across one invocation. It streams contents rather than
buffering the installed payloads in memory. A larger source fails explicitly;
it does not produce a partial file set.

Before an ordinary catalog update, its CMake install script withdraws the old
payload manifest. This includes selected-component catalog updates and failures
validating the generated catalog source. The full payload producer also
withdraws its previous ordinary record before validation. A full successful
finalizer writes into a new private file, sets mode `0644`, renames that file to
`payloads.manifest`, and verifies readback. Failed writes remove only the owned
temporary file. Failed readback withdraws the producer's own published inode.
Unknown existing directory entries are not deleted.

The finalizer honors runtime `CMAKE_INSTALL_PREFIX` and `DESTDIR`, and adds the
new file to CMake's install manifest. It rejects the `INSTALL_PARALLEL` project
property because its completion record depends on preceding install rules.
CMake documents that enabled parallel installation can run subdirectories
independently; see the [property contract](https://cmake.org/cmake/help/latest/prop_gbl/INSTALL_PARALLEL.html)
and [install command](https://cmake.org/cmake/help/latest/command/install.html).
The [CMP0082 contract](https://cmake.org/cmake/help/latest/policy/CMP0082.html)
explains why a textually last root rule is insufficient under the old policy:
subdirectory installation would follow it. The finalizer refuses that policy.
The existing `InstallSymlink` helper still embeds its configured prefix; support
for a runtime prefix in this finalizer and the shutdown hook does not establish
relocation support for the entire legacy install layout.

This is **not a whole-install transaction**. Installation must be serialized by
its owner. Invalidation occurs during the declaration phase, not before every
payload write. An install interrupted before reaching that phase can leave an
older record; existing readers can retain older snapshots. A native administrator
can also change a file after observation. No epoch, anti-rollback rule, atomic
payload update, concurrent-installer arbitration or power-loss recovery protocol
is claimed. New full-generation and prefix-lifecycle authority remain separate
work.

## Server use

An eager `InstallationDeclarations` snapshot accepts an absent payload manifest
as the existing declaration-only state. If present, the manifest must pass the
strict parser, declaration digest and exact file-set checks. The production
protected-input path applies its existing native protection requirements to this
new input too. Conflicting content records for retained hard-link aliases reject
the snapshot.

`capturePayload` additionally requires a caller-supplied read-only regular-file
descriptor, the exact retained snapshot token and membership in that snapshot.
It does not reopen an installation O_PATH member or upgrade native permissions.
The server copies the provided file, applies native write/grow/shrink/final seals,
then hashes the **sealed copy** against the installer record before returning
its read-only view. The resulting bytes and source binding can outlive the
original snapshot. The original native inode remains mutable. See the
[server contract](../src/external/darlingserver/tests/guest-metadata.md).

These inputs do not activate public guest ownership, access checks, set-ID
execution, merged-overlay origin or persistent prefix metadata. An immutable
copy matching an installation record still needs the operation's trusted
credential and route decision before it can authorize guest behavior.

## Focused controls and provenance

```sh
CMAKE=/absolute/path/to/cmake python3 -I tests/guest-metadata-payloads.py
```

The controls exercise real staged CMake installs and the actual Python producer,
including real child-directory installs through the base-image aliases and updates, shutdown-before-write and
failed-child ordering, full/component updates, exact byte and metadata separation, literal
path characters, hard links, empty files, catalog changes, interrupted I/O,
explicit byte bounds and nonregular inputs. The server's separate driver
executes the actual CMake finalizer, reader and immutable capture together.
Neither driver runs a guest or qualifies package-manager transactions.

This implementation uses the project's authored declaration contract, Python's
[descriptor-relative filesystem interfaces](https://docs.python.org/3/library/os.html),
and the public Linux [open](https://man7.org/linux/man-pages/man2/open.2.html) and
[rename](https://man7.org/linux/man-pages/man2/rename.2.html) contracts. No external
implementation code or restricted Apple material was used.
