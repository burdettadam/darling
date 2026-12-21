# Protected guest-device namespace reservation

6 December 2026. Selected Server `de22a83a06fa0a8159acbbce9ce5a450889bd2ac`,
root `36c47122b4a94293704b7c61cef22e33d96bd756`, and XNU
`c8a8e2ba315c7420d62d1ca58a2e7f717c877de6`.

## Contract

Protected selection format 2 supplies an explicit positive signed 32-bit guest
device. The installer remains the source of that value; this change does not
allocate a device, infer it from the backing filesystem, or persist a device
registry.

Before publishing a protected immutable authority, Server now:

1. Reads the current mount namespace's `/proc/self/mountinfo` using bounded
   input (4 MiB and 8,192 entries).
2. Parses each mount's major:minor device field and rejects a guest device
   matching any currently visible native mount device.
3. Opens `/proc/self/ns/mnt`, verifies nsfs, and takes a nonblocking exclusive
   `flock`.
4. Retains that close-on-exec namespace descriptor in the shared
   `AuthorityState` for the protected authority lifetime.
5. Releases the reservation on confirmed authority close. Process termination
   also releases the kernel-owned lock.

A second protected reporting authority in the same mount namespace is refused
with `EBUSY`. The lock is shared by copies of the same authority and is not
reopened or re-assigned after first-reference publication.

## Explicit limits

- This is one protected Composefs reporting authority per mount namespace,
  not a multi-volume device allocator. A future multi-volume design must
  introduce a coherent per-device reservation/namespace policy rather than
  dropping the current exclusion.
- Collision detection is against mounts visible at authority construction.
  The lock excludes another protected authority, but does not prevent an
  unrelated native mount operation from later introducing a colliding device.
  The mount manager must preserve/revalidate the device invariant across
  future mount changes before public stat/statfs activation.
- The device remains reporting identity only. It is not authorization, a
  persistent object key, or a substitute for the canonical read-only object
  ordinal.
- Public `stat`, `statfs`, `getattrlist`, and Darwin descriptor routing
  remain dormant. No production activation or sudo qualification follows.

## Verification

[Composefs authority run 47667281830](https://github.com/burdettadam/darling/actions/runs/47667281830)
passed on the exact source selection above.

- All workflow steps passed, including protected selection, parser/owner
  handoff, VM contracts, authority and actual Server startup.
- All 15 protected startup lifecycle cases completed.
- The normal and namespace-pin cases each observed exactly one retained nsfs
  reservation descriptor in addition to the existing startup ownership set.
- The tests checked descriptor identity, close-on-exec, namespace identity,
  exclusion of a second lock attempt, and release after the final authority
  closes.
- The actual native Server startup passed 371 assertions. All seven startup
  and authority component joins were true.
- The authenticated regular-file stat RPC returned the selected image's
  explicit guest device/inode, owner, mode, size, blocks, flags and generation.
  Its birth-time availability remained absent (`present=31`); no creation
  timestamp was fabricated.

This is source-bound native Linux 7.3/Composefs/Server evidence. The client is
native ELF, not a Mach-O guest. Public Darwin stat ABI execution, public file
routing, future mount-change collision prevention, fork/exec inheritance,
launchd and unchanged upstream sudo remain unqualified.
