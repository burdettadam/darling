# Opt-in Mach-O reader for Linux mldr

`DARLING_MLDR_RUST_MACHO` defaults to `OFF`. Ordinary Darling builds use
the existing C reader and require neither Cargo nor a Burdettie checkout.
The trial links only the private host archive. There is no new submodule.

## Run the comparison locally

Use a native x86-64 or ARM64 glibc Linux host and the tools listed in
[local host checks](../../../tools/upstream-sudo/LOCAL-CHECKS.md#incremental-linux-loader-and-server-checks).
The extra prerequisites are Rust 1.93 or newer with Cargo and a local
Burdettie OS checkout. With rustup installed, prepare the tested revision
once from the Darling repository root.

```sh
git submodule update --init src/external/darlingserver
rustup toolchain install 1.93.0 --profile minimal
export RUSTUP_TOOLCHAIN=1.93.0
reader="$(pwd)/../burdettie-macho-host"
git clone --single-branch --branch work/macho-reader-consolidation \
  https://github.com/burdettadam/burdettie-os.git "$reader"
git -C "$reader" checkout --detach e52532b75cc39f544f00fbca2499743da39c8f6e
cargo fetch --locked --manifest-path "$reader/crates/burdettie-macho-ffi/Cargo.toml"
```

For an existing checkout, point `reader` at its root. The path also supports
local edits. Review the [ABI and lockfile](https://github.com/burdettadam/burdettie-os/tree/e52532b75cc39f544f00fbca2499743da39c8f6e/crates/burdettie-macho-ffi)
before changing revisions.

```sh
tools/check-host.sh mldr --rust "$reader"
tools/check-host.sh --rust "$reader"
```

Both commands retain the C controls and repeat the FAT, dylinker path, segment
mapping, layout retry and environment fixtures with the adapter. The second
also runs the fast server groups. Omit `--rust` on the next invocation to
return to C alone. CMake obtains the header and archive from the same
checkout. Each source path has its own Cargo target directory. Cargo runs
with `--locked --offline` and rechecks the dependency graph. Ninja leaves
unchanged binaries linked. Missing dependencies fail the opt-in build.

## Build the loader

Follow the [normal build instructions](../../../README.md#build-instructions)
including the full set of submodules. Use a separate build directory and add
these options to your existing configuration, preserving the CPU backends.

```sh
cmake -S . -B build/reader -DDARLING_MLDR_RUST_MACHO=ON \
  -DBURDETTIE_MACHO_DIR="$reader"
cmake --build build/reader --target mldr mldr_fat_slice_test mldr_dylinker_path_test \
  mldr_segment_mapping_test mldr_layout_retry_test mldr_special_env_test mldr_slice_choice_test
(cd build/reader && ctest --output-on-failure \
  -R '^mldr_(fat_slice|dylinker_path|segment_mapping|layout_retry|special_env|slice_choice)$')
```

Also run `mldr_i386_loader_test` if enabled. For rollback, reconfigure with
`-DDARLING_MLDR_RUST_MACHO=OFF` and rebuild. Malformed input is rejected
without retrying the other reader.

## What crosses the boundary

- Rust decodes universal records in file order. C retains forced architecture,
  preferences, PowerPC subtype ranking and emulator availability checks.
- The C loader passes the selected offset explicitly. It checks the header
  extent before probing and verifies the row and header on the descriptor
  returned by the signing gate. Positional reads leave shared cursors alone.
  The borrowed source and the owned backing descriptor have distinct lifetimes.
- Rust borrows a private copy of the metadata during each call and returns
  validated command offsets, image bounds, segment ranges and page protection
  runs. C can then swap PowerPC commands in place. A metadata copy does not
  make the underlying file immutable.
- C owns address placement, mapping syscalls, final protections, sealing,
  execution policy, registration with DarlingServer, emulator dispatch and
  transfer to dyld. The adapter changes none of the server protocols.

## Qualification limits

The host tests cover synthetic images, nonzero slice offsets, truncated
slices, mismatched backing rows and headers, shared cursors, descriptor
ownership, mapping and zero fill. They cannot qualify a guest launch. Keep
distribution builds on the C reader until paired rootless guest runs compare
architecture selection, mapping and permissions, signing, dyld, server
handoff, exit status, startup time and memory. Include native ARM64 with
large pages and the supported legacy backends. Android and cross builds
remain outside the option.

## Provenance

Ported from [the fork's adapter](https://github.com/burdettadam/darling/commit/4a01fb9c684c55b8303cc1aacc2eedd1778c2a4f)
using this fork's loader contracts, public Mach-O definitions, the Rust
`object` crate and synthetic fixtures. No private Apple code, disassembly,
Apple binaries or restricted materials were used. See the
[third-party notices](../../../THIRD-PARTY-NOTICES.md).
