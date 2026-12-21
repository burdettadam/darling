# Host-only wrapgen qualification

The native wrapper generator uses libelf/GElf on the Linux build host.
Its dependency is a host development package (headers and pkg-config metadata),
with no libelf dependency added to the generated Mach-O wrappers. On Debian and
Ubuntu this is `libelf-dev`; the package is already in `debian/control`.

From the Darling source tree, with Clang, CMake 3.13 or newer, Python 3,
pkg-config and libelf development files installed:

```sh
pkg-config --modversion libelf
cmake -S tests/wrapgen -B build-wrapgen \
  -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
cmake --build build-wrapgen
(cd build-wrapgen && ctest --output-on-failure --verbose)
```

This runs the actual wrapgen CMake target without building the Darling SDK or
checking out submodules. It exercises ELF function and data exports, excluded
symbols, SONAME and fallback, stripped libraries, optional wrappers, malformed
inputs, and cross-compilation of generated Mach-O wrappers. On an arm64 Linux
host the existing arm64 trampoline tests additionally execute the generated
assembly and its negative controls.

This qualification does not replace a full Darling build or guest integration
test.
