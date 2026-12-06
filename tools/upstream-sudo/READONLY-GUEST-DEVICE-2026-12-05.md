# Shared read-only guest device and object reporting identity

5 December 2026. Selected Server candidate [`a11f30a2c02ccb5746e94988071a1d699af54f6d`](https://github.com/burdettadam/darlingserver/commit/a11f30a2c02ccb5746e94988071a1d699af54f6d),
on `work/sudo-readonly-guest-device-identity`; unchanged XNU `b0d3a1ddac51b385d4db54188b3d3bf49b6c8029`.

The existing authority status record now optionally publishes one reporting
pair: an explicitly assigned signed 32-bit device and the validated nonzero
read-only object ordinal. The device is owned by the existing shared
AuthorityState, not by a path wrapper, descriptor, calling Process, native
inode, or an independent identity table. The trusted internal caller must
assign a nonzero device before the first retained reference is issued, and
must ensure uniqueness in its guest namespace. Repeated assignment of the
same value is idempotent; a different value is refused. Retiring references
cannot reopen the assignment boundary. Mutable authorities cannot be bound.
A newly constructed or resumed authority starts unassigned; the device is
not persisted or inferred from a backing filesystem. Identical canonical
key sets with an explicit identical assignment preserve their object pair
within that exact domain.

The existing authority status operation remains responsible for the recorded
key, ownership, mode, link count, native size and backing observations. The
path resolver and development Process path/descriptor status consumers already
use it, so all three views share the reporting pair without new routing logic.
The pair is intended for st_dev / the volume fsid device component and object
file IDs, not authorization or proof of a persistent identity. No public
stat, statfs, getattrlist or new RPC is activated.

## Design boundaries

Linux OverlayFS can report different native device/inode combinations within
one overlay mount, depending on its layers and configuration. See
[Linux OverlayFS documentation](https://docs.kernel.org/filesystems/overlayfs.html#overlay-objects).
The selected managed volume therefore does not use per-object native st_dev
as its reporting device. Protected format-2 startup now consumes the
installer-authored device, rejects a collision with currently visible native
mount devices, and holds an exclusive nsfs reservation for the mount namespace
before publishing the immutable authority. It does not introduce an allocator,
persistent registry, default device or mount-option change. See
[GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md](GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md).

This reservation permits one protected reporting authority per mount
namespace. It excludes another protected authority but does not stop unrelated
native mount operations from later introducing a collision. Multiple managed
volumes and future mount-change coordination remain open. Record keys remain
the sole object authority.

Guest timestamp, birth-time, allocation, flags and generation policy are
still separate; the previous backing observations are not automatically
converted into guest values. The checked XNU stat projector is unchanged
and continues to refuse missing groups. A complete projected tuple and
public layout/provider qualification remain necessary. Sequential delivery,
cancellation, held acknowledgment, managed exec and production activation
remain unchanged. No upstream PR or paid infrastructure is used.

## Validation

Completed focused hosted native validation: actual authority records, aliases,
assignment lifetime, exact resume, foreign/refused outputs, and the existing
typed published-generation fixture joining Process path status, descriptor
status and volume-root status. Existing shared-description, Process, records,
account and path-bound suites run against the exact candidate.
The typed published-generation fixture is native development evidence,
not a mounted Composefs or Mach-O guest profile. The later protected startup
and actual Server integration is recorded separately in
[GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md](GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md)
and [run 47667281830](https://github.com/burdettadam/darling/actions/runs/47667281830).

## Verified native result

[Run 47582815916](https://github.com/burdettadam/darling/actions/runs/47582815916), attempt 1,
job `145870956247`, passed at root `037fca281e0a5d4005c112d94c557bd2a02831e2`, tree `261cff2ae1332eae102a6f106d6c00681bb8694a`.
The exact selected Server source and clean source worktrees were verified.
The native suites passed 286/286 descriptions (four added checks across the
two typed generation profiles), 394/394 Process, 138/138 authority (six added),
83/83 records, 2/2 account, 30/30 path bounds and the 1/1 independent resume
child result. The typed installed-generation checks agree on one device across
path, descriptor and root, and refuse reassignment. Hard-link aliases, explicit
resume assignment, mutable rejection and the first-reference freeze passed.
[Verification receipt](local-evidence/readonly-guest-device-2026-12-05/hosted-attempt-1/verification.json)
and [decoded job log](local-evidence/readonly-guest-device-2026-12-05/hosted-attempt-1/job.log)
preserve the observed results. XNU was not compiled by this workflow.
No public stat/statfs/getattrlist routing, multi-volume device allocation or
Mach-O guest qualification occurred. The native selected-image metadata RPC
and protected namespace reservation are qualified only within the bounds of
the later run documented above.
