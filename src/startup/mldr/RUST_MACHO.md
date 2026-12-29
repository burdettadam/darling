# Experimental Mach-O reader for mldr

The default build uses the C reader. The optional host static library reads universal tables and validates thin commands. It also calculates reservation bounds, segment layouts and page permissions. Keep the option off in distribution builds until the guest checks below pass.

## Build on Linux

Use a native x86-64 or AArch64 GNU/Linux host. Start with the normal [Darling build requirements](../../../README.md). The extra requirements are a local source checkout, Cargo and Rust 1.93 or newer with the native GNU target. Debian 13 users with the standard C build tools can install the optional toolchain through [rustup](https://rustup.rs/) and select the tested version for this shell. No Darwin Rust target is required.

From a checkout of this Darling fork, use a separate directory for Burdettie OS.

```sh
rustup toolchain install 1.93.0 --profile minimal
export RUSTUP_TOOLCHAIN=1.93.0
export BURDETTIE_MACHO_DIR="$(pwd)/../burdettie-macho-host"
git clone --single-branch --branch work/macho-reader-consolidation \
  https://github.com/burdettadam/burdettie-os.git "$BURDETTIE_MACHO_DIR"
git -C "$BURDETTIE_MACHO_DIR" checkout --detach 1afdda44c76f9a698bf6181b3cf12cb358254dd0
cargo fetch --locked --manifest-path "$BURDETTIE_MACHO_DIR/crates/burdettie-macho-ffi/Cargo.toml"
```

CMake uses the header and archive from the same checkout. The pinned revision above is the tested pairing. The local path also permits testing a reviewed change. Cargo builds offline with the archive's own lockfile. A missing checkout, toolchain or cached dependency stops the opt-in build. The build never fetches a branch. Update the pin and review both locks together on dependency changes.

### Independent host comparison

This small project builds the C and Rust variants of the same fixtures. It needs CMake 3.13 or newer and a C11 compiler, with no guest installation or Darwin SDK.

```sh
cmake -S tests/mldr/rust -B build-reader \
  -DBURDETTIE_MACHO_DIR="$BURDETTIE_MACHO_DIR" -DCMAKE_BUILD_TYPE=Release
cmake --build build-reader
(cd build-reader && ctest --output-on-failure)
```

### Opt-in loader build

Add the two options below to the normal configuration in a separate build directory with the required submodules initialized. Keep your existing guest backend selection.

```sh
cmake -S . -B build-reader-host -DDARLING_MLDR_RUST_MACHO=ON \
  -DBURDETTIE_MACHO_DIR="$BURDETTIE_MACHO_DIR"
cmake --build build-reader-host --target mldr mldr_fat_slice_test mldr_segment_mapping_test mldr_layout_retry_test
(cd build-reader-host && ctest -R '^mldr_(fat_slice|segment_mapping|layout_retry|sockpath_.*)$' --output-on-failure)
```

For a build with i386 enabled, also build and run mldr_i386_loader_test. For rollback reconfigure with `-DDARLING_MLDR_RUST_MACHO=OFF` and rebuild. The default configuration never looks for Cargo. This experiment does not enable cross-host or Android builds.

## Ownership and compatibility

- The reader preserves raw CPU and subtype numbers and original candidate order. The same C selector handles forced architecture, preferences, native choice, ties and emulator fallback. Keep backend-specific PowerPC ranking in that selector.
- mldr checks the slice header extent before probing. It still owns setup_space, code_signing_gate, the backing descriptor and the dyld load. The admitted descriptor's row must match the chosen offset, size, CPU and subtype. The adapter reads metadata with pread into private storage. Rust borrows that copy only for the duration of each call. The C backend can then swap PowerPC commands in place. A metadata copy does not make a mutable executable immutable. The existing signing policy controls snapshots.
- Rust checks the command framing, width, section arrays, payloads and slice-relative extents, then returns offsets into the validated command block. C keeps register flavors, entry points, platform selection, execution policy and emulator registration. Malformed metadata stops the load. There is no runtime retry with the other reader.
- C chooses the placement, mapping flags and effective guest and host rights. Rust calculates page ranges after relocation and combines overlapping rights. A temporary marker bit identifies runs whose copied pages need final protection. It is removed before mprotect. C owns file mappings, anonymous pages, zeroing, thread-register rewriting, sealing and cleanup. The guest process, Darwin interfaces, DarlingServer RPC and CPU engines have no Rust ABI dependency.
- The v1 records and the ABI test live in [Burdettie OS](https://github.com/burdettadam/burdettie-os/tree/1afdda44c76f9a698bf6181b3cf12cb358254dd0/crates/burdettie-macho-ffi). Unknown load commands stay opaque. The loader accepts up to 64 universal rows and 64 mapped segments. Strict command framing, alignment, path and extent checks can reject malformed files previously tolerated by C. Exercise legacy fixtures before adoption.

## Local evidence and remaining checks

The fork control was a1d7b526fbac2305b0b2522687cc354aa699b844. The standalone comparison passed all four tests. A Linux x86-64 host build of the mldr subdirectory using generated RPC bindings, i386 enabled and Darling's native CMake system settings passed 11 focused tests. These covered image protection, FAT selection, RPC architecture, mapping, i386 loading, three socket-path cases, layout retry, byte swapping and execution policy. An independent namespace helper test passed.

The adapter adds checks for a real backing descriptor switch, a changed FAT row, an incomplete header, a segment within the outer file but beyond the selected slice, and a copied zero-fill tail. ARM64 mapping fixtures also ran under QEMU user mode. Seven large-page cases skip on a 4 KiB host. Temporary host-side page-size and mmap rounding models at 16 and 64 KiB exercised those paths, with 44 original checks and six additional checks per size. Native large-page testing remains open.

The wider mldr host suite reported 27 passed, four skipped and one failure. The hostlib32 indeterminate-pointer test crashed with both settings and the test binaries were byte-identical. The skipped targets were apple_vector, emu_x11_layout_probe and both emu_compat32 variants. Investigate these separately on a supported host. Do not infer full guest or emulator qualification from the host tests.

In a separate GCC -O2 native build without emulators, the stripped file measured 244,888 bytes for C and 257,224 bytes for the adapter. Both listed libc.so.6 alone as a dynamic dependency. The private entry points were absent from the dynamic symbol table. In one local two-slice selection microbenchmark, median CPU time was about 45 ns for C and 51 ns for the adapter over 11 alternating samples of 500,000 calls each. The samples varied substantially. This measures in-memory selection only.

Before proposing a default switch, reproduce a complete pinned rootless launch with the C build, then repeat the same CLI and dylib corpus with the adapter. Compare selected architecture, mapped bytes, page rights, signing outcomes, dyld and server handoff, exit behavior, cold and warm startup time and peak memory. Repeat on native AArch64, real large pages and configured legacy backends. Keep the C control until those results and a maintainer review support removal. Treat Android as a separate Bionic and page-size qualification.

## Provenance

The implementation uses the fork's existing loader and host test contracts, public Mach-O record definitions, the object crate and original synthetic inputs. No private Apple code, restricted materials, disassembly or Apple binaries were used. The Rust dependencies are linked from a separate checkout. See [third-party notices](../../../THIRD-PARTY-NOTICES.md).
