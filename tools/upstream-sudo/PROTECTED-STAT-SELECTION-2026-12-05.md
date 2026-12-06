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

## Verified focused native results

[Run 47610642111](https://github.com/burdettadam/darling/actions/runs/47610642111) passed at exact
root `5984edd1c672473adbe6bba8ca7b802241aa1574`, tree `71990cae0db8364d0db25fe5bb2f1f34709fc5df`, Server `a6a931ac067edfd62706b9a4e71578edbe7be962`, job
`145959289871`. All four suites succeeded: 18 installer publication tests,
59 strict selection controls, 25 typed owner controls and 18 startup
filesystem controls. Both selected tracked worktrees were verified
unchanged. XNU was not materialized by this workflow.

The [evidence directory](local-evidence/protected-stat-selection-2026-12-05/)
retains the full decoded job log, run metadata and source-bound receipt.
The ordinary publisher uses its non-admitted development kind. The selection
suite exercises strict parsing and native-root refusal, not successful
privileged admission. The typed owner suite uses an explicit model capture and
authority; the actual startup suite covers legacy and refusal paths. A positive
protected Composefs format-2 transaction, complete namespace collision
avoidance, actual selected guest stat and unchanged sudo remain unqualified.

Next: run the real native protected selected-image profile with the new
record and check consistent metadata through the authenticated provider.
Before public activation, complete the guest device namespace policy;
do not treat a numeric device choice as a reservation or a collision proof.
