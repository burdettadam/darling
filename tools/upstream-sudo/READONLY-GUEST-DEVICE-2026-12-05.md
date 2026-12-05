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
as its reporting device. A future startup join must choose and reserve a
device without collision with native-visible devices before creating the
PathContext. This slice does not introduce a registry, change mount options
or qualify a namespace allocator. It does not assign a default or hard-code
a production device. Record keys remain the sole object authority.

Guest timestamp, birth-time, allocation, flags and generation policy are
still separate; the previous backing observations are not automatically
converted into guest values. The checked XNU stat projector is unchanged
and continues to refuse missing groups. A complete projected tuple and
public layout/provider qualification remain necessary. Sequential delivery,
cancellation, held acknowledgment, managed exec and production activation
remain unchanged. No upstream PR or paid infrastructure is used.

## Validation

Pending focused hosted native validation: actual authority records, aliases,
assignment lifetime, exact resume, foreign/refused outputs, and the existing
typed published-generation fixture joining Process path status, descriptor
status and volume-root status. Existing shared-description, Process, records,
account and path-bound suites run against the exact candidate.
The typed published-generation fixture is native development evidence,
not a mounted Composefs or Mach-O guest profile.
