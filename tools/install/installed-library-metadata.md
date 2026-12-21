# Explicit metadata for installed libraries

`darling_install_guest_dylib` authors one installed shared-library file at its
actual installation callsite. Building a library, including a circular-link
first pass, does not author an image entry. The normal build continues to emit
partial, unadmitted catalogs; this unit does not make the normal image complete.

```cmake
darling_install_guest_dylib(
    TARGET system_quarantine
    NAME libquarantine.dylib
    DESTINATION usr/lib/system
    COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")
```

All four arguments are required exactly once. `NAME` is an explicit literal
filename ending in `.dylib`; `DESTINATION` is a canonical physical guest
directory. The helper supports the current Darling Linux target-install model
and real, non-imported `SHARED` targets. The root selects that Linux system model
also for Android hosts detected through their compiler. It retains CMake's target installation
and chooses guest UID 0, GID 0, mode `0755`, with explicit native installation
permissions of `0755`. The installer's native identity and the build artifact's
native mode do not supply guest policy.

The existing metadata parser validates paths and components and rejects global
duplicates, including identical entries and conflicts across components.
Neither the helper nor its directory producer deduplicates a foreign declaration.
No guest alias is resolved to choose a physical destination.

## Final output checks

The explicit filename must equal CMake's final `$<TARGET_FILE_NAME:...>` for the
configuration being installed. A later `OUTPUT_NAME`, prefix, suffix or debug
postfix change cannot silently install a different entry. The check runs before
the target install. `file(GENERATE)` creates a plain guard script for each build
configuration, so a producer's 3.13 policy baseline cannot disable the checks.
Configuration names are validated literals. The install script dispatches only
to fixed generated guard paths; a selected configuration never supplies an
include pathname. An unavailable or invalid configuration fails before copying.

Version/soname chains, attached headers or resources, header sets, frameworks,
bundles and excluded build targets require separately authored installation.
They are refused when the helper is called and checked again through final
target properties at install generation. Unknown options are errors. This API
does not model those additional outputs by guessing names or modes.

The checks follow CMake's documented
[install rules](https://cmake.org/cmake/help/latest/command/install.html) and
[target filename expressions](https://cmake.org/cmake/help/latest/manual/cmake-generator-expressions.7.html#genex:TARGET_FILE_NAME).
The use of generated scripts accounts for
[CMP0087's directory-end policy semantics](https://cmake.org/cmake/help/latest/policy/CMP0087.html).
An unsuccessful install may leave earlier installed objects; this is not an
installation transaction or a production-admission boundary.

## Directory and component ownership

The root calls `darling_install_guest_library_directories()` after architecture
and component selection. Each listed directory has an explicit 0:0/`0755`
declaration and an actual directory install with that component.

| Physical directory | Owner | Selection |
| --- | --- | --- |
| `usr/lib` | `core` | Mach-O build enabled |
| `usr/lib/system` | `core` | Mach-O build enabled |
| `usr/lib/darling` | `core` | Mach-O build enabled |
| `usr/lib/native` | `cli_gui_common` | Mach-O enabled and `cli`, `dev_gui_common`, or `iokitd` selected |

Core MIG producers also install below `usr/lib/darling`, so its parent belongs
to core even when the CLI xtrace library is absent. The generated MIG children
remain outside this unit. The native directory follows the existing dbus
wrapper selection. The normal component parser supplies the dependencies for
GUI and IOKit selections. `usr` remains owned by the existing core layout.

For `COMPONENTS=cli`, `DARLING_ARCHS=x86_64`, and `Release`, the migrated root
calls author 26 library files from 25 producer files. `wrap_elf` adds the selected
generated `libdbus.dylib`; it also applies the same explicit library policy to
its other callers, preserving their chosen destination and component. The two
library aliases retain literal relative targets and explicit 0:0/`0777` policy:

- `usr/lib/libgcc_s.dylib` → `libgcc_s.1.dylib`.
- `usr/lib/libsandbox.dylib` → `libsandbox.1.dylib`.

Together with the four directories, this is 33 newly authored entries for the
reference CLI selection. The xtrace file remains conditional on x86_64.
Adjacent xcselect programs, developer shims and the xtrace script are separate
installation outputs and are not implicitly covered by a library call.

## Runtime files installed by existing build units

The [runtime file declarations](../../cmake/darling_runtime_file_metadata.cmake)
cover the loader, selected library outputs, native CLT linker and basic command
paths used by the CLI. The original producers still install the bytes and
choose native modes. Their guest policy follows the existing library and
executable convention of 0:0/0755. The two literal symlinks use 0:0/0777.
Each declaration follows the installing component and build unit. Skipped or
imported units supply no new declarations. A cross build does not install the
native CLT linker through the local cctools-port rule.

These records extend the partial catalogs. They do not select a runtime
generation, grant access or describe files copied into a separate test prefix.

## Verification and limits

`tests/installed-library-metadata.py` uses the real producer installation blocks,
output-name assignments, alias calls, directory integration and `wrap_elf`
generated-source rule. Only the Mach-O build graph and ELF inspection are
replaced with small native build stand-ins. It checks actual full and selected
component installs, literal targets, fixed modes, native identity separation,
late output changes, unsupported output families, and strict ownership errors.

The driver also composes the migrated family with the existing 42-entry core
layout in a private 75-entry fixture. The existing complete-image envelope must
accept precisely that fixture and reject unknown entries or changed literal
alias targets. Equal bytes installed at different paths do not establish a
hard-link group. All runtime and production qualification flags remain false.

Run with a supported CMake available as `cmake`, or set the test's `CMAKE`
environment variable to its executable:

```sh
python3 -I -B tests/installed-library-metadata.py -v
```

`DARLING_LIBRARY_INSTALL_SOURCE_ROOT` is a test-only selector for comparing the
actual install blocks against an archived predecessor. It is not read by the
production installation or runtime. External library/tool producers, shared
framework parent ownership, other resources and debug outputs still need their
own explicit declarations. This fixture does not configure the full normal
build, certify its external sources, install unchanged sudo, or supply native
root protection or guest/runtime qualification.
