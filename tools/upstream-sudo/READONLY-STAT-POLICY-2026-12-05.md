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

Completed independent native Server and XNU workflows on the same selected root.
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

## Verified native results

Both workflows passed at exact root `1abdb804ec697ad1c06049f7c035c65e735cf68d`, tree `aa0d9d20c93ce5be7b1752cfce1fe3eb7a8d8f4e`.

- [Server run 47588345453](https://github.com/burdettadam/darling/actions/runs/47588345453),
  job `145888583341`: 294/294 shared descriptions, 394/394 Process,
  141/141 authority, 83/83 records, 2/2 account, 30/30 path-bound and 1/1
  independent resume. The actual installed-object path and descriptor produce
  the shared tuple in both native handle profiles. The independent held-object
  statx observation, missing birth, explicit policy and publication controls pass.
- [XNU run 47588345510](https://github.com/burdettadam/darling/actions/runs/47588345510),
  job `145888583299`: 39/39 memory, 172/172 dormant adapter and 24/24
  recorded-stat projection controls. The matching shared Server declaration is
  compiled by the converter fixture; no actual guest ABI is exercised.

[Evidence directory](local-evidence/readonly-stat-policy-2026-12-05/) contains
the full decoded job logs, workflow metadata and exact-source verification
receipts. All tracked sources remained unchanged during the runs. This does
not establish a serialized RPC, startup policy selection, namespace collision
avoidance, per-object authored flags/generation, full guest stat or sudo.
