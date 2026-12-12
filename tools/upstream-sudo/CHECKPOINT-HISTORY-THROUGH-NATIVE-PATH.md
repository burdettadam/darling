# Latest sudo development checkpoint

**The v38 feature batch and focused local validation are complete. The first full
CI run passed all 26 focused commands and the production core build, then found
a stale execution context in the native Server test fixture. That fixture is
corrected and a new full CI run is required. Restricted startup and production
activation remain OFF. Unmodified sudo remains NOT_QUALIFIED: 9 passed / 10
failed / 5 not run.**

Read [the implementation report](NATIVE-PATH-WORK-2026-12-11.md) and
[full validation and fixture correction](NATIVE-PATH-VALIDATION-2026-12-11.md).
The preceding test-pause checkpoint remains intact in
[native-work history](CHECKPOINT-HISTORY-THROUGH-NATIVE-WORK.md). The latest user
request explicitly supersedes that pause and authorizes tests, CI and fixes.

## Current source

Use `work/sudo-managed-exec` on the user's forks. This correction descends from
root `37787b8b5a1f044e8b15f93e15e9b702f9efa7bf` and pins Server
`54900977c63ea58450a88b7c497735f05289cbb6`, tree
`527c8f4a05a222ce8aba275c51c6384266dcf9aa`. XNU remains
`96b5c80398cfea7bf3055ef350c2bbe5cfdf0393`; dyld and lowercase Libc are unchanged.

The Server correction changes only its counted-read fixture and an actual
microthread regression. Work now enters through the exact registered client
Thread, preserving real worker accounting and existing assertions. Production
provenance checks and execution deadlines remain unchanged. The root runner also
projects bounded actor stderr into failure diagnostics without changing verdicts.

## Evidence boundary

[Run 48893499737](https://github.com/burdettadam/darling/actions/runs/48893499737)
failed before the initial Mach-O cases. Its passing host/build stages and full
failure evidence remain preserved. The corrected fixture passed syntax compilation;
the provenance regression and bounded-diagnostic control also passed locally.
A new full CI result is required before claiming this runtime validated.

Until that result is recorded, the last validated runtime remains root
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).
Continue through the new full CI run, fix demonstrated failures, and bind the
terminal results to exact source revisions. Keep the sudo qualification ledger
and restricted-activation state unchanged.
