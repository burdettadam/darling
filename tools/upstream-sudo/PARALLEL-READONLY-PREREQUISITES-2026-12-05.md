# Parallel readonly prerequisites — 5 December 2026

Both changes remain dormant; public routing and unchanged sudo are unqualified.

- Server: [`64dd31278ead816afef83c889e5c1e6f25672b08`](https://github.com/burdettadam/darlingserver/commit/64dd31278ead816afef83c889e5c1e6f25672b08).
  The internal status record derives a nonzero one-based ordinal from the
  validated sorted read-only record set. Aliases share a key and ordinal.
  The ordinal is not a guest inode, is meaningful only within the exact
  canonical set and volume/generation domain, and is absent for mutable
  graphs. This avoids a new table or truncated-key collision. No device
  assignment or remount stability is implied; public stat, statfs and
  getattrlist still require a consistent policy and ABI projection.
- XNU: [`ea33f12e284b11a80495b9bced918747c53e7d95`](https://github.com/burdettadam/darling-xnu/commit/ea33f12e284b11a80495b9bced918747c53e7d95).
  The dormant positional vector helper captures up to 16 guest iovecs before
  one bounded read-at RPC, refuses incomplete capture or aggregate >4096
  bytes, shares scalar reply validation, and delivers through existing counted
  copyout. It stops on a short or failed copy, returns any delivered positive
  prefix, and does not change the shared offset. No public vector or
  cancellation contract is activated. The limits are private adapter limits,
  not Darwin IOV_MAX. The public Apple readv contract and existing XNU
  iovec declarations inform this slice.

Native validation uses two independent short workflow runs, selecting the
exact joined gitlinks. The authority suite uses ordinary read-only development
records and actual handles; it does not exercise the mounted Composefs profile.
The XNU fixture uses actual Linux memory operations with controlled RPC
responses. No full Mach-O/VM build, no paid runners, caches or artifact uploads.
Sequential delivery still requires reliable native target/image lifetime
and irrevocable cursor completion; no numeric-PID fallback, held acknowledgment
change, or public activation is introduced.

## Verified parallel results

Both workflows completed on the exact joined root `0aa1c0df0068d47518d33ea496fd1e8c59604c2a`,
tree `3f1cae7c58ea3b08225bd9fa7f0d8c8be0c318af`, with unchanged selected source worktrees.

- [Server run 47580386272](https://github.com/burdettadam/darling/actions/runs/47580386272):
  132/132 authority controls (five added), 282/282 descriptions, 394/394
  Process, 83/83 records, 2/2 account and 30/30 path bounds. An independent
  resume child result was also successful. Real hard aliases and exact
  read-only record-set resume preserve their ordinal; mutable records do
  not publish one. The mounted Composefs profile was not executed.
- [XNU run 47580388418](https://github.com/burdettadam/darling/actions/runs/47580388418):
  39/39 memory and 172/172 adapter controls (15 added). Native memory
  transfers exercise vector snapshot, short copy, refusal, zero count, EOF
  and cursor preservation with the controlled RPC peer.

Evidence is retained under
[local-evidence/parallel-readonly-prerequisites-2026-12-05/](local-evidence/parallel-readonly-prerequisites-2026-12-05/).
No public routing, complete guest stat, sequential delivery, managed exec,
inheritance or unchanged sudo is qualified. The ordinal policy is deliberately
limited to the exact canonical set; a managed device registry and durable
cross-generation identity policy are not implied.
