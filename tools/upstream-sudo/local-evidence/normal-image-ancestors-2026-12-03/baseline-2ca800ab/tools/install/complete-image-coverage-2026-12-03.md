# Complete-image authoring coverage review — 2026-12-03

**The envelope producer is implemented; the normal Darling installation is not completely authored.** This review identifies existing declarations and concrete missing installation inputs without converting native ownership or modes into guest metadata. It is a source snapshot, not an installed-image census.

The machine-readable [inventory](complete-image-coverage-2026-12-03.json) binds each reviewed source by SHA-256 and byte count, records all matched call starts, preserves all 47 expanded literal declarations and the nine framework templates, and lists the supporting source anchors for each gap. The root source commit was `791ed6fc6d407308c826287540df94df95e9fdd3`; all 452 scanned tracked CMake sources matched that commit when read. New envelope code and unrelated working-tree edits are outside that baseline-source count.

## Method and limits

The review searched the 452 root-tracked `CMakeLists.txt`/`.cmake` files for line-start `install`, `InstallSymlink`, and `darling_declare_guest_metadata` calls. There were 280 matching call starts in 99 files. Those numbers describe source text, including helper bodies and host-only destinations; they are not an installed payload count, a count of missing declarations, or a coverage percentage. Fixed `foreach` lists at the seven literal declaration callsites were expanded directly from their source. The framework helper remains symbolic.

No full configure, image build/install, root publication, mount, package transaction, or guest run was performed. External submodule contents were not recursively surveyed; their inclusion points are listed as unresolved producers. Held libkqueue and StackPool work was not inspected. Architecture, component selection, `NO_INSTALL`, generated names, source symlinks, and optional-resource availability still determine the actual selected image.

## Existing authored literal paths

All 47 entries below explicitly author guest UID 0 and GID 0. These are the existing source decisions, not values learned from a native install. The table includes mutually conditional paths across configurations; it does not assert that all are present in one image. Literal symlink targets remain in the JSON inventory.

| Physical path | Type | Guest mode | Component | Selection |
| --- | --- | --- | --- | --- |
| `Library/Preferences` | directory | `0755` | `core` | When its source directory is included |
| `System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist` | file | `0644` | `core` | When its source directory is included |
| `System/Volumes/Data` | symlink | `0777` | `core` | When its source directory is included |
| `Volumes` | directory | `0755` | `core` | When its source directory is included |
| `Volumes/DarlingEmulatedDrive` | symlink | `0777` | `core` | When its source directory is included |
| `Volumes/SystemRoot` | directory | `0755` | `core` | When its source directory is included |
| `bin/launchctl` | file | `0755` | `core` | When its source directory is included |
| `bin/mldr` | file | `0755` | `core_native` | When its source directory is included |
| `bin/mldr32` | file | `0755` | `core_native` | BUILD_TARGET_32BIT |
| `dev` | symlink | `0777` | `core` | When its source directory is included |
| `etc` | symlink | `0777` | `core` | When its source directory is included |
| `private` | directory | `0755` | `core` | When its source directory is included |
| `private/etc` | directory | `0755` | `core` | When its source directory is included |
| `private/etc/localtime` | symlink | `0777` | `core` | When its source directory is included |
| `private/etc/machine-id` | symlink | `0777` | `core` | When its source directory is included |
| `private/etc/mtab` | symlink | `0777` | `core` | When its source directory is included |
| `private/etc/nsswitch.conf` | symlink | `0777` | `core` | When its source directory is included |
| `private/etc/resolv.conf` | symlink | `0777` | `core` | When its source directory is included |
| `private/tmp` | directory | `1777` | `core` | When its source directory is included |
| `private/var` | directory | `0755` | `core` | When its source directory is included |
| `private/var/db/timezone/zoneinfo` | symlink | `0777` | `core` | When its source directory is included |
| `private/var/root` | directory | `0755` | `core` | When its source directory is included |
| `private/var/run` | directory | `0755` | `core` | When its source directory is included |
| `private/var/run/syslog` | symlink | `0777` | `core` | When its source directory is included |
| `private/var/tmp` | directory | `1777` | `core` | When its source directory is included |
| `proc` | directory | `0755` | `core` | When its source directory is included |
| `sbin/launchd` | file | `0755` | `core` | When its source directory is included |
| `tmp` | symlink | `0777` | `core` | When its source directory is included |
| `usr` | directory | `0755` | `core` | When its source directory is included |
| `usr/bin/codesign` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/bin/darpath` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/bin/dsmemberutil` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/bin/open` | file | `0755` | `gui` | COMPONENT_gui |
| `usr/bin/sudo` | file | `0755` | `cli` | COMPONENT_cli and DARLING_SUDO_BUILD_SHIM |
| `usr/bin/sw_vers` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/libexec/darling/mldr` | file | `0755` | `core_native` | When its source directory is included |
| `usr/libexec/darling/mldr32` | file | `0755` | `core_native` | BUILD_TARGET_32BIT |
| `usr/libexec/darling/vchroot` | file | `0755` | `core` | When its source directory is included |
| `usr/libexec/launchproxy` | file | `0755` | `core` | When its source directory is included |
| `usr/libexec/shellspawn` | file | `0755` | `core` | When its source directory is included |
| `usr/local` | directory | `0755` | `core` | When its source directory is included |
| `usr/local/share` | directory | `0755` | `core` | When its source directory is included |
| `usr/sbin/softwareupdate` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/sbin/spctl` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/sbin/system_profiler` | file | `0755` | `cli` | COMPONENT_cli |
| `usr/share/zoneinfo` | symlink | `0777` | `core` | When its source directory is included |
| `var` | symlink | `0777` | `core` | When its source directory is included |

Declaration sources: [CMakeLists.txt](../../CMakeLists.txt), [src/launchd/src/CMakeLists.txt](../../src/launchd/src/CMakeLists.txt), [src/launchd/support/CMakeLists.txt](../../src/launchd/support/CMakeLists.txt), [src/shellspawn/CMakeLists.txt](../../src/shellspawn/CMakeLists.txt), [src/startup/mldr/CMakeLists.txt](../../src/startup/mldr/CMakeLists.txt), [src/tools/CMakeLists.txt](../../src/tools/CMakeLists.txt), [src/vchroot/CMakeLists.txt](../../src/vchroot/CMakeLists.txt).

### Framework templates

The nine calls in [`cmake/darling_framework.cmake`](../../cmake/darling_framework.cmake) author selected version directories, framework binaries, current-version links, resource roots, nonsymlink resource files, and optional iOS-support aliases. Both `add_framework` and `add_separated_framework` invoke that helper. Actual framework paths and counts depend on calls and selected branches, so this review does not substitute a guessed expansion.

The helper itself states that shared parent-framework links and implicit ancestors remain outside its partial catalog. It intentionally skips source-symlink resources. Nested resource-parent directories are also not declared by the regular-resource loop. Direct installation rules beside an `add_framework` call are not automatically covered by that call.

## Fourteen already-required directory declarations are missing

Even before enumerating external projects or all framework resources, these parents are required by the 47 literal declarations and have no matching authored directory declaration in the existing callsites. The new complete-plan generator rejects such a selected child; an actual directory created by CMake cannot supply its intended guest UID/GID/mode.

| Missing physical directory | Existing child example |
| --- | --- |
| `Library` | `Library/Preferences` |
| `System` | `System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist` |
| `System/Library` | `System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist` |
| `System/Library/LaunchDaemons` | `System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist` |
| `System/Volumes` | `System/Volumes/Data` |
| `bin` | `bin/launchctl` |
| `private/var/db` | `private/var/db/timezone/zoneinfo` |
| `private/var/db/timezone` | `private/var/db/timezone/zoneinfo` |
| `sbin` | `sbin/launchd` |
| `usr/bin` | `usr/bin/codesign` |
| `usr/libexec` | `usr/libexec/darling/mldr` |
| `usr/libexec/darling` | `usr/libexec/darling/mldr` |
| `usr/sbin` | `usr/sbin/softwareupdate` |
| `usr/share` | `usr/share/zoneinfo` |

Framework and other selected producers add further parent requirements, such as the selected framework-root directories. These 14 are a concrete lower bound from the literal declarations, not a complete missing-directory inventory.

## Installation mechanisms that remain uncovered or unresolved

The following are source-backed work items. A symbolic path identifies a family to enumerate for the selected build; it is not a declaration or a permission default. The JSON inventory includes each source anchor and exact file hash.

### 1. Implicit parent directories

No existing literal directory declaration or framework-template shape covers these parents. The new complete-plan generator rejects a selected child until each required parent has explicit authored values.

Paths or templates: `Library`, `System`, `System/Volumes`, `System/Library`, `System/Library/LaunchDaemons`, `bin`, `sbin`, `usr/bin`, `usr/sbin`, `usr/libexec`, `usr/libexec/darling`, `usr/share`, `private/var/db`, `private/var/db/timezone`.

Sources: [`CMakeLists.txt` line 490](../../CMakeLists.txt#L490), [`cmake/InstallSymlink.cmake` line 42](../../cmake/InstallSymlink.cmake#L42).

### 2. Framework helper limits

Both add_framework and add_separated_framework use the partial helper for selected framework entries. Shared parent links, implicit ancestor/resource directories, and source-symlink resources remain outside that helper. Its nine template declarations are not expanded by this static review.

Paths or templates: `System/Library/Frameworks/<name>.framework/...`, `<parent>.framework/Frameworks`, `<version>/Resources/<nested parents>`.

Sources: [`cmake/darling_framework.cmake` line 11](../../cmake/darling_framework.cmake#L11), [`cmake/darling_framework.cmake` line 114](../../cmake/darling_framework.cmake#L114), [`cmake/darling_framework.cmake` line 43](../../cmake/darling_framework.cmake#L43), [`cmake/darling_framework.cmake` line 216](../../cmake/darling_framework.cmake#L216).

### 3. Independent libraries

Direct library installs and additional symlinks do not call the declaration helper. Exact output names and aliases must be resolved from the selected build, then explicitly authored; bytes alone do not imply hard links.

Paths or templates: `usr/lib/libgmalloc.dylib`, `usr/lib/system/<system_dnssd output>`, `usr/lib/libgcc_s.dylib`.

Sources: [`src/libgmalloc/CMakeLists.txt` line 11](../../src/libgmalloc/CMakeLists.txt#L11), [`src/lib/system/dnssd/CMakeLists.txt` line 13](../../src/lib/system/dnssd/CMakeLists.txt#L13), [`src/libgcc/CMakeLists.txt` line 24](../../src/libgcc/CMakeLists.txt#L24).

### 4. Tools and daemons

These direct target/file installs have no corresponding declaration in the scanned callsites.

Paths or templates: `bin/darling-binfmt`, `usr/libexec/PlistBuddy`, `usr/libexec/eventmonitor`, `System/Library/LaunchDaemons/org.darlinghq.eventmonitor.plist`.

Sources: [`src/startup/CMakeLists.txt` line 42](../../src/startup/CMakeLists.txt#L42), [`src/PlistBuddy/CMakeLists.txt` line 9](../../src/PlistBuddy/CMakeLists.txt#L9), [`src/eventmonitor/CMakeLists.txt` line 9](../../src/eventmonitor/CMakeLists.txt#L9), [`src/eventmonitor/CMakeLists.txt` line 10](../../src/eventmonitor/CMakeLists.txt#L10).

### 5. Manual pages and launch directories

The launchd executable declarations do not cover these neighboring install rules or their parents.

Paths or templates: `usr/share/man/man1/launchctl.1`, `usr/share/man/man8/launchd.8`, `Library/LaunchDaemons`, `Library/LaunchAgents`.

Sources: [`src/launchd/CMakeLists.txt` line 11](../../src/launchd/CMakeLists.txt#L11), [`src/launchd/CMakeLists.txt` line 14](../../src/launchd/CMakeLists.txt#L14).

### 6. Application and preference bundles

Direct application installs and the preference-pane helper install executables, plist/PkgInfo, resources and generated icons without complete per-entry metadata declarations.

Paths or templates: `System/Library/CoreServices/Finder.app/Contents/...`, `System/Library/PreferencePanes/<pane>.prefPane/Contents/...`.

Sources: [`src/Finder/CMakeLists.txt` line 32](../../src/Finder/CMakeLists.txt#L32), [`src/Finder/CMakeLists.txt` line 46](../../src/Finder/CMakeLists.txt#L46), [`cmake/darling_prefpane.cmake` line 19](../../cmake/darling_prefpane.cmake#L19), [`cmake/darling_prefpane.cmake` line 40](../../cmake/darling_prefpane.cmake#L40).

### 7. Generated and globbed resources

Availability-dependent generated files, globbed sounds, notice/license files and certificate resources need explicit enumeration and declarations for the selected build. Native modes are not an authoring source.

Paths or templates: `System/Library/Fonts/HelveticaNeue.ttc`, `System/Library/Sounds/<selected name>.aiff`, `usr/share/licenses/...`, `usr/libexec/darling-hostcerts/{certsIndex.data,certsTable.data,cert.pem}`.

Sources: [`src/fonts/CMakeLists.txt` line 22](../../src/fonts/CMakeLists.txt#L22), [`src/fonts/CMakeLists.txt` line 38](../../src/fonts/CMakeLists.txt#L38), [`src/sounds/CMakeLists.txt` line 3](../../src/sounds/CMakeLists.txt#L3), [`src/hostcerts/CMakeLists.txt` line 15](../../src/hostcerts/CMakeLists.txt#L15).

### 8. Generated wrapper and runtime helpers

These helper install paths are configuration/target-dependent and do not feed the existing partial-declaration API.

Paths or templates: `usr/lib/native/<wrapper>.dylib`, `usr/lib/swift/<runtime output>`, `usr/lib/darling/xtrace-mig/<output>`, `<PYC_DESTINATION>/<bytecode>`.

Sources: [`cmake/wrap_elf.cmake` line 61](../../cmake/wrap_elf.cmake#L61), [`cmake/darling_swift.cmake` line 358](../../cmake/darling_swift.cmake#L358), [`cmake/mig.cmake` line 108](../../cmake/mig.cmake#L108), [`cmake/pyc.cmake` line 23](../../cmake/pyc.cmake#L23).

### 9. Debug uuid derived links

Debug-only generated content and install-time UUID-derived links need explicit completed-build declarations; the source template does not enumerate the names.

Paths or templates: `System/Library/Caches/dsym/files/<target>.dSYM`, `System/Library/Caches/dsym/uuid/<observed UUID>.dSYM`.

Sources: [`cmake/dsym.cmake` line 12](../../cmake/dsym.cmake#L12), [`cmake/dsym.cmake` line 23](../../cmake/dsym.cmake#L23).

### 10. Xcselect shim family

The add_shim family, two additional symlinks and installed Python helper lack declarations in the scanned callsites.

Paths or templates: `usr/bin/<listed developer shim>`, `usr/bin/cc`, `usr/bin/c++`, `usr/libexec/darling/clt_install.py`.

Sources: [`src/xcselect/CMakeLists.txt` line 25](../../src/xcselect/CMakeLists.txt#L25), [`src/xcselect/CMakeLists.txt` line 66](../../src/xcselect/CMakeLists.txt#L66), [`src/xcselect/CMakeLists.txt` line 23](../../src/xcselect/CMakeLists.txt#L23).

### 11. Android only host root link

The root install explicitly excludes this dynamically named link from its partial catalog. Its intended link metadata and exact selected name require authoring.

Paths or templates: `<configured host-root segment>`.

Sources: [`CMakeLists.txt` line 462](../../CMakeLists.txt#L462), [`CMakeLists.txt` line 489](../../CMakeLists.txt#L489).

### 12. Qualified sudo stage installer

The alternative provider invokes install-package.cmake.in and package_producer.py. It does not produce this new complete-image authored plan; its independent prerequisite and package restrictions remain unchanged.

Paths or templates: `<selected sealed sudo package payload>`.

Sources: [`cmake/darling_sudo_provider.cmake` line 6](../../cmake/darling_sudo_provider.cmake#L6), [`tools/upstream-sudo/install-package.cmake.in` line 6](../../tools/upstream-sudo/install-package.cmake.in#L6), [`tools/upstream-sudo/package_producer.py` line 192](../../tools/upstream-sudo/package_producer.py#L192).

### 13. External subdirectories

src/CMakeLists.txt includes external producers across many selected components. This root-tracked-source inventory does not recursively inspect or certify their contents. Their selected install outputs and any declarations require a separate source-bound inventory. Held libkqueue and StackPool work was not inspected.

Paths or templates: `external/dyld`, `external/libc`, `external/files`, `external/shell_cmds`, `external/file_cmds`, `external/libsystem`.

Sources: [`src/CMakeLists.txt` line 385](../../src/CMakeLists.txt#L385), [`src/CMakeLists.txt` line 454](../../src/CMakeLists.txt#L454), [`src/CMakeLists.txt` line 482](../../src/CMakeLists.txt#L482).

## Remaining complete-image decisions

The root build still finalizes only partial catalogs and their payload receipt. It has no normal-image call authoring the new root UID/GID/mode, exact selected component set, or complete regular-alias policy. The new opt-in module and its test project supply those fields explicitly; they do not assign a policy to the existing root build. The stage finalizer rejects unknown paths and aliases instead of inferring an empty or complete policy from whatever happened to install.

A coherent next authoring unit should select one real installation configuration and make its root/component/alias policy explicit, then author its known physical directory hierarchy and each selected producer's outputs. Additional per-target files, generated resources, install-time names and external-project outputs need explicit metadata at their producer or an equally explicit selected-output declaration. Conflicting physical-path declarations and hard-link aliases must be resolved as authoring errors. The finished private stage must then pass exact namespace and payload comparison under the existing bounds.

Host-only installed objects such as launchers, desktop integration files, package metadata and build tools must be classified by their actual destination before inclusion. Conversely, a native-format helper installed inside the guest tree is still an image entry that requires a declaration. The root `bin/darling-binfmt` guest-tree install illustrates that distinction.

The current 4,096-entry, path-depth and byte bounds remain fixed. A larger real selected image may require a separately reviewed bounds or composition decision; no size claim follows from this source inventory. No root metadata, executable authority, native-root provenance, package readiness or runtime admission is inferred here.
