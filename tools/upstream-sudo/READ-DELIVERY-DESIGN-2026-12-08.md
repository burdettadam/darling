# Retained address-space delivery candidate

8 December 2026. **Design and bounded native feasibility work only.** Public
managed reads remain disabled. This does not qualify unchanged sudo or select a
production memory provider.

## Decision to investigate

Use a Server-owned `/proc/<pid>/mem` descriptor captured for an authenticated
image, with an independently established **no permission override** policy, as
the next bounded native delivery candidate. Keep that descriptor for the image
lifetime; do not reopen `mem` for each read. The Linux kernel stores the selected
address space on the open memory file. A retained process directory identifies
the process, but opening `mem` through it after exec selects the replacement
address space. These are different lifetimes.

The existing `process_vm_writev(numeric_pid, ...)` path does not establish this
image binding. A pidfd alone does not bind an address space. A check after a copy
cannot undo delivered bytes. The prepared shared-description accounting already
provides the other half of the operation: a bounded accepted count and an
allocation-free cursor commit.

## Required capture and delivery contract

1. Capture the proc directory from a trusted native-child lifetime while the
   child is held before guest entry. Bind it to the existing Process and native
   lifetime owner. A numeric PID supplied by a guest is not authority. The
   owned-child probe uses its own fork and a readiness barrier; it does not
   establish Darling's production capture protocol.
2. Open and retain `mem` at that image's trusted registration boundary. Record
   the exact Process/image epoch with the descriptor. Later exec requires a new
   authenticated capture; an old descriptor must never be substituted or
   refreshed following an error. Unsupported fork/exec remains refused.
3. Independently establish that the chosen kernel/provider cannot force writes
   through read-only or inaccessible destination pages. Linux documents
   `proc_mem.force_override=never`; the default depends on kernel configuration.
   Do not change the host setting, infer it from a kernel version, trust a
   caller's assertion, or silently accept the default. The optional isolated VM
   experiment binds its requested boot parameter, observed command line,
   kernel artifacts and observed negative permission controls.
4. Prepare all owning state, result storage and completion machinery before
   delivery. Retain the image owner, authenticated admission and shared open
   description independently of the caller's suspendable Server stack. Perform
   the final admission check before irreversible delivery.
5. Keep the description operation serialized while writing from a retained,
   immutable Server buffer through the captured memory descriptor. Preserve
   the actual native count. The accepted amount must equal delivered bytes;
   positive short delivery is progress. An inaccessible first destination is a
   memory fault, not file EOF. Native `EIO` from a failed memory address must be
   distinguished from data-read errors before mapping it to the guest result.
6. Once bytes have been delivered, accept and commit that count without a later
   admission check that could discard the progress. A retired caller may lose
   the reply, but cannot undo the shared offset. Do not retry the operation
   automatically. Delivery completion and cursor publication need one owner
   that survives interruption, Thread retirement and lost replies.

## Go/no-go conditions

| Condition | Required evidence |
| --- | --- |
| Exact target | Authenticated capture uses an existing native lifetime; no guest-selected PID, proc directory or memory FD. |
| Exact image | Old memory FD cannot deliver into a replacement image, including reuse of the same virtual address; no per-operation reopening. |
| Destination permissions | Read-only and `PROT_NONE` ranges remain unchanged; an accessible prefix produces its actual short count. |
| Native count | Complete, zero-length, partial, wholly invalid and exited-image outcomes are distinguished; a zero native memory transfer is never mistaken for source-file EOF. |
| Irrevocable progress | Actual delivery is joined to the existing prepared cursor transaction; cancellation, lost replies and caller-stack retirement cannot roll it back. |
| General mappings | Resolve special-VMA behavior before general activation; the initial probe covers ordinary private anonymous mappings only. |

**An explicit no-force setting is necessary but not yet a complete general
copyout proof.** Linux's remote-memory implementation can use a VMA-specific
access callback after ordinary page acquisition fails. Its mapping support and
permission contract must be resolved without racing a separate maps scan.
Anonymous-page success cannot qualify arbitrary device mappings. Source-buffer
ownership must also exclude concurrent unmapping or protection changes: a local
source fault after earlier remote writes can otherwise obscure prior progress.

## Smallest executable experiment

[`retained-memory/probe.c`](retained-memory/probe.c) creates one owned child,
captures its proc directory and memory FD while it waits, and measures ordinary
anonymous-memory writes. It checks full and partial writes, protected and
unmapped destinations, a replacement image at the same address, and process
exit. It records the kernel release and raw counts/errors. It changes no
credentials, kernel settings, installed runtime or unrelated process.

Exit zero means only this bounded anonymous-memory profile was compatible.
Exit two means a meaningful provider limitation, including permission override.
Exit one means fixture/setup failure. Every result keeps `runtime_qualified`
false. Run it with the adjacent Python driver for bounded execution and a
source-bound JSON receipt. The driver does not launch privileged tests or CI.

### Measured local result and prepared VM profile

The [final-source local receipt](local-evidence/retained-memory-2026-12-08/proc-default-final-source.json)
records successful strict compilation and exit 2 (`provider_limitation`) on
Linux 6.18.64. Actual real/effective/saved UID and GID were all 1000, with no
supplementary groups. Image binding, same-address exec and post-exit controls
passed. Destination permissions failed: the boundary write delivered 16 bytes
instead of 8, and both inaccessible and read-only destinations accepted 8 bytes.
The unmapped destination returned `EIO`. The earlier
[original receipt](local-evidence/retained-memory-2026-12-08/proc-default.json)
is preserved unchanged with its earlier source hash.

The optional `--retained-memory-probe` profile for the signed Linux 7.3 VM uses
input format 6, preserving historical profile formats and boot arguments. It
binds the source and static PIE executable, appends the explicit
`proc_mem.force_override=never` parameter only to that disposable VM, checks the
complete observed command line, and runs the fixture as ordinary UID/GID 1001
with no supplementary groups. The raw observation, native return status and
before/after executable hashes are carried in `retained_memory_probe` inside
`guest-report.json` and the verified host `report.json`.

Only passing counts, permissions, image and exit controls may set
`retained_memory_anonymous_qualified=true`. The embedded `runtime_qualified`
and `special_vma_qualified` fields remain false. Preparation and local contract
checks are not a result from that VM; the hosted execution is still required.

After the native profile passes on an explicitly bound provider, the smallest
production increment is a typed image-memory owner plus counted delivery, kept
separate from `Process::writeMemory`'s existing Boolean callers. Join it to a
single bounded private sequential read before considering public routing. This
sequence does not authorize production capture from arbitrary running guests.

## Alternatives and first sudo witness

Passing authorized immutable read-only data descriptors to the guest would let
Linux own copyout, offsets and cancellation. It is attractive reuse, but changes
the current capability contract: an exported FD can be read or mapped without
subsequent Server admission and cannot implement existing authority withdrawal.
It also needs an authenticated open-description identity and import/inheritance
contract. Treat it as a separate architecture decision, not an inert-lease
substitution. Mutable data descriptors additionally bypass revision accounting.

Tracing/stopping every native thread or adding a kernel/FUSE transport introduces
new lifecycle and deployment responsibilities. Neither is a smaller established
join than the conditional retained-memory experiment. Client-reported delivery
receipts and a numeric-PID copy followed by revalidation remain unsuitable.

The first unchanged-sudo entry/policy-access profile can be bounded to absolute
paths and the existing sealed initial image seam. It still needs the real CLI
dependency closure, trusted executable metadata driving genuine guest set-ID
entry, and the actual public open/read operations used by sudo. Starting the
caller with effective root or using the old shim would not establish that
transition. Executing a command adds fork/exec and descriptor inheritance;
password authentication and session writes remain later independent evidence.

## Primary sources and provenance

- [Linux v7.3 proc memory implementation](https://github.com/torvalds/linux/blob/v7.3/fs/proc/base.c): open-file address-space lifetime, native count/error behavior and permission-override selection.
- [Linux v7.3 remote memory access](https://github.com/torvalds/linux/blob/v7.3/mm/memory.c): ordinary page acquisition and special-VMA fallback.
- [Linux proc documentation](https://docs.kernel.org/7.2/filesystems/proc.html): retained proc descriptors do not retarget a reused PID.
- [Kernel command-line contract](https://docs.kernel.org/admin-guide/kernel-parameters.html): `proc_mem.force_override` settings and configuration-dependent default.
- [Existing prepared accounting](SEQUENTIAL-READ-ACCOUNTING-2026-12-05.md) and the inspected Darling Server/XNU source.

Implementation is independently written from public interfaces. No Linux kernel
code is copied into Darling, and no restricted Apple material is used. The
capture/commit sequence above is an engineering proposal, not a claim of tested
Darwin behavior.
