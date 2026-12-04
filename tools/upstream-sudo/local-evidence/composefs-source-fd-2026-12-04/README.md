# Composefs required EROFS source descriptor — evidence

Updated 4 December 2026. This component makes the fixed investigation helper
require the original EROFS source descriptor. It does not install a production
helper, select a live Darling image, enable authenticated guest filesystem
routing or qualify unchanged upstream sudo.

## Source and build contract

- Upstream revision: `9e20e108876790b34500e24607a76ff2e5377fc5`.
- Upstream tree: `7f3394f71441abec6b9d810093943064969cb8b5`.
- Patched tree: `635675f725ce05ad24f6f2accbbbc851db17720f`.
- Patch SHA-256: `1bf1400544a9b124b9024654d87e04a6e51c4ea04cb85873d2b1c3c0056cc5d9`.
- Complete patched source inventory: 295 tracked files, 3,641,398 bytes,
  SHA-256 `3499b00d2f86d75be386ad61a3da9c00995cde39d5ab15de07949d9f27adb8f9`.
- Server remains `dba11441cdbdeced260b75237bc22e10b6c6ecbc`; no server source change
  is required for this helper contract.

The [patch contract](../../composefs-backing/patches/composefs-source-fd.json)
and [preparer](../../composefs-backing/dependency.py) bind these inputs to the
two Cargo path packages. Their Cargo metadata has `source: null`; the separate
receipt supplies the actual upstream-plus-patch provenance. All optional
Composefs features remain disabled. The committed registry lock entries and
checksums are unchanged.

## Local evidence

| Evidence | Observed result and scope |
| --- | --- |
| [Helper checks](local/helper/helper-checks.json) | Actual locked Rust 1.100.1 release builds, exact dependency stability and metadata, strict helper profile, eight upstream mount unit tests; pristine dependency fails to compile the required API |
| [Build and contract checks](local/build-and-contract-checks.json) | A second fresh upstream checkout and exact patch/build path; 11 Git/dependency tests; 18 VM tests with one existing local runtime prerequisite skip; 28 startup tests |
| [Source-FD tests](local/source-fd-tests.json) | 16 tests: 15 pass and one explicit local ptrace prerequisite skip; includes refusal evidence, cleanup ownership, precise syscall-context parsing and survival of diagnostic evidence after fixture cleanup |

The Rust route/diagnostic tests are unit models. They do not inject actual
kernel mount errors. The Python controls are local models or unprivileged
Git/file/process tests; they do not establish a native mounted profile.

Preserved local failures and environmental limits:

1. The first Rust unit-test compile used `Errno::ACCES` instead of the Rustix
   constant `Errno::ACCESS`. The corrected test compiled and all eight mount
   unit tests passed; both logs remain under `local/helper`.
2. The first fresh staged build used the CI minimal environment in this local
   workspace and could not resolve GitHub. The next ordinary local attempt
   inherited the existing network proxy environment and completed source
   verification, dependency resolution and release compilation. No proxy
   values are retained in evidence.
3. The same fresh build then refused local runtime packaging because a host
   library failed the existing native-root ownership check. That check remains
   intact. The approved CI VM must supply the required runtime evidence.
4. Local `PTRACE_TRACEME` is denied. An independent trivial strace invocation
   reproduced the denial. Only the unprivileged local injection prerequisite
   control is skipped; all three native VM errno cases remain mandatory.

## Native execution gate

The source checkpoint prepares three required injected source-FD errors:
`EINVAL` (22), `EOPNOTSUPP` (95), and `EIO` (5). Each must preserve the exact
helper errno and prove there was no proc-path fallback, subsequent mount
operation, target/mount-table change, or retained image lock. The trace must
identify the live EROFS context and original locked image descriptor; an ordinal
alone cannot pass. Unexpected attachments are owned before receipt validation.
Bounded trace diagnostics survive a failed parser and fixture cleanup.

The same native run must repeat the successful authority and capture/drop
controls, same-UID denials, five startup lifetimes, per-case/shared cleanup,
runtime stability and exact source/transport verification. All four component
outcomes must be true through namespace, native, VM guest and host receipts.
All ten wider qualification fields remain false. **Native results are pending
at this source checkpoint.**

The last complete Darling guest ledger remains candidate18: 9 passed, 10 failed,
5 not run. Unchanged upstream sudo remains **NOT_QUALIFIED**.
