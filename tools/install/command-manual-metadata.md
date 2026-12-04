# Explicit command manual installation metadata

Four resource families attach guest ownership and permissions to the existing
selected command producers. The producers, manual bytes, native installation
rules and program implementations are unchanged.

| Family | Regular manuals | Literal links | Actual component |
| --- | ---: | ---: | --- |
| `shell-manuals` | 59 | 0 | `cli` |
| `file-command-manuals` | 41 | 0 | `cli` |
| `text-manuals` | 33 | 0 | `cli` |
| `misc-manuals` | 5 | 1 | `cli` |
| **Total** | **138** | **1** | |

The authored guest policy is UID 0, GID 0, mode `0644` for each regular
manual. The existing `cal.1` alias has mode `0777` and the exact target
`ncal.1`. Its target remains a separate regular file; duplicate bytes or roff
include directives do not imply native hard links or symbolic links.

Core's existing shared manual-directory owner now explicitly installs and
authors `usr/share/man/man6` with UID 0, GID 0 and mode `0755`. The command
families reuse that directory and the existing section-1, section-7 and
section-8 parents. These changes add **140 declarations** in total, including
that one shared directory. Other components do not redeclare its ownership.

## Source and selection contract

The four checked-in inventories bind the exact selected producer CMake file,
its provenance README and every explicitly listed manual to Git blob IDs,
SHA-256 digests and byte counts. They select individual files rather than
whole documentation directories. An adjacent unlisted manual receives no
installation or metadata. No Git executable is required when configuring or
installing the corresponding source archive.

The shared resource verifier checks each source without following symlink
ancestors, then requires the installed path to preserve its basename and
manual section. The explicit `cal.1` alias is the only generated link in these
families. Remapping a manual, omitting a selected input's output, adding a
mode override or changing the alias is refused. The full producer input is
bound even though executable, script, calendar and units-data outputs are
outside this particular authoring batch.

Each hook runs immediately before its actual producer in the root's existing
CLI selection and captures the inherited installation component. These
manual install clauses remain selected when `DARLING_NO_EXECUTABLES` is true,
matching the existing producers. A disabled CLI or Mach-O selection creates
no declaration for an absent family.

The ordinary install guard rechecks configured inventory/verifier hashes and
the corresponding source contract before that producer copies any manuals.
Core-only installation does not inspect damaged, unselected CLI inputs.
These checks are not an atomic source-and-install transaction or runtime
protection. The complete-image layer separately requires exact namespace and
payload coverage before a stage can become a completed image.

## Focused verification

Run `python3 -I -B tests/guest-command-manual-metadata.py -v`, or select
`guest_command_manual_metadata` in CTest. The independent host fixture reads
all four unchanged CMake producers, suppresses unrelated compilation and
nonmanual installers, and executes their real manual `FILES` and alias
clauses. It uses the actual core directory owner rather than synthesizing
the new section-6 parent. Native installation occurs under a private
`DESTDIR`, with spaces in the prefix, as an ordinary native user.

Controls compare the installed names, bytes, modes and literal alias with an
unchanged-producer baseline, exercise ordinary and no-executable selection,
check CLI-only and core-only installation, and reject changed, missing or
symlink-replaced source manuals and producer files. An extra adjacent manual
remains uninstalled. Inventory remapping, omitted outputs, broadened modes
and a retargeted alias are rejected independently.

The 152-entry bounded fixture contains 138 regular files, one symlink and
thirteen explicitly authored directories, including core's shared documentation parent. It completes through the ordinary
complete-image API and rejects an extra manual, changed payload or changed
alias. All runtime qualification fields remain false. This is a focused
producer installation, not a fresh census of the normal whole image.

The fixture preserves each CMake argument separately when forwarding the
literal filename `test/[.1`; flattening those arguments into a CMake list
would lose the unmatched-bracket filename. Its use of `cmake_language(EVAL)`
requires CMake 3.18 for this host test only. The production declaration helper
does not acquire that requirement.

Test-only `DARLING_COMMAND_SOURCE_ROOT` selects an exact alternate producer
checkout; `DARLING_COMMAND_POLICY_SOURCE_ROOT` selects a previous root's hooks
and directory owner for a negative control. Normal tests use the selected
source and integration directly. `DARLING_RESOURCE_METADATA_EVIDENCE`
retains the fixture's original command outputs. No installed program or
guest process is executed.

## Provenance

The policy follows the public, existing installation lists at these selected
Darling commits:

- [shell_cmds 0898ceef](https://github.com/darlinghq/darling-shell_cmds/tree/0898ceef526c0275cba3a893c21547f5979af88d).
- [file_cmds faa0d0e8](https://github.com/darlinghq/darling-file_cmds/tree/faa0d0e8b55a34a5d0ef262e68470ac4053995c3).
- [text_cmds 3edd740c](https://github.com/darlinghq/darling-text_cmds/tree/3edd740c82b8b87c17ec9cfaae7606f6176626df).
- [misc_cmds 85b24ec0](https://github.com/darlinghq/darling-misc_cmds/tree/85b24ec0e2625d75e7ee75b597b9134a49d18b1f).

The root inventories record names and object hashes. No manual text,
third-party implementation, restricted source or Apple binary inspection is
copied into this change. Native installation observations verify the result;
they do not choose guest ownership or permissions.
