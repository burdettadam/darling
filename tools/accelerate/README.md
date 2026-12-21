# Accelerate consolidation — candidate milestone 1

Base: `work/sudo-managed-exec` at `6fd54833bfbfb35fa3feca5fa4be05c0b436bd03`.
This branch does not alter credential, PAM, managed-exec or installer policy.

## Architecture
The public Mach-O Accelerate/vecLib/vImage framework names, install names and
reexports are retained. An optional, native x86_64 ELF companion
(`libdarling-accelerate.so`, installed alongside mldr's other host libraries)
uses a C-only boundary reached via the existing mldr elfcalls loader. No host
allocation is returned to a guest. The option `-DDARLING_ACCELERATE_BACKENDS=ON`
is **off by default** until guest qualification; other slices keep legacy behavior.

| Backend | Initial candidate | Retained pending qualification |
| --- | --- | --- |
| OpenBLAS | typed CBLAS single/double GEMM (formerly stubs), LAPACKE SPOSV, SSYEV, DSYSV, DGESVD; reject ILP64 | argument checking, zero-size/zero-RHS and workspace queries, fallback solvers, other BLAS/LAPACK stubs; SGEMV/SSYRK have explicit double accumulation tests and are not redirected |
| PocketFFT | general mixed-radix complex and packed-real DFT, unscaled complex inverse and twice-scaled real forward | exact-size goldens and existing real-time FFT/setup paths; no changes to biquads/conv |
| libyuv | ARGB8888 fill and non-overlapping channel permutation, fixed byte ordering, checked strides | scaling, conversion rounding, convolution/edge and alpha semantics; in-place permutation not yet qualified |

The selected OpenBLAS must advertise LP64. LAPACKE uses its ordinary C ABI
(no Fortran hidden CHARACTER lengths). If packaged separately, its resolved
Fortran entry point must match the selected OpenBLAS, or belong to the same
canonical Debian/Ubuntu OpenBLAS flavor directory (separate shared objects);
otherwise use the legacy path. There is no generic BLAS-provider fallback or ILP64 adaptation.

PocketFFT is the unmodified BSD-licensed upstream header, pinned in
`src/startup/mldr/host-accelerate/vendor/README.md`. libyuv and OpenBLAS
are maintained host system libraries, using versioned SONAMEs. No private Apple
code was used. This is an opt-in consolidation candidate, not a claim that all
Accelerate custom code has been removed.

## Qualification and cost
Run `tools/accelerate/qualify-host.sh` with an LP64 OpenBLAS, LAPACKE and libyuv
installed. The public-fork-only standard GitHub Ubuntu workflow uses a
15-minute maximum; no larger or paid runners. Direct backend checks require
all three dependencies, so an unavailable provider cannot pass by falling back.
Legacy and selected facade tests run independently.

Local qualification on 2026-12-21: actual OpenBLAS from the installed CasADi
distribution (isolated local SONAME symlink; not a substitute numerical library),
system libyuv.so.0, and pinned PocketFFT. All direct checks, legacy and selected
BLAS/LAPACK/vDSP suites, and public GEMM/general DFT tests passed. This was
host ELF testing, **not** a Mach-O guest acceptance run.

Before merging:
1. Verify CI's actual provider selection on Ubuntu, correct any packaging issues.
2. Build the real guest with this option and qualify framework exports,
   GEMM and LAPACK aliases, general and exact DFT, vImage fill/permutation
   including padding, missing backend fallback and unsupported slices.
3. Benchmark with fixed single-thread settings, compare exact goldens and
   randomized reference results; validate realtime/concurrent/fork behavior.
4. Replace qualified legacy numerical paths rather than keep duplicate code
   indefinitely; select the default only after dependency/packaging and
   integrated sudo acceptance pass. Scale/color conversion cannot be swapped
   wholesale without matching rounding, flags, alpha and overlap behavior.

GitHub qualification #1 on Ubuntu 24.04 exposed its split OpenBLAS LAPACK
shared objects. The provider check now also recognizes the matching canonical
OpenBLAS flavor directory, rather than requiring identical symbol addresses.

GitHub [host qualification #2](https://github.com/burdettadam/darling/actions/runs/50891706333)
passed on the standard public Ubuntu 24.04 runner, including actual OpenBLAS,
PocketFFT and libyuv checks and the selected/legacy API suites.

Guest gate: `tools/accelerate/qualify-guest.sh BUILD_DIRECTORY` runs the
dependency-backed checks through mldr's ELF loader (no fallback allowed),
the public GEMM, DFT, alias and vImage tests, plus existing vDSP and vImage
regressions against the installed x86_64 frameworks. The branch-only guest
workflow runs on standard public Ubuntu, can be dispatched manually, or
triggered by a commit containing `[ci accelerate-guest]`. It does not enable
the default or merge into the sudo branch.
