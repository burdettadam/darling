# Shared guest XAR backend

The shared CLI and GUI component builds libarchive 3.8.11 once as
`/usr/lib/libdarling_xar_archive.dylib`. The installer submodule implements
`XARArchive` against this target for both the installed CLI and Installer.app.
The library uses Darling's guest configuration, Expat for reading, libxml2 for writing, zlib, bzip2, lzma,
iconv and the release's portable BLAKE2 sources. The system component still
owns the public SDK, libarchive.2.dylib, bsdtar and cpio. The standalone
xar command and libxar use the same private backend. `metadata.patch`
exposes the existing Expat events, verified digest and libxml2 output callbacks
to libxar. Only the native adapter requires a hashed TOC. The installer
retains its own policy. The 79 public functions in the original installed header
are listed in `public-symbols.txt`. Private codec and parser routines are excluded.

Initialize submodules and LFS before configuring. On a fork, run
`python3 tools/configure-submodule-remotes.py` first. A recursive checkout
provides the pinned upstream release. The guest build requires the host
`patch` program (Ubuntu package `patch`) and works without network access
or Git metadata at configure time. There is no backend selection option.

```sh
cmake -S . -B build -G Ninja -DCOMPONENTS=stock,jsc -DDARLING_XAR_TESTS=ON
cmake --build build --target guest-xar-probe guest-xar-reader guest-xar-writer guest-libxar-test installer InstallerApp
python3 src/libarchive-xar/fixtures.py build/nested.xar
python3 src/libarchive-xar/package.py build
head -c 1200000 build/large.pkg > build/cut.pkg
```

Install the matching guest build before running the probes. See
`.github/workflows/libarchive-xar.yaml` for the full test sequence.
The Linux host tests compile the same adapter and exercise short input,
nested gzip, storage exhaustion via /dev/full, descriptor cleanup and
recovery, and a 24 MiB payload under a 48 MiB address-space limit.
The generated fixtures use the [public XAR format](https://github.com/mackyle/xar/wiki/xarformat).
For rollback use parent commit `97330d4fa8e461746c7a50f385e2ab15b051e718`
with its recorded submodules, a fresh build directory and its documented
configuration. Never mix the installer and parent revisions.

## Provenance

[Upstream source and license](https://github.com/libarchive/libarchive/blob/03036ffa409a2aa1c5bbad35be2202641a040fda/COPYING)
cover the pinned release by Tim Kientzle and contributors. Preserve the
original notices, COPYING and THIRD-PARTY-NOTICES.md with distributions.
The installer uses public libarchive APIs and a private mode accessor.
Native format callbacks are private to the guest library and libxar.
No private Apple code was used.

## Installer behavior

Each lookup opens an independent libarchive cursor over the source Reader.
A 64 KiB input buffer and contiguous data blocks feed a temporary file for
each opened member. The file closes with the returned Reader. Payload bytes
are never accumulated in a growing buffer. Budget temporary space for the
sum of simultaneously open decoded members. Metadata, decompressor state
and the returned file list have their own memory costs. Repeated lookups
parse the table of contents again.

The large fixture orders metadata after the payload in the XAR heap. Tests
exercise backward seeks, independent reader lifetimes, case-insensitive
lookup, short final reads, full rereads and truncated input. The large fixture also distinguishes
absent permissions from explicit 0000, 0640 and 0777 values.

## Mode presence and regression coverage

The public libarchive API reports 0777 for both missing and explicit 0777
modes. The pinned reader already recognizes the distinction while parsing.
`mode.patch` retains its HAS_MODE flag on the current reader before the
entry metadata is freed. The adapter queries the flag only after reading
a matching header. An omitted mode leaves the installer free to choose its
0644 default. This private accessor is confined to the private library.
The workflow patches a disposable host export and CMake applies the patch
to a build-tree copy of the reader. Updating the pin requires checking this patch.

The fork workflow builds fixtures on Linux with bsdtar from libarchive-tools.
It runs the unchanged `tests/installer.sh` in a separate guest prefix.
`run-suite.sh` checks that both aliases resolve to the installed binary.
The suite uses the installed commands and normal guest receipt database.
The suite selects its Distribution tests according to JavaScriptCore
availability. The expanded workflow requires JavaScriptCore to be detected
and verifies a JavaScript choice is actually evaluated. The GUI check
drives the installed application with the existing installer-ui.sh test
on a dedicated Xvfb display. It runs in a separate guest prefix with an
isolated window manager. The test sends keystrokes and must never run
against a shared display.

## Native interoperability gate

The installed xar and the pinned libarchive writer each produce a single
regular file with fixed bytes, mode and timestamp. Each reads the other's
output. The host checks both TOCs, encoding, checksum algorithms and actual
digests for stored, gzip, bzip2 and LZMA members crossed with SHA-1, SHA-256
and SHA-512. The tests exercise standard streams, repeated content, hard links,
per-file compression and property filters. The Linux host also checks ACLs,
extended attributes, script annotations and symbolic links. Native callers
can write unhashed archives explicitly but cannot open them through libxar.

The command, PackageKit and xip_extract_cpio must resolve their XAR imports
against the installed libxar. The guest exercises xip_extract_cpio on a
synthetic PBZX stream. `guest-libxar-test` exercises descriptor opens,
metadata, iteration, verification, streaming, archive-to-archive copies,
subdocuments, certificate transport and a signing callback. The callback
returns opaque test bytes. No certificate or signature trust is inferred.

For the original native engine, use parent `27b1f50e8c4a4a1f96909f599e71c8cc5ffdf56d`
with its recorded gitlinks and a clean build directory.

## Removal checkpoints

The [installed installer checkpoint](https://github.com/burdettadam/darling/actions/runs/50577905633)
and [native compatibility checkpoint](https://github.com/burdettadam/darling/actions/runs/50605813549)
both passed on the x86_64 guest. The second ran the adapter with the old
sources excluded, before deleting them. Its 32 native checks comprised
12 interchange cases, five command options, 13 PackageKit checks, one XIP
fixture and the libxar API test. The workflow checks all 79 original public
declarations. It does not promise the other 110 implementation symbols
found in the old dylib, which included private parser and codec routines.
The old 3.3.2 SDK port retains its original install name and XAR stubs.
Other guest slices remain subject to their own qualification.

## Isolated sudo package delivery

The hosted job runs the fork's existing upstream sudo recipe against the
same build and verified source manifest. It creates a script-free XAR
package from the isolated stage, installs into an empty test directory,
and compares regular-file bytes and modes, link targets, signed image
hashes and the package receipt. The fixture strips special permission bits
and copies hard links as separate files. It tests transport of staged
files only. It does not execute sudo, change the system sudo installation,
or qualify ownership, set-ID behavior, authentication or policy.
