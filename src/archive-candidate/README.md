# Guest libarchive 3.8.11 XAR qualification

Use a separate checkout outside the Darling tree and an existing configured
Darling build with the system component enabled.

```sh
git clone --branch v3.8.11 --depth 1 https://github.com/libarchive/libarchive.git ../archive-3.8.11
cmake -S . -B build -DDARLING_LIBARCHIVE_CANDIDATE="$(cd ../archive-3.8.11 && pwd)"
cmake --build build --target archive-xar-roundtrip
timeout -s KILL 60 darling shell "/Volumes/SystemRoot$PWD/build/src/archive-candidate/archive-xar-roundtrip" </dev/null
```

The guest must have the matching Darling runtime installed and access to the
host build directory. An exit status of zero requires the pinned version,
three writer/reader round trips, nested paths, exact bytes and permission
bits. The test uses synthetic data and no package scripts. Keep the checkout
unchanged between configure and build. Clear DARLING_LIBARCHIVE_CANDIDATE
to disable the target. The executable is excluded from normal builds and
installation. It does not replace libarchive.2.dylib or change installer.

Before switching providers, check interoperability with native xar, absent
permissions versus explicit 0777, independent readers, and installed receipts.
Check exported symbols and all supported slices separately.

## Third-party notice

The optional external source is Tim Kientzle and contributors' libarchive,
commit 03036ffa409a2aa1c5bbad35be2202641a040fda (v3.8.11).
See [COPYING](https://github.com/libarchive/libarchive/blob/03036ffa409a2aa1c5bbad35be2202641a040fda/COPYING)
for the BSD license, individual file terms and copyright notices. Retain
the applicable notices if distributing compiled artifacts. No upstream
source is vendored here.

On the qualification branch, the fork VM also runs the executable from
each package source directory with the native XAR path as its argument.
It requires exactly one PackageInfo and one Payload, and compares each
entry with its source file in bounded blocks before installation. The VM
report requires separate matches for the object and sudo fixtures.
