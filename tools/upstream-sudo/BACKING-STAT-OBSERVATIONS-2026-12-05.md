# Backing stat observations — 5 December 2026

The selected Server source is [`56bceac4c46a0218f8792f8ddc2ff2d6e184ac0a`](https://github.com/burdettadam/darlingserver/commit/56bceac4c46a0218f8792f8ddc2ff2d6e184ac0a),
on `work/sudo-backing-stat-observations`, parent
`04d080d0b3844bab07d86b6eb70f68fc33d05cdf`. XNU remains `a9ff6f5b3cff55c3fa5a00c8c63e382f8d109432`.

The existing authority status path already samples `fstat` on the retained or
verified reopened object. The new internal optional backing observation
preserves native atime, mtime and ctime (seconds and nanoseconds), allocated
512-byte blocks and preferred I/O block size from that same sample. Actual
successful authority status populates it; default/synthetic statuses do not.
No extra syscall, pathname lookup, metadata store, wire field or authorization
decision is added. The existing opaque object key, explicit guest metadata
and logical link count remain authoritative and distinct from native facts.
Refused operations still leave outputs unchanged.

These are backing observations, not guest timestamps or guest allocation
semantics. In particular record-only changes may not change backing ctime;
compressed storage may account for blocks differently. No guest device/inode
mapping, creation timestamp or file flags are fabricated. A public stat
projection must choose and validate these sources explicitly, including
the guest timestamp policy, stable device/inode mapping, representability
and both ABI layouts. No guest layout, public stat wrapper, managed read
routing, privilege boundary or held acknowledgment path changes.

The mechanism reuses the public Linux [fstat(2)](https://man7.org/linux/man-pages/man2/stat.2.html)
and [stat structure contract](https://man7.org/linux/man-pages/man3/stat.3type.html).
[statx(2)](https://man7.org/linux/man-pages/man2/statx.2.html) supports a separate
birth-time availability mask; no birth time is inferred from ctime here.
No external implementation code or restricted Apple material is used.

## Validation

Pending focused hosted native controls: existing authority tests now compare
against actual retained backing objects, including hard-link aliases, literal
symlink/directory observations, rename/unlink/name reuse, and unchanged
outputs on authority refusal/poison. Existing shared-description and Process
publication suites provide regression coverage. No full core or VM rebuild,
no production activation and no claim of a qualified guest stat ABI.
