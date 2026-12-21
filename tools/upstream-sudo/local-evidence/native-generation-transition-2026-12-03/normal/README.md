# Normal integration: native generation transition

The first composed attempt passed on 3 December 2026 (America/Denver).
The frozen local root implementation is
`8796b888b383b125b1add12600174655b153940d`, tree
`c9427fe2b7243dcc3a83bcdf3585162dee550c67`, with published server
`c15daa9ecc1c68585e2d0b6bb12a99bf3494d020`. Its parent is the published
metadata checkpoint `6dba5be2353725c06bd8a6310c7b7d68d2636399`.
The final root publication adds only reports and this compact evidence.

The explicit normal configure passed in 26.799 seconds. Six selected test
registrations were confirmed. The actual `darlingserver` and
`dserver_protected_generation_test` targets built in 29.312 seconds. Exactly
five selected CTests passed in 9.016 seconds: native generation transition,
protected generation, startup protected generation, command manual metadata,
and host certificate metadata. Certificate resource tests were registered;
their previously completed producer tests were not repeated in this lane.

`receipt.json` binds the full command arguments, original output files, selected
source/provider revisions, toolchain, generated Git revision, and built artifacts.
All 136 initialized selected providers were exact and clean before and after;
Swift, WebKit, Metal and iokitd remain outside the selected provider scope.
The runner reused the existing CLI/x86_64/Release Clang 19 configuration with
Swift and Metal disabled, used two jobs, and kept the configured 3 GiB reserve.
The build is incremental on this existing normal build directory.

The six output/receipt files are byte-for-byte copies from the one execution.
`run-focused.py` is the actual runner, included for command and scope provenance;
it uses this workspace's absolute paths and is not a portable test harness.
`COMMITTED-FILES.json` lists this package's bytes. No stdout was reconstructed,
trimmed, or replaced. Final report/evidence edits do not retag the built binary:
its generated revision remains bound to the frozen implementation above.

This run covers normal compilation and focused local behavior. The transaction
uses an explicit native-state model; the actual reader tests use an ordinary
native account. There was no successful native-root capture/permanent-drop
qualification, full CLI install, whole-image census, guest run, production
activation, historical log validation, AWS instance or hosted workflow.
Unchanged upstream sudo remains NOT_QUALIFIED.
