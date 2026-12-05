# Authenticated read-only descriptor transport

4 December 2026, America/Denver. This continues the verified native Server
startup at root `af0820ee6b8c23e14b4151053bc3fafdf51e6c95` and server
`6cea720693d667e5ec55ab7be7a8c2b06beb0db1`. The implementation and focused
local controls are complete; the actual Server/VM execution gate is pending.
**Unchanged upstream sudo remains NOT_QUALIFIED.**

## Implemented boundary

Three generated internal RPCs expose selected transport status, absolute-path
read-only open, and positional read. Paths contain 1–4,095 bytes and no embedded
NUL. A read requests at most 4,096 bytes with an explicit offset. Open returns
the recorded guest kind, UID, GID, mode, size, link count and content revision;
native pipe metadata is never substituted for the guest tuple.

The existing authenticated Process/Thread and selected startup attachment are
required for every operation. A successful open retains the existing filesystem
object and description in that Process's table. The client receives only the
write end of an inert anonymous pipe. An SCM_RIGHTS copy of that real descriptor
identifies the retained entry on a later read; numeric descriptor values and
caller-supplied identity fields are not lookup authority.

Native duplicates and queued descriptors retain the same lease. Final writer
closure retires the entry through the existing Server monitor. Process death
and completed image retirement release the reader even if another process
retains a writer. Retirement occurs outside Process locks, with its monitor
storage reserved before registration. Fork reservations reuse the same small
kernel-pipe identity/lifetime helper.

The shared generator supports bounded inline bytes, initializes padding and
unused tails, validates exact envelopes before registry changes or descriptor
extraction, and publishes outputs only after validating a successful reply.
Received descriptors remain owned through dispatch and delivery failures. The
real Server inbox derives its capacities from generated call storage. Storage
unions keep those capacities constant expressions without recursive macro
expansion; existing call numbers and individual wire layouts are preserved.

Selected Composefs startup continues to refuse both native and Mach-O exec
checkout and fork inheritance. A native alias's CLOEXEC flag does not promise
guest exec inheritance. The status RPC advertises only the three implemented
private capabilities; public Darwin file wrappers remain inactive.

## Focused verification

| Control | Result |
| --- | --- |
| Generator schema and existing ABI | 9 tests passed |
| Generated client transport | 160 checks passed |
| Actual handlers and generated reply ownership | 66 checks passed |
| Production MessageQueue | 13 checks passed |
| Dispatcher validation ordering | 24 checks passed |
| Process filesystem and lease lifetime | 314 checks passed |
| Exec attempts | 154 checks passed |
| Monitor registration | 38 checks passed |
| Inert pipe identity and lifetime | 20 checks passed |
| Existing fork reservation / completion, UBSan | 28 / 37 checks passed |
| Root native evidence / recovery contracts | 14 / 23 tests passed |

The complete generated-protocol suite also passes AddressSanitizer and
UndefinedBehaviorSanitizer. LeakSanitizer cannot execute under this local
executor's ptrace environment; its refused attempt is preserved, and the
successful instrumented run explicitly disables leak detection. Descriptor
inventory and final-close assertions remain enabled.

The [local evidence index](local-evidence/readonly-descriptor-transport-2026-12-04/README.md)
preserves the earlier incomplete protocol attempts, the oversized generated
macro compilation failure, the queue fixture's incorrect `send` overload, the
initial missing image-publisher test path and the sanitizer environment refusal.
The corresponding corrections are verified by the focused runs above.

## Native acceptance gate

The existing Linux 7.3 profile builds the production Server and the native ELF
fixture from the same committed source and compiler settings. The fixture now
uses actual generated status/open/read RPCs on the real authenticated listener.
It must demonstrate metadata and byte results, alias and queued-reference
lifetime, final-close and Process-death retirement, foreign Process refusal,
credential-drop retained reads, saved-ID fresh open, and refusal of unsupported
exec checkout. All sixteen earlier startup cases and seven joins remain required.

The recovery verifier requires both the new native observations and the actual
compiled transport sources/headers. Historical startup evidence cannot qualify
the new transport. Only the frozen validator from the executed commit determines
whether its transport observations are required.

The next public-facing join is the Darwin descriptor wrapper route. It must
deliberately handle unsupported operations and preserve ownership without
passing a private backing descriptor to the guest. Sequential reads, guest
fork/exec descriptor inheritance, launchd/Mach-O execution, Darwin set-ID exec
and unchanged sudo still need their own implementation and qualification.
The full guest ledger remains **9 passed / 10 failed / 5 not run**. Production
selection stays disabled, and mutable SQLite records remain separate work.

## Provenance

This component builds on the existing Darling Process, credential, filesystem,
RPC, fork-reservation and monitor abstractions and native Linux pipe/Unix-socket
contracts. Tests exercise ordinary native kernel objects and project-owned
implementations. No Apple binary inspection or restricted source was used.
