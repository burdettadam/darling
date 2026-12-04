# XZ public resource installation

The liblzma producer installs its selected `usr` source tree through the shared
libarchive guest-resource mechanism. The recipe retains its existing headers,
documentation, examples and literal manual-page aliases. Its compiled `xz`
program, library target and library alias retain their separate installers.

The pinned source has 62 newly authored objects:

| Selection | Files | Directories | Links |
| --- | ---: | ---: | ---: |
| Public include tree | 15 | 2 | 0 |
| XZ documentation and examples | 19 | 3 | 0 |
| Manual pages and literal aliases | 7 | 0 | 16 |
| **Total** | **41** | **5** | **16** |

These selected public resources have explicit guest UID/GID `0:0`. Ordinary
data files use `0644`, directories `0755`, and links `0777` with their actual
literal source target. This follows the project's authored public resource
and manual policy; no native UID, GID or source permission bits choose the
guest policy. The archive installer independently uses native data mode `0644`
and directory mode `0755`, matching the previous CMake DIRECTORY installation.
Nothing from the separate private account or service resources is included.

The producer owns `usr/include` and `usr/include/lzma`, plus its three specific
documentation directories. Existing core ownership supplies `usr`, `usr/share`
and the manual parents. `usr/share/doc` now also belongs to core, using the
same explicit `0:0/0755` policy it previously had in the optional CLI groff
catalog. Groff reuses that shared parent. This keeps system resources independent
of whether CLI resources were selected and adds no duplicate declaration.

The source-relative recipe selects the public include, XZ documentation and
manual scopes at configuration time and rejects an unrelated new subtree rather
than assigning it data policy. It preserves symbolic links without following
them. CMake tracks membership
and selected directory changes, so replacing a link with a target whose file is
older still regenerates its literal target in the recipe. The shared adapter
rejects special regular-file inputs and the producer rejects a symlinked or
missing selection root. No private archive parser or checked-in path/hash
inventory is introduced. Installation uses the last completed payload for the
configured selection; source edits require the ordinary build step.

## Focused verification

`tests/guest-lzma-archive.py` exercises the real producer while suppressing only
unrelated binary construction. Six short host cases cover all 62 records,
independent native modes, built snapshots, source and selection rebuilds,
literal-link replacement, component/no-executable selection, and source-kind
refusals. They read the archive independently with Python's tar reader.

The full bounded resource fixture has 75 physical objects: the 62 selected
resources and 13 shared ancestor/launch directories from the real core owner.
It completes through the existing complete-image interface, then refuses an
extra path, modified file bytes and a changed literal alias. Component-only
installation remains a partial catalog. No installed executable is run.

These results establish resource installation behavior. They do not establish
a new normal whole-image census, protected generation admission, guest runtime
behavior or upstream sudo qualification.

## Provenance

The original selection is the `install(DIRECTORY usr ...)` clause in
[darling-liblzma at 9f53b9b](https://github.com/darlinghq/darling-liblzma/tree/9f53b9bcc4c8abf5d5a439d0bd21c34a62fb937f).
The published producer is
[the user's fork at 5571a7b](https://github.com/burdettadam/darling-liblzma/commit/5571a7bf2915eb43165e84d53cd298041dc6b7a1),
whose complete tree equals the locally tested candidate. Its parent and signed
Git object were verified before selecting it in the root repository.
The existing project policies are described in
[resource-family metadata](resource-family-metadata.md),
[command manual metadata](command-manual-metadata.md), and
[shared archive installation](../../cmake/guest-install.md).

The source's `COPYING` identifies public-domain liblzma/public documentation
and GPLv2-or-later compressed-file helper documentation; its individual notices
remain in the unchanged resource tree. This change records producer selection
and policy and copies no implementation or documentation text into the root
repository. No restricted Apple source or binary inspection was used.
