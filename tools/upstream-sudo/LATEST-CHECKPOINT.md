# Latest sudo development checkpoint

**The v38 pathname feature batch is complete, and tests and CI are now explicitly
authorized. Local component validation is complete with two groups of native
checks still failing at local permission boundaries. Full production build and
fixed-VM CI are pending. Restricted startup and production activation remain
OFF. Unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read [native pathname work and validation](NATIVE-PATH-WORK-2026-12-11.md) for
implementation, local results, fixture fixes and remaining limits. The complete
preceding checkpoint is preserved in
[native-work history](CHECKPOINT-HISTORY-THROUGH-NATIVE-WORK.md). All earlier
history and failed-run evidence remain intact.

## Current source

Use `work/sudo-managed-exec` on the user's forks. This root increment descends
from `13c4c9605fd93778185dba7f3ddf1e6d336d6dd5` and pins Server
`1c6647912fa64a82baa906473628a1242d72cab9` (tree
`c4c53ebf057912d9777e0c94cc95689f585e7caa`). XNU remains
`96b5c80398cfea7bf3055ef350c2bbe5cfdf0393`; dyld and lowercase Libc are unchanged.

Controlled retirement now reaches retained authority and resolver pathname
operations, including the owned executable-preparation worker's path selection.
Stopped operations preserve caller outputs and retain concrete native errors.
The previously untested lifecycle and native-work changes now have focused host
coverage; stale fixtures have been repaired without discarding their failures.

## Evidence boundary

The full managed-exec pipeline is required against this source. It includes the
unchanged native observer and XNU memory checks that return EPERM on the local
host, plus the production core build and Linux 7.3 VM lifecycle cases. Until a
new terminal result is recorded, the last validated runtime remains
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).

The latest user request supersedes the earlier no-tests/no-CI pause. Continue
through CI, fix demonstrated failures, and record exact source/result bindings.
Keep restricted activation off and retain the existing sudo qualification ledger.
