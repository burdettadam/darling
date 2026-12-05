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
