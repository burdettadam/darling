# Pipeline architecture benchmark series

Candidate only. Standard public GitHub-hosted ubuntu-26.04 runners; no paid runners. Active branch remains unchanged until evidence supports promotion.

## A. Full CLI generator and pinned source preparation

The three profiles execute the same full CLI/sudo build and identical runtime gates on the same commit, using separate disposable runners. Maximum concurrency is two; fail-fast is disabled to retain comparison evidence. 
- make-serial: existing Make generator and sudo source fetch following CTest.
- ninja-serial: change generator only.
- ninja-prefetch: move the exact pinned sudo source fetch into the independent dependency/source setup. Join and verify the checkout before proceeding.
- Record phase durations, compiler calibration, core and recipe CTest outcomes, and all existing qualification outcomes. Compare same-source runs; repeat if runner calibration differs or the observed improvement falls within noise. Do not infer speed from skipped/failing work.

## Remaining migration sequence

1. Benchmark full integration generator, select only after matched build and qualification.
2. Extract independent preflight steps into a bounded parallel lane, retain fail-closed aggregate; benchmark wall time including queue and setup.
3. Prototype exact same-run artifact sharing (source SHA, recursive gitlinks, toolchain and flags, install manifest, digest). Preserve mode/ownership, symlinks and independent test results. Measure archive creation, upload, restore, verification and storage. Never reuse prior acceptance receipts or guest roots.
4. Inventory duplicate compile commands; share CMake objects only for identical compile flags/ABI/input dependencies and preserve separate linking/testing; split large Server translation units in its component fork. Benchmark clean and incremental changes.
5. Add component-scoped caches, keyed by complete source dependencies, toolchain, target, flags and generated inputs. Compare cold/warm and invalidation controls. Retain current compressed cache default until evidence changes.
6. Parallelize independent VM scenarios with fresh guest roots and verified image input archives; respect resource limits, verify artifacts, preserve gate ordering where necessary.
7. Investigate ICU object caching (no blanket unity), LLVM/libc++ exact duplicates and Rust lock/toolchain/feature keyed reuse; no stale outputs.
8. Compare combined configuration with baseline; keep full acceptance fail-closed and promote only validated improvements to the active branch.

Baseline full integration run 51110299658 completed with a passing build and existing runtime qualification failures; a candidate with comparable failures is not full qualification. The test plan must distinguish build performance and runtime eligibility.
