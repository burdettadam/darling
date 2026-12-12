# Upstream synchronization — 2026-12-11

This integration brings the project forks and active sudo development cohort onto
a common reviewed upstream snapshot. Existing fork changes remain in history;
upstream source is merged into the active development branches.

## Upstream snapshot

| Fork | Upstream revision |
| --- | --- |
| darling | `6776afab165038dc55b32990c13c8737a12721eb` |
| darlingserver | `be53d0ff93ec32e7061ffa7f2ae55a451406f355` |
| darling-xnu | `d4436945e2895d67b6b69ba82f658fe797d8847d` |
| darling-Libc | `522e7b8714283007e158591e97585c32cf074125` |
| darling-dyld | `94acd89299a124d630e202bb9b9d7e0c204d5306` |
| darling-Libinfo | `f24cfd7d136571d3e6e8c7f4ed8bcfe323a35092` |
| darling-libutil | `423b1cc3da30228714511ba1deca8d228401a697` |
| darling-openssl_certificates | `134cc530f87754ef98b009ed2a2215689ab4a390` |
| darling-liblzma | `9f53b9bcc4c8abf5d5a439d0bd21c34a62fb937f` |

All nine default branches contain these upstream revisions. Root, XNU and dyld
also retain narrow repository guards on upstream artifact-producing workflows.
The selected development revisions appear in
[LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md) and the root gitlinks. No upstream PR
is part of this synchronization; historical review branches remain unchanged.

## Integration decisions

- Server retains native-context ownership, prepared cleanup and managed execution
  integration while adopting upstream process records, task ledgers, hardware
  state, message handling and additional RPCs. All existing 162 RPC names and
  complete numeric expressions remain unchanged; 11 calls append.
- XNU retains selected execution, descriptor and metadata integration while
  incorporating upstream byte-order and architecture support. Loader and XNU
  agree on a tagged, size-checked common callback extension. Emulated execution
  remains outside the selected managed transition path.
- Libc retains the two authoritative credential forwarding wrappers. Libinfo uses
  one shared cache initializer from both platform once wrappers. Dyld keeps common
  callback-size discovery and the upstream protection-table lookup.
- The root adopts upstream build units. Imported or skipped producers do not emit
  source-authored metadata for payload they do not install. The Libc resource
  inventory binds its selected fork commit and reviewed CMake inputs; locale
  payload and guest ownership/mode policy remain unchanged. Other resource
  inventories retain their exact producer bindings.
- New architecture dependencies remain available through the upstream build
  graph. Fork runtime validation stays on its existing GitHub-hosted lane and
  approval environment, with no added cache or artifact uploads.

## Validation

The pre-sync native-context correction completed
[run 48915457934](https://github.com/burdettadam/darling/actions/runs/48915457934):
26 focused groups, production core, and all five fixed-VM guest cases passed.
That result applies to the exact pre-sync source, not this merge.

The first combined run,
[48921411718](https://github.com/burdettadam/darling/actions/runs/48921411718),
passed 28 of 29 focused groups. The remaining constructor control expected the
descriptor-vector allocation that upstream replaced with direct stable-slot
extraction. Its transport controls passed 463 checks. The corrected fixture
passes those 463 checks and 61 constructor checks, including sanitizers, while
retaining ownership and malformed-input controls. The failed hosted attempt
stopped before production, native CTests and guest execution; its evidence is
preserved. The corrected component requires the complete hosted lane again.

[Run 48922813160](https://github.com/burdettadam/darling/actions/runs/48922813160)
then passed all 29 focused groups but failed the production Server build before
native or guest execution. Its bounded head/tail output omitted the compiler
diagnostic. A local syntax compilation of the actual Server source identified
a protection-query caller using the previous method signature; this is a
reproduced source defect, not a reconstruction of the missing log. The full
production and guest lane remains required after the integration correction.

Server `c0515b7f45314a4d8281f4274fc418a81cb0c4b8` adapts the new
executable-protection scan to the existing owned mapping-work path. Local GCC
syntax checking passes for all 46 actual C++ target translation units, and the
actual-source region fixture passes 46 UBSan controls. The optional ASan fixture
retains the same earlier mapping-snapshot mismatch as the published baseline;
its new controls pass. These local results do not establish a linked runtime.
The root workflow also gains a tested, bounded diagnostic selector that extracts
compiler/linker context from the completed log before reporting wrapper errors.
The original missing diagnostic remains unknown.

Focused merge controls pass for Server execution/lifetime/registration and
protocol handling, XNU paths and metadata, loader execution/held-image/startup
and callback metadata, and resource producer/install policy. Selected-root and
stack-layout controls exercise the actual shared declarations. Resource
comparisons retain native install outputs and installation-authored UID/GID/mode
values. Libinfo's control executes the common production initializer without
claiming translated-architecture once-primitive validation.

The workflow schedules two real native message queue contracts after the production build.
Their setup uses checked nonblocking datagrams so a queue limit cannot leave the
fixture waiting for itself. The focused lane also executes the complete
readonly-descriptor profile and XNU S2C receive controls. Hosted controls must
pass; local socket/process-memory restrictions are not treated as successes.
The combined lane contains 30 focused groups, production build, two native
contracts, and the existing five guest cases.

Restricted startup and production activation remain OFF. The historical full
sudo result remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run. No translation,
privilege transition, full sudo/plugin or final predecessor-destruction claim is
added by a successful build or focused host fixture.
