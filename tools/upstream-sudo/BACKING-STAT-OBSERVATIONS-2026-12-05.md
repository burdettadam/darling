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

Completed focused hosted native controls: existing authority tests now compare
against actual retained backing objects, including hard-link aliases, literal
symlink/directory observations, rename/unlink/name reuse, and unchanged
outputs on authority refusal/poison. Existing shared-description and Process
publication suites provide regression coverage. No full core or VM rebuild,
no production activation and no claim of a qualified guest stat ABI.

## Hosted native result

[Run 47571045959](https://github.com/burdettadam/darling/actions/runs/47571045959), attempt 1, job
`145833697469`, completed at root `4c8941bdd83710922b1f5660b368e9c71c7419a4`, tree `c90f77c72fffccd4750b9d5bfff87641be31304e`.
All job steps succeeded. The exact Server gitlink was materialized and checked
before and after testing; XNU was not materialized or compiled for this run.

| Suite | Passed |
| --- | --- |
| Shared description | 282/282 |
| Process publication | 394/394 |
| Filesystem records | 83/83 |
| Account production-body | 2/2 |
| Authority actual-native | 127/127 |
| Accumulated path bounds | 30/30 |
| Independent resume (separate child result) | 1/1 |

The new controls compare actual backing observations across aliases, literal
symlink/directory status, rename, unlink and replacement. The existing
foreign/poison refusal controls also check observation output preservation.
The [verification receipt](local-evidence/backing-stat-observations-2026-12-05/hosted-attempt-1/verification.json)
and [decoded job log](local-evidence/backing-stat-observations-2026-12-05/hosted-attempt-1/job.log)
retain the actual output and tested source identities. This is native
component coverage; no Composefs VM or full guest execution occurred.

## Next metadata decision

The public projection must define guest timestamp/creation-time and block
semantics, stable logical device/inode values and representability for both
Darwin stat layouts. Keep stat, statfs and getattrlist consistent with one
identity policy; do not introduce independent synthetic IDs in each wrapper.
The existing XNU guest_mount_statfs_fd helper already aligns its native fsid
device component with the held object's st_dev. This existing contract should
be considered when selecting the managed projection, without treating native
ownership, inode or device numbers as record authority.
