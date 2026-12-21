# Composefs required EROFS source descriptor

4 December 2026. **The required source-FD helper component passes its native
Linux profile, including all three injected refusals and fresh lifetime/cleanup
evidence.** The implementation, local checks and exact native receipts are
preserved below. An installed production helper and full Darling startup remain
separate work.
Unchanged upstream sudo remains **NOT_QUALIFIED**.

## Completed implementation and exact source

The fixed investigation helper now requires Composefs to use the original EROFS
image descriptor as its mount source. Rejected source-FD configuration returns
its original error before a proc-path retry or mount creation. The dependency
change is a small opt-in policy within Composefs's existing mount implementation;
Composefs continues to own image creation, repository objects, mount composition
and garbage collection. Darling's explicit installed guest metadata remains the
permission authority. See the [patch](composefs-backing/patches/composefs-source-fd.patch),
[helper](composefs-backing/probe/src/main.rs) and [CLI contract](composefs-backing/probe/CLI.md).

| Binding | Exact value |
| --- | --- |
| Root implementation | [`5b3aa9f98295c49d72217915aa030b249ac6a569`](https://github.com/burdettadam/darling/commit/5b3aa9f98295c49d72217915aa030b249ac6a569) |
| Root tree | `a36b7e9d3151984a06c9d6b0a064957034a485d5` |
| Unchanged server gitlink | `dba11441cdbdeced260b75237bc22e10b6c6ecbc` |
| Native workflow | [Run 47433821856](https://github.com/burdettadam/darling/actions/runs/47433821856), attempt 1, job `145393762332`: success |
| Observed kernel | Linux `7.3.7-070307-generic`, x86-64 |
| Bound execution inputs | 45 root files and 79 server files |
| Complete receipts | [Source-FD evidence index](local-evidence/composefs-source-fd-2026-12-04/README.md) and [native verification](local-evidence/composefs-source-fd-2026-12-04/attempt-1/verification.json) |

The prior [startup-owner result](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md)
established lifetime and cleanup for a helper whose source-FD route still needed
external observation. That earlier successful run remains evidence for its
original binary. It cannot qualify the newly patched helper by inheritance.
This run supplies fresh refusal, authority, capture/drop and startup-lifetime
evidence against the new executable.

## Why an enforceable requirement was needed

The pinned upstream implementation tries EROFS `FSCONFIG_SET_FD` and retries
with `/proc/self/fd/...` after `EINVAL` or `EOPNOTSUPP`. Disabling optional
compatibility features alone does not remove that retry. The earlier harness
therefore traced each helper and required the observed FD route before releasing
capture. A successful exit, by itself, did not establish the required image
descriptor and kernel-retained lock relationship. The original behavior is in
[pinned upstream mount.rs](https://github.com/composefs/composefs-rs/blob/9e20e108876790b34500e24607a76ff2e5377fc5/crates/composefs/src/mount.rs).

The patch adds `MountOptions::set_require_erofs_source_fd(bool)`, with a default
of false. The helper always passes true. Strict mode preserves the original
image descriptor, bypasses loop-device conversion, and propagates a failed
source-FD result before calling the compatibility retry. It retains kernel
diagnostics for the existing filesystem-context destructor. Image and context
descriptors still retire through their existing Rust owners. The standalone
public `erofs_mount` API and other callers' default options retain their prior
compatibility behavior.

The option applies specifically to the EROFS source. The fixed helper also
excludes `pre-6.15` and `rhel9`, which enable other mount arrangements, including
OverlayFS pathname handling. Successful helper/profile receipts now require
literal `erofs_source_fd_required: true` and `proc_source_fallback: false`.
There is no command to disable the requirement. The helper still selects an
exact digest under explicit secure repository policy and hardens its detached
view to readonly, nosuid and nodev before attachment.

## Dependency provenance and build verification

The [dependency contract](composefs-backing/patches/composefs-source-fd.json)
fixes both the original upstream tree and the complete patched tree:

| Dependency input | Binding |
| --- | --- |
| composefs-rs 0.10.1 revision | `9e20e108876790b34500e24607a76ff2e5377fc5` |
| Original tree | `7f3394f71441abec6b9d810093943064969cb8b5` |
| Patched tree | `635675f725ce05ad24f6f2accbbbc851db17720f` |
| Patch SHA-256 | `1bf1400544a9b124b9024654d87e04a6e51c4ea04cb85873d2b1c3c0056cc5d9` |
| Complete patched inventory | 295 tracked files, 3,641,398 bytes |
| Inventory SHA-256 | `3499b00d2f86d75be386ad61a3da9c00995cde39d5ab15de07949d9f27adb8f9` |

Only `crates/composefs/src/mount.rs` changes. The
[ordinary build preparer](composefs-backing/dependency.py) stages a fresh checkout,
verifies the exact upstream commit/tree, applies the patch to the index and
working tree, and verifies every tracked blob and its executable mode. It rejects
unstaged changes, extra tracked paths, and untracked files even when Git ignores
them. Symlinks are bound by their literal bytes without reading external targets.
The complete source inventory must match the committed contract before build.

Cargo receives explicit path overrides for `composefs` and `composefs-ioctls`.
The resolver must report exactly those prepared manifests, version 0.10.1 and
empty feature sets. These packages correctly have `source: null` in metadata and
no Git source in the lockfile; the separate receipt supplies their precise
upstream-plus-patch provenance. Registry checksums stay unchanged. Compilation
uses Rust 1.100.1 and `--locked`, followed by another exact dependency inventory
and lockfile check. The preparer does not edit Cargo's downloaded Git cache.

The patch retains the upstream MIT license and its origin in
[third-party notices](../../THIRD-PARTY-NOTICES.md). It has not been submitted
upstream. No restricted Apple material or disassembly informed this change.

## Native refusal and lifetime results

Run 47433821856 completed successfully, and independent recovery checked its
actual receipts against the exact executed Git objects. All four component
outcomes are literal true through namespace, native process, Linux VM guest and
host reports. All ten broader qualification fields remain literal false.

| Injected EROFS source-FD result | Helper exit / native errno | Fallback, mount creation or attachment | Post-helper state |
| --- | --- | --- | --- |
| `EINVAL` | `2` / `22` | None observed | Both descriptors closed; image unlocked; target and mount table unchanged |
| `EOPNOTSUPP` | `2` / `95` | None observed | Both descriptors closed; image unlocked; target and mount table unchanged |
| `EIO` | `2` / `5` | None observed | Both descriptors closed; image unlocked; target and mount table unchanged |

The new [refusal controller](composefs-backing/source-fd.py) runs before the
successful authority mounts. Test-only strace injection supplies `EINVAL` (22),
`EOPNOTSUPP` (95) and `EIO` (5) at the source operation. There is no production
fault-injection switch. Each case proved all of the following:

- A successful readonly flag precedes the exact rejected EROFS source-FD
  operation on the same live filesystem context. The trace identifies the PID,
  descriptor lifetime, shared image lock and injected error; a syscall ordinal
  alone cannot pass.
- The helper exits 2 and preserves the selected errno. No proc source string,
  subsequent filesystem creation, mount construction or attachment is observed.
- Image and filesystem-context descriptors close. The exact image is unlocked
  after helper retirement, the target stays empty with the same native identity
  and mount ID, and the mount table is unchanged.

An unexpected attachment is registered with the enclosing cleanup owner before
response validation. Failure records retain commands and bounded trace
diagnostics, including raw SHA-256/byte count and at most 8 KiB of JSON-encoded
text when strict parsing refuses a trace. Cleanup may then remove the disposable
fixture without destroying the offending event's diagnostic evidence.

The same execution repeated the existing authority and capture/drop controls,
same-UID denials, and all five startup cases: normal retirement, helper refusal,
capture failure, parent death and an explicitly retained namespace descriptor.
Each case keeps its independently pinned fixture and the existing cleanup
limits. The independent successful-mount trace check remains in place alongside
the enforced helper option. These requirements are defined by
[authority.py](composefs-backing/authority.py), [startup.py](composefs-backing/startup.py)
and the [workflow](../../.github/workflows/composefs-authority-vm.yaml).

Completed receipts now require `source_fd_contract_joined` alongside
`authority_joined`, `capture_drop_joined` and `startup_owner_joined`, through
namespace, native, Linux VM guest and host reports. Cleanup failure revokes the
completion-dependent joins. All ten wider qualification fields remain false.
The public hosted runner, existing `ci-approval` environment, fixed isolated VM,
absence of guest networking/host shares, and log-based evidence transport remain
the execution arrangement.

The original normal-authority, confinement-loss and capture/drop actors passed
466, 205 and 273 assertions respectively. Normal startup and namespace-pin
actors each passed 263 assertions with twelve declared entries. Helper refusal
exited 72 before capture/readiness; wrong-image capture exited 71 without
readiness; deliberately killed parents and waiting children were reaped.
All 32 same-UID sibling access attempts were denied with `EACCES`.

The selected image object, image registration and unique payload remained
protected during the live instance and the deliberately prolonged namespace
lifetime. After the last required reference retired, upstream GC collected
those A-only objects while preserving generation B and shared payloads.
All five independently pinned roots and the shared fixture were removed under
the unchanged 256-object/64-MiB cleanup bounds. Processes, mounts, private procfs,
namespace references and QEMU retired; outer host mounts stayed unchanged.
No data descriptor was retained during the live-GC interval. Capture had already
hashed the regular payloads, so subsequent reads prove reopening/lifetime rather
than first-ever or cold-cache access.

Recovery verified all 124 source inputs, the exact server gitlink, the complete
patched dependency binding and all seven guest transport outputs. Host and guest
source/tool/runtime/consumer/kernel/base-image stability checks passed. The four
CI suites passed with zero skips: 18 VM, 28 startup, 11 dependency and 16
source-FD tests. This includes the unprivileged host tracer prerequisite that
could not run in the local workspace. Twelve compact receipt files total
288,411 bytes; byte-identical before/after inventories are preserved once with
their reconciliation recorded.

The [verification receipt](local-evidence/composefs-source-fd-2026-12-04/attempt-1/verification.json)
has SHA-256 `49952d40436ef542ac53eebafaf92e1d729443bb74967a346db1b79fd2fa190e`.
The original native JSON has SHA-256
`acfff0c265020f56bc6a65e5fff97d97159f962ecc8674f1615907ef000c1bb3`.
These results apply to the fixed Linux component, its source and observed profile.

## Local checks and preserved limitations

| Check | Observed local result |
| --- | --- |
| Strict Rust helper | Locked release compilation and exact dependency stability pass; profile declares strict source-FD handling. |
| Pristine dependency control | Current helper fails compilation against the original upstream API, as expected. |
| Upstream mount unit tests | Eight pass: four source-result routing models and four existing diagnostic-reader controls. |
| Git/dependency controls | Eleven pass, including changed bytes hidden by skip-worktree and ignored configuration inputs. |
| VM contracts | Eighteen tests: seventeen pass, one existing local runtime-prerequisite skip. |
| Startup contracts | Twenty-eight pass. |
| Source-FD evidence/cleanup tests | Sixteen tests: fifteen pass, one explicit local ptrace-prerequisite skip. |

See the [helper receipt](local-evidence/composefs-source-fd-2026-12-04/local/helper/helper-checks.json),
[build receipt](local-evidence/composefs-source-fd-2026-12-04/local/build-and-contract-checks.json)
and [refusal-test receipt](local-evidence/composefs-source-fd-2026-12-04/local/source-fd-tests.json).
The Rust routing tests model syscall results; they do not perform native mount
injection. The Python tests use explicit models and ordinary Git/file/process
operations. No local result qualifies the Linux mounted profile.

The first Rust unit compilation failed because a new test used `Errno::ACCES`
instead of Rustix's `Errno::ACCESS`. The corrected build and all eight tests pass;
both attempts are preserved. A fresh build initially could not resolve GitHub
under the CI minimal environment in this workspace. Inheriting the existing local
network environment allowed source verification and compilation; no proxy values
enter the evidence. Runtime packaging then refused a local library that failed
the existing root-ownership requirement. That protection stays intact.

Local `PTRACE_TRACEME` is denied, also reproduced by an independent trivial
strace command. The local prerequisite test records the skip explicitly; all
three native VM errno cases remain mandatory. These limitations cannot be
converted into native passes or replaced by the earlier helper's results.

## Next implementation boundary: protected helper handoff

The following is a recommended next increment, not established production
behavior. The current executable is still an investigation adapter with caller
paths and build/ref/GC commands. A trusted installed helper, selector and live
Darling startup route remain absent. A validated source-FD mount policy is one
prerequisite for that handoff.

Real [main](https://github.com/burdettadam/darlingserver/blob/dba11441cdbdeced260b75237bc22e10b6c6ecbc/src/darlingserver.cpp)
creates the legacy mounted view and retains `StartupDirectories` before cloning
launchd. It leaves the Composefs owner slot empty after child readiness and before
Server construction. The next concrete boundary should coordinate fixed helper
execution and the existing
[typed capture/drop owner](https://github.com/burdettadam/darlingserver/blob/dba11441cdbdeced260b75237bc22e10b6c6ecbc/src/startup-composefs-generation.cpp)
at that parent-only point, with live selection still disabled until qualified.

That coordinator needs an installation-owned request binding generation,
manifest digest, image fs-verity digest, volume and final native identity. It
must execute a fixed protected helper/runtime under a sanitized environment,
retain protected target ancestry through attachment and capture, reap the helper
before capture, and cancel/reap the waiting child on failure. Caller-provided
paths or repository refs cannot manufacture this request. Reuse the strict
Composefs mount route and existing capture transition; expose no raw descriptor
promotion or arbitrary helper callback.

The next native coverage should exercise that actual coordinator with the live
startup-directory references and mount propagation. The existing fixture uses
`MS_PRIVATE | MS_REC`; main uses `MS_SLAVE | MS_REC`. Actual launchd and its
descendants, full Server initialization and namespace-reference retirement need
their own joined evidence. Capture also hashes every regular payload, so earlier
post-GC reads demonstrate reopening and lifetime, not cold-cache access or
qualified full-image startup cost.

After that startup boundary, authenticated guest filesystem routing must consume
the authority with explicit installed UID/GID/mode. Writable identity/copy-up,
SQLite/native-file recovery, Darwin exec and the unchanged sudo acceptance run
remain separate work. Production selection stays empty and activation remains
`EOPNOTSUPP`. The last full Darling guest ledger is still
[candidate18](EIGHTEENTH-CANDIDATE-RESULTS.md):
**9 passed, 10 failed, 5 not run**.
