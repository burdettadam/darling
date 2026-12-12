# Native predecessor deallocation milestone — 2026-12-11

This milestone adds an explicit observation of completed native predecessor Task and Thread deallocation to the ordinary replacement fixture. It extends the previous reference-release evidence with allocator forwarding controls, exact allocation identity and a conservative observation phase. The corrected hosted run passed; both ordinary cases observed both exact predecessor frees before the held successor resumed.

The published runtime source is [2b1a8568851d7a9c81c34b859636760618cd699c](https://github.com/burdettadam/darling/commit/2b1a8568851d7a9c81c34b859636760618cd699c), tree `7225abcfd99cfe9ea7650fe579ea1a4cf1c48c0d`, on `work/sudo-managed-exec`. Its parent is the first candidate, `45158f5f60c9ec3cb2c6cfe70ecc760ce31972f4`.

## Observation and build contract

A separate native observer library is linked into the initial Mach-O fixture using GNU ld’s `--wrap=free`. The [GNU ld options manual](https://sourceware.org/binutils/docs/ld/Options.html) documents how wrapping redirects undefined references through a wrapper and provides access to the original function. Because wrapping applies to unresolved references, the build verifies the effective allocator call routes in the linked artifacts.

The observer reserves three fixed slots: a forwarding control and the two exact predecessor allocations. It records completion only after the real allocator returns. A negative control checks that the retained predecessor objects have not been freed. The observer forwards unrelated and null allocations through the same allocator, and its forwarding path performs no allocation, logging or native locking. The production executable retains its normal allocator linkage and shared Server compilation settings.

Build inspection is restricted to this project’s own source-built Linux ELF objects and executables. It verifies the Task/Thread object relocations, production and fixture destructor call targets, and forwarding to the real allocator. The build inventory binds the binaries, objects, link commands, inspection tool and bounded inspection outputs. These static observations establish the intended build routes; actual predecessor destruction requires the separate runtime receipt.

## Receipt and recovery changes

Binding format 10 selects the new requirement. Result format 12 and lifecycle format 2 carry it through both ordinary replacement cases, including replacement with stderr closed. Both exact frees, the positive forwarding control and the retained negative control are required. Missing, incomplete or inconsistent evidence refuses the result.

The recorded phase is the first sampled phase in which both completions are present: `before-guest-resume` or `after-guest-exit`. The latter requires normal exit and cleanup evidence and makes no claim that both observations completed while the successor was live. It also does not assign an individual destruction time to either object.

The allocator-link projection is canonical JSON with a 16 KiB limit. Live validation requires its generated-input reference to match the nested proof and repeats the actual linked-route inspection before staging and after VM execution. Offline recovery enforces the same projection binding. Historical release-only records retain their original meaning; they do not acquire a destruction claim. Existing aggregate receipt limits remain unchanged.

## Local validation and attempt history

| Local scope | Recorded result |
|---|---|
| Initial Mach-O contract | 79 passed |
| Native build contract | 35 passed |
| Offline recovery contract | 29 passed |
| Final VM contract | 58 run: 57 passed, one existing skip |
| Observer forwarding controls | 14 passed |
| Controlled allocator ordering | 7 passed |

The VM skip concerns host runtime-loader ownership in the local workspace. A deliberately unwrapped observer produced the expected three failing checks. The final live projection controls reject missing, foreign and oversized projections; expected pre-correction failures are retained separately. Earlier failing attempts remain separately recorded. These local controls do not establish actual guest deallocation.

The [first hosted run, 48931318492](https://github.com/burdettadam/darling/actions/runs/48931318492), ended cancelled during the production build. All 32 focused groups completed successfully before cancellation. Subsequent native-message and guest stages were skipped. That attempt retains its cancelled outcome.

## Completed hosted validation

[Run 48932628770, attempt 1](https://github.com/burdettadam/darling/actions/runs/48932628770), job `150498352509`, completed successfully at the exact runtime commit and tree above.

| Hosted gate | Observed result |
|---|---|
| Focused contract groups | All 32 passed |
| Production core and replacement fixture | Built successfully |
| `darlingserver_message_recv_reuse` | Actual registered CTest passed |
| `darlingserver_message_send_stall` | Actual registered CTest passed |
| Five fixed-VM cases | All completed their expected outcomes |

The signed initial case and both ordinary replacement cases exited successfully. The unsigned and tampered images were refused as expected. All five cases reported child reaping, registry/namespace retirement, fixture removal and unchanged payload observations.

Both ordinary cases report lifecycle format 2 and `phase: before-guest-resume`. Their forwarding and retained negative controls passed; both exact predecessor native allocations were freed, all four fixture-owned references were released, and the replacement current contexts survived. Ordinary replacement retained all three standard slots; the closed-stderr case retained only stdin and stdout at both Admit and Confirm. Neither case broadens its outstanding-work or privilege claims.

The complete 3,741-byte allocator-link projection records the real production `free` route, the fixture wrapper route, and forwarding to the real allocator. The live controller validated the bound build inputs and repeated the linked-route inspection before staging and after VM execution. Built and packaged binary identities remain distinct in the evidence.

| Receipt boundary | Observed bytes | Limit | Remaining bytes |
|---|---:|---:|---:|
| Namespace producer | 253,552 | 256,000 | 2,448 |
| Namespace pipe payload | 253,552 | 262,144 | 8,592 |
| Initial result | 41,046 | 49,152 | 8,106 |

No receipt limit increased. The retained evidence includes the complete available job log, nine complete printed reports (including the allocator-link projection), and five complete bounded case projections. The original 269,748-byte native report was printed with a bounded middle omission of 204,212 bytes. That missing body and the large original build inventories were not reconstructed; complete-source replay is not claimed from the retained projections. The live CI validators performed the source, build and guest joins while the full artifacts were present.

## Next separate lifetime work

The next case should keep predecessor native references across the successor's exit, observe current-object disposal first, then release the predecessors. Fixture-owned C++ references must not mask the production ownership being tested. Outstanding predecessor work needs a separate admission/completion contract; this increment adds no blanket wait or drain and does not treat cancellation as completed work.

## Qualification and provenance

Unmodified sudo remains **NOT_QUALIFIED: 9 passed, 10 failed, 5 not run**. Production activation and restricted startup remain **OFF**. Exact predecessor allocation destruction does not establish retirement of all outstanding work, Mach or exception observers, or security and privilege readiness.

Implementation, test design and review were AI-assisted. The work uses the project’s source, source-built Linux ELF artifacts and documented GNU linker behavior. No restricted source material or Apple-binary inspection was used. The published source and explicit test scopes support review without expanding the qualification claims above.
