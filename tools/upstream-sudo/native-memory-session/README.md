# Native supervisor memory session control

Build `native-memory-session-test` in the existing native `server-startup`
adapter configured with `DARLING_INITIAL_MACHO_FIXTURE=ON`. Run it only in the
isolated Linux VM as the native supervisor, with
`proc_mem.force_override=never` and the selected scope-2 tracing policy.

```sh
native-memory-session-test SOURCE EXPECTED_SHA256 [CASE]
```

The source is independently selected before launch and prepared by the existing
`SupervisorInitialImage` factory. The native target receives an alias of the
same sealed object. The service enrolls an ordinary UID/GID 1001 caller, server
and target, creates its observer and serves paired initial and replacement
captures. The listener and pre-exec release stay with the native service.

Cases are `standards` (default), `retry`, `queued-exec`, `cancel` and
`resume-fail`. They check actual target progress between Admit and Confirm,
send backpressure, same-loader re-exec, cancellation and failed continuation
after a published response. Native prerequisites missing on a host return 77.

The native target checks snapshot ownership and memory/descriptor operations;
it does not execute the Mach-O contents. This is protocol evidence. It does
not qualify an installed supervisor, Darling native-worker integration,
authenticated upstream sudo or restricted credential activation.
