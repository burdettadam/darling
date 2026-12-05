# Shared read-only descriptions and dormant Darwin adapter

4 December 2026, America/Denver. This increment completes the shared read-only
description operations and implements the private Darwin-side adapter planned
after the [qualified transport milestone](COMPOSEFS-READONLY-TRANSPORT-2026-12-04.md).
Focused local controls, the combined actual native Server/VM execution and
frozen-source recovery all pass. The native run succeeded on its first attempt.
**Unchanged upstream sudo remains NOT_QUALIFIED.**

The root source candidate selects Server
`aeda684071f268654ea6877ef01f32ea3acfc3e0`, tree
`f223058175ee6c1183e87ced2372ffdd5795675c`, and XNU
`55a8753bc9a8580f121e6eab9ba9a444f536e9c6`, tree
`64a23f7091414cf6ce44520666e0ae8bc7045084`.
Both are published on the existing development branches in the user's forks.
[Run 47480654679](https://github.com/burdettadam/darling/actions/runs/47480654679),
attempt 1, job `145550527380`, executed root
`91e138a75a09ab671db775e60518f7a95e25ee99`, tree
`843dfde6a0842a1f0abe4ff648ceb14c657e36fe`. The native test branch retains that
exact executed source. This subsequent results publication does not change it.

## What changed

Five additive generated RPCs supply explicit classification, sequential read,
signed seek, recorded description status and shared file-status changes. The
existing 126 call schemas, numbers, individual wire layouts and prototypes are
preserved. Private protocol version 1 now advertises capabilities 255. Bounded
absolute regular read-only opens and reads of at most 4,096 bytes retain their
existing limits.

The operations use the existing Process-owned regular open description. Native
aliases therefore share its cursor and recorded flags; positional reads do not
move that cursor. A prepared operation holds the description lock, stages its
state change and rechecks Process, Thread, session, image and lease admission
before committing. Refused publication preserves state and caller outputs. Once
an operation commits, losing its reply does not undo it; the transport and
adapter do not automatically retry.

Classification first retains the actual native descriptor identity. An admitted
owned writer lease is managed. A non-FIFO object can explicitly be native.
Unknown, foreign, retired and reopened FIFO endpoints are terminal refusals.
This conservative boundary deliberately leaves ordinary pipe routing incomplete;
an error never licenses a native fallback.

The dormant XNU C adapter pins an operand with native `F_DUPFD_CLOEXEC`, performs
capability negotiation and explicit classification, and retains that same object
through dispatch. Its native result exposes the retained descriptor to its
caller, so descriptor-number replacement cannot redirect an admitted operation.
Managed reads, seek, status and flags delegate to the Server-owned description.
The adapter publishes the recorded guest tuple, not native pipe attributes.

Read-only open now requires an explicitly provided atomic close-on-exec receive
hook. Providers without it refuse before sending. The XNU provider uses
`MSG_CMSG_CLOEXEC` for this open while ordinary receives keep their existing
flags. The shared S2C receive body and the paused push-acknowledgment
implementation are unchanged. No public Darwin syscall wrapper invokes the
adapter, and no production selector is enabled.

## Actual adapter join and evidence boundary

The native Server fixture compiles the actual XNU adapter C source unchanged and
links it to the real generated RPC provider. It uses real authenticated
Process/Thread objects, actual SCM_RIGHTS descriptors and the selected filesystem.
It exercises the full private operation chain, descriptor replacement after
native acquisition, and terminal adapter refusals. The existing credential,
alias, final-close, Process-death, captured-startup and GC checks remain.

The format-2 read-only receipt requires all 30 observations: the 17 original
transport observations, ten shared-operation/classification observations, and
three actual-adapter observations. Its four public scopes remain false: Darwin
FD ABI, public sequential reads, guest-memory delivery and fork/exec inheritance.

The native build inventory recognizes only the exact generated include mapping
to the pinned XNU emulation headers. It records those bytes as tracked project
inputs and rejects a remapped or untracked source. Recovery requires both the
adapter C source and its header in the actual compiled closure before it can
report the new native adapter qualification. Historical native runs cannot
qualify this new join.

## Focused verification

| Control | Local result |
| --- | --- |
| Generator and preservation of existing RPC ABI | 11 tests passed |
| Generated bounded client | 282 checks passed |
| Missing atomic receive provider | 4 checks passed |
| Actual handlers and generated reply ownership | 131 checks passed |
| Actual MessageQueue | 24 checks passed |
| Dispatcher ordering | 24 checks passed |
| Process/filesystem lifecycle and shared operations | 346 checks passed |
| Existing open-description regression | 218 checks passed |
| Existing RPC regression | 148 checks passed |
| Actual XNU adapter with controlled peer | 65 checks passed |
| Root receipt / recovery contracts | 14 / 24 tests passed |
| Exact adapter include-mapping controls | 2 tests passed |

The final protocol suite passes AddressSanitizer and UndefinedBehaviorSanitizer
with leak detection explicitly disabled. The adapter's production source also
passed those controls with its preceding fixture; the final fixture additionally
aligns its FIFO refusal expectation with the conservative classifier and passes
normally. Do not describe that final fixture revision as sanitizer-executed.
LeakSanitizer's refusal under the local ptrace environment remains preserved.

The [local evidence index](local-evidence/readonly-description-operations-2026-12-04/README.md)
binds the original logs by byte length and SHA-256, including early failures and
their corrections. The full native build and its 29 build controls also pass
in the existing CI toolchain, as recorded below. Focused host evidence retains
its local scope; no result qualifies public guest descriptor semantics.

## Verified native execution

The actual native Server fixture passes **323 assertions**, including all
**30 read-only observations**. All **16 earlier startup cases** and **seven
component joins** pass through the host, VM, namespace and native receipts.
All 32 recorded same-UID sibling access denials remain valid. Required process,
descriptor and namespace cleanup, live/retired GC and stable-input checks pass.

The production Server and fixture each build from 40 Server sources; all 39
shared translation units retain identical effective compiler settings. The
actual XNU adapter is an additional native C static target. The observed native
build took 70.468 seconds. CI controls pass with no skips: 27 VM, 48 startup,
14 Server, 29 build, 11 dependency and 19 source-FD tests, followed by
71 coordinator and 18 startup-filesystem assertions.

Frozen-source recovery verifies **9,229 tracked source entries**, **840 compiled
project inputs**, 753 generated inputs and 567 system inputs. It checks the
exact committed adapter C source/header, generated transport and native fixture
provider against the compiler-observed closure. Independent review confirmed
the same source bindings and actual runtime observations.

The [verification receipt](local-evidence/readonly-description-operations-2026-12-04/native-attempt-1/verification.json)
has SHA-256
`995c69e7d4648d08888274c767cc7b2b35ed98f0c2ee19806c373ab7e9f4f85e`.
It reports native Server continuation, read-only descriptor transport and the
dormant adapter as validated. Public guest syscall/routing, Mach-O, launchd,
production-selection and fork/exec scopes remain false.

The [native evidence index](local-evidence/readonly-description-operations-2026-12-04/native-attempt-1/README.md)
preserves original receipts and independently checked lossless inventory/runtime
chunks. The completed job log was fetched once. No run was repeated, no binary
was downloaded or rebuilt during recovery, and the native fixture uses its
Linux RPC provider. This does not execute or qualify the XNU guest receive/S2C
provider.

## Remaining work toward installers and unchanged sudo

The [next milestone](READONLY-DESCRIPTOR-NEXT.md) is a coherent public guest
descriptor boundary and an owned Mach-O probe in the selected initial Process.
It needs complete Darwin metadata, open/path policy, fault-safe guest-memory and
cancellation behavior, ordinary-pipe routing, and deliberate handling of every
relevant descriptor operation. The selected startup path also needs a real
initial-image contract: its current vchroot-to-init exec transition is refused,
and an inert writer lease is not a loader image descriptor.

That guest probe would still leave fork/exec inheritance, writable installation
state and recovery, sudo's authentication/policy/PTY/command path, package cutover
and complete Apple development workflows to qualify. The full guest ledger
remains **9 passed / 10 failed / 5 not run**. These native improvements close
prerequisite gaps without changing that ledger or the sudo qualification.

## Provenance

Implementation follows the existing Darling filesystem, Process, generated RPC,
descriptor ownership and emulation layers and publicly documented native
descriptor/read/seek contracts. The XNU adapter's own README links its public
API references. No Apple binary inspection, restricted source or third-party
implementation copying was used. No new external dependency was introduced.
