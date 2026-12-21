# Shared DarlingCLT directories and xcrun installation metadata

The normal Mach-O installation explicitly authors four physical directories in
`core` and the existing DarlingCLT `xcrun` executable in `cli`:

| Physical path | Type | Component | Intended guest UID:GID/mode |
| --- | --- | --- | --- |
| `Library/Developer` | Directory | `core` | 0:0/0755 |
| `Library/Developer/DarlingCLT` | Directory | `core` | 0:0/0755 |
| `Library/Developer/DarlingCLT/usr` | Directory | `core` | 0:0/0755 |
| `Library/Developer/DarlingCLT/usr/bin` | Directory | `core` | 0:0/0755 |
| `Library/Developer/DarlingCLT/usr/bin/xcrun` | Regular file | `cli` | 0:0/0755 |

`Library` remains owned by the existing base layout. The shared directory
helper runs after the normal Mach-O selection guard and before guest producer
subdirectories. It names `core` explicitly: cctools installs tools in this
directory even when `cli` is absent. The CLI producer no longer independently
installs the shared DarlingCLT root. A CLI-only component install may still
cause CMake to create physical parents; those incidental directories do not
supply guest declarations or complete the component's ancestor coverage.

`src/clt` retains the existing `xcrun_clt` target and `xcrun` output name. Its
install rule now names the CLI component and existing executable permissions
explicitly, alongside its declaration. This executable is distinct from
xcselect's `usr/bin/xcrun`. Native ownership remains the installing user's
ownership. The authored guest values do not come from native UID/GID, mode,
umask or an external filesystem observation.

The four directories use the same administrator-owned, publicly traversable
guest policy as the existing base hierarchy. These are project installation
decisions, not claims about every Darwin version's filesystem layout. The
native rules explicitly preserve 0755. No recursive ownership operation,
permission inheritance, or stat-based declaration fallback is introduced.

## Installation-script component guard

The expanded controls also exercise the generated metadata installer with
CMake's boolean policy unset, old and new. With the earlier generated
`TRUE` token and CMP0012 unset or old, the script could fail to recognize a
full-install-only guard and install `generation.manifest` during a `core`
component install. The emitted guard now uses numeric 1 or 0, which has the
same interpretation under these policies. Configure-time declaration contents,
catalog identity and full-install behavior are unchanged.

CMake 4 removed the old policy behavior. The version-aware control therefore
checks its unset and new-policy contexts, while CMake 3 also runs the old-policy
case. Both a full install and the selected core component are checked.

This correction preserves the existing selected-component contract. A component
update cannot publish a replacement manifest for the complete configured
selection. It does not make a multi-file installation atomic or establish
runtime admission. The earlier failure and CMake trace are retained separately
from the corrected result.

## Focused controls and limits

The declaration driver preserves the actual Mach-O return, shared-parent
installation call, CLI selection and complete `src/clt` CMake producer. Only
the executable compilation graph is replaced by a tiny native test program;
neither the test program nor a guest xcrun is executed.

The controls check full, core-only, CLI-only, and unrelated component installs;
CLI-off and Mach-O-off configurations; exact output names, copied bytes and
native modes even when the built source is mode 0600; ordinary native ownership;
and rejection of duplicate shared parents and executable declarations.

A bounded fixture contains **47 nonroot entries and one regular file**: the
existing 42-entry core layout, four CLT parents and xcrun. Its ordinary install,
payload receipt and complete-envelope checks run against a private `DESTDIR`
whose prefix contains spaces. An undeclared extra tool or changed executable
bytes prevents envelope completion. Selecting only CLI declarations refuses
because their core ancestors are absent. All runtime and replacement
qualification fields remain false.

These controls do not cover the complete normal image, cctools leaf output
declarations, a whole CLT toolchain, execution inside Darling, or package
installation and rollback. They do not select or admit a published generation.

## Sources

The installation mapping comes from public Darling CMake source and the pinned
public cctools producer's installation clauses. The native interface uses
CMake's documented [install commands](https://cmake.org/cmake/help/latest/command/install.html)
and [CMP0012 behavior](https://cmake.org/cmake/help/latest/policy/CMP0012.html).
Tests were independently written. No private Apple source, restricted source,
Apple binary inspection, or copied external implementation was used.
