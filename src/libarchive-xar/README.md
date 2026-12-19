# Guest XAR reader experiment

This opt-in target compiles upstream libarchive 3.8.11 into a separate Mach-O
test executable with guest Expat and zlib. It leaves the SDK, installed
libarchive.2.dylib, command-line tools and installer unchanged. It does
not test dylib compatibility, receipts, package trust or installation.

Use a configured Darling build with the system and CLI components, guest
executables, initialized submodules, Git and tar. From the Darling root,
with a separate writable directory available next to the checkout, run

```sh
git clone --depth 1 --branch v3.8.11 https://github.com/libarchive/libarchive.git ../libarchive-3.8.11
cmake -S . -B build -DDARLING_XAR_SOURCE="$PWD/../libarchive-3.8.11"
cmake --build build --target guest-xar-probe
```

With the corresponding guest runtime installed, run the executable from
the host through Darling. Adjust the build path for a multi-config generator.

```sh
timeout 120 darling shell "/Volumes/SystemRoot$PWD/build/src/libarchive-xar/guest-xar-probe" </dev/null
```

Require exit zero, libarchive 3.8.11 and PASS. The test checks the entry name,
size, bytes and EOF for both stored and zlib-compressed content, plus
rejection of a truncated TOC and bad magic. Fixtures are synthesized in
memory from the [public XAR format](https://github.com/mackyle/xar/wiki/xarformat).
No archive members are written to disk. Reset with
`cmake -S . -B build -DDARLING_XAR_SOURCE=`.

## Provenance

[Upstream source and license](https://github.com/libarchive/libarchive/blob/03036ffa409a2aa1c5bbad35be2202641a040fda/COPYING)
cover the pinned release by Tim Kientzle and contributors. The build exports
COPYING and original source notices into the build directory. Retain them
with any redistribution (BSD 2-clause with individual file exceptions,
including BSD 3-clause). The integration uses the existing Darling guest
configuration and public libarchive API. No private Apple code was used.
