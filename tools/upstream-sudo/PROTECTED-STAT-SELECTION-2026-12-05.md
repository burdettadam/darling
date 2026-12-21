# Protected startup reporting selection

Selected Server candidate `a6a931ac067edfd62706b9a4e71578edbe7be962`. The existing protected selection.json
gains strict format 2, with four explicit reporting fields: positive signed
32-bit guest device, backing-observation source, uint32 flags and generation.
The original format 1 remains valid and unassigned. Format 2 preserves
guest_activation=false, the exact helper/image/manifest/volume/launcher
binding and all existing protection checks.

The coordinator retains the scalar policy with the protected request,
revalidates the original protected node graph, and copies the policy to its
completed startup owner only after the native capture/drop succeeds. The
existing consuming immutable authority construction applies the device and
policy before publishing the authority or issuing PathContext references.
A failed join preserves the generation owner and destination. No native
identity or privileges change, and no backing descriptor is added.

The device remains installer-authored; no allocator or persistent registry
was introduced. Protected Composefs startup now validates it against currently
visible native mount devices and holds an exclusive nsfs reservation for the
mount namespace. This is one protected reporting authority per namespace, not
a multi-volume allocator, and it does not prevent unrelated future native mount
operations from introducing a collision. See
[GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md](GUEST-DEVICE-NAMESPACE-RESERVATION-2026-12-06.md).

The positive protected format-2 transaction now reaches the actual immutable
authority and authenticated regular-file stat provider in the native
Composefs/Server VM. This is not Mach-O guest execution or public stat routing;
the public stat ABI and volume/path operations remain dormant. No upstream PRs,
paid infrastructure, caches, or artifact uploads.

## Verified focused native results

[Run 47610642111](https://github.com/burdettadam/darling/actions/runs/47610642111) passed at exact
root `5984edd1c672473adbe6bba8ca7b802241aa1574`, tree `71990cae0db8364d0db25fe5bb2f1f34709fc5df`, Server `a6a931ac067edfd62706b9a4e71578edbe7be962`, job
`145959289871`. All four suites succeeded: 18 installer publication tests,
59 strict selection controls, 25 typed owner controls and 18 startup
filesystem controls. Both selected tracked worktrees were verified
unchanged. XNU was not materialized by this workflow.

The [evidence directory](local-evidence/protected-stat-selection-2026-12-05/)
retains the original focused run's decoded log, metadata and source-bound
receipt. The ordinary publisher uses its non-admitted development kind. The
selection suite exercises strict parsing and native-root refusal, not
successful privileged admission. The typed owner suite uses an explicit model
capture and authority; the original startup suite covers legacy and refusal
paths.

## Protected selected-image integration

[Run 47667281830](https://github.com/burdettadam/darling/actions/runs/47667281830)
passed with the protected format-2 selection joined to the actual Composefs
authority and native Server startup. The run passed all workflow steps, 15
startup lifecycle cases and 371 actual Server assertions. The Server returned
the selected regular file's metadata through the authenticated stat RPC:
device 301, inode 11, UID/GID 999:888, mode 0000, size 42, blocks 8, flags 0
and generation 57. Birth time remained explicitly unavailable. The native
client is ELF; this does not qualify the Mach-O guest provider or public stat
ABI.

Namespace collision checking and reservation are now partially qualified,
with the future-mount and multi-volume limits recorded in the linked namespace
reservation report. Public stat/statfs/getattrlist, unchanged sudo and
production activation remain unqualified.
