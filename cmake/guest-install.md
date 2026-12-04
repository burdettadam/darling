# Shared guest resource installation with libarchive

`darling_install_guest.cmake` couples a producer's selected files, directories
and literal links to two outputs: the existing guest metadata declarations,
and a standard pax archive built with native libarchive. The component's
installation consumes that completed archive. There is no second maintained
list of payload paths or hashes.

This is build and installation machinery. It does not select a runtime
generation, attest a package author, activate guest set-ID execution or grant
native privileges. The existing declaration catalogs, payload completion and
complete-image envelope retain their formats and requirements.

## Producer interface

Include `darling_install_guest` from a selected producer, then register the
exact entries it installs:

```cmake
include(darling_install_guest)

darling_install_guest_directory(ARCHIVE example-resources PATH usr/share/example
    GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0755 COMPONENT system)
darling_install_guest_files(ARCHIVE example-resources FILES example.dat
    DESTINATION usr/share/example
    GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0644 COMPONENT system)
darling_install_guest_symlink(ARCHIVE example-resources
    PATH usr/share/example/current TARGET example.dat
    GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0777 COMPONENT system)

darling_install_guest_archive(ARCHIVE example-resources)
```

Paths are physical guest-root-relative names, without `libexec/darling`.
`FILES` accepts source or generated files and an optional single-file `RENAME`.
Directories and symlinks have explicit paths; link targets remain literal.
All entries in an archive have the same explicit install component. Shared
parents may be declared by another component, as with existing declarations.
Registering children never grants guest metadata to an implicit parent.

The CMake interface rejects semicolons in source and installed pathnames:
Unix Makefiles cannot preserve them as prerequisites, and CMake's conventional
install manifest treats them as record separators. Source names containing
`$<` are also refused because CMake interprets them as generator expressions.
These limitations are reported during configuration. Spaces, dollar signs,
balanced brackets, quotes and hash characters remain literal; symlink target
text can also contain semicolons because it is not a build or manifest path.
Staged install manifests also preserve unmatched brackets and a trailing
backslash in installed basenames. The staging prefix is removed while records
remain newline-delimited text, before CMake's manifest serialization.

`GUEST_UID`, `GUEST_GID` and `GUEST_MODE` are always explicit. They pass through
the existing declaration API's validation. Files default to native `0644`,
directories to native `0755`, and links retain native symlink semantics. An
optional `NATIVE_MODE` on files or directories can select ordinary native
permission bits, but cannot restore native set-ID or sticky bits. Guest modes
including set-ID bits remain archive/catalog data. New native objects belong
to the installing account; guest owners are never restored onto native files.

Finish the producer with `darling_install_guest_archive`. Its optional
`DEPENDS` list names existing generation targets or additional inputs. Every
selected regular source is also a file dependency. The generated
`guest-archive-<name>` target participates in the normal build.

## Build artifacts and snapshots

CMake generates a private build plan with the selected source paths and guest
and native attributes. This JSON file is an internal command input, analogous
to a generated install script; it is not a checked-in resource inventory or a
runtime format. It avoids implementing a second parser for an archive format.

The native Python adapter uses opaque libarchive handles and public entry APIs
to write and read pax. No tar parser or archive header encoder is implemented
in the project. Selected regular files must be bounded regular inputs, not
links or special files. The adapter creates an archive and a SHA-256 sidecar;
installation checks both the artifact digest and its exact selected entries
before applying the independent native installation policy.

The archive filename includes the configured plan's digest. Changing selection,
destinations or policy therefore requires a newly built archive. Editing source
bytes triggers the ordinary build dependencies. `cmake --install` uses the last
completed archive for the current plan; it does not rebuild or reread current
source bytes. Missing build artifacts fail installation. This is the same
build-before-install requirement used for compiled targets.

An additional unselected file in a generator directory is not packaged. The
complete-image checks still reject unexpected files in a completed installed
namespace. The archive checksum detects a changed build artifact; it does not
authenticate an author, defend against an actor who can rewrite both artifacts,
or turn ordinary installation into an atomic protected publication.

Install components, `DESTDIR`, the installation prefix and CMake's file
manifest are preserved. A selected-component install still cannot emit the
existing full-generation or payload-completion records.

## Certificate producers

The certificate provider's CMake recipe owns the sorted certificate selection,
OpenSSL subject-hash aliases, bundle destinations and explicit guest policy.
Changes to selected certificate contents trigger reconfiguration so aliases
remain consistent. The original bundle generator runs unchanged. Its selected
outputs and input dependencies are explicit.

Seven plist files are installed directly from their authoritative source
resources. Only the three generated bundle files are taken from the generator
output. Extra generated leaves and modified unused plist copies have no effect
on the installed archive. The baseline producer still supplies 147 certificate
files, 147 aliases, ten bundle files and six directories under component
`system`, including with executables disabled.

Host certificate importer resources use a separate archive under their existing
`core` component. The executable retains its ordinary target install; its plist
and backup resources use this same shared mechanism.

## Dependency, provenance and scope

The build host needs Python 3.7 or later and the native libarchive shared library
on 64-bit Linux. The
guest libarchive target is not a host tool. Debian build dependencies include
`libarchive-dev`; RPM requires `libarchive`. No extra Python package is needed.
The dependency is loaded through its public C API; no libarchive implementation
is copied into this repository. Upstream documents BSD-style licensing, with
the distribution's file-specific notices remaining applicable.

Public references:

- [libarchive project and license](https://www.libarchive.org/)
- [Archive ownership and permission API](https://manpages.debian.org/unstable/libarchive-dev/archive_entry_perms.3.en.html)
- [Archive pathname and link API](https://manpages.debian.org/unstable/libarchive-dev/archive_entry_paths.3.en.html)
- [Archive writing API](https://manpages.debian.org/unstable/libarchive-dev/archive_write.3.en.html)
- [Disk extraction API](https://manpages.debian.org/unstable/libarchive-dev/archive_write_disk.3.en.html)

Implementation follows those public interfaces and existing project contracts.
The certificate generator is used as an existing opaque build tool; its
implementation was not inspected or copied. No restricted Apple implementation
was used. Focused native tests establish packaging and installation behavior;
they do not qualify certificate trust semantics or upstream sudo execution.
