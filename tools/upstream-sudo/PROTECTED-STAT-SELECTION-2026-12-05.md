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

The device is explicitly authored, **not** allocated or reserved by this
slice. No assertion of namespace-wide uniqueness, per-object flags or
public metadata semantics is made. Public stat routing remains disabled.
Positive protected Composefs startup and actual guest transport still
require the separate native guest profile. The focused ordinary native
workflow exercises the producer, strict parser, model owner transfer, and
actual startup/legacy refusal and ownership controls. No upstream PRs,
paid infrastructure, caches, or artifact uploads.

Validation pending.
