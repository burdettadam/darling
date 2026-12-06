# Private regular-file stat delivery

6 December 2026. XNU `61c7b2a60d11dd5430e0da333dc0befebc78bf93`, focused test root `137356e8b67932643f75dfc18e8480ba6a03be7a`.

## Implementation

The private `readonly_guest_stat` helper obtains one existing regular-file
metadata tuple from the authenticated read-only descriptor adapter. It projects
the tuple to a complete local legacy or wide Darwin stat object with the existing
checked converter, then invokes the existing counted self-process copyout once.
Source or conversion refusals precede copyout. Negative native copy errors are
returned unchanged; a short positive transfer returns EFAULT without retry or
rollback of the written prefix. Reserved fields/padding remain zero. Birth-time
absence is represented by the documented wide-layout zero, not a fabricated
ctime. There is no public syscall caller or native fallback in this helper.

## Validation

[Hosted run 47677146221](https://github.com/burdettadam/darling/actions/runs/47677146221),
job 146169474230, completed successfully against the pinned test root above.
All 39 counted-memory, 190 adapter and 32 projection/delivery assertions passed,
with zero failures. The new delivery checks cover both layouts, unavailable birth
time, source and conversion refusal without copying, inaccessible memory, an
actual short guard-page transfer and the unchanged unwritten suffix.

The delivery fixture supplies a controlled metadata source and calls the real
production projector and counted Linux memory primitive. Existing native RPC
coverage remains separate. The composed root adopts the tested XNU descendant;
this does not requalify the complete Composefs/Server VM profile on the changed
root. The last successful mounted profile is run 47667281830 at its original
source. No Mach-O guest, public stat syscall, sequential guest delivery,
production selection, general installation, managed exec or sudo qualification
is asserted.

## Next gate

Qualify the existing authenticated metadata adapter, projection and guest
copyout together using the actual selected Mach-O provider; then integrate
public descriptor/path/volume APIs as a coherent set, without exposing inert
transport descriptors or weakening existing authority boundaries.
