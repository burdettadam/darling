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

## Milestone 4 — package selection and remove superseded DFT code

Host qualification #5 on b354d7a0 passed its real-provider, facade, direct
PocketFFT and benchmark steps. Guest qualification #3 was still building
when this candidate was prepared; it had not reached guest acceptance.

PocketFFT now lives under vDSP and is linked privately for every enabled
Mach-O slice. The temporary direct-mode switch, old general mixed-radix
kernels, and the duplicate FFT entry points in libdarling-accelerate.so
have been removed. Exact-size compatibility and realtime FFT setup/kernel
paths remain unchanged. The guest workflow compiles the adapter for i386
and arm64 as well as exercising the real x86_64 guest; the other slices
are compile-only checks, not claimed runtime acceptance.

OpenBLAS and libyuv are selected by default in this **candidate**. The
native companion is installed only in core_native; the architecture-
independent frameworks do not condition their x86_64 selection on which
host generated them. Unsupported slices, missing libraries and
numerically non-equivalent operations retain their existing compatible
paths. Debian's shlibdeps cannot discover dlopen dependencies, so
darling-core-native gets explicit libopenblas0-pthread, liblapacke and
libyuv0 dependencies if and only if the companion was staged. This works
for both source and prebuilt packaging, including the opt-out. PocketFFT's
license and copyright notices are installed with vDSP.

Local qualification passed actual CMake core_native installation, real
dpkg-gencontrol metadata (selected, prebuilt, absent, and independent),
OpenBLAS/LAPACKE/libyuv direct and compatibility tests, the single direct
PocketFFT implementation, previous vDSP goldens, lengths/packing,
thread/fork/in-place tests and benchmark checksums. The benchmark no
longer reports a DFT speedup against a deleted kernel; historical
measurements remain in milestones 2 and 3.

The branch is enabled for source-coherent integrated sudo acceptance
using its existing public-fork-only standard runner. Publication is not
permission to merge: verify the exact SHA passed host, guest and
integrated sudo acceptance (including the real acceptance steps),
then verify the current active branch is an ancestor before updating
with a lease. Reconcile and requalify if the active branch moves.

Provenance: the pinned BSD-3-Clause PocketFFT header and public numerical
contracts, existing Darling tests and independently evaluated transforms;
no private Apple code was used. OpenBLAS/LAPACKE and libyuv remain external
system libraries.

## Milestone 5 — correct native profile selection and remove level-1 stubs

Reconciled with sudo-managed-exec through `80120fb20b01de251d58187abe956a9e8eed5ace`
(the default disk-image adapter and bound ownership inventory). Host qualification #6 on `265e8af2`
passed the real provider, packaging and benchmark steps. Guest #4 and
integrated sudo #175 were still executing when this candidate was prepared.

Guest #1 completed its build and host tests, but exited during silent
guest preflight, before invoking any guest suite. Inspection found a
native packaging bug: the top-level project sets `x86-64`, whereas
mldr's companion selector accepted only `x86_64`. The selector now uses
Darling's existing processor normalization. The host fixture exercises
the **same** selection file, including x86-64, x86_64, AMD64, unsupported
targets and opt-out. The guest workflow builds the actual companion
target before the full build and checks installed artifacts explicitly.
The old run did not identify the failing preflight command, so only the
new guest run can confirm the observed failure is resolved.

Removed 14 untyped real CBLAS Level 1 stubs (84 lines), replacing them
with typed OpenBLAS calls and LP64 NEWLAPACK aliases: AXPY, COPY, SCAL,
DOT, ASUM, NRM2 in both precisions, DSDOT and SDSDOT. Direct provider and
public API tests cover scalar results, negative increments, padding and
neutral edges. No new math kernel or duplicate DSDOT resolver. The
existing float GEMV shares the same cached provider symbol. Unsupported
slices and absent providers do not claim successful numerical work.
Other unimplemented signatures, incompatible numerical operations,
exact/realtime FFT behavior, and fallback paths with distinct supported
semantics are deliberately retained.

The generated ELF wrapper pipeline was reviewed; it is not yet a
drop-in replacement for this internal optional native companion across
independent/native Debian builds and all Mach-O slices. Keep the small
adapter boundary until that path can satisfy the same packaging,
fallback and slice contracts; do not replace working compatibility
semantics merely to delete lines.

Local host-only qualification and benchmark do not satisfy the guest
and integrated sudo merge gates. Report those on the exact published
candidate, using standard public GitHub-hosted runners only.

## Milestone 6 — reconcile sudo acceptance and consolidate real swaps/rotations

Host qualification #7 passed actual OpenBLAS/LAPACKE, libyuv, direct
PocketFFT, package metadata and benchmark checks on ac746be6. Guest #5
was still building when this candidate was prepared. Integrated sudo
#177 failed its host acceptance-ledger fixture (declared lower mode did
not match the synthetic native payload) and guest credential/ownership
contracts; downstream direct, delivery and Debian gates did not run.

Reconcile sudo-managed-exec through bd757ff9934bf994d5bb1218b752232136d3a60a,
including 0fc839587 (explicit modes in the synthetic acceptance fixture),
the updated DarlingServer blocking-work completion pin, indexed guest
exit diagnostics and ICU benchmark corrections. All 79 ledger controls
and 75 native ownership controls pass locally. This does not establish
that the real guest credential transitions or copy-up links now pass.

Replace six additional untyped CBLAS stubs (36 lines): SWAP, ROT and ROTG
in both precisions. The existing shared facade/provider macros implement
the public calls and LP64 NEWLAPACK aliases without numerical duplication.
Direct and public tests verify negative strides, untouched gaps, inverse
rotations, rotation parameter generation and zero-size calls. Legacy
vImage scaling now uses the identical shared rounding helper instead of
its private duplicate. Preserve compatible fallback, exact/realtime FFT,
modified rotations, and unsupported slices pending their own qualification.

Local host and benchmark checksum qualification passed using the available
LP64 OpenBLAS and system libyuv; real Mach-O and integrated runtime gates
remain required. No paid runners or upstream changes. Do not merge until
the exact combined SHA passes all three required gates and the active
sudo ref is still its ancestor.

## Milestone 7 — reconcile with the active sudo development tree

On `7f6d242d76e7ae9302af7ffd804a124a8ad7ff2d`, the real
[host #8](https://github.com/burdettadam/darling/actions/runs/50913076453)
and [installed Mach-O guest #6](https://github.com/burdettadam/darling/actions/runs/50913076281)
both passed every qualification step. The guest compiled the additional
PocketFFT slices and exercised the actual selected numerical backends.
[Full sudo #182](https://github.com/burdettadam/darling/actions/runs/50913076291)
built and installed the matched runtime and unchanged sudo, but failed
the real set-ID, ownership and direct PAM/command gates. Normal-path
delivery and Debian archive preparation were blocked by those prerequisites.

The hard-link copy-up probe rejected the parent ownership before opening
the file for write. Consequently, missing upper link names are not proof
of a lost successful copy-up. The pinned Server still selects its legacy
directory mirror for ordinary startup; the separately tested prospective
overlay helper is not a production activation. The effective-ID failure
also persists independently of the Accelerate provider tests. Do not
change expected guest owners, test admission or acceptance criteria.

Merge the active development tree through
`c27d53f38caf547fb8e8633192bc4a3eef9e2fff` into this feature only, including
the reviewed runner digest, pinned Server/XNU, LLVM and disk-image changes.
The merged tree passes 80 native ownership, 79 acceptance ledger, 13 PAM
policy and 29 PAM input controls, actual local host provider/facade and
benchmark checks, and the Debian dependency fixture. The local OpenBLAS
is the available LP64 CasADi distribution; the earlier hosted qualification
used the Ubuntu packages. These are not new installed-guest or full sudo
results for the merged tree. Requalify all three gates together after a
concrete shared runtime correction is available. Do not request repeating
full builds solely because the active branch advances.

## Milestone 8 — complex vector operations

[Host #9](https://github.com/burdettadam/darling/actions/runs/50927995022)
passed all provider, package and benchmark steps on the reconciled tree
`3c1035e6fc0a9938aa03e8ef03d6f0551f2b0bc6`. Guest and integrated
sudo were not requested on that intermediate reconciliation.

Remove fourteen untyped complex CBLAS stubs (84 stub lines): complex
AXPY, COPY, SWAP, complex and real SCAL, ASUM and NRM2 for both precisions.
Use the existing LP64 OpenBLAS resolver, typed C ABI and NEWLAPACK
aliases, sharing the same dispatch and status machinery as the real
level-1 implementations. Complex vectors are passed as interleaved
real/imaginary elements; no new numerical kernel is introduced.
Tests exercise actual provider status, complex multiplication, conjugate-free
AXPY, negative and padded complex-element strides, neutral unary increments,
and both public aliases. Unsupported slices and absent providers keep
their explicitly unsupported behavior.

Source contract: OpenBLAS's public CBLAS header (v0.3.30), existing
Darling facade and independently calculated complex fixtures; no private
Apple code used. The public facade test also runs via the installed Mach-O guest
qualification script; local host results alone cannot establish this ABI
on guest slices. Retain the full sudo merge gate.

Reconcile through `94606180863dee4c3d846c33ab76fdc9035e0a5c`, including
the active saved-ID review/source-binding preflight correction, typed
DarlingServer BSD credential readers, and the active CI/ICU configuration
changes. The active [sudo #195](https://github.com/burdettadam/darling/actions/runs/50928737965)
is qualifying the updated reader pin; that is not yet evidence of a fixed
guest set-ID or hard-link ownership path. Request host and real installed
guest qualification for the new complex operations. Keep integrated sudo
acceptance mandatory before promotion, without duplicating pending full
runtime builds on speculative fixes.

## Milestone 9 — one non-fallback backend test for both loaders

On `a6ebbb83763ceee2261309e380824896db6b47ab`,
[host #10](https://github.com/burdettadam/darling/actions/runs/50929394416)
passed the actual provider, package and benchmark steps. [Guest #8](https://github.com/burdettadam/darling/actions/runs/50929394321)
built and installed the guest, compiled the additional PocketFFT slices,
and passed the native backend checks, but its first Mach-O test failed to
link: fourteen complex `da_*` calls had not been redirected through the
loader by the test's separate per-symbol alias list. This was a test
binding defect, not evidence of a missing numerical implementation.

Use one invocation macro in the shared non-fallback backend test, with
direct ELF calls on the host and the existing typed DA_TRY loader for
the guest. No per-symbol guest alias list remains; all numeric and
provider-status assertions are unchanged. Host qualification also builds
the loader-only test without linking the companion and executes it against
the actual provider. The original source fails that link on all fourteen
symbols; the new source links and passes both invocation paths. Keep
guest test output in a file and propagate the guest exit status, including
a bounded kill timeout.

Reconcile through `1b55f370aae1bf98e40ab0abbf06e814c603920f`, preserving the
active indexed startup/profile work, new source bindings and shared
ordinary ownership preparation. The active [sudo #203](https://github.com/burdettadam/darling/actions/runs/50950736186)
still failed independent set-ID, root parent ownership before copy-up,
real PAM and direct command gates. [Sudo #206](https://github.com/burdettadam/darling/actions/runs/50960408839)
is qualifying the newer shared implementation. No runtime success is
inferred from test fixture changes or host checks.

Local direct and loader-only provider tests, public real/complex level-1
tests, Debian dependency fixture and benchmark checksums passed with the
available LP64 OpenBLAS and libyuv. The complete local CMake/guest and
synthetic ownership/ledger suites cannot run in this checkout without
CMake and installed Darling. PAM policy/input controls and all ten
saved-ID root digests pass. Request host and installed guest qualification
for the corrected candidate; require a full combined sudo acceptance
on the exact candidate before promotion. No private Apple code was used.
