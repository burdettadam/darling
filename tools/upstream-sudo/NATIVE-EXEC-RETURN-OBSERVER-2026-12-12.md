# Native exec-return observer — 2026-12-12

**The native returning-error observation prerequisite is implemented and its focused hosted controls passed.** The nineteen native tests completed in 0.477 seconds. Guest Checkout/Bind/cancellation integration remains the next increment. Production activation and the full sudo qualification result are unchanged.

## Changes

Tested root [`ae2256c4bc196b1b58dec0719fd9dff4be129f8d`](https://github.com/burdettadam/darling/commit/ae2256c4bc196b1b58dec0719fd9dff4be129f8d) contains three separable commits:

| Commit | Change |
| --- | --- |
| [`c427135`](https://github.com/burdettadam/darling/commit/c427135efc99023a5d7e0c1d2b88ad6056ef206c) | Opt-in bounded native syscall-return observation |
| [`aec8aa8`](https://github.com/burdettadam/darling/commit/aec8aa8b6d7a7d2534ccc92e7ce581222af58f6e) | Five real native child controls, preserving the previous fourteen |
| [`ae2256c`](https://github.com/burdettadam/darling/commit/ae2256c4bc196b1b58dec0719fd9dff4be129f8d) | Five-minute overall limit for the existing standalone native job |

Server remains pinned to `e1617b0d73f5555f4084c2c467c0c982d7bf5485`. No production source, guest API, authority policy or Server gitlink changed.

`NativeExecObserver` now accepts `observe_exec_returns=True`. A caller arms one window with `arm_exec_return(...)` while holding a validated native generation. The observer uses kernel syscall information to pair the first subsequent native x86-64 `execve` entry with its actual configured error return; the default expected error is `E2BIG`. One initial unpaired exit can synchronize observation but cannot supply evidence.

Each window permits at most five seconds and 128 ptrace stops. A monotonic timerfd, exposed through epoll to the existing waiter, also wakes an idle or stopped child observation. The deadline is checked after reading syscall metadata and before accepting it. Successful pairing returns to ordinary continuation. Wrong errors, unexpected successful exec, incomplete ordering, unsupported ABI, timeout and abort cannot supply a successful return receipt.

The separate `exec_return_receipt()` records task, source, generation, ABI, syscall and actual entry/exit-stop metadata. Existing receipt formats remain unchanged. The observer decodes no instruction pointer, stack pointer or argument values, performs no tracee memory access or GET/SETREGS, and writes no tracee state. It follows the public Linux [ptrace](https://man7.org/linux/man-pages/man2/ptrace.2.html), [timerfd](https://man7.org/linux/man-pages/man2/timerfd_create.2.html) and [epoll](https://man7.org/linux/man-pages/man7/epoll.7.html) contracts.

## Focused validation

[Run 49058600260](https://github.com/burdettadam/darling/actions/runs/49058600260), attempt 1, succeeded at the exact tested root. Its [native job](https://github.com/burdettadam/darling/actions/runs/49058600260/job/150904587113) ran all **19 tests in 0.477 seconds**, with no skipped controls. This is unittest execution time, excluding workflow setup and checkout. The test step retains its three-minute limit; the overall job limit is five minutes. The long managed-exec VM workflow was skipped.

The five new controls establish:

- A real oversized-argument `E2BIG` return, preserved queued `SIGUSR1` and userspace `SIGTRAP`, group-stop/continuation handling, an armed held sample, continued native-child execution, and a fresh successful exec with the existing capture/detach sequence.
- Rejection of real `ENOENT` when `E2BIG` is expected.
- Rejection of successful exec as a substitute for a returning error.
- A deadline wake while the child is idle, with no successful pair receipt.
- Owned-child retirement and signal-mask restoration after explicit abort, without a pair receipt.

All fourteen preceding test method bodies remain unchanged. The held-sample control does not require one specific interrupt-stop subtype; a racing event stop is valid. Detailed receipt fields are checked by the native tests; their individual runtime receipt bodies are not retained separately from the complete job log.

Local Python syntax and whitespace checks passed. The same new positive control against the exact preceding observer fails at its unsupported opt-in API, before tracing; this is a feature-absence baseline, not native execution evidence. A separate local capability attempt reached ptrace and was denied by the workspace. Those attempts remain recorded. No VM build or full validation matrix was run in this increment.

## Next increment and limits

Wire the new return observation into the existing guest fixture: selected Checkout and successful Bind, actual native `E2BIG`, exact-attempt `exec_cancel` acknowledgement, continued predecessor use, then a distinct successful replacement. The current native control does not establish those guest transaction joins, committed-credential preservation, saved-ID timing or privileged recovery.

The earlier [native capture-refusal milestone](NATIVE-REPLACEMENT-CAPTURE-REFUSAL-2026-12-12.md) remains accepted within its recorded scope. Production sealing, production activation and restricted startup remain **OFF**. Full unchanged sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run** across the historical candidate-18 gates.

Provenance: AI-assisted implementation and review using existing project source and public Linux contracts. No restricted material was used.
