# Installation guest metadata declarations

Ordinary Darling installation now has an explicit source for a bounded subset
of its **intended guest UID, GID, and mode**. The
[declaration module](darling_guest_metadata.cmake) produces a deterministic
catalog per installation component and a digest manifest for the configured
catalog set. These are build declarations: no filesystem or executable policy
consumes them as guest authority.

This producer is part of normal CMake installation. It has no dependency on a
qualified sudo stage, a running guest, or prerequisite sudo results. It reads no
native file ownership or mode to determine the guest values. Production of the
catalog requires only CMake; Python is used by the focused host controls.

## Declaring an installation object

Authors declare the intended values explicitly beside the corresponding
installation work:

```cmake
install(FILES example.conf DESTINATION libexec/darling/private/etc COMPONENT core)
darling_declare_guest_metadata(
    PATH private/etc/example.conf TYPE file
    UID 0 GID 0 MODE 0644 COMPONENT core)

InstallSymlink(private/etc "${CMAKE_INSTALL_PREFIX}/libexec/darling/etc" COMPONENT core)
darling_declare_guest_metadata(
    PATH etc TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core
    TARGET private/etc)
```

The declaration does not create, inspect, chmod, or chown the described object.
Its native installation command remains responsible for the payload. At the end
of ordinary installation declarations, call
`darling_install_guest_metadata_declarations()` once. Later declarations or a
second finalization are errors.

`PATH`, `TYPE`, `UID`, `GID`, `MODE`, and `COMPONENT` are mandatory; no defaults
are inferred. `TARGET` is mandatory for a symlink and forbidden for other types.
Unknown or repeated argument keys are errors. The API preserves literal quoted
or bracketed CMake arguments, including semicolons, quotes, backslashes, spaces,
`${...}`, and `@...@` text. It JSON-escapes string data without evaluating it.

| Field | Contract |
| --- | --- |
| `PATH` | Physical name relative to the installed lower root, without a leading/trailing slash, empty component, `.` or `..` component. Nonempty printable ASCII, at most 4,095 bytes and 64 components. |
| `TYPE` | Exactly `directory`, `file`, or `symlink`. A file declaration does not supply a content hash or describe hard-link identity. |
| `UID`, `GID` | Canonical unsigned decimal from 0 through 4,294,967,294. Signs, leading zeroes, other numeric spellings, and the all-ones sentinel are rejected. |
| `MODE` | Exactly four octal digits, stored as text. Special mode bits can be declared but acquire no runtime effect from this catalog. |
| `COMPONENT` | An explicit 1–64 character name, starting with a letter or digit and containing only letters, digits, `.`, `_`, `+`, or `-`. CMake-false names are rejected because a false selected component can invoke all-components installation. |
| `TARGET` | The literal symlink text, nonempty printable ASCII and at most 4,095 bytes. Absolute targets and `..` remain literal. The producer does not resolve, normalize, or authorize the target. |

These are bounds of this declaration API, not new guest pathname or filesystem
limits. Unsupported declarations fail configuration rather than being silently
omitted. A configuration can contain at most 4,096 declared records across at
most 128 component catalogs.

Every duplicate physical `PATH` is an error, including an identical repeated
record or a record in another component. There is no overwrite or component
precedence. A file or symlink cannot be the lexical ancestor of another declared
entry. That check applies across components and in both declaration orders;
declaring a child first cannot conceal a later incompatible ancestor. Directory
ancestors are allowed. Implicit ancestors are remembered for conflict checking
but do not acquire declarations of their own.

The names describe the physical lower namespace. For example, ordinary
installation creates `var -> private/var` and then installs through `var/root`.
Its declaration explicitly names `private/var/root`. The producer does not
translate `var/root` with host `realpath`, a guest lookup, or an alias rule.
Declaring that child below the declared `var` symlink would be rejected.

## Connected coverage and output

The initial [top-level installation declarations](../CMakeLists.txt) cover
28 literal base-image objects in component `core`: 14 directories and 14
symlinks. The authored guest IDs are `0:0`; the authored modes are `0755` for
ordinary directories, `1777` for the existing shared temporary directories, and
`0777` for symlinks. The native installation commands and permissions are
unchanged.

The ordinary [framework helpers](darling_framework.cmake) also declare the
physical version directory, framework binary, listed resource files and resource
directory. A current version declares its framework and `Versions` directories,
`Versions/Current`, main binary alias and resource alias. The iOSSupport alias,
when requested, carries its exact computed relative link text. Private,
iOSSupport, custom-root and nested parent/version layouts use the physical
destination already selected by the installation helper. The guest values are
authored in the helper: `0:0`, with `0755` for binaries/directories, `0644` for
resource files and `0777` for symlinks. No native mode supplies these values;
the separated framework helper still installs its native binary as an ordinary
`FILES` payload with its existing native mode. Its non-current binary retains
the actual installed basename `<name>_<version>`; the declaration does not
invent a `<name>` file or alter the native install rule.

A resource source that is a symlink at configuration time is omitted from this
partial catalog, because CMake's `install(FILES)` preserves that link and the
resource list does not provide an explicit guest link declaration. It is never
declared as a regular file or resolved to label its target. Other listed
resources declare an intended regular file; a later generated/replaced source
can still differ, which is one reason runtime binding must validate final types
and catalog data alone cannot be admitted authority.

The framework catalog uses the same scoped CMake installation component as the
payload, including CMake's `Unspecified` component when no default is defined.
`NO_INSTALL` frameworks remain outside the catalog. Their native
`EXCLUDE_FROM_ALL` behavior is unchanged: an explicit component install may
include them, but this partial catalog does not claim them. A nested child does
not declare its parent's shared `Frameworks` link, which can be installed by
multiple children and can belong to a different `PARENT_COMPONENT`. Duplicate
payload destinations remain errors; the strict duplicate rule has not been
weakened to accommodate repeated helper calls.

Explicit declarations beside ordinary executable install rules add these
payloads:

| Component | Declared payloads |
| --- | --- |
| `core` | `sbin/launchd`, `bin/launchctl`, `usr/libexec/launchproxy`, `usr/libexec/shellspawn`, `usr/libexec/darling/vchroot`, and `System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist`. |
| `core_native` | Both installed names for `mldr`; both names for `mldr32` only when that existing build option is enabled. These are native loader payloads located in the lower image, not guest-compiled executables. |
| `cli` | The ordinary `sudo` shim only when selected, `sw_vers`, `codesign`, `dsmemberutil`, `darpath`, `softwareupdate`, `spctl`, and `system_profiler`. |
| `gui` | `usr/bin/open`. |

All these files are explicitly `0:0`, mode `0755`, except the shellspawn plist,
which is `0644`. The ordinary sudo shim is not declared set-ID. A qualified-stage
sudo selection still has its existing producer and prerequisite checks; this
batch supplies no declaration for that distinct payload.

This remains partial coverage. Implicit parents such as `System` and `Library`,
nested resource directories and symlink resources, a parent framework's shared link, the Android-only
dynamically named link, unconverted executable/library install calls, and all
other unlisted objects remain outside the catalog. No generic target scan or
native filesystem walk fills those gaps. A declared host-export symlink
describes only its own intended metadata; it grants no metadata or access
authority over its target. Every native installation command and permission
remains unchanged.

Each configured component's catalog is written to
`<build>/guest-metadata/<component>.json` and installed under
`<prefix>/share/darling/guest-metadata/<component>.json`, using the same explicit
installation component. Normal `DESTDIR` staging applies. A `core_native` or
other component-only install does not install the `core` catalog. An ordinary
all-components install includes the configured components' catalogs.

The same configure step writes `<build>/guest-metadata/generation.manifest`.
Its first line is exactly `darling-guest-metadata-generation 1` followed by a
newline. Each subsequent line contains the catalog's 64 lowercase SHA-256
digits, one ASCII space, its `<component>.json` filename, and one newline.
Complete filenames are sorted lexicographically; there are 1–128 records, no
blank lines and no trailing data. The digest covers each JSON file's exact
bytes. The SHA-256 of the complete manifest identifies this **declaration
snapshot**, not a monotonically increasing installation or immutable payload
generation. Identical declarations deliberately produce the same identity.

Only a full, unselected install publishes this manifest, after the catalog
install rules. Selecting even the default component does not publish it. A
component update can therefore leave an old manifest with mismatched bytes;
that set must be rejected by the production snapshot reader. A later full
install publishes the new complete configured set. A configuration with no
declarations produces neither a catalog nor a manifest.

CMake's ordinary file installation can skip a destination with the same
timestamp as its source. The small catalog and manifest installs explicitly
request copying, preserve their normal `0644` permissions and install-manifest
bookkeeping, and read back the exact configured SHA-256. This also detects a
generated declaration file changed after configuration. Copy settings are
restored before another install rule runs; native payload installation is
unchanged. Both `DESTDIR` and an install-time `--prefix` apply to these files.
The relevant CMake contracts are its
[file installation behavior](https://cmake.org/cmake/help/latest/command/file.html#copying)
and [component installation](https://cmake.org/cmake/help/latest/command/install.html).

The declaration artifact has this shape:

```json
{
  "format": 1,
  "kind": "darling-guest-metadata-declarations",
  "component": "core",
  "coverage": "partial",
  "runtime_admitted": false,
  "entries": [
    {"path":"private/etc","type":"directory","uid":0,"gid":0,"mode":"0755"},
    {"path":"etc","type":"symlink","uid":0,"gid":0,"mode":"0777","target":"private/etc"}
  ]
}
```

Ordering is deterministic and independent of the order of declarations,
configuration directories, install prefix, or staging path. The implementation
uses hashes of literal path strings only as internal configure-time keys and
ordering values. They are not native-object keys, content hashes, or generation
identifiers and are not emitted in the catalog. `format: 1` versions this build
declaration artifact; it does not choose the later runtime ownership persistence
format.

## Installed regular-file payload record

The ordinary full install now runs the separate
`darling_install_guest_metadata_payloads()` finalizer after payload and catalog
installation. It writes `payloads.manifest`, identifying the exact declaration
generation and the size/SHA-256 of every declared regular file. Catalog-only
installs retain the existing declaration API. Component catalog updates
withdraw a previous payload record; they do not publish a new complete one.
See [installed payload observations](guest-metadata-payloads.md) for the strict
format, native descriptor reads, bounds, immutable server capture and the
remaining transaction/authority limits.

## Admission, updates, and cleanup remain separate

A successful configure/install operation and a well-formed catalog do not
authenticate the declaration producer or prove that every named object exists,
matches the declared kind, belongs to the current installation, or retains the
same contents. A native root-owned catalog file or a digest of these bytes does
not supply that proof either. All entries remain unadmitted, including listed
entries. No default metadata applies to omitted entries.

The server's `InstallationDeclarations` reader is connected to its retained
Root/kernel-overlay startup references. It has separate untrusted parsing and
snapshot interfaces, and a production protected-input path. The latter must
verify descriptor-bound host control, the exact manifest/catalog set, every
declared physical object and conflicting hard-link declarations before
publishing a protected declaration snapshot. See the server's
[reader contract](../src/external/darlingserver/tests/guest-metadata.md).
That state is still separate from runtime ownership admission.

No shared metadata query, access/open check, ownership or mode change, creation,
copy-up or executable privilege decision uses this catalog as authority. Those
operations still need coherent authenticated credentials, object/ancestor
resolution, native backing access and persistent origin handling. A matching
pathname cannot identify the origin of a pre-existing prefix or mirrored upper
object. Holding a declared inode does not make its payload bytes immutable.

Installation update/removal is not an atomic generation protocol here. A stale
catalog can remain after a component stops declaring objects. Direct uninstall
now uses a validated generation's explicit catalog inventory and conservatively
recognizes a matching payload manifest; unlisted or unvalidated metadata is
retained and reported. Catalog presence cannot establish installation presence,
current component selection, completeness, freshness, or authority. A new full
manifest does not silently remove retired component catalogs. The protected
snapshot reader rejects any extra catalog, so the installation owner must
remove retired files explicitly before that set can be accepted. This is a
content-consistency and protection protocol, without signing, anti-rollback,
payload-update atomicity or prefix migration.

## Focused validation

Run from the repository root, with CMake on `PATH` or selected explicitly:

```sh
python3 -B tests/guest-metadata-declarations.py
CMAKE=/absolute/path/to/cmake python3 -B tests/guest-metadata-declarations.py
```

The focused cases execute the real CMake module in private projects and use real
CMake installs. They cover the actual top-level base-image install/declaration
block, direct and `DESTDIR` staging, component isolation, explicit values that
differ from native metadata, omitted objects, deterministic output, literal
CMake/JSON data, both-order ancestor conflicts, duplicates across components,
required fields, and all API bounds. The additional framework cases execute both
real installation helpers with tiny native build artifacts substituted for the
Mach-O compilation graph. They exercise actual target/file/resource/symlink
installs, current and non-current versions, nested/custom/private/iOSSupport
layouts, component selection, excluded payloads and duplicate/invalid paths.
The non-current separated-framework control executes its actual layout and
install blocks with an inert artifact substituted for the compilation graph.
The existing full non-current graph has a duplicate slice-alias declaration;
this test neither changes that unrelated rule nor claims that build succeeds.
Program cases use the actual CLI/GUI install code and the selected core/loader
install blocks with tiny native executables. These verify payload presence,
native modes, literal target associations, optional `mldr32`, and component
catalog isolation without a Darling build. They do not qualify framework
functionality, loader execution or installed-generation admission.

Missing CMake reports `BLOCKED` with a
nonzero exit. The registered host test is `guest_metadata_declarations`, with a
60-second timeout and `FAIL|BLOCKED` failure expressions.

The original 28-object increment passed **22/22 cases in 3.275 seconds** locally. The exact new root
CTest registration, extracted unchanged into a private CMake project, also
passed **1/1 in 3.37 seconds**, retaining its timeout and failure expressions.
That checks the registration command; it is not a complete root build.
A separate native
comparison executed the unchanged base-image install block from
`bc011b4585fea54af2705c1f1099c0caccdd7faa` and the current block in private
`core` stages. All **34 lower objects** had identical types, modes, native IDs,
and literal symlink targets. The current installation additionally emitted the
separate 28-entry declaration catalog; no intended guest values were derived
from those native observations.

The [eighteenth composed execution](../tools/upstream-sudo/EIGHTEENTH-CANDIDATE-RESULTS.md),
root `092e31bc8e46d751a4eddfbeb335c1da5c266bf7`, passed complete source
compilation/installation and all 146 required host cases. The registered
`guest_metadata_declarations` case passed in 5.35 seconds. This confirms the
new registration in the full build in addition to the focused local controls.
The retained Actions log contains only tails of ordinary install output and
does not expose the installed catalog's path or bytes; it supplies no direct
installed-catalog readback or admission observation. That reporting limit
does not establish that installation omitted the file.

The later framework/executable coverage extension passed **33/33 focused cases
in 8.050 seconds** locally with CMake 4.5.1, including the original 22 cases.
This source extension was not present in the eighteenth candidate; its local
result does not amend that historical run or claim a new complete-image build.

The focused declaration controls do not build the entire Darwin image, run a guest, qualify a
package-manager transaction, authenticate an installed generation, or activate
runtime ownership. The implementation and controls are independently written
from the repository's ordinary install rules and the explicit declaration
contract; no external implementation or restricted source was copied.
