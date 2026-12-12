# Latest sudo development checkpoint

**Directory delivery and loader-path delivery now retain their selected owners through refused-submission status checks. Hosted validation passed: 32 shared focused groups, two production builds, both native message tests in each profile, and all five ordinary plus four inverse cases. Production activation and restricted startup remain OFF. Full unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read the [directory and loader record](DIRECTORY-LOADER-REFUSAL-2026-12-12.md) for behavior, before/after comparisons and evidence limits. The preceding [retained-submission and read-delivery record](REFUSED-SUBMISSION-2026-12-12.md), [image callback accounting](IMAGE-LIFETIME-2026-12-12.md) and [inverse lifetime foundation](INVERSE-LIFETIME-2026-12-12.md) remain available.

## Runtime source

Use `work/sudo-managed-exec` on `burdettadam/darling`. The tested runtime is [38d1691a09fc1ced051834b8a660a9a021d637fd](https://github.com/burdettadam/darling/commit/38d1691a09fc1ced051834b8a660a9a021d637fd), tree `9ccaf314c662eca61f51f6c25bce860695c3afdc`, extending reporting checkpoint `81c9218e208859affad4cf2d077f890637284818`. It changes only the Server gitlink. This documentation-only checkpoint remains separate from the tested runtime.

| Component | Commit |
| --- | --- |
| Server | `c4bd45c6d915a3831b9dc0b4dca2f9e5277d217f` |
| XNU | `cbe353c67b2b6bb9f2829d68db0a7984a917bc3f` |
| dyld | `64b0df92d6844e12d9a59480d2315052098454db` |
| Libc | `17773d855960ebfc35169fadb7060c89c46037fa` |
| Libinfo | `754c0b57b1b9c06a037478efa8fb15a8e51499e4` |
| Libutil | `423b1cc3da30228714511ba1deca8d228401a697` |
| Certificates | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| liblzma | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

Server branch `work/sudo-directory-loader-refusal-20261212` contains the implementation. Earlier development branches remain preserved. PR #2831's `fix/sudo-command-listing-path-iteration` branch remains at `e90c7efd507719a14f83a31f6870991bb04a01ad`. This increment opens no upstream PR.

## Delivered behavior

Both consumers now use the existing retained `BlockingSubmission` outcome. Each shares its exact authoritative publication checker between an accepted callback and a refused caller. The outcome retains the selected operation and captures until the check releases Process/Thread locks. Worker results are consumed only after completed ownership is obtained.

Directory refusal preserves records, base cookie, output count and directory position. Loader refusal retains the moved path through the recheck and writes no destination bytes. Existing authoritative errors retain their precedence; current or cancellation-only selections retain the compatibility exception. Accepted directory partial effects, cursor commit, loader truncation, NUL delivery and short-write behavior remain unchanged. No production seal caller or new guest refusal errno was added.

## Completed validation

| Local control | Before | Candidate |
| --- | ---: | ---: |
| Immutable directory baseline | 686/686 | Preserved |
| New directory controls with old body | 690/708; 18 expected failures | 708/708 |
| New loader controls with old body | 56/71; 15 expected failures | 71/71 |
| Existing full Process runner | Existing controls | 625/625 plus loader 71/71 |
| Added CMake target and CTest | New wiring | 1/1, loader 71/71 |
| Both changed production TUs against project headers | Syntax passed | Syntax passed |

The directory comparison preserves all 686 original assertions and adds 22 across Export and IdentityOnly. The loader's 71 controls are handle-independent: its method is extracted verbatim, while initial selection and publication statuses are explicit models. Real native memory writes, partial delivery and owner retirement are exercised. These plain GCC controls do not establish guest startup or scheduler authority. Initial setup failures and all before/after failures remain retained.

[Run 49005158371, attempt 1](https://github.com/burdettadam/darling/actions/runs/49005158371) passed at this exact runtime. Both profiles built the production core with `stubs: false`, executed the two native message CTests, and passed their expected VM cases and cleanup. Ordinary retained both replacement variants; inverse retained current-before-predecessor native lifetime observations and separate C++ weak expiration. Combined pair observations do not establish within-pair destruction order or individual free timestamps.

Nine complete printed report/result groups per profile, all case projections and full available decoded logs are retained. The hosted tail includes 11 directory refusal assertions and all 71 loader assertions; the complete local directory logs retain all 22. Native report middles and full binary inventories remain unavailable. Existing cases, bounds and workflow are unchanged.

## Next work

Eight typed Process consumer sites still use the compatibility wrapper. `readonlyFilesystemPrepareExec` is the next bounded conversion: keep image FD, size and prepared-exec publication tied to actual completion. Capture, exec-startup and memory-query consumers retain separate result and cleanup contracts.

Before production sealing, establish the still-current refusal contract and failed-handoff recovery with exact image/attempt/recipient joins. Cancellation acknowledgement does not prove callback completion or predecessor resumption. Broader native retirement, selected-fork, application and privilege qualification remain separate. The historical full-sudo ledger is unchanged.

Provenance: AI-assisted work using project-owned source and existing contracts; no restricted implementation material was used.
