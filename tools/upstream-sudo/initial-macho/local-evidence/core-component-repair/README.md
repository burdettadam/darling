# Core D-Bus producer selection repair

The [second hosted attempt](../native-attempt-2/README.md) built the repaired
kernel-async target, mldr and system_kernel, then failed at the mDNSResponder
link with `ld: library not found for -ldbus`.

The existing component graph selects mDNSResponder for core. Its pinned
`3db63f1438ed0c9b987edef87f4926af182486b0` CMake source builds the daemon and
links `system`, `dbus` and `darling_dbus_loader`. Root CMake previously selected
the `dbus` wrapper only for CLI/developer GUI/IOKit configurations. The saved
source fragment and its hash in `component-repair.json` bind that diagnosis.

The correction makes the existing optional wrapper a core producer and makes
core own its shared `usr/lib/native` directory. Explicit guest metadata stays
UID 0, GID 0, mode 0755 for both directory and installed wrapper. Larger
component selections reuse that single ownership declaration. The optional
host-library availability behavior stays intact.

The strengthened existing installation test executes the actual component
selector instead of extracting an unconditional wrapper call. Against the old
rules, two focused tests report five failing assertions. After the correction,
all 18 existing tests pass, including core-only wrapper generation, native
fixture build, installation and metadata checks. The original before/after
logs and exact three-file repair are preserved here.

This private native CMake fixture substitutes Mach-O compilation. It validates
component selection and installation, not the complete core link or a Mach-O
launch. The next hosted run remains required for both.
