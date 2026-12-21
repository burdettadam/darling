# Qualified upstream sudo in the existing CLI package

The actual `src/tools/CMakeLists.txt` install graph now has an explicit
`DARLING_SUDO_PROVIDER` choice. Its default remains `shim`. Selecting
`qualified-stage` first verifies the prerequisite evidence, then removes the
shim target/install rule and makes the signed system stage the sole sudo
producer in the existing `cli` component. Debian and RPM already map that
component to `darling-cli`; no overlay package, forced overwrite or transfer to
`darling-core` is introduced.

The CLI owner is deliberate. It is the existing shim owner and already depends
on the system and shared CLI framework components. Moving sudo to core would
need a separate package migration and would invert that dependency structure.

## Selection is preparation, not package acceptance

`package_producer.py` reconstructs the acceptance ledger from the sealed run.
Every gate except **Package-manager install, upgrade and removal** must pass,
including actual normal-path runtime, persistence and rollback. The package
gate itself cannot be a prerequisite for creating the archive it must test.
Missing or failed evidence is rejected; there is no CLI bypass or acceptance
flag that makes a source stage qualified.

The selector verifies clean original source/recursive gitlinks and installed
runtime bytes against the same candidate receipt. It then reuses the delivery
transaction's fresh inspection of the canonical `sudo-system-stage` and
`sudo-system-build`, requiring equality with the system phase's sealed
inventory. This binds production PAM policy, signed sudo/plugin images,
configuration, modes and the actual runtime dependency closure.

Source archives do not have to contain Git metadata. They must match every
tracked regular file, executable bit and symbolic-link target in the verified
checkout and its recorded recursive components. Missing files, changed bytes
and aliased parent directories fail. Materialized LFS files are compared by
their actual contents. A copied SHA string alone is insufficient. Package build
outputs can live in the separate archive tree without modifying the original
checkout used by the acceptance run.

The generated `sudo-package-selection.json` records this binding, exact payload
inventory, package destinations and configuration paths. It explicitly leaves
package-manager qualification false. Selection is checked again before and
after installation, and again when producing package metadata. Current missing
guest prerequisites prevent a real candidate selection; host controls do not
remove that boundary.

## CMake component interface

The current stage is x86_64-only. The provider rejects a multi-architecture or
other-architecture build and any installation prefix other than `/usr`.
Use the ordinary Darling build inputs with these explicit additional settings:

```sh
cmake -S "$package_source" -B "$package_build" \
  -DCOMPONENTS=cli -DDARLING_ARCHS=x86_64 -DCMAKE_INSTALL_PREFIX=/usr \
  -DDARLING_SUDO_PROVIDER=qualified-stage \
  -DDARLING_SUDO_WORK="$work" \
  -DDARLING_SUDO_VERIFIED_CHECKOUT="$verified_darling_checkout" \
  -DDARLING_SUDO_SOURCE_SHA="$candidate_sha" \
  -DDARLING_SUDO_RUN_ID="$run_id:$run_attempt"
```

The existing component install must use a separate, existing, absolute
`DESTDIR`. The native recipe loops create their component staging directories
and pass their canonical absolute paths, including Debian's
`debian/tmp/cli` and RPM's `build/tmp/cli`. The provider keeps rejecting relative,
missing, aliased or protected destinations. Files are copied
without stripping, relinking or re-signing. Guest `/usr` goes beneath the
normal `usr/libexec/darling/usr` package path; guest `/etc` and `/var` go under
`usr/libexec/darling/private`, matching Darling's existing guest aliases.
Payload bytes, modes and symbolic-link targets must remain exact.

Every existing destination is checked before copying. Different contents from
another producer cause failure, while an exact repeated package staging is
allowed. A destination parent alias cannot redirect a write outside the
package tree. A failed staging operation can leave a partial package directory;
its nonzero status must abort the package build. It never changes the running
guest or original system stage.

## Existing Debian and RPM recipes

`debian/rules` forwards the opt-in through the Mach-O package configuration.
The normal `tools/debian/make-deb` wrapper preserves these explicit inputs:

```sh
DARLING_DEB_ARCHS=x86_64 \
DARLING_SUDO_PROVIDER=qualified-stage \
DARLING_SUDO_WORK="$work" \
DARLING_SUDO_VERIFIED_CHECKOUT="$verified_darling_checkout" \
DARLING_SUDO_SOURCE_SHA="$candidate_sha" \
DARLING_SUDO_RUN_ID="$run_id:$run_attempt" \
tools/debian/make-deb --indep-only
```

Run this from the separate matched package-source tree. The original verified
checkout and its runtime receipt remain available for rechecking throughout
the build. The ordinary architecture-specific native package build retains its
existing producer. The new mode/configuration hooks run only when debhelper
selects `darling-cli`, including during a combined package build.

After `dh_fixperms`, the helper verifies the entire selected payload's contents
before restoring its exact qualified modes, including sudo `04755`, sudoers
`0440` and restricted state directories. A changed byte or object type prevents
all mode restoration. After `dh_installdeb`, the helper verifies bytes and modes
again and merges the actual guest configuration files into the CLI package's
`DEBIAN/conffiles`. Existing declarations are preserved. These are configuration
files inside the existing guest image layout, not new host `/etc/sudoers` files.

The existing RPM spec offers `--with upstream_sudo` in its Mach-O build. It
requires `darling_archs=x86_64` and explicit definitions of `darling_sudo_work`,
`darling_sudo_verified_checkout`, `darling_sudo_source_sha` and
`darling_sudo_run_id`. After the existing component staging loop, it verifies
the selected payload in the real buildroot and annotates the corresponding
entries in `files.cli.txt` with `%config(noreplace)`. Missing or duplicate
configuration entries fail the package build. The existing RPM mode/strip
settings remain unchanged. Both packaging systems need Git for source receipt
verification; their build dependencies now declare it.

## Required acceptance after archive creation

The separate [native Debian artifact preparation](PACKAGE-ARTIFACTS.md) can invoke
this existing producer after the earlier guest gates pass, then inspect the
actual emitted archives and their build metadata. It retains the independent
package-manager lifecycle boundary and leaves runtime qualification false. That
runner uses the recipe's combined `-b` path to include the same-version native
core package, derives the concrete CLI dependency subset from archive metadata,
and records a separate archive-derived runtime expectation. Rebuilt package
bytes never replace the original source-installed runtime receipt or inherit
its guest qualification; a genuine prior package baseline is still required.

This seam does not establish package installation or upgrade behavior. The
owner must inspect actual candidate archives and compare their sudo/plugin
bytes, signature-bearing contents, modes, configuration declarations and
dependency metadata against the selection receipt. Package ownership must
remain singular under `darling-cli`, with the shim absent from that candidate.

The dedicated package-manager phase still needs real fresh installation,
upgrade from the recorded old package, retained user configuration/state,
removal behavior and rollback to the exact previous package. Its guest tests
must run against the package-installed files. Archive construction, the host
file rehearsal and a successful CMake component install are separate evidence.
No package-manager result is synthesized by this producer.

## Provenance and controls

This integrates the existing repository's CMake install component and native
packaging rules. It uses ordinary [CMake installation](https://cmake.org/cmake/help/latest/command/install.html),
Debian [conffile metadata](https://www.debian.org/doc/manuals/debian-faq/pkg-basics.en.html#conffile)
and RPM [configuration attributes](https://rpm.org/docs/latest/manual/spec.html).
The installed program is the unchanged pinned sudo source identified by the
system build receipt. No restricted source, disassembly, module implementation
or external code was copied; component pins remain unchanged.

`upstream_sudo_package_producer` runs 23 host controls, including the actual
CMake producer graph, exact temporary-tree payload/mode binding, prerequisite
failure, source-copy drift, Debian rule failure propagation and configuration
metadata. The actual Debian install targets and RPM component shell loop also
run through CMake into the real destination validator, starting with absent
staging directories and checking component-failure propagation. Qualification
and native-tool facades used by individual controls
are explicitly host fixtures. They neither execute a guest nor qualify an
archive or package-manager lifecycle. The standalone command is:

```sh
python3 tools/upstream-sudo/tests/package-producer.py /path/to/cmake
```
