# xcselect tool installation metadata

The existing `xcselect` producer explicitly authors 105 additional `cli`
records at its actual installation sites:

| Files | Count | Intended guest policy |
| --- | --- | --- |
| Named shims at `usr/bin/<name>` | 100 | Regular files, 0:0, 0755 |
| `usr/bin/xcrun`, `usr/bin/xcode-select` | 2 | Regular files, 0:0, 0755 |
| `usr/libexec/darling/clt_install.py` | 1 | Regular file, 0:0, 0755 |
| `usr/bin/cc` → `clang`, `usr/bin/c++` → `clang++` | 2 | Literal symlinks, 0:0, 0777 |

`add_shim` declares the existing output name, not the internal `<name>_shim`
target name. Both existing shim groups remain unchanged: 86 ordinary shims and
14 requiring Xcode. `llvm-g++` and `llvm-gcc` remain executable shims. The
already-authored `usr/lib/libxcselect.dylib` installation is unchanged.

Native executable and program installation retains mode 0755, now stated
explicitly with the existing CLI component. Guest IDs and modes are authored
policy, independent of the installer's native ownership or source-file modes.
The two links retain their exact relative text. No parent is newly declared:
core already owns `usr`, `usr/bin`, `usr/libexec`, and `usr/libexec/darling`.
This unit changes no `Library/Developer/DarlingCLT` producer or shared policy.

The declaration controls preserve the real `add_shim` function, output-name
assignments, both named shim lists, install rules, installer payload, and link
calls. A single tiny native object replaces compilation of the tool code and
is linked into 102 independent executable artifacts. The installed tools,
shims, and Python installer payload are never executed. Controls verify all
105 records, exact payloads and link text, components, source-mode independence,
distinct regular-file identities, and duplicate refusals. A bounded 147-entry
fixture combines these records with the existing 42-entry core layout and
rejects unknown files, changed installer bytes, and even a link-text change
that resolves to the same target. CLI-only completion requires explicit core
ancestors.

Provenance: existing Darling source, the configured installation map and exact
repository payload, and ordinary private CMake installs. No restricted source,
Apple binary inspection, or copied external implementation was used. Coverage
of this producer does not establish normal-image completeness, authority
capacity, tool runtime behavior, or sudo qualification.
