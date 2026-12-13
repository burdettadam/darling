# Latest sudo development checkpoint

**The native exec-return observer prerequisite is implemented and the focused hosted job passed all nineteen controls; unittest reported 0.477 seconds.** Guest Checkout/Bind/cancellation integration is next. Production activation and restricted startup remain **OFF**. Full unchanged sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run** across the historical candidate-18 gates.

Read the [native return-observer record](NATIVE-EXEC-RETURN-OBSERVER-2026-12-12.md) for implementation, checks and limits. The preceding [native capture-refusal record](NATIVE-REPLACEMENT-CAPTURE-REFUSAL-2026-12-12.md) and [retained Process consumer record](RETAINED-PROCESS-CONSUMERS-2026-12-12.md) remain unchanged. All twelve inventoried typed Process consumers use retained submission.

## Source and behavior

[Tested root `ae2256c4bc196b1b58dec0719fd9dff4be129f8d`](https://github.com/burdettadam/darling/commit/ae2256c4bc196b1b58dec0719fd9dff4be129f8d) retains Server `e1617b0d73f5555f4084c2c467c0c982d7bf5485`. This reporting update is separate from that tested commit. The three implementation commits change only the native observer, its tests and its existing standalone workflow.

An opt-in window, armed in a held validated generation, observes the first subsequent native x86-64 `execve` entry and its actual expected error return. It is bounded to five seconds and 128 stops. A timer also wakes the supervisor when the child is idle. Successful pairing resumes ordinary continuation. Existing default modes and receipt formats remain unchanged; the separate return receipt leaves guest transaction qualification false.

## Short-cycle validation

[Run 49058600260](https://github.com/burdettadam/darling/actions/runs/49058600260), attempt 1, passed all **19 native controls**, including **five new controls**, with no skips. The recorded **0.477 seconds** is unittest time, excluding workflow setup and checkout. The job is capped at five minutes, with a three-minute test step. The long managed-exec VM job was skipped.

The positive control observes real `E2BIG`, preserves signals and a group stop, exercises an armed held sample, continues the native child and completes a fresh exec. Negative controls reject wrong errno, successful-exec substitution, idle timeout and abort. All fourteen earlier test method bodies remain unchanged. The held-sample test does not force a particular interrupt-stop subtype. Individual runtime return-receipt bodies are checked by the tests but are not retained separately from the complete job log.

Local syntax checks passed. The old observer rejects the new control's unsupported API; a separate local tracing attempt was denied by the workspace. These local attempts establish no native kernel behavior. The focused hosted job supplies the native execution evidence. No VM build or full qualification rerun was performed.

## Next work

Join the native return observation to actual guest Checkout/Bind, matched `exec_cancel`, continued predecessor state and a fresh replacement. Saved-ID timing, privileged recovery and full sudo acceptance remain separate gates. Keep production sealing and activation off and continue with focused checks for changed paths.

Provenance: AI-assisted work using existing project source and public Linux contracts; no restricted material was used.
