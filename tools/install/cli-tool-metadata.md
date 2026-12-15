# CLI tool installation metadata

The existing CLI producers explicitly author these regular guest files with
UID 0, GID 0, and mode 0755:

| Guest path | Actual installation form | Selection |
| --- | --- | --- |
| `usr/sbin/diskutil` | `FILES` with executable permissions | `cli` |
| `usr/bin/ditto` | Executable `TARGETS` | `cli` |
| `usr/bin/unxip` | `PROGRAMS` | `cli` |
| `usr/libexec/xip_extract_cpio` | Executable `TARGETS` | `cli` |
| `usr/bin/xtrace` | `FILES` with executable permissions | `cli` and `TARGET_x86_64` |

These values are chosen guest installation policy, independent of the native
installer's IDs and source-file modes. The existing install forms and native
0755 permissions are preserved; target and program defaults are now explicit.
The `xtrace` script declaration stays inside the actual x86_64 guard. Its
previously authored `libxtrace.dylib` installation is unchanged.

The core layout already owns `usr`, `usr/bin`, `usr/sbin`, and `usr/libexec`.
This unit adds no directory owner, alias, or Developer/CLT policy. Partial CLI
catalogs do not acquire ownership of the native directories that CMake creates
implicitly. Complete-image selection must select the existing core ancestors;
global duplicate and unknown-path refusals remain intact.

The declaration driver uses the actual install clauses and exact repository
script bytes. Tiny native executables replace only the `ditto` and
`xip_extract_cpio` build graphs. The xtrace control extracts its actual guard
and script install tail, excluding the separately tested dylib producer.
Controls verify full and component-selected installs, omitted CLI selection,
the false architecture guard, exact bytes, native 0755 and ordinary ownership
despite source modes of 0600, duplicate refusal, and a bounded 47-entry fixture
that rejects unknown tools and changed script bytes. All programs and scripts
remain unexecuted.

Provenance: existing Darling installation source and scripts, the configured
CLI inventory, and observed private CMake installs. No restricted source,
Apple binary inspection, or copied external implementation was used. These
controls establish installation metadata coverage for this family; they do
not establish full-image closure, tool runtime behavior, or sudo qualification.
