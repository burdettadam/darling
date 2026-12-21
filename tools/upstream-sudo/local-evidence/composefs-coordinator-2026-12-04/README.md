# Protected Composefs coordinator evidence

This index accompanies the [coordinator report](../../COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md).
The complete source-bound native component profile passes on root `fa2260d`
and server `5e95d19` in
[run 47448337650](https://github.com/burdettadam/darling/actions/runs/47448337650).
All eleven lifecycle cases and all five component joins are verified. Both
earlier failed attempts are retained separately.
The production selector remains empty and unchanged sudo remains
**NOT_QUALIFIED**.

## Preserved native attempts

| Attempt | Executed source and result |
| --- | --- |
| [1](attempt-1/README.md) | Root `94c4cb1`, server `6d1fc48`; all four CI host suites and 71 coordinator controls passed, then the static helper link failed before VM launch. Complete diagnostics and source verification are retained. |
| [2](attempt-2/verification.json) | Root `53c5450`, server `6d1fc48`; complete static helper build and native source-FD controls passed, then the first lifecycle case failed constructing its legacy overlay before coordinator preparation. Transport, all 135 source inputs and outer cleanup are verified; the runtime outcome and top-level joins remain failed. |
| [3](attempt-3/verification.json) | Root `fa2260d`, server `5e95d19`; all eleven lifecycle cases, five component joins, native refusal controls, required cleanup and stability pass. All 135 source inputs and seven guest outputs match the frozen source and transport. |

Attempt 3's verification SHA-256 is
`97065998215f5e37d1aee16c4f01bce1459cfa29018a2b260273d9d49aa659f0`.
Its actual helper SHA-256 is
`2a2ca3f17bf3b8f1e9342dd2f14c74fe87ebca8e1b07fbaf52c41a335920f3df`.
All CI prerequisites pass with no skips: 23/33/11/19 Python checks and 71
coordinator assertions. The original native actors report 466/205/273 assertions;
normal and namespace-pin each report 270. All 32 recorded same-UID denials are
`EACCES`. All wider qualification flags remain false.

## Local evidence

| Evidence | Scope |
| --- | --- |
| [Coordinator receipt](local/coordinator/receipt.json) | 71 actual process/ELF/protocol/child-ownership controls, 25 existing modeled owner controls, full syntax checks of four production translation units, integrated consumer compilation and ordinary refusal |
| [Helper receipt](local/helper/helper-checks.json) | Locked probe/helper builds, static ELF properties, two Rust contract tests, 13 ordinary actual-binary refusals, source-FD parser/contract checks |
| [Startup fixture receipt](local/startup/checks.json) | Required eleven-case receipt controls, actual ordinary subprocess/descriptor/reaping checks, and real helper blocked-lock observation without mounting |
| [VM transport receipt](local/transport/transport-checks.json) | Twenty VM schema/binding/ELF controls and validation of the actual local static binary |
| [Static-link correction receipt](local/static-link/receipt.json) | Revised 23-test VM suite and actual Ubuntu archive through a failing dependency-local Cargo link followed by successful final-target static linking and execution |
| [Legacy overlay correction receipt](local/legacy-overlay/README.md) | Two readonly lower layers with the same retained startup directory pair; focused consumer build and ordinary refusal before the successful attempt-3 native run |

The initial helper/transport receipts retain their original source hashes. The
static-link receipt records the subsequent build correction separately. Attempt 3
binds the complete corrected source and its own exact executable.

Each receipt binds its source hashes and compact logs. The local source-FD suite
has one documented ptrace prerequisite skip; its three real VM injections remain
mandatory. The VM contract suite has the existing local runtime-loader ownership
prerequisite skip. Neither skip permits a native result or qualification flag to
be set without the corresponding VM evidence.

The coordinator receipt preserves the initial integrated fixture compile error
and the successful correction. The helper receipt preserves an initial erroneous
test expectation for a structural missing-metadata error; the corrected expected
errno is `EINVAL`, with no helper implementation change for that correction.

The static helper's local build SHA-256 is
`63ee279396525e4096b6e1a1247c4ac8d0f397fcca700ebacb40ba28085d48b1`.
This is local build evidence. Each native run separately binds its exact
host-built executable, server gitlink, source map, dependency patch/tree, runtime
and all seven guest transport outputs; the local hash is not substituted.

## Verified native evidence and scope

The successful run demonstrates all five component outcomes through namespace,
native, guest and host receipts: authority, capture/drop, startup owner, required
source-FD refusals, and protected coordinator. It includes the dedicated
helper's three exact injected errno refusals, eleven complete startup cases,
the actual selected image's GC lifetime, all children reaped, namespace and
fixture retirement, unchanged outer mounts, and stable inputs. Every case uses
the actual startup-directory owner and recursive slave operation, while explicitly
recording that a live shared-master topology is not reproduced. Terminal capture
failure records the child killed and externally reaped without guard unwinding.
This is not full Server construction, Darwin guest execution or sudo admission.

Evidence is recovered once from the existing workflow's decoded job log. Exact
guest output bytes are reconciled against the seven transport hashes; identical
before/after inventories are stored once with explicit mappings. Recovery uses
validators reconstructed from the executed root commit and exact server gitlink,
not later working-tree implementations. The [recovery tools](recovery-tools/README.md)
are preserved with this checkpoint so the validation can be repeated after a
workspace reset. No Actions cache or artifact is used.
