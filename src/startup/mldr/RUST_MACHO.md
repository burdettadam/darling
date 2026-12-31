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

## Measure the loader on Linux

Use a separate optimized build for timings. The normal host checks stay
incremental. Both executables use the same five-segment fixture and signing
stub. `select` times a two-row FAT32 table already in memory. `thin` and
`universal` include descriptor reads, the loader, a data and zero-fill check
and unmapping. The latter includes selection and the Rust backing-row
check. Output is nanoseconds per operation after warmup. A failed load
invalidates the run. Keep the samples for each workload separate.

```sh
bench=build/reader-bench
cmake -S tests/mldr/host -B "$bench" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG" -DDARLING_MLDR_RUST_MACHO=ON \
  -DBURDETTIE_MACHO_DIR="$reader"
cmake --build "$bench"
ctest --test-dir "$bench" --output-on-failure
for pass in 1 2 3 4 5; do
  for variant in c rust rust c; do
    suffix=
    if [ "$variant" = rust ]; then suffix=_rust; fi
    echo "$pass $variant"
    "$bench/mldr_segment_mapping${suffix}_test" --benchmark || exit 1
  done
done
```

The opt-in archive uses Cargo release optimization level 3 locally. Other
Burdettie consumers keep their usual profile. The loader reads the complete
metadata from the admitted descriptor, checks the header against the
original raw probe before parsing and holds both bytes and command offsets
in a single allocation.

## Qualify two guest installs

Use an isolated Linux machine or disposable VM with two private, non-setuid
installs of the **same revision**, server, guest and CPU backend configuration.
Keep an unstripped `mldr` in both. Build one with the default C option and
the other with the Rust option above. Use matching guest XNU and server
RPC definitions. Mixing independently built releases can stall startup
before shellspawn. Check the prefix's `private/var/log/dserver.log` in that case.

Set `c_install` and `rust_install` to the absolute prefixes containing
`bin/darling`. Build the probes once against the matching Darling SDK.
For x86-64, use Clang and ld64.lld from the repository root. Point
`guest_build` at the build containing the generated Darwin headers.
Use disposable installs since these commands write test executables.

```sh
(
  set -eu
  guest_build=${guest_build:-build/reader}
  sdk=Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk
  runtime=${c_install:?}/libexec/darling
  out=build/reader-probes
  mkdir -p "$out"
  build_probe() {
    clang -target x86_64-apple-macos10.15 -O2 -nostdinc -ffreestanding -fblocks \
      -D_DARWIN_C_SOURCE -DDARLING -D__DYNAMIC__ -Wno-nullability-completeness -Ibasic-headers \
      -I"$sdk/usr/include" -I"$guest_build/$sdk/usr/include" -Iframework-include \
      -I"$(clang -print-resource-dir)/include" -Isrc/external/darlingserver/include \
      -c "tests/mldr/$1.c" -o "$out/$2.o"
    ld64.lld -arch x86_64 -platform_version macos 10.15 10.15 \
      -syslibroot "$runtime" -L"$runtime/usr/lib" -L"$runtime/usr/lib/system" \
      -o "$out/$2" "$out/$2.o" -lSystem "$3"
  }
  build_probe reader-guest reader-guest -adhoc_codesign
  build_probe executable-hashes-guest hashes -adhoc_codesign
  build_probe executable-hashes-guest unsigned -no_adhoc_codesign
  build_probe shared-region-guest shared -adhoc_codesign
  for prefix in "$c_install" "${rust_install:?}"; do
    install -Dm755 -t "$prefix/libexec/darling/usr/local/bin" \
      "$out/reader-guest" "$out/hashes" "$out/unsigned" "$out/shared"
  done
)
```

Use an ordinary account with procfs, GNU or BusyBox utilities,
`nm` and space in /tmp for a disposable prefix. The helper defaults to
`DARLING_NONROOT=1`. Run a separate series with `DARLING_ROOTLESS=1` for
user namespaces. Record the mode, kernel, architecture, page size, build
options, revisions and whether the CPU is emulated with each series.

```sh
qualify=tests/mldr/qualify-reader.sh
"$qualify" c "$c_install" 8 &&
"$qualify" rust "$rust_install" 8 &&
"$qualify" rust "$rust_install" 8 &&
"$qualify" c "$c_install" 8
```

Each invocation creates a fresh prefix and checks the reader symbols and
the actual launchd process executable. It times first use through
`darling shell`, including prefix creation. `VmHWM` is the Linux high-water
mark of that launchd process at the time of the sample. The guest probe
checks its architecture, dyld, RX text, RW data and zero fill. It then
times `posix_spawn` through `waitpid` for true and false, dropping a warmup
per command and alternating which goes first. Each exit status is checked.
The helper also checks signed and unsigned images with both positive and
negative controls, shared region placement, shell recovery and shutdown.
Discard incomplete runs.
Report medians and spread separately for fresh prefixes and guest spawns.
Repeat on native hardware before making latency claims from emulated runs.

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

## Local qualification on 2026-12-31

The x86-64 comparison used Clang 19 at -O2 and Rust 1.93. The native test
used a warm file cache and a signing stub. A separate comparison with
linker wrappers counted 14,350 reads and 8,202 allocations before the
change and 10,250 reads and 4,102 allocations afterwards across 4,100
executable mappings. Each executable saved one positional read and one
allocation. The dynamic linker still has its own header read.

The guest check used an isolated two-vCPU QEMU TCG Linux VM without
networking. The launcher, server and both loaders came from this fork.
The CLI subset came from Darling nightly `20261231-08f6a07d7a`, with
`libsystem_kernel` rebuilt for the matching XNU and server RPC definitions.
Both installs used the same guest, dyld and server. A new prefix and home
were used for every run. This covers the CLI launch path only.

Native medians below are from 24 batches per variant, cycling through
all six orders. The prior Rust column used the parent loader and Cargo
settings with the same harness. Both C controls were byte-identical.
Each batch timed two million selections and 2,000 mappings per image.

| Operation | C | Prior Rust | Updated Rust |
| --- | ---: | ---: | ---: |
| Two-row selection | 20.45 ns | 26.03 ns | 24.03 ns |
| Thin load and unmap | 19.34 µs | 17.62 µs | 16.62 µs |
| Universal load and unmap | 21.30 µs | 19.15 µs | 16.44 µs |

On Darling base `975aa12` with server `2794249`, all four NonRoot sessions
passed in C, Rust, Rust, C order. Two fresh prefixes per reader took a
median 17.19 s for C and 17.33 s for Rust. Alternating the order of true
and false gave 64 timed spawns per reader. C took 330 ms (middle half
272–498 ms) and Rust 309 ms (253–361 ms). Launchd high-water medians
were 54,946 and 55,848 KiB respectively. Earlier runs with server
`c2480d8` and each command timed in a separate block gave 306 and 352 ms
over another 64 spawns per reader. The order, server and system load
varied. The guest results do not establish a general speedup.

An additional pair of fresh launches used the ordinary system installation
inside a disposable VM. A regular user ran the same guest checks. The VM
verified each running loader separately. Both sessions passed, including
shutdown and removal of the overlay work directory using the launcher's
`remove-workdir` command. The private-install helper above deliberately
refuses setuid launchers.

Separate ARM64 Linux VMs ran 37 i386 and PowerPC slice selection checks
per loader at each of 4, 16 and 64 KiB page sizes. These cross-compiled
test binaries exercised the real loader up to the point of dispatch.
Native hardware and complete legacy guest runs are still required.

The user namespace path (`DARLING_ROOTLESS=1`) stalled before shellspawn
with both readers. During diagnosis, launchctl saw the LaunchDaemons
directories owned by 1000:1000 while its caller was 0:0. Its existing
ownership check skipped those directories. See the
[ownership findings](../../../tools/upstream-sudo/FINDINGS.md#file-ownership-regression-and-rejected-candidate)
for the same failure mode. Keep that check in place. Requalify both readers
on a working namespace baseline before drawing conclusions about that path.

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
