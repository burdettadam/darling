# Namespace protocol diagnostics — 13 December 2026

## Status

Source change: [root 5901b5b](https://github.com/burdettadam/darling/commit/5901b5b28c2005936f71d9e9006dae15e2f7ce56), Server remains `c5d9d6ae7bf27841139fe92b677a23d32d63535f`. Production privilege activation is OFF. **No completed returning-exec guest transaction has been demonstrated.**

## Original failure retained

[GitHub run 49170728349](https://github.com/burdettadam/darling/actions/runs/49170728349) was pinned to root `43a8fcdafc325327fc65f997edb95405c9f385ba`. Its focused controls, production core, Server startup fixture build, and both native message tests passed. The VM subsequently failed with `ValueError: ordinary actor closed its protocol early`, before an accepted initial Mach-O case result was retained. The enclosing host report noted incomplete native cleanup; that was a consequence of the failed namespace result, not proof of a distinct runtime fault. The VM did not qualify the earlier reply-boundary correction or the requested return/cancel/retry sequence.

The result originates from the parent reading a namespace supervisor pipe that reached EOF before a complete JSON record. In the previous `erofs-backing/native.py` isolated-child wrapper, a `BaseException` caused immediate exit code 1 without any diagnostic record. The parent consumed the pipe before checking the child's exit status. Thus the retained message does **not** establish whether the child failed while producing a result, exceeded a bound, or terminated for another reason. No semantic runtime correction is justified from that message alone.

## Implementation and bounded evidence

The updated isolated-child wrapper attempts to send one bounded, nonqualifying `namespace-child-exception` record on a Python exception, then exits nonzero. Error text is ASCII-escaped and length-bound; transport/send failure still causes nonzero exit. If the child dies without a complete record, the parent waits for and reaps its exact child and reports its actual exit or signal status instead of replacing it with a generic early EOF. A normal successful child follows the existing record/exit-zero route. Failed child status and explicit failure frames always refuse qualification.

The short, source-pinned [host run 49178330695](https://github.com/burdettadam/darling/actions/runs/49178330695) passed **19/19 native observer tests** and **3/3 new error transport tests**, including a real forked child and pipe. It used the free GitHub-hosted runner and did not build a Darling guest or VM. The native test lane retains the five-minute overall cap and the new failure-transport test has its own 30-second process deadline. The returning-exec profile now runs the new test during preflight. This is component evidence only.

## Next acceptance step

Use one targeted diagnostic guest profile when appropriate, capture its underlying child error (or exact signal exit), and fix that specific failure before retrying the unchanged returning-exec acceptance gate. Preserve historical failed runs, full qualification checks, and the separation between ordinary guest execution and privileged set-ID work. Do not expand or relax privilege admission based on the diagnostic change. Avoid the full three-profile CI matrix.

No upstream PR, paid infrastructure, cache, or artifact upload was introduced in this increment.
