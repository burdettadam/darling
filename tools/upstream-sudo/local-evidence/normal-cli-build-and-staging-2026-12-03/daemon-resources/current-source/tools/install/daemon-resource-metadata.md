# Daemon and launch-resource metadata

The four existing producer install sites explicitly own these guest files:

| Component | Binary under `usr/libexec` | Plist under `System/Library/LaunchDaemons` |
| --- | --- | --- |
| `core` | `darling-prefsd` | `org.darlinghq.prefsd.plist` |
| `cli_gui_common` | `runningboardd` | `com.apple.runningboard.plist` |
| `cli_gui_common` | `usernoted` | `com.apple.usernoted.plist` |
| `cli_gui_common` | `mediaremoted` | `com.apple.mediaremoted.plist` |

All eight declarations use intended guest UID 0 and GID 0. Binaries use mode
0755; plist data uses 0644. These are authored installation policy, independent
of the ordinary installer's native IDs or source-file permissions. The actual
`install(TARGETS)` and `install(FILES)` rules now state those permissions and
components explicitly. They preserve the preceding native executable/data
defaults and the components selected by `src/CMakeLists.txt`; no native
ownership change or daemon execution is requested.

The normal Mach-O graph includes prefsd in `core`. It includes the other three
producers when `COMPONENT_cli` or `COMPONENT_dev_gui_common` is selected. The
existing core layout remains the sole owner of `usr/libexec`,
`System/Library/LaunchDaemons`, and their ancestors. A partial component catalog
does not claim those implicit native parent directories. Complete-image
selection must include their explicit core declarations; duplicates and
unknown paths remain errors.

`tests/guest-metadata-declarations.py` keeps the real install/declaration
clauses and repository plist bytes, replacing only the executable build graph
with tiny native stand-ins. Its private installs verify component exclusion,
exact resources and binary bytes, explicit metadata, native 0755/0644 modes,
and ordinary native ownership even after source modes change. A bounded
50-entry fixture combines these eight files with the 42-entry core layout and
rejects unknown files and changed plist bytes. This is host installation and
metadata coverage; it does not qualify the daemon implementations, the normal
full image, runtime admission, or sudo.

Provenance: existing Darling source and plist inputs, the configured CLI
installation inventory, and public CMake installation semantics. No restricted
source, Apple binary inspection, or copied external implementation was used.
