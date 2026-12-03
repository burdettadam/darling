# Terminfo and generated MIG installation metadata

This root-owned unit authors two selected producer families. It changes no
external source, gitlink, installer ownership, component selection or capacity
bound. Ordinary installation metadata remains separate from runtime admission.

## Committed terminfo data

The selected ncurses producer is
`darlinghq/darling-ncurses@8aab5f656c0f7a655180a4a4090d560d4e4f1b5d`.
Its committed `gen/usr/share/terminfo` tree is
`db9980792851ac2ea6438c70eeb7ebcc20c91478`. The actual CMake rule copies this
source directory to `libexec/darling/usr/share`; it does not run the maintenance
`darling/script/gen_terminfo.sh` generator during a normal build or install.

The checked-in `cmake/terminfo-source-inventory.json` records every source path,
expected kind, regular-file SHA-256 and Git blob ID, together with the exact
install-producer digest and source provenance. It contains 43 directories
(including `usr/share/terminfo`) and 2,684 regular files. There are no symlinks
in this selected committed tree. Names with identical data remain separately
authored regular files; no alias or link is invented from equal content.

The family explicitly chooses this guest policy:

| Kind | UID | GID | Mode | Component |
| --- | ---: | ---: | --- | --- |
| Directory | 0 | 0 | 0755 | `core` |
| Regular file | 0 | 0 | 0644 | `core` |

The existing core layout already owns `usr` and `usr/share`. The family does
not duplicate those ancestors. `darling_declare_guest_terminfo_metadata()` is
called immediately before the selected ncurses subdirectory. Its verifier
reconstructs the recorded Git tree, checks the unchanged install producer and
the exact source path/kind/byte set, then emits ordinary literal declarations
from the inventory. It rejects duplicate/unsupported inventory kinds, missing
or additional source names, changed bytes and source symlinks. Native IDs and
permission bits never supply guest policy.

The verifier repeats the same source check before ncurses' actual DIRECTORY
installation and requires its configured inventory/verifier bytes to remain
unchanged. The original install rule still copies the data and creates its
directories, preserving native modes and component behavior. This is ordinary
build/install validation. It does not make a source/install transaction atomic,
protect native backing files, or authorize an arbitrary staged namespace.

The fixed inventory can be used from a source archive; validation needs no Git
executable. Updating the selected ncurses data requires an intentionally
updated inventory derived from its committed producer tree. Unknown files
found in a source directory or stage never automatically acquire policy.

## Generated MIG libraries

The existing root `cmake/mig.cmake` creates and installs each selected
`<name>_xtrace_mig` target. It now declares the literal final guest path
`usr/lib/darling/xtrace-mig/lib<name>_xtrace_mig.dylib` as a regular file,
UID 0, GID 0, mode 0755, in the same explicit caller component. The declaration
is inside the existing new-target branch. `MIG_NO_XTRACE`, repeated target
names, architecture selection and first-created target ownership retain their
existing behavior. Generated C/C++ source suffixes do not infer installed names.

The selected historical normal-CLI graph has 45 such outputs: 32 `core`,
11 `cli_gui_common`, one `system`, and one `cli`. This number describes that
selected graph, not a hardcoded production allowlist. The producer declares
only the targets it actually creates. Its root-owned shared directory has one
explicit `core`, 0:0, 0755 owner; `usr/lib/darling` already has a separate owner.

`darling_declare_guest_mig_output(TARGET ... NAME ... COMPONENT ...)` requires
the actual non-imported Linux shared-library target and literal generated name.
Per-configuration install guards check final target properties, including
changes after `mig()` returns. Renamed, versioned, bundled or extra-resource
output models require separately authored policy. Generated guards retain
the producer's existing CMake policy scope.

The native `install(TARGETS ...)` rule is unchanged. In particular, its native
shared-library permissions need not equal the separately authored guest 0755.
The existing guest-dylib installer also imposes native 0755, so substituting
that installer would not have been a neutral metadata change here.

## Focused controls

`tests/guest-runtime-support-metadata.py` uses the pinned ncurses CMake producer
and real committed data in private ordinary-user installs. Only unrelated
ncurses compilation and tool installations are suppressed. The actual `mig()`
command/output/install graph uses small native generator inputs and shared
libraries; installed artifacts are never executed. The all-output control uses
the 45 selected target names, while also exercising repeated names,
`MIG_NO_XTRACE`, multiarch and nondefault C/C++ generated-source suffixes.

Controls compare bytes and native modes against the exact predecessor MIG
producer and unchanged terminfo installer, separately checking authored guest
policy and ordinary native ownership. They cover full and component installs,
duplicate/invalid-component refusals, source symlink/extra/missing/changed
refusals, final target renaming/versioning, and no-Mach-O selection. A bounded
2,777-entry complete-image fixture contains these families and their four
existing ancestors; it refuses extra files, substituted links and changed
recorded data. Every qualification flag remains false.

The default test source is the current pinned ncurses submodule. An explicit
`DARLING_TERMINFO_SOURCE_ROOT` supports a separately recorded source location.
`DARLING_RUNTIME_SUPPORT_POLICY_SOURCE_ROOT` changes only the root integration
hooks and actual `mig.cmake` used for predecessor discrimination; candidate
helpers, fixture code and pinned data remain identified separately. That
comparison is not qualification of an entire previous root/server tuple.
`DARLING_RUNTIME_METADATA_EVIDENCE` retains private fixture commands with their
exact argument arrays, explicit environments and output logs.

This unit changes no declaration/payload/publisher entry bound or filesystem
record authority object bound. These records advance
installation coverage. They do not establish whole-image capacity, production
admission, guest behavior or sudo replacement acceptance.

Provenance: existing public Darling producer code, the committed ncurses data
and its maintenance recipe, and observed private normal-CLI installation maps.
No restricted crypto implementation, Apple binary inspection, or held native
lifecycle draft informed this change. AI assistance was used for implementation,
validation and review.
