# Latest sudo development checkpoint

**The combined upstream cohort passed its complete CI lane at tested runtime root
`bdb2b4b02d645032fbdc7608bed30885d2d583ff`, selecting Server
`c0515b7f45314a4d8281f4274fc418a81cb0c4b8`: all 30 focused groups, the actual
production build, both native message queue contracts, and all five fixed-VM
guest cases passed. All nine project fork defaults contain the reviewed upstream
updates. Restricted startup and production activation remain OFF. Unmodified
sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read [the upstream synchronization record](UPSTREAM-SYNC-2026-12-11.md) for the
selected source and merge validation. Native-context implementation history
remains in [its original record](NATIVE-CONTEXT-LIFETIME-2026-12-11.md), and the
preceding pathname history remains in
[native-path history](CHECKPOINT-HISTORY-THROUGH-NATIVE-PATH.md).

## Tested runtime source

Use `work/sudo-managed-exec` on `burdettadam/darling`. The tested runtime root is
`bdb2b4b02d645032fbdc7608bed30885d2d583ff`, tree
`e4abfea89148fdd67e05194d2b781cf0ac8897a4`. It follows merge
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

Libutil and the certificate/liblzma producer forks already contain their upstream
tips; their selected producer commits remain intact. Explicit fork URLs preserve
the selected source on fresh recursive checkouts. Historical feature and review
branches remain separate.

## Latest completed full validation

[Run 48925644717](https://github.com/burdettadam/darling/actions/runs/48925644717),
attempt 1, completed successfully at the exact tested runtime source above.

| Gate | Completed result |
| --- | --- |
| Focused Server, XNU, loader and build-diagnostic groups | 30 passed |
| Actual production core and ordinary replacement fixture | Built successfully |
| `darlingserver_message_recv_reuse` | Registered CTest executed and passed |
| `darlingserver_message_send_stall` | Registered CTest executed and passed |
| Fixed-VM guest cases | All 5 passed their expected outcomes |

The guest cases cover signed initial execution, expected unsigned and tampered
image refusal, ordinary replacement, and ordinary replacement with stderr closed.
All five completed with their cleanup observations satisfied. Both replacement
cases preserve the new current contexts while releasing the fixture's retained
predecessor and replacement references. Final predecessor destruction and
retirement of all old work remain unqualified.

The hosted lane executed the real native datagram contracts, the complete XNU
readonly-descriptor profile and S2C receive controls. Earlier local Unix-socket
and process-memory restrictions remain documented; they were not counted as
passing tests. The complete available job log, source binding and bounded guest
receipts were audited without reconstructing omitted log or receipt bodies.

## Earlier validation and corrections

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

The combined cohort has completed this bounded validation lane. Full sudo/plugin,
privilege-transition and translated-architecture qualification remain outside
these results. Restricted startup and production activation remain OFF; the
historical sudo result remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.
