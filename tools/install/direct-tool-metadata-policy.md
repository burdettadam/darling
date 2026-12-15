# Explicit metadata for direct tools and launch resources

The ordinary install rules for the native binfmt helper, PlistBuddy,
eventmonitor and launchd's adjacent resources now author their intended guest
metadata beside their actual payload rules. The policy adds twelve entries;
all have guest UID 0 and GID 0. These are explicit project installation choices,
not values inferred from the installing user's identity, native source modes,
file contents or a filesystem scan.

| Physical guest path | Type | Mode | Component |
| --- | --- | --- | --- |
| `bin/darling-binfmt` | file | `0755` | `core_native` |
| `usr/libexec/PlistBuddy` | file | `0755` | `cli` |
| `usr/share/man/man8/PlistBuddy.8` | file | `0644` | `cli` |
| `usr/libexec/eventmonitor` | file | `0755` | `cli_gui_common` |
| `System/Library/LaunchDaemons/org.darlinghq.eventmonitor.plist` | file | `0644` | `cli_gui_common` |
| `usr/share/man/man1/launchctl.1` | file | `0644` | `core` |
| `usr/share/man/man8/launchd.8` | file | `0644` | `core` |
| `usr/share/man` | directory | `0755` | `core` |
| `usr/share/man/man1` | directory | `0755` | `core` |
| `usr/share/man/man8` | directory | `0755` | `core` |
| `Library/LaunchDaemons` | directory | `0755` | `core` |
| `Library/LaunchAgents` | directory | `0755` | `core` |

## Installation ownership and scope

The payload rules now name their component explicitly, matching the ordinary
component selection in `src/CMakeLists.txt`. Each declaration uses that same
component. Optional PlistBuddy and eventmonitor producers contribute nothing
when their subdirectories are not selected. Native-only installation still
receives only `core_native` metadata; it cannot acquire core declarations from
directories that CMake created implicitly.

The three manual-page ancestors are installed and declared once by launchd's
core installation block. Its existing `Library/LaunchDaemons` and
`Library/LaunchAgents` directories are also declared there. The shared
`Library`, `usr/share` and other higher ancestors remain in the existing core
base-layout policy. No optional component redeclares those directories, and
the declaration module still rejects every duplicate physical path, even
when values match.

The binfmt executable is a native-format helper installed inside the managed
image at `bin/darling-binfmt`. That actual destination makes it an image entry.
The host launcher, host `darpath` executable and optional host binfmt
configuration remain outside the image and receive no guest declarations.
No launcher privilege settings, native UID/GID operations or host integration
behavior changes in this unit.

The executable and data installation rules keep their existing native
permissions and payload bytes. Core's five explicit directory rules request
native mode `0755`; native ownership remains the ordinary installer's actual
identity. Guest metadata is a separate authored tuple. The declarations do not
activate ownership, set-ID behavior or filesystem authority.

## Focused controls

The existing `tests/guest-metadata-declarations.py` driver adds five methods:

1. Actual producer installation blocks run with tiny native executable
   stand-ins and the repository's real manual pages, launch plist and host
   binfmt template. Full and individual component installs verify exact
   catalogs, native payload presence and absence, data bytes, declared modes,
   ordinary native ownership, and the separation of host-only outputs. Source
   data modes are changed to `0600` inside the private fixture; intended guest
   metadata remains the authored `0644`.
2. Three optional-producer configurations verify that omitted PlistBuddy or
   eventmonitor producers leave neither payloads nor component declarations.
3. Additional declarations for the actual core-owned manual and launch
   directories are rejected as duplicates across components.
4. An actual bounded install is completed using the existing envelope
   producer. It has **54 nonroot entries and seven regular-file records**:
   the existing 42-entry base layout plus these twelve entries. Its explicit
   component plan has no regular aliases. An extra undeclared helper prevents
   completion and produces no image envelope.
5. Complete-plan selections containing only `cli`, `cli_gui_common` or
   `core_native` refuse because the selected catalogs lack their explicitly
   authored core ancestors.

The five new methods passed in 4.700 seconds. The combined declaration driver
passed **50/50 methods in 17.575 seconds**, including the concurrent framework
resource change's two updated expectations. Those expectations now require an
explicit nested resource directory and an exact literal source-symlink record;
the historical method names remain for receipt continuity. That combined run
was stable across its recorded source inputs. It is not a standalone result
for an arbitrary later framework helper revision.

The exact seventeen archived predecessor files were checked against published
root `b8da1e428ec46a0588d311445be9c7593b5fba38`. Running the five new methods
against those old producers preserves their lack of the new declarations.
The comparison is an authoring-delta discriminator: the older partial catalogs
never claimed to cover these outputs or qualify a complete image. No prior
failure or historical coverage inventory is rewritten.

The first baseline observer incorrectly grouped unittest subtest failures as
`runTest`. That observer failure, script and raw output are retained separately.
Only the observer's method-name extraction was corrected; the repeated run
records all five expected failing methods and ten assertion events without
changing production files or test expectations.

Run the current declaration driver with the native CMake executable:

```sh
CMAKE=/absolute/native/cmake python3 -I -B tests/guest-metadata-declarations.py -v
```

## Remaining boundary

The 54-entry composition is a private fixture, not the normal Darling image.
Other installation producers still require explicit authoring and selected
output coverage. The root build still emits partial catalogs; this unit adds
no normal-root complete-image finalization hook, generation publication or
selection, filesystem-authority activation, guest execution, native package
transaction or runtime qualification.

The implementation uses the existing declaration contract and CMake's public
[installation interface](https://cmake.org/cmake/help/latest/command/install.html)
for target/file installation, components and directory permissions. Intended
guest values are explicit project policy. No restricted Apple material,
binary instruction inspection or external implementation was used.
