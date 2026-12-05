# Initial Mach-O native fixture: bounded host syntax check

The exact `initial_macho_test.cpp` translation unit passes g++ 14.2.0
`-fsyntax-only` in 2.122 seconds with no diagnostics. Its source SHA-256 is
`c34aca3b5c9e78c781dfbd78585e01a936e0acd7c29dcb14d8d35611b28acb5c`.
Source and generated-header hashes remain unchanged before and after the check.

The receipt records the exact command and reuses the previous production-TU
include/define recipe with real Server `9c156911` headers. The optional CMake
entry was independently checked: replace the native startup entry, remove its
adapter-only include, and add the actual mldr include directory.

This is a host syntax check. Its reused configuration header has `/usr/local`,
while the hosted Clang build uses `/usr`. It neither reproduces that configured
build nor validates the separately compiled `initial_image.c`, linking or
execution. It uses no replacement runtime object and makes no native or guest
qualification claim. The actual optional target remains part of the hosted
initial-execution gate.
