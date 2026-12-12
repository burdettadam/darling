# Latest sudo development checkpoint

**Both ordinary replacement cases now observe completed frees of the exact
predecessor native Task and Thread before the successor resumes. Tested runtime
root `2b1a8568851d7a9c81c34b859636760618cd699c`, selecting unchanged Server
`c0515b7f45314a4d8281f4274fc418a81cb0c4b8`, passed all 32 focused groups, the actual
production build, both native message queue contracts, and all five fixed-VM
guest cases. Restricted startup and production activation remain OFF. Unmodified
sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read [the native deallocation record](NATIVE-DEALLOCATION-2026-12-11.md) for this
increment, evidence bounds and next lifetime cases. The
[upstream synchronization record](UPSTREAM-SYNC-2026-12-11.md) retains the selected
cohort and merge validation. Native-context implementation history
remains in [its original record](NATIVE-CONTEXT-LIFETIME-2026-12-11.md), and the
preceding pathname history remains in
[native-path history](CHECKPOINT-HISTORY-THROUGH-NATIVE-PATH.md).

## Tested runtime source

Use `work/sudo-managed-exec` on `burdettadam/darling`. The tested runtime root is
`2b1a8568851d7a9c81c34b859636760618cd699c`, tree
`7225abcfd99cfe9ea7650fe579ea1a4cf1c48c0d`. It extends documentation checkpoint
`d4b173948f154068a9ec12583d6e542084e5f19c` and the previously tested upstream cohort
`bdb2b4b02d645032fbdc7608bed30885d2d583ff`. That cohort follows merge
`4b14a731eccb623515da61ebb9b98bc4dc356ec1`, which merges upstream root
`6776afab165038dc55b32990c13c8737a12721eb` into previously tested root
`a14fe638403520ef6494d18b9d4de191bd592c1c`. Its gitlinks select:

| Component | Commit |
| --- | --- |
| Server | `c0515b7f45314a4d8281f4274fc418a81cb0c4b8` |
| XNU | `cbe353c67b2b6bb9f2829d68db0a7984a917bc3f` |
| dyld | `64b0df92d6844e12d9a59480d2315052098454db` |
| Libc | `17773d855960ebfc35169fadb7060c89c46037fa` |
| Libinfo | `754c0b57b1b9c06a037478efa8fb15a8e51499e4` |
| Libutil | `423b1cc3da30228714511ba1deca8d228401a697` |
| Certificates | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| liblzma | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

Libutil and the certificate/liblzma producer selections remain those of the
reviewed upstream cohort. Explicit fork URLs preserve
the selected source on fresh recursive checkouts. Historical feature and review
branches remain separate.

## Latest completed full validation

[Run 48932628770](https://github.com/burdettadam/darling/actions/runs/48932628770),
attempt 1, completed successfully at the exact tested runtime source above.

| Gate | Completed result |
| --- | --- |
| Focused Server, XNU, loader, observer and build-diagnostic groups | 32 passed |
| Actual production core and ordinary replacement fixture | Built successfully |
| `darlingserver_message_recv_reuse` | Registered CTest executed and passed |
| `darlingserver_message_send_stall` | Registered CTest executed and passed |
| Fixed-VM guest cases | All 5 passed their expected outcomes |

The guest cases cover signed initial execution, expected unsigned and tampered
image refusal, ordinary replacement, and ordinary replacement with stderr closed.
All five completed with their cleanup observations satisfied. Both replacement
cases preserve the new current contexts while releasing the fixture's retained
predecessor and replacement references. Exact predecessor native frees and
replacement-current survival have separate observations: both exact native
predecessor frees completed before guest continuation, including with stderr
closed. Retirement of all old work remains unqualified.

The hosted lane executed the real native datagram contracts, the complete XNU
readonly-descriptor profile and S2C receive controls. Earlier local Unix-socket
and process-memory restrictions remain documented; they were not counted as
passing tests. The complete available job log, source binding and bounded guest
receipts were audited without reconstructing omitted log or receipt bodies.

## Earlier validation and corrections

The first observer candidate, `45158f5f60c9ec3cb2c6cfe70ecc760ce31972f4`, passed
32 focused groups in
[run 48931318492](https://github.com/burdettadam/darling/actions/runs/48931318492),
then was cancelled during its production build when the corrected candidate was
published. Native CTests and guest cases did not execute in that attempt. Local
regressions drove the correction to the live build-inventory validator and its
durable projection binding. The cancelled outcome is retained separately.

The prior upstream cohort at `bdb2b4b02d645032fbdc7608bed30885d2d583ff` passed
all 30 focused groups, the production build, both native CTests and all five
guest cases in
[run 48925644717](https://github.com/burdettadam/darling/actions/runs/48925644717).
That earlier lifecycle format established reference release and current-context
survival; it did not claim the new exact predecessor frees.

[Run 48915457934](https://github.com/burdettadam/darling/actions/runs/48915457934)
passed all 26 focused groups, the production core build, and all five fixed-VM
guest cases for root `a14fe638403520ef6494d18b9d4de191bd592c1c` and Server
`8e068cbaeb20b9b93afa26ef470f20c783211c33`. It validates the native-context and
memory-query correction before the upstream merge. Its earlier fixture compile
failure in [run 48914217682](https://github.com/burdettadam/darling/actions/runs/48914217682)
is preserved; that attempt executed no guest cases.

The first combined run,
[48921411718](https://github.com/burdettadam/darling/actions/runs/48921411718), at
root `4b14a731eccb623515da61ebb9b98bc4dc356ec1` and Server
`1df8a3331f0e74d20207a16df990b1906f5b7137`, passed 28 of 29 focused groups.
Its only failure was a constructor fixture that still
expected a descriptor-vector allocation removed by the upstream slot-transfer
implementation. All 463 transport checks passed. The fixture now verifies the
allocation-free generated transfer and the separate call-storage failure boundary;
463 transport and 61 constructor checks pass locally, including sanitizers. No
production descriptor code changed in this correction. The failed run did not
execute its production build, native CTests or guest cases.

The subsequent [run 48922813160](https://github.com/burdettadam/darling/actions/runs/48922813160)
at root `2bf6f30bd3d13d9f78cb7762f09cf4c8d965d55d` and Server
`33bc62cef41aee824b5ed1ba012cecd86443d5a0` passed all 29 focused groups,
including 463 transport and 61 constructor checks,
then failed in the production Server build. Native CTests and guest cases were
skipped. The captured head/tail log slices omitted the compiler diagnostic;
local compilation of the actual Server source subsequently identified an
upstream protection-query caller still using the previous method signature.
This failure and the diagnostic limitation remain part of the validation record.

The successful cohort selects the corrected constructor fixture and adapts the
protection-region scan to the existing owned mapping-work
path. All 46 actual Server C++ translation units pass local GCC syntax checking,
and its 46 UBSan region controls pass. These local checks preceded the successful
hosted production build. The workflow retains bounded compiler/linker context from
the full build log, with a separately tested diagnostic selector.

The current increment has completed this bounded validation lane. Full sudo/plugin,
privilege-transition and translated-architecture qualification remain outside
these results. Restricted startup and production activation remain OFF; the
historical sudo result remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.
