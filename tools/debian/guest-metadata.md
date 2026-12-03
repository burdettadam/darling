# Metadata for normally installed Debian components

The core package now finalizes explicit guest metadata during `postinst
configure` and `postinst triggered`. This closes the production component-install
gap: Debian stages individual CMake components, while the ordinary full-install
finalizers deliberately skip component installs.

The installed helper is `/usr/lib/darling/finalize-guest-metadata.py`. It loads
the same `guest-metadata-payloads.py` used by full CMake installation from its
installed sibling location, using isolated Python execution. The core package
declares its Python dependency. No package test creates an alternative authority
receipt in place of this normal installation path.

## Finalization and failure behavior

The helper opens the selected prefix through held directory descriptors,
refuses symlink parents, and takes a nonblocking advisory lock on the installed
catalog directory. The package manager remains responsible for serialization;
the lock only excludes another cooperating helper.

The previous payload and generation completion records are withdrawn. Every
remaining catalog-directory entry must be a bounded, valid component JSON
catalog. The helper checks exact filenames, catalog digests, explicit UID/GID
and mode declarations, conflicting paths, declared object types and literal
symlink targets. It publishes the sorted installed catalog generation and
records the bytes of each declared regular payload after package transformations.

Both publications use private temporary files, exact readback, bounded sizes
and replacement by rename. A failed payload recording removes its own generation
publication, including when allocating another descriptor would fail. It
preserves a different concurrent publisher's inode if one is observed. Such
unsupported concurrent updates do not become a successful installation.

The helper does not infer guest IDs or mode from native ownership, add defaults
for unlisted files, make the installed tree immutable or perform runtime
admission. Native ownership and permissions remain backing constraints. These
bounded observations and two completion records are not an atomic or power-loss
transaction across the entire package tree.

## Configuration, triggers and removal

The existing shutdown step runs before finalization and receives the exact
selected installation prefix. A shutdown failure prevents finalization. The
same prefix is passed during `prerm`; alternate-root operations do not silently
fall back to an outer launcher found on PATH.

The core package declares two file interests:

| Interest | Why it is needed |
| --- | --- |
| `/usr/share/darling/guest-metadata` | Component catalog installation, replacement and removal change the installed declaration set. |
| `/usr/libexec/darling` | Payload-only updates can change the installed bytes without changing a catalog. |

Both use `interest-noawait`. The core package depends on its matching native
package; an awaited core trigger can leave a native-only same-version reinstall
unfinished. A native control observes dpkg exit zero but `triggers-pending` for
core and `triggers-awaited` for native. With noawait, the core's triggered
postinst runs and both reach `install ok installed`. Therefore an eventual
package qualification must inspect settled package states and valid metadata
in addition to command status.

On core removal, purge or disappearance, `postrm` removes only the two known
completion records. It uses a bounded shell path walk because Python and the
helper may already be removed, refuses symlink/nonregular targets, and preserves
unknown administrator files and component catalogs. Upgrade actions retain the
records until the next normal finalization replaces them.

## Controls and limits

The `package_metadata` host control exercises actual CMake component installs,
the installed helper/producer and the production maintainer scripts. It covers
component additions, updates and removals; native payload transformations;
malformed, conflicting or changing catalogs; missing, nonregular or redirected
objects; bounded inputs; publication/readback failures; descriptor exhaustion;
lock refusal; selected-prefix shutdown; and bounded removal. Shutdown itself
is an explicit argument-checking stand-in.

The separate `package_metadata_triggers` control builds small test-owned
archives and executes native dpkg only against an explicit temporary root and
database. It preserves the unsuccessful awaited-state observation and verifies
normal noawait configuration, payload-only changes and component removal. Its
host shell/Python and ordinary archive ownership are explicit test seams. They
do not qualify target dependencies, native protected ownership, the actual
Darling package set, a guest runtime, upgrade from the authentic baseline or
rollback. Missing required native tools fail the control rather than create a
passing package result.

No package/runtime qualification flag is set by these controls. The independent
[package lifecycle requirements](../upstream-sudo/PACKAGE-LIFECYCLE.md) remain.

## Public contracts

Implementation is independently written against Debian's public
[file-trigger interface](https://manpages.debian.org/unstable/dpkg-dev/deb-triggers.5.en.html),
[trigger processing specification](https://sources.debian.org/src/dpkg/1.17.25/doc/triggers.txt/)
and [maintainer-script policy](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html).
It reuses the project's existing declaration format and payload recorder.
