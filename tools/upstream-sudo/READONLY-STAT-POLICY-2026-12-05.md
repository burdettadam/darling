# Explicit read-only guest stat reporting policy

5 December 2026. Selected Server [`fcd41f7a2ef888e2ded5378f82f7fceb2cfe02c4`](https://github.com/burdettadam/darlingserver/commit/fcd41f7a2ef888e2ded5378f82f7fceb2cfe02c4)
and XNU [`45ada55580f5c40162c4add9109e18d418dce6be`](https://github.com/burdettadam/darling-xnu/commit/45ada55580f5c40162c4add9109e18d418dce6be).

## Scope and decisions

The existing read-only authority can now bind an explicit reporting policy with
its device before first reference issuance. The caller deliberately selects
backing timestamps and allocated blocks for this bounded profile, and supplies
file flags and generation as explicit reporting values. There is no default
policy, no inference of flags from read-only status or generation from content
revision, and no claim that backing timestamps/allocation describe every Darwin
filesystem. Mutable authorities remain excluded. An identical assignment is
idempotent; a new or changed assignment after issuance refuses. Device-only
bindings remain valid but cannot later acquire policy after first issuance.

When the policy is selected, the existing held-object fstat remains authoritative
for its native observations and a descriptor-based statx query requests only
STATX_BTIME. The optional creation time is populated only when the returned mask
reports availability; failures retain their native error, and no ctime fallback
is used. The extra query is not an atomic snapshot with fstat. Existing status
and I/O callers are not failed by missing optional birth time.

The private C++ recordedRegularStat projection converts the existing record,
logical identity and explicitly selected policy to the same C-compatible tuple
consumed by the checked XNU legacy/wide stat converter. There is one shared
declaration in darlingserver/recorded-regular-stat.h. It is not a serialized RPC
layout or an authorization token. Missing policy/identity refuses; absent birth
time leaves its availability bit clear, so the wide converter refuses it. No
native owner, backing inode or inert pipe metadata replaces guest authority.

Provenance: Linux [statx(2)](https://man7.org/linux/man-pages/man2/statx.2.html)
defines descriptor-based AT_EMPTY_PATH and the returned availability mask.
The existing pinned public Darwin stat declarations and projector remain the
layout/width source. No additional dependency or restricted implementation is used.

## Validation

Pending independent native Server and XNU workflows on the same selected root.
Server controls exercise the actual typed published-generation path and open
descriptor, policy freeze, explicit missing birth, the real held object's native
birth availability and output preservation. XNU controls compile the converter
with the exact shared header; native fixture results do not execute the complete
guest, the Composefs VM, or the full SDK.

## Remaining work

The production startup selector still needs a collision-free device assignment
and a protected, explicit metadata reporting policy. No installation manifest
schema or default timestamp policy is added here. Current policy fields are
volume-wide, not per-object authored attributes. Public RPC transport and
stat/statfs/getattrlist integration, other object types, actual guest ABI,
sequential delivery and cancellation remain unqualified. No held acknowledgment
path, managed exec or production activation is changed. Sudo remains NOT_QUALIFIED.
