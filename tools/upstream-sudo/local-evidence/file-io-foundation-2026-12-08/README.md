# File I/O foundation evidence

8 December 2026. These files retain compact functional receipts with their own
exact source pins. The active cohort is listed in
[the current checkpoint](../../LATEST-CHECKPOINT.md).

`local-controls.json` preserves the original composed native controls at root
`0942914` and XNU `ac8017f`. `host-layout-correction.json` separately binds the
later harness correction to root `d56f177` and XNU `76621b5`.
The two local memory-related suites retain the same failed
labels and order as their unchanged baselines; their counts are not reported as
fully passing. Detailed original working logs remain separately retained.

`first-workflow-failure.json` preserves the host-wrapper compilation failure.
`second-workflow-failure.json` records the corrected hosted run: native controls
and full builds passed, but the actual Server fixture failed before counted
delivery and the signed guest case did not run. The independent memory experiment
completed separately and does not qualify actual Server delivery.

`reporting-correction.json` binds the two-file host-reporting correction to
`25b23df`, its focused local validation and replay of the same failed receipts.
It leaves the actual runtime result failed and records no new hosted execution.

Local results do not substitute for the source-bound runtime result. These runs
do not rerun unchanged sudo or activate general public file I/O.
