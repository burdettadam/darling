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

## Milestone 2 — measured expansion

* Host qualification #3 on `4433466d` passed all dependency and facade steps.
  Guest qualification #1 was still building when this milestone was prepared.
* Double GEMV and SYRK replace two more untyped stubs; GEMM/GEMV/SYRK also export
  the LP64 `$NEWLAPACK` aliases from the common facade. No duplicate numerical
  implementation is introduced for the aliases.
* Float GEMV uses OpenBLAS DSDOT (float operands, double accumulator);
  float SYRK widens once and uses OpenBLAS DSYRK, with a 64 MiB scratch ceiling.
  Existing double-accumulation golden tests pass in the forced profile,
  including cancellation, row/column layouts, negative vector increments,
  and untouched matrix triangles. The normal candidate uses GEMV only for
  contiguous dots of length >=32 with unit vector increments, and SYRK when
  both dimensions >=32. Small/strided paths and missing providers retain
  the legacy kernels.
* Libyuv ScalePlane replaces the exact planar two-axis half-size case
  (including non-overlap checks after guest overlap staging). A seeded
  comparison on the installed libyuv found 0 / 307742 planar pixel differences
  versus the existing rounded 2x2 average. General packed ARGB resizing
  was **not** selected: 461534 / 1230968 packed bytes differed by up to one
  unit in the initial comparison. Pixel compatibility takes precedence.
* `tools/accelerate/benchmark-host.sh` reports median ns/call from five
  warmed samples per operation, comparing legacy, normal selected and
  force-selected policies in separate processes, single-thread OpenBLAS.
  It also verifies output checksums. Host CI runs it after real qualification.
  Local representative selected/legacy ratios (not a guaranteed guest speedup):
  contiguous 32/128/256 GEMV: 1.28x / 1.72x / 1.67x;
  32/128/256 SYRK: 3.05x / 8.27x / 6.26x;
  general complex DFT 120/960/3840: 24.52x / 37.49x / 39.26x.
  Forced small and strided GEMV regressed, hence the conservative dispatch.
  These are host measurements, not real-time or guest benchmarks.
* All local direct backend, legacy, selected, forced and public facade tests
  passed, including the newly added alias and planar tests. Mach-O guest
  qualification remains outstanding; the feature is still opt-in. The active
  sudo swap branch has moved since our base, so reconcile and requalify the
  combined candidate before any merge.

The final local run also measured general real DFT (120/960/3840: about
14.9x, 27.7x, 34.3x). Legacy, selected, and forced public-suite tests and
the direct backend checks passed on the final milestone tree. To avoid
cancelling a distinct still-running guest candidate, guest workflow
concurrency is now scoped to the tested SHA. This milestone deliberately
does not request another expensive guest build against a superseded sudo
base; reconcile with the active sudo branch and run the combined guest
gate next.

## Milestone 3 — eliminate the selected x86_64 general DFT fallback

Reconciled with the active sudo branch at
`b6daa4f7c08e51fa85d5d3a151350c5546c14f5a` without conflicts. This is a
merge into the feature branch only, not into sudo.

PocketFFT is bundled source, unlike OpenBLAS and libyuv. Its single
`pocketfft-adapter.cpp` implementation is now compiled into a private Mach-O
static library linked to vDSP in the selected x86_64 guest. The general
complex/real DFT functions (~148 lines of custom mixed-radix kernels) are
not compiled in this profile. No ELF loader is needed for vDSP general
transforms; the exact-size and realtime FFT paths are unchanged. A
temporary opt-out (`DARLING_ACCELERATE_DIRECT_POCKETFFT=OFF`) and legacy
unsupported slices still compile the old kernels. The native companion
also uses the same adapter source for now, so existing host checks and
older optional bridge behavior keep working.

Local host qualification built the direct C++14 object and checked its
C facade has no dlopen/dlsym imports. Existing vDSP regressions passed,
as did concurrent shared-setup forward references, in-place inverse,
padding preservation and sequential reuse in parent/child after fork.
The direct profile ran without the native ELF companion. This is not
a claim of realtime or guest qualification. The guest gate explicitly
selects direct mode, checks the actual vDSP dylib has no ELF bridge
imports, and adds the shared-setup test.

Local measured direct/legacy median speedups for complex DFT at
120/960/3840: 30.16x / 24.25x / 35.32x; real: 17.12x / 31.12x / 35.20x.
The direct 960 complex case was slower than the bridge in this local
measurement while still substantially faster than legacy. All benchmark
checksums matched within the test tolerances. No default change for
OpenBLAS/libyuv, or removal of fallback source for unqualified slices,
has been made. The overall Accelerate selection remains opt-in.
