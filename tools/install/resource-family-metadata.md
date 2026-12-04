# Explicit metadata for installed resource families

`darling_declare_guest_resource_metadata(FAMILY <name> COMPONENT <component>)`
attaches authored guest metadata to the existing, selected resource producers.
The caller passes its actual installation component immediately before adding
the producer. The wrapper does not install resource files, change the producer
or derive guest ownership and permissions from native filesystem observations.

## Selected outputs and policy

| Family | Files | Directories | Links | Total | Current normal CLI component |
| --- | ---: | ---: | ---: | ---: | --- |
| Vim runtime, vimrc and manual | 1,939 | 78 | 0 | 2,017 | `cli_python_common` |
| zsh shared functions, help and scripts directory | 1,237 | 5 | 17 | 1,259 | `system` |
| libc locale data | 418 | 441 | 824 | 1,683 | `core` |
| curl manuals | 497 | 0 | 0 | 497 | `cli` |
| groff static content and manual aliases | 369 | 33 | 3 | 405 | `cli` |
| file magic data and manuals | 323 | 2 | 0 | 325 | `cli` |
| PCRE explicitly selected manuals | 51 | 0 | 0 | 51 | `cli` |
| darling-files static Library, System and usr resources | 292 | 13 | 0 | 305 | `system` |
| Certificate files, literal subject aliases and generated bundle | 157 | 6 | 147 | 310 | `system` |
| shell command manuals | 59 | 0 | 0 | 59 | `cli` |
| file command manuals | 41 | 0 | 0 | 41 | `cli` |
| text command manuals | 33 | 0 | 0 | 33 | `cli` |
| miscellaneous command manuals and calendar alias | 5 | 0 | 1 | 6 | `cli` |
| **Family declarations** | **5,421** | **578** | **992** | **6,991** | |

All declarations explicitly select guest UID/GID `0:0`. The four command-manual
families are described and tested separately in [command manual metadata](command-manual-metadata.md). Ordinary directories use `0755`,
ordinary resource files use `0644`, and symbolic links use `0777` with their
exact literal target text. Eleven named groff scripts use explicit `0755`:

- `usr/bin/{afmtodit,gdiffmk,grog,groffer,mmroff,neqn,nroff}`
- `usr/lib/groff/groffer/groffer2.sh`
- `usr/share/groff/1.19.2/font/devdvi/generate/CompileFonts`
- `usr/share/groff/1.19.2/font/devps/generate/{afmname,symbol.sed}`

That list is guest policy, checked by the verifier against the inventory. Source
Git modes bind the committed source objects; native modes are independent.
For example, zsh functions remain guest data even when their committed blobs
carry an executable mode. groff's unchanged `USE_SOURCE_PERMISSIONS` rule still
controls the ordinary native install, independently of its guest declarations.

The `system-resources` family has a second narrow, explicit mode policy.
`System/Library/DirectoryServices/DefaultLocalDB/Default` and its five
`aliases`, `computers`, `groups`, `networks` and `users` directories use `0700`.
Their 258 plist templates use `0600`. The pinned public `hierarchy.osx` and
`Default/Makefile` specify those root:wheel policies. Each inventory output
records its override, and the verifier requires the exact permitted mode and
kind. It rejects omitted overrides, broader modes and overrides on other data.
The unchanged native DIRECTORY installation still uses its ordinary CMake
permissions; source chmod operations do not change the authored guest policy.

The families reuse shared ancestors owned by core. This change also extends
the existing owner in `src/launchd/CMakeLists.txt` to author and install
`usr/share/man/man3`, `man5` and `man7` with guest `0:0` and `0755`; those three
parents were previously missing. They bring this unit to **6,189 new
declarations** for the original six-family unit. PCRE adds 51 regular-file
declarations while reusing the same manual parents. The static system resources
add 305 declarations and reuse nine existing core ancestors, including `Library`,
`System` and `System/Library`. The root's fourteen-directory policy is unchanged. The families
do not redeclare their parents. Vim's manual is copied to two separate regular
paths by the existing producer; equal bytes do not imply a hard-link group.

## Certificate resources and generated outputs

The `certificate-resources` family authors 310 paths using the same explicit
root:wheel data policy: 147 certificate files, 147 literal subject-hash aliases,
ten bundle files and six directories. Three directories are the previously
undeclared `System/Library/OpenSSL`, `System/Library/OpenSSL/certs` and
`System/Library/Security` parents. Existing core owns `System` and
`System/Library`. The certificate family follows the actual inherited `system`
component and remains selected when executable construction is disabled.

The inventory binds the complete `certs` and `security-bundle-resources` source
trees, the exact unchanged CMake producer and its existing generator script.
The verifier checks each authored alias against already-verified certificate
bytes with the public `openssl x509 -subject_hash_old` command, the same option
selected by that producer. Certificate names follow the producer's ordered glob;
collision suffixes follow that order. This preserves the existing index format
without implementing certificate parsing or hash algorithms here.

Before any selected certificate copy, the install guard also checks the entire
build `certs` directory against 160 expected generated paths: the 147 aliases
and thirteen bundle entries. Unknown or missing names, symlinked directories,
wrong file kinds and changed literal targets refuse installation. The seven
copied plist files must match their bound source hashes. The three generated
files (`certsIndex.data`, `certsTable.data` and `EVRoots.plist`) must be bounded
regular files at their exact declared paths. Their internal formats and trust
semantics remain the unchanged generator's responsibility; this metadata
verification does not certify those semantics or a particular trust store.
The complete-image publisher separately binds their actual installed bytes.

The existing producer remains the only installer and generator. Native copy
permissions, certificate membership and contents, generated-table code and
certificate trust behavior do not change. A source or generator change requires
an explicit inventory review; observing a new source or build pathname never
gives it guest policy. The namespace check and subsequent producer copy are
ordinary sequential build operations, not an atomic protected publication.

## Selection and component ownership

Root calls follow the existing Mach-O and component selection. Vim's runtime
and vimrc inherit the enclosing component independently of its executable
child. The wrapper captures that component; it does not hardcode `cli`.
The zsh and system-resource calls stay inside the existing `COMPONENT_system` branch, and curl,
groff and file calls stay inside `COMPONENT_cli`. Locale and file-magic
declarations also follow their producers' `DARLING_NO_EXECUTABLES` conditions.
Curl and PCRE manuals, groff static content and the static system resources retain their existing independent
installation behavior when executable construction is disabled.

Arguments are strict `FAMILY` and `COMPONENT` pairs. Unsupported families,
invalid components and duplicate declarations fail configuration. Disabled
families need no materialized data. There is no production source-directory
or inventory override.

## Source contracts

Each checked-in JSON inventory under `cmake/resource-source-inventories` lists
the selected source trees, bound producer and provenance inputs, explicit
output paths and kinds, copied link targets, known exclusions and shared
ancestors. The inventory is authored from the pinned Git objects. Configuration
and installation need only the corresponding source archive, not Git.

`verify-resource-source.py` reconstructs each recorded Git tree, checks exact
selected source membership and validates every regular file or literal link
against its recorded SHA-256, Git blob ID and size. It opens source ancestors
without following symlinks, refuses unsupported kinds and unknown children,
and checks file stability during each bounded read. Only after the whole
family verifies does it emit calls to the existing declaration API.

PCRE's producer explicitly lists three section-1 and 48 section-3 manuals.
Its inventory binds those 51 file objects, its unchanged `CMakeLists.txt`, and
`pcre/LICENCE` as individual inputs; no complete documentation tree is selected.
An adjacent file outside that fixed list remains uninstalled and unauthored.
The original library targets and aliases are outside this manual-only policy.

The darling-files inventory binds the complete selected `Library`, `System`
and `usr` trees, their unchanged CMake producer, public license/provenance
inputs, and `hierarchy.osx`. It reproduces the producer's exact exclusions:
`Makefile` leaves, Python files under `System`, and `firmlinks` under `usr`.
The verifier requires the same source and destination names for all selected
copies and directories. Its bound `Default/Makefile` supplies the restrictive
template policy described above; that source file is excluded from installation.
The separate `private` DIRECTORY clause remains unchanged and outside this
inventory. Its account, service and home-directory ownership needs a separate
authored policy. No installed account bytes, native permissions or certificate
trust contents change in this unit.

The zsh help aliases match the exact rows in its bound `help.txt`. groff's
three aliases are explicitly listed and bound to the unchanged CMake producer.
The actual-producer fixture verifies those literal `InstallSymlink` outputs.
Curl's excluded files are the explicitly recorded source entries outside its
two selected `.3` globs; a newly observed source name never gains metadata.

The verifier accepts at most 4,096 source entries and 4,096 output records per
family, 2 MiB per JSON inventory, 8 MiB per source file and 64 MiB of source
bytes per family. Source names retain the existing 4,095-byte and 64-level
bounds. The separate 8 MiB source bound accommodates the pinned 6,649,560-byte
compiled magic database; it does not increase the JSON or whole-image bounds.
Every source read is further bounded by that entry's exact declared size.

The source commit is provenance recorded during inventory authoring. Checking
selected trees, blobs and producer bytes from an archive does not authenticate
an entire commit graph. Integration evidence additionally binds the selected
submodule pins and their clean state.

Configuration records verifier and inventory hashes and emits an install guard
under the same component before the selected producer. Installation refuses
changed verifier/inventory bytes and rechecks that family's source contract.
A damaged unselected family does not block another component's install.

These are ordinary build checks. Verification and the later producer copy
are not atomic, and failure may leave earlier unrelated installation outputs.
The checks do not establish native backing protection or runtime authority.
Complete-image validation still checks the staged namespace and payloads
independently, including extra outputs outside the selected source scopes.

## Verification

Run the bounded actual-producer driver from the repository root:

```sh
python3 -I -B tests/guest-resource-metadata.py -v
```

The driver reuses the ordinary declaration and complete-envelope APIs. It
includes each unchanged selected producer, builds only the certificate bundle
generator when that family is selected, and suppresses unrelated target
construction, compiler detection and the unselected darling-files `private`
clause, and installs privately through `DESTDIR`
with a prefix containing spaces. Nothing installed is executed.

The resource fixture has 6,868 non-root entries: 6,852 declarations for its nine selected families
plus sixteen shared directories, including the core owner's `man6`. It consumes the actual core directory-owner
block, including the three newly authored manual parents, instead of creating
synthetic manual-parent declarations. It compares native bytes, kinds, modes and literal
links with an unchanged-producer baseline and checks full and component-only
catalogs. It completes the exact fixture envelope and refuses added paths,
modified payloads and rewritten link targets. Additional controls cover source
membership and kind changes, post-configuration mutations, disabled producers,
inherited Vim components, explicit executable policy, inventory drift and
finite input bounds. All runtime qualification flags remain false.

Test-only environment controls are `CMAKE`,
`DARLING_RESOURCE_POLICY_SOURCE_ROOT` for an exact previous root's integration
hooks, `DARLING_RESOURCE_SOURCE_ROOT` for exact producer inputs, and
`DARLING_RESOURCE_METADATA_EVIDENCE` for retained command logs. Final integration
clears source overrides and binds the actual selected inputs. The previous-root
comparison exercises its integration hooks and core directory owner with the
current helper and pinned producers; it does not qualify an entire previous
source tuple. The earlier 6,195-entry fixture synthesized its manual parents
and therefore did not detect their missing production declarations; that
historical result is retained separately from this corrected fixture.

The PCRE controls exercise both ordinary and no-executable configurations,
the real explicit FILES installs under the inherited `cli` component, unchanged
native data permissions, exclusion of unlisted adjacent documentation, and
install-time refusal of changed, missing or symlink-replaced selected manuals.
Core-only installation ignores a damaged unselected PCRE manual. The fixture
suppresses the library-target aliases together with unrelated compilation;
all actual PCRE manual install clauses remain unchanged.

The focused system-resource controls compare the three selected native
DIRECTORY outputs with their unchanged-producer baseline, exercise ordinary
and no-executable selection under the inherited `system` component, and verify
all 305 guest declarations and restrictive template modes. They also reject
changed, missing, symlink-replaced and newly added selected source entries,
changed policy inputs, broadened mode overrides and remapped copy names.
Core-only installation ignores damaged unselected system resources. The native
copy comparison covers bytes, names, kinds and permissions; it does not execute
the installed templates or establish whole-image or runtime qualification.

The focused certificate controls run the unchanged native producer and actual
bundle target, compare the result with a producer-only baseline, and verify
all 310 declarations in full and `system`-only installs. They exercise
no-executable selection, ordinary native ownership independent of guest policy,
source and generator drift, malformed copy and alias mappings, generated-path
membership, literal alias targets, copied plist bytes and file/directory kinds.
A `core`-only install ignores damaged unselected certificate inputs and outputs.
The combined resource fixture completes a 6,868-entry envelope and retains the
existing extra-path, changed-payload and rewritten-link refusal controls.

Private account and service resources remain outside these families. Public
producer policy specifies distinct service IDs for `appinstalld`,
`installcoordinationd` and `diskimagesiod`; blanket root ownership would be
incorrect. The selected producer also includes platform-specific `mobile`,
`frontrow` and `sysdiagnose` paths, while its public root-home directory policy
must be reconciled with the existing core directory owner. This checkpoint
adds no guessed private-resource declarations.

## Provenance

The mappings bind these public, unchanged Darling producer commits. Declared
licenses are listed below where the source supplies them. No installed Apple implementation, restricted source or
native owner/mode inference is used:

- [Vim](https://github.com/darlinghq/darling-vim/tree/7f8da1dd66fc8f0654ebfa597b6013c8cf15185a): root and runtime CMake producers, selected runtime trees, explicit leaves, `local/vimrc` and `LICENSE`.
- [zsh](https://github.com/darlinghq/darling-zsh/tree/e1a4d4f4d228e97e6e92e1e87832a39339717ef8): root producer, selected function/help trees, `help.txt`, `README.md` and `zsh/LICENCE`.
- [Libc](https://github.com/darlinghq/darling-Libc/tree/9f761b94f48513692bb0dd7c30b948ceb7bd6843): root and locale producers, `darling/assets/locale` and `APPLE_LICENSE`.
- [curl](https://github.com/darlinghq/darling-curl/tree/098513685a84ac6a7c1500ef448017b265694e20): root producer, selected manual tree and two explicit manuals, and `curl/COPYING`.
- [groff](https://github.com/darlinghq/darling-groff/tree/10dd5a6be4915a99065bc15dfc6b6b1e9e1a2714): root producer, `gen/usr`, `groff/COPYING` and `groff/LICENSE`.
- [file](https://github.com/darlinghq/darling-file/tree/c6ee65265d253d24b1a496f8ca54b5e449fe108c): selected producer, magic source tree, committed database/manuals and `file/COPYING`.
- [PCRE](https://github.com/darlinghq/darling-pcre/tree/6f67e33869a2b08da9465034c41e64e16fc7faf9): root producer, its 51 explicitly listed manuals and `pcre/LICENCE`. The BSD license applies to the documentation; no manual text is copied into this root repository.
- [darling-files](https://github.com/darlinghq/darling-files/tree/1c45a50ae0d6ca5bbb8b01d2b588f52bc0e39263): root producer, selected `Library`, `System` and `usr` trees, `hierarchy.osx`, `README.md` and `APPLE_LICENSE` (APSL 2.0). The root inventory records names and object hashes; no template or manual contents are copied into this repository.

- [OpenSSL certificate producer](https://github.com/darlinghq/darling-openssl_certificates/tree/134cc530f87754ef98b009ed2a2215689ab4a390): exact CMake producer, existing generator script, certificate tree and bundle resource tree. This root change records only paths, object hashes and independent installation metadata; it does not copy the generator or certificate payloads. The existing script does not supply a license header, so no claim of a newly licensed algorithm implementation is made.
- [OpenSSL public x509 interface](https://docs.openssl.org/3.4/man1/openssl-x509/): the documented `-subject_hash_old` option. No OpenSSL or Apple crypto implementation source was used or reproduced.
