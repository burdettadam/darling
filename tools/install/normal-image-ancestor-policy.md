# Explicit shared ancestors in the normal installation

The base installation now explicitly creates and declares fourteen shared
physical directories in component `core`. Their intended guest metadata is
**UID 0, GID 0, mode 0755**. These are authored installation choices; no native
owner, group, mode, umask, directory name, or resolved symlink supplies them.

| Physical directory | Existing use that needs the ancestor |
| --- | --- |
| `Library` | `Library/Preferences` |
| `System` | `System/Volumes/Data` and system content |
| `System/Library` | Core launch-daemon declarations |
| `System/Library/LaunchDaemons` | `org.darlinghq.shellspawn.plist` |
| `System/Volumes` | The literal `Data` symlink |
| `bin` | Core `launchctl` and native loader copies |
| `private/var/db` | The physical timezone hierarchy |
| `private/var/db/timezone` | The literal `zoneinfo` symlink |
| `sbin` | Core `launchd` |
| `usr/bin` | CLI tools and GUI `open` |
| `usr/libexec` | Core launch and shell helpers |
| `usr/libexec/darling` | Core `vchroot` and native loader helpers |
| `usr/sbin` | CLI administration tools |
| `usr/share` | The literal `zoneinfo` symlink |

## Policy and installation

These directories provide shared system namespace structure. The guest
administrator can modify them, and other guest users can read and traverse
them. The choice follows the existing explicit core policy for `private`,
`private/etc`, `private/var`, `usr`, `usr/local`, and `Library/Preferences`.
It is a project policy decision, not an observation of every Darwin release's
filesystem metadata. These directories are neither per-user private storage
nor shared writable temporary directories. Their declarations add no set-ID,
sticky-bit, ACL, or native capability policy.

Root `CMakeLists.txt` contains one fixed list. Each entry has an actual empty
directory-install rule and an explicit guest directory declaration together.
Both name component `core`. The new native install rules also explicitly
request owner read/write/execute and group/other read/execute; native UID/GID
are still the installer's actual IDs. The guest tuple is separately written
as constants in the declaration call. No `chown` or recursive metadata inference
is introduced.

The base-layout catalog consequently contains **42 entries: 28 directories and
14 symlinks**, compared with the previous 28 entries. The previous declarations,
literal link targets, and `1777` temporary-directory policy remain. Directory
creation is registered before dependent links and component subdirectories.
The physical variable-data paths are `private/var/db` and
`private/var/db/timezone`; guest aliases such as `var/...` are not used as
declaration names.

## One component owns the shared declarations

`core` already authors the shared base hierarchy. A single core declaration is
appropriate where several child components use the same directory: `usr/bin`
serves CLI and GUI files, while `bin` and `usr/libexec/darling` serve both core
guest programs and native-format loader payloads inside the image.

A core-only install now creates all fourteen directories and includes their
entries in `core.json`, even when optional child payloads are absent. A CLI,
GUI, or core-native-only install receives its selected catalog without
`core.json`. CMake may create physical parents while installing such a child;
that does not supply guest metadata. These selected catalogs remain partial.

The package dependency direction is unchanged: `darling-core` depends on its
matching `darling-core-native`, and `darling-core-native` does not depend on
core. A native-only installation therefore remains a valid partial state. This
change adds no reverse dependency or package-configuration qualification.

The declaration API continues to reject every duplicate physical path, even
identical values in another component. It also rejects declared descendants of
a symlink or regular file. A child producer cannot silently redeclare
`usr/bin`, and a declaration through `var/db` cannot be normalized into the
already-authored physical directory. No skip-if-present or deduplication rule
weakens those checks.

## Real CMake controls

The existing `tests/guest-metadata-declarations.py` driver exercises the changed
policy with five focused test methods:

1. The actual root base-layout block installs exactly 42 declarations into a
   private `DESTDIR` with spaces in the prefix. All fourteen new native objects
   must be directories with their explicit tuples; temporary modes and literal
   links are checked, and the unstaged prefix must remain absent.
2. A composition uses the real base block, real CLI/GUI tool install rules,
   and real 64-bit mldr install fragment. Its compilation/linking graph uses
   tiny native C executables, as the existing driver already does. Full,
   core-only, CLI-only, GUI-only, and native-only installs verify that the core
   declarations appear once and do not leak into unselected child catalogs.
3. Identical and conflicting declarations of an actual shared ancestor fail,
   including an attempted replacement with a symlink. Declarations through
   the existing `var` and `System/Volumes/Data` aliases also fail.
4. The bounded complete fixture has **53 nonroot entries and 11 regular-file
   records**: 42 base entries, eight CLI entries, one GUI entry, and two loader
   entries. It authors explicit root/component/alias input, completes the
   actual install receipt, and runs the existing envelope producer. Native
   owner observations remain the ordinary installer UID, distinct from the
   authored guest UID 0. An undeclared extra staged payload refuses completion.
5. Complete-plan selections containing only CLI, GUI, or core-native are
   refused because their core ancestors were not selected.

Only the complete fixture requests the modern ordered-install policy before
the metadata module is included. The generic declaration controls retain their
existing CMake baseline. An initial draft of this fixture set that policy too
late; the existing payload-finalizer guard correctly refused it. The corrected
fixture changes its test-project minimum to CMake 3.14. No production guard was
weakened.

The exact committed pre-change root source and test file are preserved from
`2ca800ab181e1a83ee18d3f817f53e11f1acf917`; the original 28-entry control remains
in the archived evidence and passed there. The frozen
[source coverage inventory](complete-image-coverage-2026-12-03.json) and
[coverage review](complete-image-coverage-2026-12-03.md) remain historical
snapshots of their recorded source, rather than being rewritten to describe
this later policy.

Run the declaration driver with an actual native CMake/compiler toolchain:

```sh
CMAKE=/absolute/native/cmake python3 -I -B tests/guest-metadata-declarations.py -v
```

## Completion remains unavailable for the normal image

The root build still emits partial catalogs and its existing declared-payload
receipt. This unit adds no normal-root complete-image declaration call, envelope
finalization hook, generation publication or selection, filesystem-authority
activation, or guest execution. The 53-entry positive is a private test
composition, not the normal Darling installation.

Other producers' implicit parents, direct target/file installs, generated and
globbed resources, source-symlink resources, application bundles, external
producer outputs and the other gaps recorded by the source review still need
explicit authoring. A native-only or child-only catalog cannot become complete
by relying on these physical directory creations. Existing entry/path/byte
bounds, duplicate-path rules and unknown-path refusals remain in force.

No root operation, mount, full CI, native package transaction, guest run, or
wider qualification is supplied by these controls.

## Public interface

The installation rules use CMake's documented
[directory creation, directory permissions, component selection and ordered
installation interface](https://cmake.org/cmake/help/latest/command/install.html).
The new syntax adds no requirement beyond the existing project installation
baseline. Guest metadata decisions come from this explicit project policy,
not from an external implementation or restricted platform source.
