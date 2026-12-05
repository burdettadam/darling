# Dormant managed open admission — 5 December 2026

This slice does not activate public file routing or qualify sudo. It advances an
independent open prerequisite while the sequential-delivery lifetime boundary
remains unresolved.

The selected XNU source is [`a9ff6f5b3cff55c3fa5a00c8c63e382f8d109432`](https://github.com/burdettadam/darling-xnu/commit/a9ff6f5b3cff55c3fa5a00c8c63e382f8d109432),
parent `ccbd9d44206c66caae9cace748a7f132de9d311c`. The matching Server remains
`04d080d0b3844bab07d86b6eb70f68fc33d05cdf`. The new helper accepts only an already-selected absolute
regular-file path and the private flag subset `O_RDONLY | O_CLOEXEC`, optionally
`O_NOFOLLOW`. Unknown/unsupported flags are terminal before guest copying or
RPC. It delegates guest-string capture, symlink policy and managed lease
adoption to the existing adapter. It then applies the existing
`nofile_limit_exceeded` to the actual received CLOEXEC descriptor before
publishing the operand or metadata. On limit refusal it closes that unpublished
alias and returns negative Linux `EMFILE`; the Server's normal lease retirement
still applies. It does not promise immediate rollback of Server admission.

No public open/read wrappers, descriptor inheritance, held acknowledgment path
or production-selection guard changes. Ordinary open without CLOEXEC, directory
and relative routing, devices, mutation flags and complete guest stat remain
unqualified. The close-on-exec requirement is a private admission policy,
not a claim about Darwin's ordinary open contract.

## Sequential delivery dependency

The earlier Server accounting accepts a bounded count under its description lock.
It cannot yet be connected to arbitrary remote memory delivery: Linux 7.3's
[process_vm implementation](https://github.com/torvalds/linux/blob/v7.3/mm/process_vm_access.c)
still uses numeric PID lookup and rejects nonzero flags; the
[pidfd-targeted proposal](https://lists.openwall.net/linux-kernel/2026/06/02/966)
does not establish availability on the selected kernel. A pidfd alone also
does not pin an exec image's address space. No numeric-PID fallback or change
to the held acknowledgment dependency is authorized by this slice.

## Validation

Pending focused hosted native controls using the existing pathname workflow.
Previous native baseline: 39 memory and 131 adapter checks passed at their
original source. New checks exercise supported and refused flags, private
publication, actual received CLOEXEC descriptor identity, nofile refusal and
cleanup, malformed provider and copy failures. The limit query uses an explicit
host fixture seam; this is not an actual guest RLIMIT test or public open ABI.
No complete guest/runtime qualification is claimed. The old results remain
preserved. The selected helper reuses Darling's existing nofile/flag definitions
and the public [open(2) contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html);
no restricted implementation or Apple binaries informed this change.
