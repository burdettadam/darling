# Build upstream sudo against Darling

See [SERIES.md](SERIES.md) for the fork-only development policy and acceptance gate,
and [FINDINGS.md](FINDINGS.md) for the prior experiments.
The [working architecture](ARCHITECTURE.md) records the current Root-first scope,
existing storage baseline, server credential authority and Libinfo →
OpenDirectory → PAM dependency direction.

This opt-in recipe cross-compiles unchanged upstream sudo, stages it under
`/opt/sudo-upstream`, and ad-hoc signs the resulting x86_64 Mach-O images. It does
not install the result, replace Darling's sudo, or run guest programs. A build
success establishes compilation and linking only; guest startup, policy,
authentication, identity changes, and command execution require separate tests.

The exercised upstream source is [sudo v1.9.17p2](https://github.com/sudo-project/sudo/tree/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4),
commit `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The earlier experiment built
this source against Darling `bfd3cae463fd45a4cfd1b164d438e68b73e35ab6` with the
libutil header fix; it did not demonstrate a working sudo replacement. A new
Darling revision needs its own build and guest qualification.

## Prerequisites

Use matching, clean Darling sources and an installation built from those exact
sources, including recursively pinned submodules. Build/install the complete
`cli` component closure for a source-built runtime: `core` alone omits libutil,
PAM, the shell, `id`, `cat`, `stat` and LibreSSL. The source-tree SDK supplies public headers. The
installed guest tree supplies libraries and Darling's ld64. The libutil header
must expose its existing PTY declarations; this recipe applies no source patch.

The host needs Python 3, Git, a native C compiler, Clang, LLVM ar/ranlib/nm, Make,
and the native `adhoc-sign` program from the same Darling build. Use absolute
paths without whitespace for these Autoconf build inputs, and keep build/stage
directories outside both source checkouts. `BUILD_DIR` and `STAGE_DIR` must not
already exist; each qualification starts with fresh outputs.

### Additional tools for the full host regression suite

The fork's Ubuntu 26.04 integration job installs these extra test dependencies
so the Classic dispatch and Mac resource tests run during qualification.

```sh
sudo apt-get install --no-install-recommends binutils-m68k-linux-gnu bison \
    libboost-wave-dev libboost-filesystem-dev libboost-thread-dev \
    libboost-regex-dev libboost-program-options-dev
```

The job enables `-DMACFORK_BUILD_REZ=ON` for the Rez fixtures and runs the
`cctools` stage of [the PowerPC toolchain recipe](../ppc-toolchain/README.md)
for the CFM assembler checks. Only the host CTest invocation receives
`DARLING_PPC_TOOLCHAIN`. The standalone sudo recipe below needs neither tool.

## Record the completed Darling build

After a full build and normal install, compare the installed core binaries with
the build outputs, then create a receipt. `DARLING_COMMIT` and `SUDO_COMMIT` must
be the full expected commit IDs selected for that build, not inferred version
labels. `DARLING_PREFIX` is the native install prefix, for example `/usr`;
the guest system image is `$DARLING_PREFIX/libexec/darling`.

```sh
python3 tools/upstream-sudo/manifest.py create \
    --darling-source "$DARLING_SRC" --sudo-source "$SUDO_SRC" \
    --prefix "$DARLING_PREFIX" \
    --darling-commit "$DARLING_COMMIT" --sudo-commit "$SUDO_COMMIT" \
    > "$INPUT_MANIFEST"
```

The JSON receipt records both source commits, all recursive Darling gitlinks,
and SHA-256 hashes of the native launcher/server/loader, guest startup commands, dyld,
linker and the 45 guest libraries referenced directly or transitively by
sudo, libsudo_util and sudoers.so in the pinned CLI build. It also records
`/usr/lib/libncurses.5.4.dylib` for the guest shell and
`/usr/lib/libbsm.0.dylib` for launchd.
Run the [Darwin link diagnostic](../../tests/mldr/exec-transition.md)
with `--sudoers` to check the 45 libraries. Add `--guest-shell` to include
the shell and ncurses in the load and binding checks. Use `--guest-startup`
to cover launchd, launchctl, shellspawn, the shell, `id` for prefix startup, and
`cat` and `stat` for the prefix state check. The receipt also records the shellspawn
job definition. The CLI build needs `shell_cmds`, `text_cmds` and
`file_cmds` for these three utilities. Runtime selection
and libraries opened dynamically still need separate evidence. Earlier
receipts missing any required path are incomplete for a new qualification.
The shell is recorded at its installed `/bin/sh` path, hashing the in-prefix target
when that path is a symlink. Creating it requires clean,
initialized sources at the expected pins and every required installed file.
Verification rejects changed files, changed source, missing components, or a
receipt that omits a required runtime image. Hashes establish consistency across
build and test steps; they do not independently prove that an installed file was
built from the declared source. The build job must establish that provenance
before creating the receipt. Do not create a new receipt to conceal a mismatch.

## Build and stage

Export `DARLING_SRC`, `DARLING_PREFIX`, `SUDO_SRC`, `INPUT_MANIFEST`, `BUILD_DIR`,
`STAGE_DIR`, and `SIGNER`, then run:

```sh
tools/upstream-sudo/build-and-stage.sh
```

Optional host-tool selections are `HOST_CLANG`, `CROSS_AR`, `CROSS_RANLIB`,
`CROSS_NM`, `CC_FOR_BUILD`, and `CPP_FOR_BUILD`; `JOBS` defaults to 4. The recipe
verifies the receipt before and after the build, compiles the PTY header probe,
and configures sudo with PAM and TLS. It uses no configure cache or site file.
Authentication and upstream policy checks remain enabled.

The private LibreSSL prefix pairs the existing 3.3.6 headers with
`libssl.48.dylib` and `libcrypto.46.dylib`. This avoids Darling's older
unversioned OpenSSL aliases without modifying them. The configure option is
`--enable-openssl=DIR`.

Build logs, a copy of the input receipt, and `signing-manifest.json` are written
to `BUILD_DIR`. The signing manifest lists the staged Mach-O images, their
hashes, and signature load commands. It is not evidence of guest execution.

## CTest

The recipe has its own CMake project and does not alter Darling's ordinary build:

```sh
cmake -S tools/upstream-sudo -B /absolute/path/recipe-tests
ctest --test-dir /absolute/path/recipe-tests --output-on-failure
```

By default this runs receipt regression tests with isolated local repositories
and shell syntax checks. To register the actual build as `upstream_sudo_build`,
configure with `-DUPSTREAM_SUDO_BUILD_TEST=ON` and absolute cache values for
`DARLING_SRC`, `DARLING_PREFIX`, `SUDO_SRC`, `INPUT_MANIFEST`, and `SIGNER`.
`SUDO_BUILD_DIR` and `SUDO_STAGE_DIR` default to fresh subdirectories of the CMake
build directory. The input-verification fixture must pass before the build test.
This opt-in test still stages only; guest acceptance belongs to the integration
workflow.

## Provenance

The build reuses the previously exercised local recipe and existing public
Darling build tools. Sources retain their original licenses and notices; no
upstream sudo implementation is vendored or modified. Header/runtime selection
follows Darling's [guest-testing guide](https://github.com/darlinghq/darling-skills/blob/master/darling-guest-testing/SKILL.md).
The PTY probe uses the documented `openpty` interface and the existing
`libutil.h` include path. No restricted Apple source or Apple binary disassembly
was used.
