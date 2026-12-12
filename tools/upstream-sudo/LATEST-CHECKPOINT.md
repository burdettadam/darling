# Latest sudo development checkpoint

**The inverse native lifetime case and callback-accounting foundation passed
hosted validation. Runtime root `1104fe65d75fae33175ea482b528d734a03af0ba`, selecting
Server `af721e8252e6f1bd0089197a263cbdb04da89ad3`, passed the 32 shared focused groups,
two independent production core builds, both native message tests in each
profile, and all five ordinary plus four inverse VM cases. Restricted startup
and production activation remain OFF. Unmodified sudo remains NOT_QUALIFIED:
9 passed / 10 failed / 5 not run.**

Read [the inverse lifetime and callback accounting record](INVERSE-LIFETIME-2026-12-12.md)
for implementation, validation and evidence limits. The
[preceding native deallocation record](NATIVE-DEALLOCATION-2026-12-11.md),
[upstream synchronization record](UPSTREAM-SYNC-2026-12-11.md),
[native-context implementation history](NATIVE-CONTEXT-LIFETIME-2026-12-11.md)
and [earlier pathname history](CHECKPOINT-HISTORY-THROUGH-NATIVE-PATH.md)
remain available at their original source revisions.

## Tested runtime source

Use `work/sudo-managed-exec` on `burdettadam/darling`. The tested runtime is
`1104fe65d75fae33175ea482b528d734a03af0ba`, tree
`ba6295847a4af8a6cde6a1ac197e85c2cc6f4a04`, extending documentation checkpoint
`e0820f3662566eb4537025883542c86d650e9c88`. Its selected gitlinks are:

| Component | Commit |
| --- | --- |
| Server | `af721e8252e6f1bd0089197a263cbdb04da89ad3` |
| XNU | `cbe353c67b2b6bb9f2829d68db0a7984a917bc3f` |
| dyld | `64b0df92d6844e12d9a59480d2315052098454db` |
| Libc | `17773d855960ebfc35169fadb7060c89c46037fa` |
| Libinfo | `754c0b57b1b9c06a037478efa8fb15a8e51499e4` |
| Libutil | `423b1cc3da30228714511ba1deca8d228401a697` |
| Certificates | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| liblzma | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

The Server change is separately reviewable on
`work/sudo-callback-lifecycle-20261212`. Its previous managed-exec branch remains
at `c0515b7f45314a4d8281f4274fc418a81cb0c4b8`. Other selected components retain
the upstream-synchronized cohort. PR #2831's branch remains at
`e90c7efd507719a14f83a31f6870991bb04a01ad`; this work opened no upstream PRs.

## Latest completed validation

[Run 48974659196](https://github.com/burdettadam/darling/actions/runs/48974659196),
attempt 1, completed successfully at the exact runtime source above.

| Gate | Ordinary profile | Inverse profile |
| --- | --- | --- |
| Shared focused controls | 32 groups passed | Intentionally run once in ordinary |
| Actual production core, `stubs: false` | Built | Built independently |
| Native message CTests | Both executed and passed | Both executed and passed |
| Ordered VM cases | 5/5 completed | 4/4 completed |
| Binding / result format | 10 / 12 | 11 / 13 |

The ordinary profile retains signed execution, unsigned/tampered rejection,
ordinary replacement and replacement with stderr closed. Both replacement
cases observed exact predecessor Task/Thread frees before guest resume and
current-context survival. The inverse profile repeats the three initial
controls, then retains the predecessor through normal successor exit. It
observes current native frees first, still-live C++ contexts under predecessor
ownership, then predecessor frees and separate Process/Thread weak expiration.
All cases completed their cleanup checks.

Production offload accounting now enrolls accepted callbacks and releases the
count only after their actual return or exception. Ancestor counts, refused
admission rollback and permanent idle sealing have focused controls. No
production path invokes the seal. Callback idle does not authorize image
replacement, native teardown, completion publication or capture destruction.
Image-wide aggregation across canceled admission epochs remains a next step.

The complete available decoded logs and bounded case projections are retained.
The native report bodies were printed only as bounded head/tail excerpts;
missing middle bytes and full build inventories were not reconstructed.
This documentation checkpoint changes only Markdown and is distinct from
this tested runtime source.

## Prior native lifetime validation

Runtime `2b1a8568851d7a9c81c34b859636760618cd699c`, tree
`7225abcfd99cfe9ea7650fe579ea1a4cf1c48c0d`, passed 32 focused groups, the production
build, both native CTests and all five ordinary cases in
[run 48932628770](https://github.com/burdettadam/darling/actions/runs/48932628770).
That is the predecessor-deallocation baseline; it did not execute the new
inverse lifetime profile or callback-accounting controls.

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

The predecessor-observer increment completed its bounded validation lane. Full sudo/plugin,
privilege-transition and translated-architecture qualification remain outside
these results. Restricted startup and production activation remain OFF; the
historical sudo result remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.
