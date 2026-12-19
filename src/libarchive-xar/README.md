# Guest XAR reader experiment

The opt-in build compiles libarchive 3.8.11 with a small mode-presence
patch, guest Expat and zlib. It provides a Mach-O format probe, a Reader
test and an optional backend for the standard CLI installer. The SDK,
installed libarchive.2.dylib and GUI stay unchanged. These checks cover package reading and
installation. Dylib compatibility and package trust remain separate work.

Use a configured Darling build with the system and CLI components, guest
executables, initialized submodules, Git, tar and patch. From the Darling root,
with a separate writable directory available next to the checkout, run

```sh
git clone --depth 1 --branch v3.8.11 https://github.com/libarchive/libarchive.git ../libarchive-3.8.11
cmake -S . -B build -DDARLING_XAR_SOURCE="$PWD/../libarchive-3.8.11"
cmake --build build --target guest-xar-probe
```

With the corresponding guest runtime installed, run the executable from
the host through Darling. Adjust the build path for a multi-config generator.

```sh
python3 src/libarchive-xar/fixtures.py build/nested.xar
timeout 120 darling shell "/Volumes/SystemRoot$PWD/build/src/libarchive-xar/guest-xar-probe" \
  "/Volumes/SystemRoot$PWD/build/nested.xar" </dev/null
```

Require exit zero, libarchive 3.8.11 and PASS. The test checks the entry name,
size, bytes and EOF for both stored and zlib-compressed content, plus
rejection of a truncated TOC and bad magic. The separate nested fixture checks paths, permissions,
multiple heap offsets and gzip data wrapped with deflate and bzip2. It reads
each member twice in separate passes, first as contiguous blocks and then
in 31-byte stream reads. Both paths must stop at the declared member size.
A successful run still leaves installer random-access reads and rewind
behavior to be tested separately. Fixtures are synthesized by the tests from the [public XAR format](https://github.com/mackyle/xar/wiki/xarformat).
No archive members are written to disk. Reset with
`cmake -S . -B build -DDARLING_INSTALLER_LIBARCHIVE=OFF -DDARLING_XAR_SOURCE=`.

## Provenance

[Upstream source and license](https://github.com/libarchive/libarchive/blob/03036ffa409a2aa1c5bbad35be2202641a040fda/COPYING)
cover the pinned release by Tim Kientzle and contributors. The build exports
COPYING and original source notices into the build directory. Retain them
with any redistribution (BSD 2-clause with individual file exceptions,
including BSD 3-clause). The integration uses the existing Darling guest
configuration and public libarchive API. No private Apple code was used.

## Installer offset experiment

[Run 50504422222](https://github.com/burdettadam/darling/actions/runs/50504422222)
passed the host and guest C probes at 496533cd0aefc230443b2da9ad150cba0ed1efc6.
The following separate host check uses the installer's MemoryReader with
small members (64 KiB maximum). It verifies reads after closing the XAR,
including a partial final read, rewind, full reread and EOF. It deliberately
uses contiguous data blocks because a local libarchive 3.7.4 stream read
returned 862 bytes for an 851-byte member. Both APIs passed on 3.8.11.

With host libarchive development files and the installer submodule present,
run from the Darling root, using the nested fixture generated above.

```sh
c++ -std=c++11 -Wall -Wextra -Werror -Isrc/external/installer/src/archive \
  src/libarchive-xar/offsets.cpp -larchive -o build/xar-offsets
build/xar-offsets build/nested.xar
```

The fixture limit belongs only to this test. Large payloads need a bounded
reader that supports backward reads without keeping the full member in RAM.
No installer backend or package acceptance rules change here.

## Standard CLI installer

The source path alone enables the probes. To switch the CLI in the same
build tree, configure the option explicitly and rebuild the normal target.

```sh
cmake -S . -B build -DDARLING_INSTALLER_LIBARCHIVE=ON
cmake --build build --target guest-xar-reader installer
python3 src/libarchive-xar/package.py build
head -c 1200000 build/large.pkg > build/cut.pkg
```

The option defaults to OFF. When enabled it requires a source-built CLI
and the pinned checkout above. The existing installer target replaces
XARArchive.cpp with the adapter and pinned sources. Existing install rules
provide /usr/bin/installer, /usr/sbin/installer and /usr/bin/pkgutil.
Receipts use /private/var/db/receipts in a fresh guest prefix. To revert,
set DARLING_INSTALLER_LIBARCHIVE to OFF, rebuild and reinstall the CLI.
Do not remove the legacy translation unit from the installer submodule
while the default build and GUI still use it.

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
0644 default. This private accessor is confined to the candidate build.
The workflow patches a disposable host checkout and CMake patches a fresh
export in the build tree. Updating the pin requires checking this patch.

The fork workflow builds fixtures on Linux with bsdtar from libarchive-tools.
It runs the unchanged `tests/installer.sh` in a separate guest prefix.
`run-suite.sh` checks that both aliases resolve to the installed binary.
The suite uses the installed commands and normal guest receipt database.
The suite chooses the appropriate Distribution checks for the JavaScriptCore
availability it observes. The CLI build alone cannot qualify both paths.

## Isolated sudo package delivery

The hosted job runs the fork's existing upstream sudo recipe against the
same build and verified source manifest. It creates a script-free XAR
package from the isolated stage, installs into an empty test directory,
and compares regular-file bytes and modes, link targets, signed image
hashes and the package receipt. The fixture strips special permission bits
and copies hard links as separate files. It tests transport of staged
files only. It does not execute sudo, change the system sudo installation,
or qualify ownership, set-ID behavior, authentication or policy.
