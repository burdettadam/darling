# Latest sudo development checkpoint

**Native-context ownership and memory-query retirement are implemented and pass
focused local validation. The combined full CI run is pending. Restricted
startup and production activation remain OFF. Unmodified sudo remains
NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read [the implementation and validation record](NATIVE-CONTEXT-LIFETIME-2026-12-11.md).
The preceding pathname checkpoint is preserved in
[native-path history](CHECKPOINT-HISTORY-THROUGH-NATIVE-PATH.md). The user's request
authorizes tests, CI and fixes after the earlier feature-only batches.

## Current source

Use `work/sudo-managed-exec` on the user's forks. This increment descends from
root `77d9e17b63f5c8a4cda299a6782270b7173a0808` and pins Server
`1bacd53d69356612dcfc8a8407ea151855fd7e27`, tree
`8f760db7f2ea2cca5fc55ad64d40c1d70be8a65c`. XNU remains
`96b5c80398cfea7bf3055ef350c2bbe5cfdf0393`; dyld and Libc pins are unchanged.

Each registered native Task/Thread now retains its exact C++ callback owner
through disposal, independently of which context is currently selected. Prepared
entries cover original, replacement and staged candidate contexts. Memory-region
and residency work consistently distinguishes explicit requests from lifecycle
retirement while retaining authoritative image checks.

## Evidence boundary

The expanded exec controls pass 192/192; nine new ownership assertions fail
against the preceding source. The memory-query controls pass 36/36; ten explicit
request cases fail against the preceding source. Existing assertions remain.
Affected lifecycle, registration, scheduler and kernel-work controls also pass.
The address/undefined sanitizer exec run passes 192/192; no leak scan is claimed.
Independent source review found no blocking issue in the integrated scope.

The last full validated runtime is root
`77d9e17b63f5c8a4cda299a6782270b7173a0808`, Server
`54900977c63ea58450a88b7c497735f05289cbb6`, in
[run 48898823353](https://github.com/burdettadam/darling/actions/runs/48898823353).
All 26 focused commands, the production core build and all five guest cases
passed for that exact cohort. Its preceding failed run is retained in
[the pathname validation record](NATIVE-PATH-VALIDATION-2026-12-11.md).

The new source requires the same combined CI lane before claiming its guest
regression validated. This change does not establish final native destruction,
all-predecessor-work completion, Mach/exception observer retirement or reset,
traced-guest execution, continuous descriptor authority, privilege transitions,
selected fork or full sudo/plugin execution.
