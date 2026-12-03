# Authored framework resource metadata

Both framework installation helpers now author the physical parent directories
of their listed resources and the literal targets of existing source symlinks.
The declarations remain partial installation input. They do not activate guest
filesystem authority or certify the complete normal Darling image.

## Policy and ownership

The resource producer explicitly chooses guest UID 0 and GID 0, with these
modes:

| Resource object | Guest mode | Source of its description |
| --- | --- | --- |
| `Resources` and its nested physical directories | `0755` | Lexical parents of the explicit destination names |
| Data files | `0644` | The framework resource's data-file policy |
| Existing source symlinks | `0777` | Literal source-link text, without resolving its target |

Native ownership, source permissions, umask, and the link's destination do not
choose guest UID/GID/mode. A source file with native mode `0700`, for example,
still has the authored guest data-file mode `0644`.

Each framework-version invocation owns the resource parents needed by its one
explicit resource list. Repeated use of `nested/deep` in that list declares the
directory once. Newly nested directories also receive actual empty-directory
install rules with explicit native `0755` permissions and the same selected
component. This local accounting does not inspect or bypass the global
declaration registry. A directory already declared by another producer remains
a duplicate-path error, even with identical metadata. Duplicate leaves and
file/symlink-versus-directory conflicts also fail in either order.

The original physical leaf is validated before lexical parents are derived.
Noncanonical names such as `nested/../file`, repeated separators and absolute
resource destinations are refused. No guest alias or native realpath supplies
an alternate destination. An unpaired resource destination/source list is an
authoring error.

## Literal links and generated inputs

For an existing source symlink, CMake's `file(READ_SYMLINK)` supplies its literal
text. Relative targets remain relative, absolute targets remain absolute, and
dangling targets are retained. The ordinary `install(FILES)` rule still copies
the link itself. The helper neither follows the final source link nor copies
the linked file or directory. Relative source *names* retain CMake's existing
current-source-directory interpretation.

An input that is not a source symlink at configure time retains the explicit
data-file declaration. This permits a generated regular file to appear during
the build. It does not discover or authorize a later generated symlink: the
existing regular-payload recorder refuses that type mismatch. A generated link
needs separately authored literal link input; this change supplies no deferred
target inference or fallback to native metadata.

Declarations describe the configured inputs. If a source link's target changes
after configuration, ordinary copying may install the new target, while the
catalog retains the original declaration. The existing complete-image envelope
comparison refuses the mismatch. A partial catalog and its regular-file payload
receipt alone do not certify installed symlink text, full namespace coverage,
or a trusted image. Concurrent source mutation is not an installation
transaction supported by this helper.

## Preserved installation behavior

`NO_INSTALL` continues to exclude normal framework installs and to emit no guest
declarations for them. CMake's explicit component install may still select the
excluded native payload; it remains outside the partial catalog.

Current versions retain their `Versions/Current`, binary and resource links.
Other versions author only their own physical version content. Normal and
separated frameworks use the same resource declaration helper. Private,
iOS-support, custom and child framework destinations retain their existing
layout. Separated noncurrent binary naming is unchanged.

Shared parent-framework links and directories above the owned version remain
unclaimed. A child framework cannot independently choose those parent objects'
ownership or component. Source declarations outside the explicit resource list,
whole-image ancestors and other installation producers remain separate work.

## Controls and provenance

`tests/framework-resource-metadata.py` uses the existing private CMake fixture
harness. It runs actual configure, native build and `DESTDIR` installation,
while substituting tiny native artifacts for the Mach-O compilation graph.
No fixture artifact is executed as a Darling guest.

The controls cover shared nested parents, both framework helpers, selected
components, current and noncurrent versions, `NO_INSTALL`, literal dangling
links and links whose source targets exist, generated regular files, refusal of
generated symlinks as regular payloads, strict path/ownership conflicts, and a
bounded complete resource image. The latter explicitly authors its own outer
directory; it does not supply normal-image completion. A changed source-link
target cannot complete that image.

The separated noncurrent control executes its actual argument/layout and install
blocks while substituting its pre-existing slice-alias compilation graph. It
does not claim that the complete separated noncurrent build works.

Run with a native CMake/compiler toolchain:

```sh
CMAKE=/absolute/native/cmake python3 -I -B tests/framework-resource-metadata.py -v
```

The test-only `DARLING_FRAMEWORK_METADATA_MODULE` environment variable selects
an exact archived helper for baseline comparison. It changes neither production
runtime behavior nor installation qualification.

The public contracts used are CMake's
[file operations and literal `READ_SYMLINK` interface](https://cmake.org/cmake/help/latest/command/file.html),
[file/directory installation and component selection](https://cmake.org/cmake/help/latest/command/install.html),
and [filename components](https://cmake.org/cmake/help/latest/command/get_filename_component.html).
`READ_SYMLINK` is available in the project's existing CMake 3.14 minimum; the
implementation does not use the later optional `RESULT` extension. The guest
metadata policy is an explicit project choice. No Apple private material,
disassembly, third-party implementation, or new dependency informed this unit.
