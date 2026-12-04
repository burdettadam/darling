# Server upstream merge: focused local evidence

This package records the final local server merge and its focused verification.
It contains exact final invocation receipts, actual captured final stdout,
the two runner scripts used, and final source SHA-256 hashes in `aggregate.json`.
No source snapshots or historical log archives are included. Empty syntax stdout
files are intentional; the corresponding receipt records exit zero.

## Frozen local source

- Commit: `575f86d92c70617214d5920ea60d602664c394b6`
- Tree: `7249f918a374ef0420988bb80af158522c19f02a`
- First parent: `9b4815e1d9508415a6ea0ae09f876661cb4a3915`
- Second parent: `36ca2097a522915409b871af976c695dca2bcde0`
- Worktree: `/workspace/scratch/79e0bb195ad2/server-main-merge`
- Original final evidence directory: `/workspace/scratch/79e0bb195ad2/server-merge-evidence`

The final source hashes identify the frozen merge tree. They are not per-run
snapshots of every intermediate candidate. The root publication checkpoint
records the corresponding published commit and integrated submodule tuple.
All paths embedded in the exact command receipts identify the original local
environment; reproducing elsewhere requires equivalent paths or an explicit
path adaptation.

## Final results

All eleven focused configurations exited zero:

- Blocking offload with one worker and with multiple workers: result/exception
  return, eight prepared-admission allocation failures, accepted completion and
  wake with allocation denied, interruption, complete discarded Work/result/
  exception retirement, unrelated replacement suspension, forced stack-address
  reuse, and inline execution with interrupts disabled.
- Microthread migration: seven migration scenarios, suspension-lock host
  handoff, and stale-continuation replacement.
- Registry publication: 88 checks, zero failures.
- Process construction/fork ownership and Call fork/check-in registration.
- Process region lookup, including native PROCMAP_QUERY holes and text fallback.
- Log stream exception handling unit test; this is not historical log validation.
- Existing StackPool cache controls: six cache/guard configurations.
- IOSurface registry controls.
- Managed exec attempts and source ownership: 147 checks, zero failures.

Four actual translation units (`thread.cpp`, `process.cpp`, `call.cpp`, and
`iosurface.cpp`) passed syntax compilation using flags from the normal build.
This is compile evidence, not a claim that these invocations linked a full
native target. Root integration results are recorded separately.

## Review findings and corrected attempts

The first failed output files were overwritten by later invocations of the
same focused runner. They are not available here or claimed to survive as
original scratch logs. No reconstructed failed logs have been substituted.
The observed failures and corrections were:

1. Initial generic-host links could not find the installed Clang 19 ASan runtime
   archives. Final generic controls used UBSan trap mode instead.
2. The microthread fixture initially could not find the new blocking-work header
   through its include search path. Its include now uses the actual header's
   relative path; production include behavior was unchanged.
3. The existing microthread host-handoff control reported `FAIL host handshake
   completes`. Cleanup was reacquiring the Thread lock after releasing the
   suspension gate. `drainAndUnlock` now takes retirement ownership under the
   existing lock, unlocks and destroys captures in an ordinary helper, then
   releases the gate without reacquiring that lock. Final migration and both
   offload configurations passed after this correction.
4. Independent review found that stale completion could retire a replacement
   wait at the same reused stack address. Completion now retires its exact Work
   identity; the forced-reuse regression passed. This was a review finding,
   not an archived observed failing test run.

The final identity and lock-handoff corrections were independently reviewed.
No extra tests were run to assemble this package.

## Scope and limits

The recorded compiler is the normal local Clang 19 installation. `SANITIZE`
in a receipt is an environment setting, not proof that every driver applies
it. Generic `run-host.sh` cases use UBSan trap mode where supported. Blocking
offload and microthread migration deliberately use their unsanitized stack-
switching compile paths. The exec-attempt driver and normal-TU syntax checks
use their own normal compiler paths. No ASan execution is claimed.

The offload allocation sweep starts after both work queues are initialized;
it covers prepared admission, completion and wake, not native worker bootstrap.
The forced stack-address reuse is supplied by a StackPool fixture model, not
native StackPool failure injection. Held native StackPool and libkqueue drafts
were not imported. No guest runs, historical acceptance/log replay, or new
protected-generation activation were performed for this evidence.
