# Native context ownership and memory-query retirement

## Scope

Server `1bacd53d69356612dcfc8a8407ea151855fd7e27`, tree
`8f760db7f2ea2cca5fc55ad64d40c1d70be8a65c`, contains this increment.

This increment continues from validated root
`77d9e17b63f5c8a4cda299a6782270b7173a0808` and Server
`54900977c63ea58450a88b7c497735f05289cbb6`. That cohort passed all 26 focused
commands, the production core build and the five ordered guest cases in
[run 48898823353](https://github.com/burdettadam/darling/actions/runs/48898823353).
Its first failed run and the subsequent fixture correction remain documented in
[the pathname validation record](NATIVE-PATH-VALIDATION-2026-12-11.md).

The new implementation keeps the C++ callback owner of each registered native
Task or Thread until that exact native object's disposal. Selecting a replacement
and completing an older native context are independent lifecycle events.
Registration storage is prepared before publication; staged candidates receive
their own registration. Disposal removes the matching registration without
allocation, updates the current-context fields only for the current native
object, and releases detached owners outside the Process or Thread lock.

The existing initial-context, registry, death and kernel-bootstrap ownership
paths remain in use. This does not wait for callbacks, mark unfinished work
complete, or change native observer policy. Capture work retains its prepared
candidate registrations across the existing offloaded wait.

Memory-region lookup, next-region traversal and residency now consistently use
the existing lifecycle-retirement filter. An explicit cancellation request
remains observable but does not independently refuse an otherwise current image
operation. Actual lifecycle retirement still prevents publication. The completed
work token exposes the same retirement-only predicate as the worker token.

## Validation

The memory-query controls execute the production mapping and smaps bodies against
real mappings. Ten explicit-request cases failed against the preceding source;
the corrected UBSan run passed all 36 controls, including unchanged mapping
fallback checks, actual-retirement refusals and output-preservation controls.
The new completion-token assertions also preserve observation of every request
reason while distinguishing lifecycle retirement.

The expanded exec suite passes all 192 checks. Running those same controls
against the preceding Server revision produces nine expected failures in the
new ownership cases, while preserving all 166 inherited assertions. The controls
exercise the actual replacement and disposal bodies with explicit native-service
seams: overlapping predecessor registrations, delayed candidate disposal,
current-context disposal before predecessors, exact identity matching, and
preparation allocation failures. Those seams do not claim actual kernel object
destruction or general callback completion.

The affected ordinary-lifetime, registration, scheduler, asynchronous-kernel
work and impersonation controls also pass locally. The existing full
managed-exec CI lane remains required for the combined production build and
five-case guest regression. Its result will be recorded against the exact
tested root and Server revisions; the previous successful run does not validate
the new implementation.

## First full run and fixture correction

[Run 48914217682](https://github.com/burdettadam/darling/actions/runs/48914217682),
job `150437005630`, attempt 1, tested root
`7ccf841e06d7b8ebf97933374360339bba02d29e` and the Server revision above. All
26 focused commands passed. The production build gate then found a missing
native-thread type alias in the microthread and kernel-cleanup fixture
configurations. The native-context owner member is shared by those fixtures,
while the alias had been declared only in the async and blocking configurations.
The following class declaration diagnostics were consequences of that error.
The guest stage did not run; diagnostics and cleanup completed successfully.

Server `8e068cbaeb20b9b93afa26ef470f20c783211c33`, tree
`f1d75ad0d10d88f9fce13dfbaf64f68244d4da76`, corrects the fixture declaration.
Production code and assertions are unchanged. The microthread compilation
failure was reproduced locally before the correction. Migration, cleanup in
both worker modes, and blocking-offload controls all pass afterward. The full
failed job log and local before/after evidence are retained separately.
The corrected cohort still requires its full build and guest run.

## Remaining boundary

The ownership mechanism does not seal all accepted work, interrupt native
syscalls, prove final destruction of every predecessor native object, retire
Mach or exception observers, or authorize restricted startup. Traced-guest exec,
continuous descriptor authority, privilege transitions, selected fork and full
sudo/plugin execution remain separate work. Restricted activation and production
selection remain OFF. The historical sudo ledger is unchanged:
**NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

This is an internal ownership and cancellation-policy change based on the
existing implementation contracts. No new public Apple API, application-specific
behavior, external code or dependency is introduced.
