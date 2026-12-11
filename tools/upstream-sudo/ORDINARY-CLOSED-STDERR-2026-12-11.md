# Ordinary replacement with stderr closed

## Exact-source guest result

[Run 48838258456](https://github.com/burdettadam/darling/actions/runs/48838258456),
job `150170820034`, passed at root
`7295e9e2be742c9316957cf8c6c8af248597fc7c`, tree
`003cf88769c4aa72a25fa34dc5a83c77c69b9172`. Dependency preparation, exact recursive
sources, focused contracts, production core/fixture build and the fixed-VM gate
all passed. The job completed at `2026-12-11T18:17:19Z`.

All five cases completed in the required order: signed, unsigned refusal,
tampered refusal, ordinary replacement, and ordinary replacement with stderr
closed. The original replacement kept slot presence `[1,1,1]` at both Admit and
Confirm; the added case kept `[1,1,0]` at both. Its observed 179-byte stdout
matches the exact expected guest handshake, including `stderr_closed=1` after
the target's EBADF checks, SHA-256
`9ec04e989c8b3ccfde2b08f46010e3492d90c78a7cb70afad0344adf1ea650ba`.

Each replacement recorded two native exec events, capture generations 1/2,
one fresh replacement memory capture, held generation-2 Admit/Confirm samples,
successful phase-3 detach and restored signal masks. Child reaping, namespace
retirement, fixture removal and payload preservation passed. Restricted startup,
continuous quiescence, Mach observer retirement, selected fork, broad managed
exec, sudo and production selection remain unqualified.

| Actual encoded/raw boundary | Observed bytes | Existing/selected limit |
| --- | ---: | ---: |
| Compacted namespace before parent field | 251,638 | 256,000 |
| Returned namespace including parent field | 251,662 | Measured separately |
| Initial five-case result | 39,090 | 49,152 |
| Closed-stderr case | 10,672 | Included in aggregate |
| Closed-stderr actor stdout + stderr | 3,563 | 131,072 |
| Raw outer native report | 267,834 | 2,097,152 |

The namespace has 4,362 bytes of headroom under the unchanged producer cap and
also fits the unchanged 262,144-byte pipe limit. These are exact workflow size
measurements of the identified objects. The raw native report remains available
only as bounded workflow excerpts plus projections; missing body bytes are not
reconstructed. The observations qualify this bounded ordinary case, including
closed-slot preservation, without extending its declared scope.

The remaining sections preserve the implementation and source-preparation
record. This result was added in a documentation-only follow-up to the exact
tested source above; it does not supply a new runtime qualification.

## Implementation

This explicitly selected fixture extends the passing four-case ordinary cohort
with one live closed-slot case. It descends from the successful format-9 source
`9b3449ea4f628bfccfd6aeafe32a1d892fb540d9`; Server, XNU, dyld and Libc gitlinks,
production policies and private protocol versions are unchanged. The existing
signed, unsigned, tampered and three-pipe replacement cases remain mandatory.
No restricted startup or null repair is activated.

## Exact case and observations

The new core build option is `--ordinary-replacement-closed-stderr`, requiring
the original ordinary-replacement and composed path-query options. Binding
format 8 joins that flag to the exact caller/target source, compiler defines,
signed image and installation-authored 501:502/0755 target metadata. The target
supports its original mode plus exactly `replacement-post-closed-stderr` in
this profile. Unselected builds keep binding format 7 and their original modes.

The `ordinary-replacement-closed-stderr` case emits the original pre-exec
markers, waits for the E barrier, closes descriptor 2 and checks EBADF before
selected exec. The post-image must retain PID, exact argv/environment, all six
guest root IDs, empty supplementary groups and clear taint. It checks FIFO and
descriptor flags for stdin/stdout, and EBADF from both fstat and F_GETFD on
stderr. Its distinct POST marker precedes the unchanged X/EOF handshake.

Independent Admit and Confirm observations must both contain the original
stdin/stdout pipe identities and flags, with an all-zero absent slot-2 row.
The two complete slot vectors must be equal. Existing source, attempt, owner,
memory capture, native exec event, held sample, Confirm detach, signal-mask
restoration and cleanup checks remain required. The original ordinary case
still requires all three pipes. No arbitrary guest-selected mask is accepted.

This tests preserved absence through real selected exec. It does not report the
temporary descriptor numbers assigned by recvmsg, continuous table quiescence,
Mach observer retirement, restricted disposition or sudo compatibility.

## Receipt and timeout bounds

Only this explicit selection uses result format 10 and five cases. The modeled
five-case receipt is 39,119 bytes; two maximum 18-event observations require
41,077 bytes. Its aggregate limit is therefore 48 KiB, while original result
format 9 retains 32 KiB and initial-only profiles retain 24 KiB.

| Boundary | Limit / behavior |
| --- | --- |
| One guest stream | Existing 16 KiB |
| Combined actor stdout/stderr | Existing 128 KiB; new case records actual bytes after finish drains both streams |
| Five-case initial result | 48 KiB, selected format 10 only |
| Compacted authority namespace | Existing 250 KiB |
| Namespace child-to-parent message | Existing 256 KiB |
| Outer native/VM files | Existing 2 MiB |
| Workflow diagnostic read | Existing 1 MiB |

Workflow diagnostics measure the canonical aggregate, each case, and namespace
before/after the parent's `namespace_reaped` addition separately from raw native
file bytes. Missing evidence stays unknown. These projections are bounded
diagnostics, not a substitute for validator success or a recovered raw receipt.

One added case contributes exactly 240 seconds to the selected investigation
ceilings. Its namespace budget is 1295 seconds with a selected ceiling of 1380;
old namespace ceilings 900/1140 and all default budgets remain unchanged.

## Validation at source preparation

All 72 initial Mach-O contract controls pass, preserving the previous 67 and
adding profile, case/layout, marker and size-bound controls. VM contracts report
56 passes and one existing local skip because this executor's native loader is
not root-owned. Twenty-three C fixture compile/selector controls pass. These
local checks do not qualify the new guest behavior: the exact-source five-case
VM gate is required. The passing base run is
[48830290120](https://github.com/burdettadam/darling/actions/runs/48830290120).

All fixtures are authored here from existing shared mechanisms and ordinary
POSIX close/fstat/fcntl/exec expectations; no external implementation is copied.
Unchanged sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run. Production
selection stays off, and restricted/selected-fork work remains separate.
