# Counted delivery and ordinary-pipe provenance: evidence

Checkpoint: 4 December 2026, America/Denver. **The native Server/VM gate and
frozen-source recovery pass. Public Darwin descriptor and guest-memory ABI
qualification remain false. Unchanged upstream sudo remains NOT_QUALIFIED.**

The [checkpoint report](../../COUNTED-DELIVERY-PIPE-PROVENANCE-2026-12-04.md)
describes the implementation, evidence limits and next gates. This directory
preserves the focused local attempts and the separate successful native result.

[Native attempt 1](native-attempt-1/README.md), run `47488139366`, executes root
`a3e3b41f7c14ff997f0fe85ac79b6857bcb5f501` and passes **356 actual Server
assertions**, all **39 positive transport observations**, **30 memory checks**,
**102 adapter checks**, **23 ordinary-pipe checks** and all **32 build
controls**. All sixteen earlier startup cases and seven joins remain passing.
The native directory contains the original verified receipts, source/runtime
bindings and lossless inventories; this result does not change any earlier
local failure or claim public guest execution.

## Exact preservation and source binding

[manifest.json](manifest.json) records each copied file's original path, byte
length and SHA-256. Every copied file was compared byte for byte with its source.
[SHA256SUMS](SHA256SUMS) covers this evidence directory, excluding itself. The
new [native publication manifest](native-attempt-1/publication.json) separately
binds its copied original receipts and lossless chunks.
No failure output, timestamp, base revision or historical metadata was rewritten.

The original manifests describe work captured before publication. Their recorded
bytes now match these published fork objects:

| Component | Commit | Tree | Recorded files matched |
| --- | --- | --- | ---: |
| Server | `2d88fecd0fd10c513c7aee87ca193a47142a2b00` | `29a0251372a39045a329d565cc7fe1ec032bd154` | 17 |
| XNU | `8b96664ca27ff25d5fb7c14fa6d0f6c1d6174f19` | `f3f3477945c2e800597fdee2d933124c9d478ef2` | 13 |

Those local manifest comparisons are file-content checks against the committed
objects. They do not give the historical local integration logs a frozen root
identity. The separate native attempt binds its own executed root and source
composition explicitly.

## Preserved groups

| Directory | Evidence |
| --- | --- |
| [pipe-provenance-next](pipe-provenance-next/manifest.json) | Native O_PATH probe source/log, component and Process checks, transport checks, sanitizer attempts, owned-source and prior-131-ABI hashes. |
| [guest-memory-next-evidence-2026-12-04](guest-memory-next-evidence-2026-12-04/README.md) | Original memory and adapter attempts, exact command/exit metadata, independent native EPERM probe, source manifest and unchanged public-boundary hashes. |
| [counted-pipe-integration-evidence](counted-pipe-integration-evidence/build-controls-attempt-1.log) | Root build, recovery and Server receipt controls, including five missing-CMake failures. |
| [native-attempt-1](native-attempt-1/README.md) | Successful actual Server/VM run and frozen-source recovery, unchanged source/runtime receipts and verified lossless inventory chunks. |

The native probe's executable and reproducible baseline generator outputs were
not copied. The small original O_PATH probe source is retained. No environment
credential dump or binary download is included.

## Results retained without normalization

| Attempt or final control | Recorded result |
| --- | --- |
| O_PATH probe | 384 checks passed across 16 bounded rounds. |
| Native-pipe component, ordinary and final ASan/UBSan | 23 checks passed in each completed run. |
| Process filesystem, ordinary and final ASan/UBSan | 392/392 checks passed in each completed run. |
| Initial ordinary protocol suite | 13 generator tests; 352 client, 6 unsupported-provider, 151 handler, 24 queue and 24 registration checks passed. |
| Final ASan/UBSan protocol suite | 13 generator tests; 358 client, 6 unsupported-provider, 151 handler, 24 queue and 24 registration checks passed. Six added client checks cover send/lost-reply handling. |
| First sanitizer attempts | Component, protocol and Process runs terminated with LeakSanitizer's reported ptrace incompatibility; all three logs are retained. |
| Existing adapter baseline/common join | 65 checks, zero failures in each recorded attempt. |
| Counted memory attempt 1 | 29 checks, 17 failures. |
| Counted memory attempt 2 | 30 checks, 18 failures; adds non-dumpable self-copy. |
| Adapter guest-delivery attempt | 102 checks, 8 failures. |
| Root build controls | 32 tests: 27 passed, 5 failed because CMake was unavailable. |
| Root recovery / Server receipt controls | Latest recovery attempt: 26 tests passed; original 25-pass attempt retained. Server receipt: 14 tests passed. |

The [second recovery attempt](counted-pipe-integration-evidence/recovery-controls-attempt-2.log)
adds an optional initial-native-build closure, target and runtime refusal control.
Its exact output is preserved alongside the original 25-test attempt.

Final component/protocol/Process sanitizer commands use
`ASAN_OPTIONS=detect_leaks=0`; they qualify AddressSanitizer and
UndefinedBehaviorSanitizer execution, not LeakSanitizer. Descriptor-count and
exact-owner cleanup checks remain enabled. The final XNU memory/adapter revision
has no sanitizer execution claim.

The local memory failures remain failures. A separate raw native self-copy probe also
returned `-1/EPERM` for both `process_vm_readv` and `process_vm_writev`, with
unchanged destinations and a reported seccomp filter. The evidence supports an
environment restriction; that local probe does not qualify full, short or faulting transfers.
No successful-copy substitute, accepted EPERM result or skipped case was added.
The separate hosted native run now passes the genuine transfer and build
controls. It adds a successful source-bound result without normalizing the
earlier outcomes.

## Native and public gates

The completed native run builds and executes the exact production common memory
module and dormant XNU adapter with the generated native RPC provider and actual
Server. Its verified result establishes full/short/fault delivery, an unchanged
positional cursor, owned-pipe routes, ordinary endpoint behavior and Process
retirement. The previously blocked memory and CMake-dependent controls pass in
the intended hosted environment.

This native run does not qualify the XNU guest receive/S2C
provider, public read/pread/pipe wrappers, cancellation, Mach-O execution,
fork/exec descriptor inheritance, general installation or unchanged sudo.
