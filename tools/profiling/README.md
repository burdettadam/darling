# Darling runtime profiling

This branch is for measurement and experiments, not a change to the default
loader. Preserve the C default and guest credential/signing checks. No paid
runners and no automatic benchmark workflow. Reuse existing host/VM builds.

## Baseline (native Linux, optimized, unstripped)

Follow `src/startup/mldr/RUST_MACHO.md` to configure the paired host build,
including its exact Burdettie revision and pinned darlingserver submodule.
Run all CTest checks first:

    ctest --test-dir build/reader-bench --output-on-failure
    python3 tools/profiling/reader-profile.py --build build/reader-bench \
      --darling . --burdettie ../burdettie-os --output /tmp/reader.json

Use a new output filename each time. The collector runs both correctness
fixtures and an untimed benchmark invocation, then alternates ABBA/BAAB
blocks; each variant gets 12 measured batches by default. It records raw
ns/op, median, MAD, range, paired Rust/C ratios, source refs and binary
hashes. Ratio <1 means Rust was quicker on that fixture; do not equate it
with guest startup. Use clean trees, record compiler/linker/Rust versions,
CMake configuration (including optimization, LTO), CPU model/governor and
native versus VM in an accompanying note. Source status is not a content
hash of dirty files; use committed revisions for publishable results.

For attribution, add `--perf` on a native machine with permitted perf access
and debug symbols retained. It separately records aggregate hardware
counters and DWARF call stacks; timing samples are not instrumented.
Inspect with `perf report -i /tmp/reader.json.rust.data`. Unsupported
counters/permissions must not be treated as zero. On a disposable test
machine, use syscall summaries or heap profiling as separate diagnostic
runs, not latency measurements. Do not weaken security configuration or
compare traced measurements to untraced runs.

## Guest baseline and larger workload ladder

Use the existing private-install procedure and
`tests/mldr/qualify-reader.sh` from RUST_MACHO.md. Use the same runtime,
server, kernel, probes and options, one install per reader. Alternate C,
Rust, Rust, C and retain each complete stdout/stderr log. Separate fresh
prefix, warm posix_spawn true/false, launchd high-water and every failure.
Use a native machine first; KVM and TCG data are separate populations.
Do not drop the global page cache. A fresh prefix is not a cold disk.
NonRoot and rootless are distinct; rootless currently has a known ownership
startup blocker, so do not report its timing as successful.

Next benchmarks, in priority order:

| Path | Measure | Attribution |
| --- | --- | --- |
| mldr / Rust FFI | select, thin/universal load/unmap, FAT/segment scaling | cycles, instructions, reads, allocation count, page faults |
| darlingserver | startup and nonprivileged IPC round trips/concurrent throughput | CPU samples, scheduler wait, context switches |
| dyld | initial process and repeated spawn, many dylibs | mapping, relocations, file lookups |
| syscall/filesystem | stat/open/read and process creation, synthetic files | syscall frequency, context switches, overlay cost |
| Frameworks | source-built Foundation/ObjC and UI fixtures | CPU, allocation and render latency |
| Developer build | configure/build/link/install, warm and fresh separately | existing compile-profile workflow and local build timing |

The Burdettie branch `work/runtime-profiling` adds scaling benchmarks to
the real Mach-O core. Its existing perf-bench crate is a separate
in-process runtime benchmark, not the Darling adapter. Do not combine
the datasets. Start with hot paths confirmed by a profile, then change
one variable at a time and run the same correctness/measurement suites.
Require repeatable improvement greater than observed noise, no new
failures, no weakening of validation, and native guest acceptance before
making the Rust reader a default. Keep all original fixtures, no private
Apple code or binary corpora.

Collector tests: `python3 -B tools/profiling/test_reader_profile.py`.

### Automated paired guest collection

After preparing both private non-setuid installs and their probes using the
existing procedure, run as a regular user:

    python3 tools/profiling/guest-profile.py --darling . \
      --c-install /absolute/c-install --rust-install /absolute/rust-install \
      --mode nonroot --environment native --output-dir /tmp/guest-reader-series

This uses the existing helper for all checks and shutdown. By default it
runs two alternating four-session blocks, preserving each session's
stdout/stderr, checking the running loader hash, matching probe binaries,
and requiring all requested timings before writing a report. The report
keeps individual true/false spawn samples and launchd high-water separate.
Only record completed reports; partial output remains useful for diagnosing
qualification failures. The caller must ensure matching server and guest
build inputs and specify the actual execution environment; the collector
does not establish package equivalence from probe hashes alone.

Test the guest report parser with
`python3 -B tools/profiling/test_guest_profile.py`.
