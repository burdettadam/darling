# Fixed Composefs mount helper

`darling-composefs-mount` performs one selected, protected Composefs mount for
the startup coordinator. The executable shares the strict mount implementation
in `src/lib.rs` with the investigation CLI. Repository creation, refs and GC
remain in the investigation executable and upstream Composefs APIs.

## Fixed invocation

The helper accepts exactly one argument: a canonical lowercase, 64-character
fs-verity SHA-256 image digest. It reads two inherited directory descriptors:

| Descriptor | Meaning |
| --- | --- |
| 0 | Coordinator-supplied null input |
| 1 | Bounded acknowledgment pipe |
| 2 | Coordinator-selected diagnostic destination |
| 3 | Selected repository directory |
| 4 | Empty mount target directory in the existing instance mount namespace |

The coordinator supplies only these descriptors across `execveat`; its held
executable descriptor closes on exec. The helper takes ownership of descriptors
3 and 4, validates their directory types, and rejects a nonempty target before
opening the repository. It opens repository metadata relative to descriptor 3,
requires explicit secure SHA-256/4096 fs-verity and the V1 image format, and
selects the image by the expected digest. The mount always requires the original
EROFS source FD. The detached Composefs mount is hardened to readonly, nosuid
and nodev before attachment relative to descriptor 4 using the path `.`.

Successful stdout is exactly 74 ASCII bytes:

```text
DSCM1 OK <64 lowercase hexadecimal digest characters>\n
```

Here `\n` denotes one LF byte. Exit status is zero. Both inherited directories
and every temporary repository, image and detached-mount descriptor have closed
before this record is written. The attachment remains in the caller's existing
mount namespace. The coordinator verifies the exact digest, complete record,
exit status and child retirement before capture/drop.

Failure stdout is exactly one bounded record:

```text
DSCM1 ERR <decimal native errno>\n
```

Exit status is 2. Native errors such as `EINVAL`, `EOPNOTSUPP`, `EIO`, `EBADF`
and `ENOTDIR` survive contextual error wrapping. An argument, format or other
structural error without a native errno is reported as `EINVAL`. A failed
stdout write exits 74. Diagnostics are separate from the protocol; the helper
emits a short numeric diagnostic, and upstream may emit filesystem-context
messages. The coordinator owns deadlines and complete helper/child retirement,
including loss of the acknowledgment channel. Cleanup of an attached mount
follows the existing instance mount namespace and supervisor lifetime.

There are no subcommands, repository or target path arguments, loader arguments,
runtime-library options, compatibility switches, or insecure-policy switches.
The helper grants no privilege by itself and is installed without set-ID bits
or file capabilities.

## Protected installation layout

The coordinator derives fixed relative names below its protected installation
root:

| Relative name | Role |
| --- | --- |
| `code/darling-composefs-mount` | Dedicated static executable |
| `repo` | Upstream Composefs repository |
| `generation` | Explicit authored guest policy/manifest inputs |
| `mount` | Empty mount target before helper execution |

The code file and every traversed ancestor must satisfy the coordinator's
root-ownership, no-symlink and non-writable-by-others checks. The executable is
pinned by descriptor and validated as bounded x86-64 ELF without a program
interpreter or dynamic `DT_NEEDED` dependencies. A caller cannot supply an
alternate loader, library search path or executable basename through the helper
interface.

Upstream's `repo/images/<digest>` entry is a registered symlink. The regular
image object is at `repo/objects/<first two digest characters>/<remaining 62>`.
Protected regular-file capture uses that object path; upstream digest opening
still verifies the image selected through its own registration. Image lifetime,
shared locks and garbage collection remain upstream responsibilities.

The coordinator uses a fixed environment containing `LC_ALL=C` and
`OPENSSL_CONF=/dev/null`; caller loader, allocator, OpenSSL configuration and
module variables are not inherited. Static ELF verification establishes the
absence of a program interpreter and declared dynamic dependencies. It does
not establish that all library configuration or runtime loading behavior has
been removed from GNU libc or OpenSSL.

## Reproducible build

The helper uses the existing exact Composefs commit, bounded source-FD patch,
checked full dependency tree, Cargo lockfile and disabled optional Composefs
features. The GNU static build uses system development archives and adds no
Rust dependencies or alternative target toolchain. Ubuntu 26.04 needs
`libjitterentropy3-dev` in addition to `libssl-dev`, `pkg-config` and the C
toolchain: its OpenSSL archive has a private static jitterentropy dependency.
The [Ubuntu package report](https://lists.ubuntu.com/archives/foundations-bugs/2026-August/551051.html)
documents the missing development-package dependency and the named-archive
`-l:libjitterentropy.a` output.

`vm-run.py` queries the trusted build host's `pkg-config --static --libs openssl`
and translates its bounded output into explicit static native-library arguments
for the final `cargo rustc --bin darling-composefs-mount` invocation. The pinned
Rust `pkg-config` crate emits a named archive as a `rustc-link-arg` local to
`openssl-sys`; it does not propagate that argument to this final binary.
Passing native libraries at the final binary boundary supplies the missing
archive while leaving the dependency sources and lockfile unchanged.

The adapter accepts only the known OpenSSL, jitterentropy, compression and GNU
thread/dynamic-loader libraries, with system search paths `/usr/lib` and
`/usr/lib/x86_64-linux-gnu`. It preserves the declared library order and repeated
dependencies; `-pthread` becomes the static pthread archive. It constructs
individual `-l static:+verbatim=libNAME.a` arguments and never forwards arbitrary
shell or linker options. See the documented [Rust native-library modifiers](https://doc.rust-lang.org/rustc/command-line-arguments.html#linking-modifiers-verbatim)
and [final-target Cargo rustc arguments](https://doc.rust-lang.org/cargo/commands/cargo-rustc.html).

For the observed Ubuntu closure, after the checked dependency preparation in
[CLI.md](CLI.md), the final invocation has this form:

```sh
OPENSSL_STATIC=1 RUSTFLAGS='-C target-feature=+crt-static' \
  cargo rustc --locked --release --target x86_64-unknown-linux-gnu \
  --bin darling-composefs-mount \
  --config 'patch."https://github.com/composefs/composefs-rs".composefs.path="/absolute/prepared-composefs/crates/composefs"' \
  --config 'patch."https://github.com/composefs/composefs-rs".composefs-ioctls.path="/absolute/prepared-composefs/crates/composefs-ioctls"' \
  --manifest-path tools/upstream-sudo/composefs-backing/probe/Cargo.toml -- \
  -l static:+verbatim=libssl.a -l static:+verbatim=libcrypto.a \
  -l static:+verbatim=libjitterentropy.a -l static:+verbatim=libz.a \
  -l static:+verbatim=libzstd.a -l static:+verbatim=libdl.a \
  -l static:+verbatim=libpthread.a
```

The VM build obtains this vector from its actual system closure; the example
is not an alternative unchecked library-selection interface. The helper build
receipt records the exact pkg-config command, stdout bytes and hash, and final
Rust argument vector. It describes declared link inputs under the existing
trusted-host build assumption, not a content inventory of every static system
archive. The completed executable's hash and ELF checks bind the resulting
helper independently.

The binary is at `TARGET_DIR/x86_64-unknown-linux-gnu/release/darling-composefs-mount`.
Compilation refuses a nonstatic or non-x86-64-GNU target. The build and
coordinator independently validate the produced ELF. The VM preparation stages
the hash-bound executable separately from the investigation executable and its
dynamic runtime; the authority fixture installs its protected copy in the fixed
layout before calling the actual coordinator.

The source-FD fault harness directly exercises this dedicated binary through
`mount-helper-fd-exec.py`, a test-only descriptor adapter under the tracer. It
requires exact `DSCM1 ERR` responses for `EINVAL`, `EOPNOTSUPP` and `EIO`, verifies
that image/context and inherited directory descriptors retire, and checks that
no fallback, filesystem creation, mount attachment or image-lock leak occurred.
Production startup does not use that adapter or tracer.

This component supplies the helper/ownership interface. The production selector
remains empty; authenticated guest routing and unchanged sudo remain separate
qualification gates.
