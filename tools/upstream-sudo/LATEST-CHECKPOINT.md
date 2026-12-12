# Latest sudo development checkpoint

**All nine project fork defaults contain the reviewed upstream updates. The active
component merges are published and this root integrates their exact revisions.
The preceding native-context correction passed its complete CI lane; the combined
upstream merge now requires its own full run. Restricted startup and production
activation remain OFF. Unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed /
5 not run.**

Read [the upstream synchronization record](UPSTREAM-SYNC-2026-12-11.md) for the
selected source and merge validation. Native-context implementation history
remains in [its original record](NATIVE-CONTEXT-LIFETIME-2026-12-11.md), and the
preceding pathname history remains in
[native-path history](CHECKPOINT-HISTORY-THROUGH-NATIVE-PATH.md).

## Current source

Use `work/sudo-managed-exec` on `burdettadam/darling`. This integration merges
upstream root `6776afab165038dc55b32990c13c8737a12721eb` into previously tested root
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

[Run 48915457934](https://github.com/burdettadam/darling/actions/runs/48915457934)
passed all 26 focused groups, the production core build, and all five fixed-VM
guest cases for root `a14fe638403520ef6494d18b9d4de191bd592c1c` and Server
`8e068cbaeb20b9b93afa26ef470f20c783211c33`. It validates the native-context and
memory-query correction before the upstream merge. Its earlier fixture compile
failure in [run 48914217682](https://github.com/burdettadam/darling/actions/runs/48914217682)
is preserved; that attempt executed no guest cases.

The first combined run,
[48921411718](https://github.com/burdettadam/darling/actions/runs/48921411718), passed
28 of 29 focused groups. Its only failure was a constructor fixture that still
expected a descriptor-vector allocation removed by the upstream slot-transfer
implementation. All 463 transport checks passed. The fixture now verifies the
allocation-free generated transfer and the separate call-storage failure boundary;
463 transport and 61 constructor checks pass locally, including sanitizers. No
production descriptor code changed in this correction. The failed run did not
execute its production build, native CTests or guest cases.

The subsequent [run 48922813160](https://github.com/burdettadam/darling/actions/runs/48922813160)
passed all 29 focused groups, including 463 transport and 61 constructor checks,
then failed in the production Server build. Native CTests and guest cases were
skipped. The captured head/tail log slices omitted the compiler diagnostic;
local compilation of the actual Server source subsequently identified an
upstream protection-query caller still using the previous method signature.
This failure and the diagnostic limitation remain part of the validation record.

The current cohort follows root merge
`4b14a731eccb623515da61ebb9b98bc4dc356ec1` and retry
`2bf6f30bd3d13d9f78cb7762f09cf4c8d965d55d`. It selects the corrected constructor
fixture and adapts the protection-region scan to the existing owned mapping-work
path. All 46 actual Server C++ translation units pass local GCC syntax checking,
and its 46 UBSan region controls pass. These checks do not replace the hosted
production build. The workflow now retains bounded compiler/linker context from
the full build log, with a separately tested diagnostic selector.

The combined merge is not yet a fully validated runtime. Its next CI lane
executes 30 focused groups, builds the actual production
core, runs two native datagram contracts, and repeats all five guest cases. Locally
restricted Unix sockets and process-memory operations remain explicit CI gates.
This checkpoint does not claim full sudo/plugin or privilege-transition
qualification, nor final destruction of every predecessor native context.
