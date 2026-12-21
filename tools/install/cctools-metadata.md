# Explicit cctools installation policy

The root build authors the selected cctools outputs immediately after including
the external producer. The cctools submodule and its native installation rules
remain unchanged. This is an explicit policy at the integration point; it does
not learn guest ownership or modes from a native installation.

| Selected outputs | Count | Component | Guest policy |
| --- | ---: | --- | --- |
| Executables in `Library/Developer/DarlingCLT/usr/bin` | 21 | `core` | 0:0/0755 |
| Regular manual pages in `usr/share/man/man1` | 18 | `core` | 0:0/0644 |
| `usr/lib/system/libmacho.dylib` | 1 | `core` | 0:0/0755 |

The tool list includes 19 ordinary misc targets, vtool and otool. The unchanged
manual installer lists segedit.1 twice; one physical name receives one metadata
record. No hard-link relationship is inferred from duplicate install commands
or identical bytes. Native modes and ownership are unchanged and are distinct
from this guest policy. In particular, a native test platform may install a
shared library without execute bits while its intended guest mode is 0755.

Shared CLT parents belong to the separate core directory helper. Existing
library and manual producers own their shared parents. The cctools declaration
function refuses missing selected targets and duplicate records. It runs only
for the Mach-O configuration and does not declare the separate CLI xcrun.

## Validation scope

`guest_cctools_metadata` executes the actual pinned misc, otool, manual and
libmacho CMake producers. The fixture substitutes a small native compilation
and linkage graph, preserving target output names and actual installation
clauses. It copies the real manuals; it does not execute an installed program.

The native install is compared with the same unchanged producers before the
declaration hook, including native ownership and modes. Forty physical files
receive exactly forty distinct authored records, and all bytes match their
selected build or source inputs. Core-only and CLI-only selections remain
separate. An output-name change cannot complete the old payload declaration.

A bounded complete fixture adds explicit parents and the real CLI xcrun
producer. Its 52 nonroot entries contain 41 regular files. Complete-envelope
verification rejects an extra tool and a changed manual after payload recording.
All runtime, native-root protection and replacement qualification fields remain
false. The fixture is not a census of the normal installed image.

## Sources and provenance

The selected outputs come from public Darling root CMake and
[`darling-cctools` at 8777b6dc](https://github.com/darlinghq/darling-cctools/tree/8777b6dc7c4de87087c028e17db075795b3684d3),
specifically its CMake installation declarations and existing manual files.
Executable and library compilation is replaced only in the independently
written host fixture. No private or restricted Apple source, Apple binary
inspection, or external implementation copying informed this policy.
