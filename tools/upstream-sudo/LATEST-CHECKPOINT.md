# Latest sudo development checkpoint

Updated 5 December 2026. Read this first, then verify the live fork heads.
**Unchanged upstream sudo remains NOT_QUALIFIED.**

Current work preference: group related implementation, focused local tests and
compact evidence into coherent, somewhat larger commits. Use bounded resumable
transfers, keep payloads outside conversation, and avoid broad historical log or
acceptance-ledger validation as a routine gate.

## Current continuation

**The source-bound initial Mach-O bootstrap now passes its hosted guest gate
and frozen-source recovery.**
[Run 47496640057](https://github.com/burdettadam/darling/actions/runs/47496640057),
attempt 1, job `145601140469`, executed root
`f2b48a1d4b0671596078fe61cd7609ce27e4ca30`, tree
`f8e24072cebc4ad06337a9136d24305176290f96`. The signed owned policy caller
executes and reports guest root; unsigned and tampered copies are refused under
observed signing enforcement without producing policy output. All three cases
retain native UID/GID 1001, the selected-owner boundary, Process/Thread
retirement, GC and required namespace/prefix cleanup.

The [preserved fourth-attempt evidence](initial-macho/local-evidence/native-attempt-4/README.md)
includes the unchanged verification receipt, SHA-256
`3ecb6369de8d70caf271c49bbdedd93912cbdd42465945125a6f7b20d1a5c836`.
The repaired core inventory records 361,865 source files and 8,647 compiled
project inputs. Its complete 130,023,331-byte decoded inventory fits in a
40,263,681-byte envelope; the 64 MiB transport bound remains unchanged.
Separate native source recovery verifies 9,451 tracked entries and 846 compiled
project inputs. Core inventory records are bound observations, not an
independent local rebuild or rehash of every core blob.

**Next: qualify the public Mach shared-memory exercise and corrected guest
receive provider, then complete the public read-only guest profile.** The
current candidate adds an opt-in `caller-memory` mode; this successful run used
the earlier `caller` mode and supplies no evidence for that new workload.
The next candidate selects published Server
`64388d5dbba57438e75cb25397245da0fefca998` and XNU
`2c536a0321dc5a6cbb997212bccdaee1666d585c` for the shared received-descriptor
validator and corrected S2C provider. Those sources are distinct from the
executed first-launch revisions recorded below.
Public managed file routing, managed exec, fork/exec inheritance, launchd,
general app installation, production activation and unchanged sudo remain
unqualified. The verified native descriptor branch stays pinned to `a7bcbc42`.

The [explicit final-symlink milestone](FINAL-SYMLINK-POLICY-2026-12-04.md)
**passes its actual native Server/VM gate and frozen-source recovery**.
[Run 47493625695](https://github.com/burdettadam/darling/actions/runs/47493625695),
attempt 1, job `145591692638`, executes root
`a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c`, tree
`c244eb3f415ca46ceb987cbccaa139a13e542ba5`.
The fixture passes **380 assertions and 44 positive transport observations**.
All **30 counted-memory, 114 adapter and 23 ordinary-pipe checks** pass with
zero failures, alongside all 16 startup cases, seven component joins,
32 sibling denials and required GC/cleanup checks.

Recovery verifies **9,241 tracked source entries and 843 compiled project
inputs**. The
[verification receipt](local-evidence/final-symlink-policy-2026-12-04/native-attempt-1/verification.json)
has SHA-256
`26caa1cf7d57878a43bc64ea015403dbbf5c807e48464fd5a31c6b19e822831e`.
The [native evidence index](local-evidence/final-symlink-policy-2026-12-04/native-attempt-1/README.md)
preserves original receipts and lossless bounded inventories.

Recovery continued from the screenshot through the later saved source and
actual hosted logs. Root `c821a3eafb2951322096f9d6fedee3bcbda4f176` publishes
the recovered results, kernel-async fixture repair and public read/pread count
width correction. Its initial Mach-O gate is
[run 47491650747](https://github.com/burdettadam/darling/actions/runs/47491650747),
which passed the repaired kernel-async target, mldr and system_kernel before
failing at the mDNSResponder link: the core selection omitted its D-Bus wrapper.
The [unchanged failure evidence](initial-macho/local-evidence/native-attempt-2/README.md)
is preserved; no guest ran. The current root corrects the wrapper and native
directory's component ownership, with all 18 installation metadata controls
passing after the baseline regression was reproduced. The full core/guest
rerun subsequently passes as the fourth attempt above.

The current source also implements
[explicit final-symlink policy](FINAL-SYMLINK-POLICY-2026-12-04.md) through the
existing private open path and dormant XNU adapter. Version 1 gains capability
512 (mask 1023); the original open and previous capability requirements remain
compatible. Focused controls pass, with the same eight recorded local
memory-copy EPERM failures as baseline; the native run above passes all of those
checks. The continuation report records the qualified private cases and the
remaining public guest boundaries.

The executed native and first-launch component sources are Server
`9c15691198741caf00cbc71effa090d8e668f9b2` (tree
`e62c3049853ccc553d0ba1487d8146678cb24b26`) and XNU
`6e9166f393ecc50cb5a8957bc740ff90e9055b86` (tree
`5f813db0552af33c68bf24025c6b7daae44d4bc9`). Their executed root gitlinks select
these exact published fork commits. [Focused evidence](local-evidence/final-symlink-policy-2026-12-04/README.md)
preserves the local results separately from the genuine native receipt.

The corrected core and initial Mach-O gate runs separately from this same
executed root in
[run 47493627306](https://github.com/burdettadam/darling/actions/runs/47493627306).
All six core preparation commands passed: configure, compile, install,
policy-caller compilation, signing and loader packaging. It then failed while
serializing `core-build-inventory.json` beyond its 64 MiB bound; the guest step
was skipped. The [original third attempt](initial-macho/local-evidence/native-attempt-3/README.md)
is preserved. The current source adds a bounded lossless inventory envelope,
retaining all original source/compiler/output records and the 64 MiB transport
limit. The [initial profile](initial-macho/README.md) documents its decoded
bound and strict shared reader. The fourth attempt above completes that
separate initial guest gate; the native descriptor result is not its substitute.

The [counted positional delivery and owned ordinary-pipe milestone](COUNTED-DELIVERY-PIPE-PROVENANCE-2026-12-04.md)
**passes its actual native Server/VM gate and frozen-source recovery**.
[Run 47488139366](https://github.com/burdettadam/darling/actions/runs/47488139366),
attempt 1, job `145574459558`, executes root
`a3e3b41f7c14ff997f0fe85ac79b6857bcb5f501`, tree
`aa64b72d610ce637693cff5711a01668f788bd29`, selecting Server
`2d88fecd0fd10c513c7aee87ca193a47142a2b00`, tree
`29a0251372a39045a329d565cc7fe1ec032bd154`, and XNU
`8b96664ca27ff25d5fb7c14fa6d0f6c1d6174f19`, tree
`f3f3477945c2e800597fdee2d933124c9d478ef2`.

The genuine **30-check counted-memory**, **102-check adapter** and **23-check
ordinary-pipe** suites pass with zero failures. The actual native Server fixture
passes **356 assertions** and **39 positive transport observations**, including
partial positional delivery without cursor movement and positive pipe
provenance/retirement. All **16** startup cases, **7** component joins and **32**
sibling denials pass, with the required lifetime, GC and cleanup boundaries.
CI additionally passes **36 VM, 48 startup, 14 Server, 32 build, 11 dependency
and 19 source-FD tests**, **71 coordinator** and **18 startup-filesystem
assertions**, without skips. Earlier local EPERM, sanitizer-environment and
missing-CMake failures remain preserved with their original outcomes.

Frozen-source recovery verifies **9,238 tracked source entries** and **843
compiled project inputs**. The
[verification receipt](local-evidence/counted-delivery-pipe-provenance-2026-12-04/native-attempt-1/verification.json)
has SHA-256
`ea0e740626370937e6ff83b0e301e4e3a27414d67bf6ebf4038c9768cd3e9ea6`.
The [native evidence index](local-evidence/counted-delivery-pipe-provenance-2026-12-04/native-attempt-1/README.md)
binds unchanged original receipts and verified lossless native/build inventories.
Publication reuses the already recovered evidence; no completed native run or
log download needs repeating.

**Initial bootstrap history; the fourth attempt above now passes.**
The [source-bound first-launch profile](initial-macho/README.md) was published
in the same root candidate and executed separately in
[run 47488141176](https://github.com/burdettadam/darling/actions/runs/47488141176).
Its core build failed linking `dserver_kernel_async_test` because that fixture
omitted production scoped-wake methods. No Mach-O guest ran. The
[original failure](initial-macho/local-evidence/native-attempt-1/README.md) is
preserved. Server `79cd8ba14bc11d181373a4c2c13a68074908a17c` repairs the
extraction; the existing 16 async checks and actual CMake target/CTest pass.
The actual signed/unsigned/tampered initial-launch cases now pass in the fourth
attempt; the new public memory workload remains a separate guest gate.

XNU `2c7ac55e4b9cf98e49ddcf375f988784413fb727` also corrects the public
read/pread byte-count width: the baseline dispatched 17 bytes from a request
for 4,294,967,313; the corrected wrapper retains the original full count. The
[34-check host control](local-evidence/read-count-width-2026-12-04/README.md)
passes through the actual generic C dispatcher, preserves cancellation/errno
routes and covers BPF hook forwarding. The production Mach-O emulation build
now completes; public read/pread ABI behavior retains its separate guest gate.
No public managed route is
activated by this width correction.
The successful counted-delivery profile does not establish this separate gate.

Public Darwin read/pread/pipe routing, the actual guest receive/S2C provider,
complete metadata/open policy, sequential delivery and cancellation ordering,
authenticated descriptor imports, and fork/exec inheritance remain open.
Production selection stays disabled, the selected exec guard and paused
acknowledgment boundary remain in place, and the full guest ledger remains
**9 passed / 10 failed / 5 not run**. General app installation, launchd, managed
Mach-O execution and unchanged sudo remain unqualified.

The completed source journals are `publish-counted-memory-xnu`,
`publish-counted-pipe-server` and `publish-counted-initial-root-complete` under
`/workspace/scratch/0f3db3f6377a`. The incomplete earlier
`publish-counted-initial-root` staging journal was superseded by the completed
root publication; do not replay it. Both native test branches were dispatched
from the executed root above. Verify their live heads before advancing them;
results-only commits must not replace historical executed-source identities.

### Previous verified read-only operations and adapter

The [shared read-only operations and dormant Darwin adapter](COMPOSEFS-READONLY-OPERATIONS-2026-12-04.md)
**pass their actual native Server/VM gate and frozen-source recovery**.
The new operations share the existing server-owned cursor and flags. The actual
XNU adapter is compiled unchanged as native C and executed through real
generated RPCs and authenticated Process/Thread state.

[Run 47480654679](https://github.com/burdettadam/darling/actions/runs/47480654679),
attempt 1, job `145550527380`, executed root
`91e138a75a09ab671db775e60518f7a95e25ee99`, tree
`843dfde6a0842a1f0abe4ff648ceb14c657e36fe`, selecting Server
`aeda684071f268654ea6877ef01f32ea3acfc3e0`, tree
`f223058175ee6c1183e87ced2372ffdd5795675c`, and XNU
`55a8753bc9a8580f121e6eab9ba9a444f536e9c6`, tree
`64a23f7091414cf6ce44520666e0ae8bc7045084`.

The native fixture passes **323 assertions**, all **30 read-only observations**,
all **16 earlier startup cases**, all **seven component joins** and the required
cleanup/GC boundaries. All 32 sibling access denials remain valid. Both native
executables build with identical effective settings for 39 shared Server
translation units; the adapter is an additional C target.

CI passes with no skips: **27 VM, 48 startup, 14 Server, 29 build, 11 dependency,
19 source-FD tests, 71 coordinator and 18 startup-filesystem assertions**.
Recovery verifies 9,229 tracked source entries and 840 compiled project inputs,
including the exact adapter source/header. The
[verification receipt](local-evidence/readonly-description-operations-2026-12-04/native-attempt-1/verification.json)
has SHA-256
`995c69e7d4648d08888274c767cc7b2b35ed98f0c2ee19806c373ab7e9f4f85e`.
The run passed on its first attempt; its full log was fetched once. The
[evidence index](local-evidence/readonly-description-operations-2026-12-04/README.md)
preserves local successes/failures and lossless native inventories.

At that checkpoint, the [next milestone](READONLY-DESCRIPTOR-NEXT.md) described parallel counted
guest-memory delivery, ordinary-pipe provenance, complete metadata/open policy
and a source-bound initial loader/runtime fixture. Counted delivery and pipe
provenance are now verified above; the remaining public and initial-launch
boundaries retain their separate gates. The existing selected exec
guard, paused acknowledgment path and descriptor ownership boundaries remain.
Production selection stays disabled; the full guest ledger remains
**9 passed / 10 failed / 5 not run**. Public Darwin file operations, fork/exec
inheritance, launchd/Mach-O execution and unchanged sudo remain unqualified.
The successful adapter join uses the native provider, not the XNU guest S2C
runtime.

Completed source publication journals are `publish-readonly-operations-server`,
`publish-readonly-operations-xnu` and `publish-readonly-operations-root` under
`/workspace/scratch/0f3db3f6377a`. Do not replay completed steps. The native test
branch retains the executed root above; subsequent results commits do not
replace that source.

### Previous verified native descriptor transport

The [authenticated read-only descriptor transport](COMPOSEFS-READONLY-TRANSPORT-2026-12-04.md)
**passes its actual native Server/VM gate and frozen-source recovery**.
It supplies bounded generated status/open/read-at RPCs, Process-owned inert pipe
leases, native alias/final-close lifetime and independent Process retirement.
The native fixture uses real generated RPCs and authenticated Process/Thread
objects; public Darwin wrappers remain inactive.

Executed root `f697dbf42f4d578be3a970f35fb96356b5c6dabc`, tree
`c3eaee718e3b6470878280a0e6f66ecedd188b11`, selects server
`09a4e608eaf30e23016674e04bf10a35e56ce273`, tree
`a309224bb326b194194100aa2b4a188978009ae6`.
[Run 47471975119](https://github.com/burdettadam/darling/actions/runs/47471975119)
attempt 1, job `145522447575`, passes **302 actual Server assertions**, all
seventeen transport observations, all sixteen earlier startup cases and all
seven joins. Both native executables built with identical effective settings
for 39 shared translation units. Live/retired GC, 32 sibling access denials and
required cleanup all pass.

CI passes with no skips: **27 VM, 48 startup, 14 Server, 27 build, 11 dependency,
19 source-FD tests, 71 coordinator and 18 startup filesystem assertions**.
Recovery checks all 9,222 tracked source entries and the actual compiled transport
closure. The [verification receipt](local-evidence/readonly-descriptor-transport-2026-12-04/native-attempt-1/verification.json)
has SHA-256 `7aa040e65104516ff22ef6f9e90be51354929de25de3931369989fedcebac43d`.
The [evidence index](local-evidence/readonly-descriptor-transport-2026-12-04/README.md)
preserves earlier focused failures and verified lossless native/build inventories.
The job log was fetched once and the new native run passed without rerunning it.

At that checkpoint, the next increment was shared read-only description
operations and a dormant adapter. Those sources are now implemented above;
their native gate is separate from this historical transport result. Internal
native IPC routing and the paused acknowledgment boundary remain intact.

The previously interrupted results publication completed at root
`141c9b3590078254785b5ddfbb571222066d6d21`, with the exact tree of local recovered
candidate `957058ba4def1800778ca329969c9d3e3aeace60`. Source publication journals
`publish-readonly-server` and `publish-readonly-root` are under
`/workspace/scratch/0f3db3f6377a`; do not replay completed steps. At that checkpoint, the native test
branch retained the exact executed root above. Subsequent results/roadmap
commits do not replace historical executed source.

### Last verified native Server startup

The selected filesystem ownership and **actual native Server continuation now
pass**. `StartupFilesystem` establishes either legacy declarations or the captured
private Composefs context before Server workers and sockets start. The original
waiting child's retained pidfd binds first Process attachment. Actual check-in
attaches before consuming fork readiness, and repeated check-in preserves cwd,
open descriptions and shared offsets.

[Run 47467560941](https://github.com/burdettadam/darling/actions/runs/47467560941),
workflow attempt 1, job `145508034391`, executed root
`af0820ee6b8c23e14b4151053bc3fafdf51e6c95`, tree
`bb218deb2f6b5b77421f0e8dd302f6ce94160690`, and server
`6cea720693d667e5ec55ab7be7a8c2b06beb0db1`, tree
`a8b77f1362f13c749ff49525288369cd84f871d1`. Both native executables built;
all 38 shared translation units had identical effective compiler settings.
The actual Server fixture passes **249 assertions**, with real generated
check-in/credential RPCs, Process/Thread registries, credential-denied fresh opens,
retained reads, repeated check-in, saved-ID restoration and bounded retirement.
All **seven joins** pass through all four receipt layers, and all **sixteen earlier
startup lifecycle cases** remain passing. Live and retired GC preserve the
required image/content lifetime and the other generation.

CI controls pass with zero skips: **27 VM, 48 startup, 11 Server, 27 build,
11 dependency and 19 source-FD tests**, plus **71 coordinator** and **18 startup
filesystem assertions**. Frozen-source recovery verifies all 9,208 tracked
source entries, the exact root/server gitlink, all transported files and the
observed compiler/generated/system/runtime closure. The
[verification receipt](local-evidence/composefs-server-startup-2026-12-04/attempt-5/verification.json)
has SHA-256 `f0eedcf602396e2a8d6136b189f579af07218be44ce2b6699aa71ec73f5a8047`.
See the [Server results](COMPOSEFS-SERVER-STARTUP-RESULTS-2026-12-04.md) and
[evidence index](local-evidence/composefs-server-startup-2026-12-04/README.md).

Four earlier CI attempts remain preserved: checkout URL resolution, fixture
CMake scope, linker Make-rule parsing, and absolute MIG custom dependencies.
The first recovery of the successful fifth run also remains preserved: an
Actions chunk BOM/timestamp contaminated a host-group separator. A scoped
transport parser correction passes **21 recovery controls** and the fresh
recovery now succeeds against the original successful run. All 316 earlier
raw-log/workflow/failed-recovery artifacts remain byte- and mtime-identical.
The 1,938,096-byte build inventory is published losslessly in bounded chunks,
with its independently recorded byte count and digest. Native binaries and
generated source bytes were not recovered or rebuilt; their original observed
hashes are preserved. No completed native run was rerun or replaced.

At that startup checkpoint, the next milestone was authenticated read-only
descriptor transport, now verified above. It adds
bounded absolute-path open, recorded metadata and reads at a supplied offset.
Each Process owns its existing file description through an inert pipe writer
lease; real descriptor identity and authenticated Process/Thread state authorize
each operation. Duplication/final-close lifetime and independent Process/image
revocation must be verified before public Darwin wrapper activation.

The production main is built but not executed. The fixture client is native ELF;
its filesystem observations use the internal handle API. Public Darwin file
routing, launchd/Mach-O execution, fork/exec descriptor behavior, Darwin set-ID
execution and unchanged sudo remain unqualified. Production selection remains
disabled. The full guest ledger stays **9 passed / 10 failed / 5 not run**.
Composefs immutable storage and GC remain separate from SQLite mutable records
and database/native-file recovery.

The completed source journals include `publish-server-startup-server`,
`publish-server-startup-root`, `publish-server-startup-empty-lower`,
`publish-server-startup-upstream-urls`, `publish-server-startup-real-inventory`,
`publish-server-startup-cmake-scope`, `publish-server-startup-linker-dependencies`
and `publish-server-startup-custom-dependencies` under the session scratch
workspaces. Do not replay completed publication steps. The successful executed
source above is distinct from subsequent results-only commits.

### Last verified selector checkpoint

Trusted installation selection and the real parent startup call site are now
implemented. Read the [selection report](COMPOSEFS-SELECTION-RESULTS-2026-12-04.md)
and [installer contract](../install/composefs-installation-selection.md).
The fixed build-time installation root defaults to empty. When configured, the
startup path requires the installer's protected `selection.json`, binds the
policy/image/volume/static helper and compares its permitted native UID/GID with
the independently captured launcher identity. Selection failure is terminal.
The real parent adopts the waiting child and re-establishes non-dumpability
before opening protected inputs and calling the existing coordinator.

Focused local tests, the linked native consumer and both real main translation
unit configurations pass. The actual Linux 7.3 native profile extends all eleven
preserved lifecycle cases with five selector refusals, uses the real native
installer writer, and passes all sixteen cases and six component joins.
[Run 47454186300](https://github.com/burdettadam/darling/actions/runs/47454186300),
attempt 1, job `145463346879`, executed root
`489c189b781c5929cec77bbeda8b62af2bb22692`, tree
`7a0fae4fb3b2262c991621a5c1998b1a45d69062`, and server
`6c4c5c77bbf338f95f161080e74333d34ebcc255`, tree
`af77a0f244701139229e7011d611dc79a1225324`, on observed Linux
`7.3.7-070307-generic`. At that checkpoint the native test branch remained on
that exact source and the following work-branch commit recorded results only.
It has since advanced to the Server continuation candidates above.

CI passes with zero skips: 23 VM, 47 startup, 11 dependency and 19 source-FD
tests, plus 71 coordinator checks. Normal and namespace-pin each report 274
native assertions. All 32 sibling access denials remain `EACCES`; the helper's
three source-FD injected errors and all required cleanup/input-stability gates
pass. Frozen-source recovery verifies 50 root and 90 server inputs, the gitlink,
all seven transported outputs, and independent policy/helper/image/launcher
bindings. The [verification receipt](local-evidence/composefs-selection-2026-12-04/attempt-1/verification.json)
has SHA-256 `0aa1c10f0a0a021d7d272025e0bee44237c1c3d9b88ccb05aed06659caf949b6`.

At the selector checkpoint, full Server/launchd construction, authenticated guest
routing and unchanged sudo remained unqualified. The actual native Server join
is now verified above; launchd and public Darwin routing still require their
own implementation and acceptance. The guest ledger remains
**9 passed / 10 failed / 5 not run**. The configured selector
does not activate guest authority. SQLite persistence and database/native-file
recovery remain separate work.

The completed source journals are
`/workspace/scratch/5ab327458473/publish-composefs-selection-server` and
`/workspace/scratch/5ab327458473/publish-composefs-selection-root`; do not replay
them. The results publication journal is
`/workspace/scratch/5ab327458473/publish-composefs-selection-results`.

### Previous verified coordinator checkpoint

The protected Composefs startup coordinator and dedicated static mount helper
are implemented and pass their complete Linux 7.3 component profile. Read the
[coordinator report](COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md) and
[evidence index](local-evidence/composefs-coordinator-2026-12-04/README.md).

The exact tested root is `fa2260ddbcc55441c7781faa43981c7432ae8d05`, tree
`34d35a679bbc63ad7245d0ba2f4e102b79544e76`, with server
`5e95d19dac4b1ca26f1ad5a79169e048d6d853ef`, tree
`4ab74d24b9172bde12d3cea75846ca6c4bf614a4`.
[Run 47448337650](https://github.com/burdettadam/darling/actions/runs/47448337650),
workflow attempt 1, job `145443420826`, passes on observed Linux
`7.3.7-070307-generic`. At that checkpoint the native test branch remained on that
exact source and subsequent work-branch changes recorded results and architecture
only. The selection run above is the newer executed source.

All five component joins are true through all four receipt layers. All eleven
startup cases pass, including protected-input refusals, actual helper failure
and timeout, terminal capture, parent death and retained-namespace lifetime.
Normal and namespace-pin each report 270 assertions; the original authority,
confinement-loss and capture/drop actors report 466, 205 and 273. All 32 recorded
same-UID sibling denials are `EACCES`. The actual dedicated-helper source-FD
controls preserve errno 22/95/5, with no fallback or attachment and complete
required descriptor/lock retirement. CI checks pass with zero skips: 23 VM,
33 startup, 11 dependency and 19 source-FD tests, plus 71 coordinator assertions.

Recovery verifies all 49 root and 86 server inputs, the exact gitlink, seven
transported guest outputs, complete final inventories, stable inputs and all
required cleanup. The [verification receipt](local-evidence/composefs-coordinator-2026-12-04/attempt-3/verification.json)
has SHA-256 `97065998215f5e37d1aee16c4f01bce1459cfa29018a2b260273d9d49aa659f0`.
This run's static helper SHA-256 is
`2a2ca3f17bf3b8f1e9342dd2f14c74fe87ebca8e1b07fbaf52c41a335920f3df`.
The exact declared system OpenSSL link closure is recorded separately from the
binary hash. It is not a complete static-system-archive content inventory.

The fixture invokes the real coordinator, typed capture/drop and startup
ownership code. It retains the actual `StartupDirectories` pair using a minimal
readonly two-lower kernel overlay. It performs main's recursive slave operation
in its existing namespace, but does not reproduce a live shared-master topology.
The live production request remains empty. Full Server/launchd construction,
authenticated guest routing and all wider qualifications remain unadmitted.
The last full Darling guest ledger remains candidate18: **9 passed / 10 failed /
5 not run**; unchanged sudo is **NOT_QUALIFIED**.

Both earlier failures remain source-bound evidence:

| Attempt | Executed source | Preserved result |
| --- | --- | --- |
| [1](local-evidence/composefs-coordinator-2026-12-04/attempt-1/README.md) | Root `94c4cb1`, server `6d1fc48`; run `47443062762` | Static OpenSSL link failed before VM launch. Explicit archive prerequisite and final Cargo target linkage corrected it. |
| [2](local-evidence/composefs-coordinator-2026-12-04/attempt-2/verification.json) | Root `53c5450`, server `6d1fc48`; run `47446513232` | Static helper and native source-FD controls passed; one-lower readonly overlay setup failed before coordinator preparation. A fresh empty second lower corrected it. |

Local receipts preserve the initial checks, actual Ubuntu archive link regression,
and corrected consumer build/refusal. Offline recovery tools are committed beside
the evidence. Full decoded logs remain in recovery scratch; no Actions artifacts
or caches are used. Each CI log was fetched once after completion.

The completed source publication journals are
`/workspace/scratch/4008a53b65c5/publish-composefs-coordinator-server`,
`/workspace/scratch/4008a53b65c5/publish-composefs-coordinator-root`,
`/workspace/scratch/4008a53b65c5/publish-composefs-coordinator-static-link`,
`/workspace/scratch/4008a53b65c5/publish-composefs-coordinator-legacy-server`, and
`/workspace/scratch/4008a53b65c5/publish-composefs-coordinator-legacy-root`.
Do not replay them. The results journal is
`/workspace/scratch/4008a53b65c5/publish-composefs-coordinator-results`; inspect
its recorded state before any recovery publication.

That checkpoint's next implementation was trusted installation selection and the
complete real startup path, binding authored policy/image/volume identity to the
protected installation and current launcher identity. The selection continuation
above advances that work. Complete the full startup join, then connect an actual
guest open/read route through authenticated Process/Thread identity before
Darwin set-ID exec and unchanged sudo acceptance. Native root ownership cannot
substitute for installation authorization or authored guest policy. SQLite
mutable persistence and explicit database/native-file recovery remain separate
work. The protected integration and PR branches remain outside this work track.

### Prior verified source-FD checkpoint

The strict helper component is implemented and passes its native profile: a small attributed patch against
Composefs `9e20e108876790b34500e24607a76ff2e5377fc5` adds an opt-in requirement
for the original EROFS source descriptor. The fixed helper always selects it;
`EINVAL` and `EOPNOTSUPP` preserve their original errno before a proc-path retry
or mount creation. The default upstream API remains compatible. The exact
upstream tree, patch, resulting tree, all 295 tracked inputs and both Cargo path
packages are checked before compilation. Features remain empty. See the
[source-FD evidence index](local-evidence/composefs-source-fd-2026-12-04/README.md).

Local locked release builds, eight upstream mount unit tests, the pristine
dependency compile refusal, eleven actual Git/dependency controls, seventeen
VM contract checks (one further existing runtime-loader prerequisite skip),
twenty-eight startup controls and fifteen source-FD controls (one further local
ptrace prerequisite skip) pass. The staged local build reaches the unchanged
host-runtime ownership refusal; native runtime packaging remains a CI gate.
The exact published source `5b3aa9f98295c49d72217915aa030b249ac6a569`, tree
`a36b7e9d3151984a06c9d6b0a064957034a485d5`, passes
[run 47433821856](https://github.com/burdettadam/darling/actions/runs/47433821856),
attempt 1, job `145393762332`, on observed Linux `7.3.7-070307-generic`.
The three actual injected source-FD errors preserve `EINVAL` (22),
`EOPNOTSUPP` (95) and `EIO` (5), each returning helper exit 2 before fallback,
mount creation or attachment. Both descriptors close, the image lock releases,
and the exact target/mount table remains unchanged. All five existing lifetime
cases and required per-case/shared cleanup pass with the strict helper. The
original actors pass 466/205/273 assertions, normal/namespace-pin actors each
pass 263, and all 32 same-UID sibling attempts receive `EACCES`.

All four component outcomes, including `source_fd_contract_joined`, are true
through all four receipt layers; all ten broader flags stay false. Recovery
verified all 124 executed source inputs, the exact dependency patch/tree and
seven guest transport outputs, with complete final inventories and stability.
All four CI suites pass with zero skips: 18 VM, 28 startup, 11 dependency,
16 source-FD controls. The [verification receipt](local-evidence/composefs-source-fd-2026-12-04/attempt-1/verification.json)
has SHA-256 `49952d40436ef542ac53eebafaf92e1d729443bb74967a346db1b79fd2fa190e`.
See the [complete source-FD report](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md).
No installed production helper, trusted selector or real guest startup is enabled.
The server gitlink remains `dba11441cdbdeced260b75237bc22e10b6c6ecbc`.
That checkpoint's next implementation was the protected installed helper
coordinator at the real parent-only startup point; the continuation above
retains its tested typed capture/drop owner.

The source publication journal is complete at
`/workspace/scratch/4008a53b65c5/publish-composefs-source-fd-complete`; do not
replay it. The results publication journal is
`/workspace/scratch/4008a53b65c5/publish-composefs-source-fd-results`. The older
unpublished `publish-composefs-source-fd` plan predates adding the preserved logs;
do not publish it. The native test branch remains on exact executed source
`5b3aa9f98295c49d72217915aa030b249ac6a569`; the work branch additionally holds
these results-only documentation/evidence updates.

### Prior native startup checkpoint

The dormant fixed-instance Composefs startup owner is implemented at server
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`. It retains the independently selected
generation through the complete capture/drop transaction and validates the
handoff before Server workers or sockets. The live selection remains empty.
The same native executable now reproduces the parent/launchd-like handshake,
fixed helper retirement, source-FD observation gate and typed handoff in one
existing instance mount namespace. Five fresh-repository cases cover normal,
helper-failure, capture-failure, parent-kill and retained-namespace-FD lifetimes
against upstream GC. See the [startup evidence index](local-evidence/composefs-startup-2026-12-04/README.md).

Local strict consumer compilation, ordinary refusals, 25 explicit-model startup
ownership checks and direct syntax checks of all three affected production
translation units pass. The VM/receipt contracts pass 15 tests with one existing
local loader-precondition skip. The staged protocol/lifecycle suite now passes
27 tests, including six exact authored-size partition controls and eight
cleanup ownership, refusal and descriptor-inheritance controls.

The first native attempt at root `e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`,
[run 47423135236](https://github.com/burdettadam/darling/actions/runs/47423135236),
failed before starting the first lifecycle actor: the reused comparison helper
required a 4 MiB shared object, while the authority fixture authors 64 KiB.
This checkpoint binds that check to the equal, positive, explicitly authored
sizes for both generations. The new regression reproduces the failure against
the frozen original source and passes after correction. The server source is
unchanged. The corrected root `342b978449a3ccea4266199e63c9d934fd4f0274`
reached all five lifecycle cases in
[run 47424502956](https://github.com/burdettadam/darling/actions/runs/47424502956).
Normal and namespace-pin cases each passed 263 assertions, and every case
demonstrated the required GC lifetime. Final outer fixture cleanup then exceeded
the existing 256-object inventory bound, so the combined run correctly failed.
This correction gives each case its own identity-pinned fixture and retires
it through the same bounded cleanup, retaining all original limits. The corrected
root `c24abe5546157d51e299fd9c3477e0ad0435f026` now passes
[run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590),
including all five individually pinned case roots, the shared outer fixture,
process/mount/VM retirement and final host/guest stability. All three component
joins are true through the receipt layers; all ten wider fields remain false.
Normal and namespace-pin actors each pass 263 assertions; the original
466/205/273 controls pass again and all 32 same-UID sibling attempts are denied.
All 116 source inputs and seven guest transport outputs match their exact
bindings. See the [complete startup results](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md).
The original authority/capture controls remain in the same workflow, and a
completed run now additionally requires `startup_owner_joined` at every receipt
layer. The installed-helper/source-FD-only production contract, trusted selector,
real guest startup and unchanged sudo remain unqualified.

## Earlier component evidence

The interrupted Composefs authority increment has been recovered and qualified
at root `0dc0008b74d218d5476725d2720e41408b5b8252`, server
`d74277ce65b9cc3c8006c635261476c00e4127e3`, in
[run 47415431728](https://github.com/burdettadam/darling/actions/runs/47415431728).
It passed 466 normal authority assertions and 205 confinement-loss assertions
on actual Linux `7.3.7-070307-generic`. Explicit guest policy, actual repeated
native-FID isolation, alternate policy on the same image, retained-description
lifetime and complete cleanup passed. The original failed run is preserved;
its flat/nested helper-response mismatch was corrected with a focused regression.
See [authority results](COMPOSEFS-AUTHORITY-RESULTS-2026-12-04.md) and
[both native receipts](local-evidence/composefs-authority-native-2026-12-04/README.md).

The subsequent dormant path-based Composefs capture/drop factory is now
qualified in its fixed native component profile at root
`3530242a743154ca6315daa1212c19a1a55581bb`, server
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`, in
[run 47417239407](https://github.com/burdettadam/darling/actions/runs/47417239407).
It shares the fixed native preparation with the directory-backed transaction,
opens protected inputs after effective-ID changes and confinement, and preserves
terminal failure after mutation. The new single-generation actor passed 273
assertions, retained one root descriptor and restored its signal mask. Its
independent observer saw ordinary native IDs 1001, zero capabilities,
no-new-privileges one and dumpability zero. The wrong-image actor terminated 71
before readiness with empty stdout. The original 466/205 controls passed again;
all 20 same-UID sibling attempts were denied and cleanup/stability passed.
Both join fields are true through all receipt layers; all ten wider fields
remain false. Focused local builds, ordinary refusals and the 45/17
transition/owner controls pass. The recorded baseline GCC direct-inclusion
warning and local loader-precondition skip remain explicit. See the
[capture/drop receipts](local-evidence/composefs-capture-2026-12-04/README.md).

That capture/drop checkpoint established the next target: instance
mount/namespace/ref/GC ownership around the tested transaction. The current
continuation implements its dormant owner and adds the five native lifecycle
controls described above; their exact execution and cleanup status is recorded
in the current continuation. Production selection,
authenticated guest filesystem routing, writable identity/copy-up, Darwin exec
and unchanged sudo remain separate unqualified gates. SQLite remains the planned
mutable-record store. The last full guest ledger remains 9 passed / 10 failed /
5 not run; no fresh guest sudo result is implied.

The preceding continuation completes the
[Composefs responsibility investigation](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md).
The first native attempt at root `8a1dc9e1269e57ef82175270bcb02c698be31890`
passed [run 47369252062](https://github.com/burdettadam/darling/actions/runs/47369252062)
on actual Linux `7.3.7-070307-generic`. All five gates passed: identity,
source-FD mounting, strict integrity, attached-mount live GC and the separate
plain-EROFS control. Thirty-two source inputs are frozen at that tested commit.
The actual helper calls pinned composefs-rs v0.10.1 for import, image creation,
content sharing, mounting and GC; it implements no second CAS or collector.

Upstream GC retained A's unopened unique payload after its named reference was
removed and the mount helper exited. After normal mount/actor retirement it
collected A's image and unique data while retaining B/shared data. All five
integrity negatives refused at the required point. The two-generation fixture
used 7.29 MiB allocated with Composefs versus 11.20 MiB as separate EROFS images;
adding B used 160 KiB versus 4.16 MiB. These are bounded fixture measurements,
not general compression or performance rankings. Full evidence and independent
reviews are in the [evidence index](local-evidence/composefs-2026-12-04/README.md).

That comparison led to the distinct dormant Composefs generation binding now
qualified above. Its observed FIDs and mount IDs repeat across images; the new
join binds them to validated image selection, explicit guest policy and
volume/generation and verifies stale-key refusal. Guest mode-zero policy was
preserved but not enforced in the comparison alone. SQLite remains planned
mutable-record persistence. At that comparison's source, startup capture/drop,
production activation, guest execution,
writable copy-up, Darwin exec and unchanged sudo remain unqualified. All ten
wider fields remain false. The existing EROFS/server source and test branch
are unchanged; the results checkpoint adds reports and evidence outside the
frozen inputs.

The preceding continuation implements the dormant typed EROFS backing and joins
it to the existing filesystem authority, path resolver, Process filesystem
methods and regular open descriptions. Original explicit guest policy is bound
to fresh native identity-only FID objects. It retains one idle root descriptor,
opens temporary or granted data descriptors on demand, and preserves guest
permissions independently of the readable native projection.

Root source `c7e93bc14734533b999d3bd2baec26f1147a1db1` with server
`133749c3c826f4f7bf3ecfb66e77ad9553aa4e34` passed
[run 47347721013](https://github.com/burdettadam/darling/actions/runs/47347721013)
on actual Linux `7.3.7-070307-generic`: 307 positive-path assertions and 202
confinement-loss assertions. Both actors ran with independently observed ordinary
native identities; all eight sibling probes were denied. Source/output bindings,
descriptor retirement, normal EROFS/procfs unmount, child/VM cleanup and input
stability passed. All 94 bound inputs are frozen at that source.

The first failed attempt is preserved. Review found both the wrong EROFS UAPI
constant and an inherited procfs view inconsistent with the private PID
namespace; both were corrected without weakening product checks. The checkpoint
also fixes partial-clone publication fetching unrelated promised blobs; its
12 focused tests passed. Final checkpoint additions are reports, compact evidence
and that separately tested publication fix, outside the frozen native inputs.

See the [EROFS authority results and diagrams](EROFS-AUTHORITY-RESULTS-2026-12-04.md),
[complete receipts](local-evidence/erofs-authority-2026-12-04/README.md), and
[persistent architecture boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md).
The current startup increment adds the dormant whole-instance owner around the
Composefs capture/drop transaction qualified above. The earlier EROFS component
fixture captures before changing effective/filesystem IDs and does not qualify
that production transition. Live selection, authenticated guest routing, Darwin
exec and unchanged sudo remain unqualified; all ten wider fields remain false.

The user's Composefs question prompted a [pinned-source assessment](COMPOSEFS-FIT-2026-12-04.md).
The completed comparison above supplies that assessment's requested native
evidence. Its bounded authority prototype and native capture/drop follow-ups now
pass above; complete production startup and activation remain unqualified.

The preceding [Linux 7.3 backing comparison](EROFS-LINUX73-RESULTS-2026-12-04.md)
passed at source `042f41aaa3efb138af79e00f5f6c2186aa96f6be`, including read-only
mounting, lazy reads/mappings/inert Linux exec, FID alias/reopen behavior and
same-image remount identity. Those historical receipts and two earlier harness
failures remain in [its evidence](local-evidence/erofs-linux73-2026-12-04/README.md).
Libarchive retains archive mechanics; the earlier OverlayFS qualification does
not transfer to an EROFS lower.

The preceding [Linux 7.0 comparison](EROFS-BACKING-RESULTS-2026-12-04.md) remains
valid historical evidence: source-FD mounting returned `EINVAL` / `Non-string
source`, while a protected readable directory projection supported lazy access
through one retained root FD. The runner host itself still uses Linux 7.0; the
new experiment supplies Linux 7.3 inside a bounded KVM VM without a new host or
paid infrastructure. Kernel release alone is not a production admission rule.

The preceding continuation extends the shared resource installer to XZ/liblzma's
62 public resource entries, corrects literal names in staged install manifests,
and qualifies the actual native protected-generation capture/drop component.
The normal configure, XZ archive build and three selected CTests passed; a
separate normal archive installation verified 62 entries and five shared core
ancestors. After a compiler-driver correction, the focused native job passed at
root `7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6`: actual capture, permanent native
identity drop, retained protected reads, descriptor retirement and wrong-digest
termination all passed. The original failed build and successful rerun are
preserved. This qualifies only the fixed six-entry native component; live
selection, filesystem activation, guest execution and sudo remain unqualified.
See [continuation results](XZ-AND-NATIVE-CAPTURE-2026-12-03.md) and
[native receipt](local-evidence/native-capture-qualified-2026-12-03/README.md).

The preceding checkpoint replaces the checked-in certificate inventory with shared
native libarchive installation. Producer-selected entries generate the existing
guest catalogs and standard pax archives; the same mechanism installs the
host-certificate backup resources. The actual normal configure and both archive
targets passed, all four selected CTests passed (23 focused cases), and a private
normal installation matched 315 selected objects plus five shared ancestors.
See [libarchive installation results](LIBARCHIVE-INSTALLATION-REFACTOR-2026-12-03.md).
No runtime catalog migration or activation is included.

The preceding checkpoint pins the dormant native generation capture-and-drop
transaction and records a passing normal server build with all five selected
CTests passing. See [native transition results](NATIVE-GENERATION-TRANSITION-RESULTS-2026-12-03.md)
for the exact source scope, tests, preserved failures and native qualification
limits. Production selection and activation remain inactive.

Its parent metadata checkpoint, `6dba5be2353725c06bd8a6310c7b7d68d2636399`,
adds **456 explicit installation declarations** for certificate resources,
command manuals, the shared section-6 manual directory, and the host-certificate
importer/backup resources. See
[installation resource results](INSTALLATION-RESOURCE-RESULTS-2026-12-03.md).
The earlier main-merge build scope below remains historical to that checkpoint.

## Current source

| Repository | Branch | Current source |
| --- | --- | --- |
| `burdettadam/darling` | `work/sudo-metadata-exec-batch` | This checkpoint's published root tree; verify the live branch head. |
| `burdettadam/darlingserver` | `work/sudo-runtime-foundations` | `79cd8ba14bc11d181373a4c2c13a68074908a17c` |
| `burdettadam/darling-xnu` | `work/sudo-owner-denial` | `2c7ac55e4b9cf98e49ddcf375f988784413fb727` |
| `burdettadam/darling-Libinfo` | `fix/cold-account-initialization` | `0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8` |
| `burdettadam/darling-openssl_certificates` | `work/producer-guest-metadata` | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |
| `burdettadam/darling-liblzma` | `work/producer-guest-metadata` | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |

The preceding root merge `d2bcdc2952c672c79e80bd7aca70e7c6eb4ce120` combined
upstream `master` at `1afb443bc60b6fdcc67ec8afbbdad891d7226462`
with first parent `db8e943651d6d0407481b6401b5c73d8870c0de5`. The server's preceding
merge, and the preceding XNU and Libinfo merge commits, preserve both ordered parents
from their respective upstream `main` merges. Libutil selects
`423b1cc3da30228714511ba1deca8d228401a697`,
whose tree equals the prior PTY fix. PCRE remains
`6f67e33869a2b08da9465034c41e64e16fc7faf9`.

That preceding merge's final local implementation/build scope is
`784cccc30a49f49cb583a809a46abecd651bcb96`, tree
`14869ff9e975da5e83e3d042e5a1f98908b73c2a`. This is a local test scope,
not a separately published branch head. The final root publication differs
only in reports and compact evidence. See the
[main merge and roadmap report](MAIN-MERGE-RESULTS-2026-12-03.md) for exact
source scopes, failures, repairs, qualifications and normal-build receipts.

The new resource implementation was configured normally at local commit
`097779f2d829c3bd7de91643e0bcae2d5c9ef3e4`, tree
`a3543420332c50862fd1d10d89242c25985636f0`. Its 456 declarations have focused
actual-producer evidence. Publication adds configuration receipts and report
updates; it does not assert a new whole-image census or guest qualification.

The native transition's normal integration used frozen local root
`8796b888b383b125b1add12600174655b153940d`, tree
`c9427fe2b7243dcc3a83bcdf3585162dee550c67`, and published server `c15daa9`.
Explicit configuration passed, the actual `darlingserver` and
`dserver_protected_generation_test` targets built, and all five selected CTests
passed in the first composed attempt. All 136 initialized selected providers
remained exact and clean. The final publication differs from this tested root
only in reports and compact evidence; the built artifact's generated revision
remains `8796b888b`. See
[normal integration evidence](local-evidence/native-generation-transition-2026-12-03/normal/README.md).

## What the preceding merge completes

The merge retains authored resource policy and the loader's managed exec gate,
adopts upstream core build units and the real DNS-SD producer, and joins both
sides of the updated XNU/server interface. Blocking-work ownership now survives
cancellation and discarded microthread stacks without allowing stale completion
to detach a replacement wait. Prepared admission and wake controls, stack reuse,
and the final migration/lock handoff received focused tests and independent review.

The normal configuration and selected production targets were built locally.
All 11 selected CTests have passing results across their recorded scopes; one
fixture needed the new restartable signal constant and an exact mask-restoration
control. Only the failed and previously unstarted tests were rerun. The final
composition uses the published Libinfo merge and removes the temporary root
link bridge. Full CLI installation and guest qualification were not rerun.

Libinfo's API write was refused with HTTP 403. The user-requested browser
Sync fork action completed the exact reviewed two-parent merge; readback verified
its tree and ancestry. Its old API plan is **superseded: do not replay it**.
The unchanged journal at batch zero is historical, not a completed API receipt.

## Resume publication without conversation payloads

Use [CHECKPOINT-PUBLICATION.md](CHECKPOINT-PUBLICATION.md),
`prepare-checkpoint-publication.py`, and `publish-checkpoint.js`.
New version 3 plans bind all ordered parent commit/tree pairs, reuse blobs from
all verified parent trees, and retain the first-parent branch lease. Version 2
single-parent plans remain readable without rewriting. Parent/tree and commit
readbacks must match before the non-forced ref update.

Use the current 128 KiB soft transfer target and 256 KiB hard cap where whole
blobs fit; local reads stay at 8 KiB. Keep payloads in files and orchestration
memory, and save each acknowledged tree in the atomic journal. Commit size and
transfer batch size are independent. Do not replay completed old uploads, the
72 MB interrupted plan, or the separate 61 MB preparation proof.

The startup server publication is complete at
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`; its verified journal is
`publish-composefs-startup-server` under `/workspace/scratch/4008a53b65c5`.
The matching original root source is
`e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`, with completed journal
`publish-composefs-startup-root`. The authored-size correction is complete at
root `342b978449a3ccea4266199e63c9d934fd4f0274`, with journal
`publish-composefs-startup-partition-root`. The per-case cleanup continuation
is complete at root `c24abe5546157d51e299fd9c3477e0ad0435f026`, with journal
`publish-composefs-startup-cleanup-root`. Its native attempt is
[run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590).
Read the journal and live branch head before resuming publication. The result
checkpoint uses `publish-composefs-startup-results`; preserve both failed attempts
and the verified successful third attempt. The test branch remains at the exact
tested root while the work branch records these results; do not rerun a passing
native attempt merely to recover its outcome.

The preceding capture/drop source publications are complete: server
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2` and root
`3530242a743154ca6315daa1212c19a1a55581bb`. Their verified journals are
`publish-composefs-capture-server` and `publish-composefs-capture-root` under
`/workspace/scratch/4008a53b65c5`. The latter root includes the recovered failed
and successful authority receipts. Do not replay either completed source
publication. The new capture/drop native attempt passed in
[run 47417239407](https://github.com/burdettadam/darling/actions/runs/47417239407),
bound to that exact source pair. Its result-only checkpoint uses
`publish-composefs-capture-results` under the same recovery root. Read that
journal and the live work-branch head before resuming an interrupted publication;
do not rerun a passing native attempt merely to recover its outcome. The test
branch stays at the tested source, while the work branch records these results.

Current recovery root is `/workspace/scratch/4008a53b65c5/darling`, restored from
the published fork with the selected server checkout. Earlier scratch roots and
normal builds may no longer exist; use committed source and compact receipts.
The older normal source/build paths were
`/workspace/scratch/77906fa79d60/normal-cli-source` and its `normal-cli-build`
sibling. Earlier merge plans used `/workspace/scratch/79e0bb195ad2`;
compact recoverable receipts are in
[main merge evidence](local-evidence/main-merge-2026-12-03/README.md) and
[native transition evidence](local-evidence/native-generation-transition-2026-12-03/README.md).
The installation-resource and server-transition uploads are complete; do not
replay their saved plans. Read the final root publication journal before resuming
an interrupted transfer. Local implementation and publication-candidate refs
retain the pre-publication source scopes independently of canonical API commits.
Recover code from the published Git trees and source hashes, not chat payloads.

The interrupted libarchive upload is now complete at root
`54aea069b91efd5da26c3b2333dd5c8b957a4b96`, tree
`1c121b5bbc867ff7cbf1ae4ca45eb2eeb4c93a5d`. Its six-batch journal and remote
commit receipt are complete; do not replay them. New continuation work and
publication receipts are under `/workspace/scratch/38e1d250c8b3`. The normal
continuation implementation is `1a5304717fe45eeb6828f4f230e15a9037c5db5f`.
Its resource source publication is `96697e54bc9630babe12770b4e761d2d2eae98a6`;
the compiler-driver correction and successful native test use
`7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6`. Both publication journals are
complete. [Hosted run 47283509707](https://github.com/burdettadam/darling/actions/runs/47283509707)
passed `capture_transition`; the two older jobs skipped. Final checkpoint edits
add only documentation and the native receipts to that tested source.

The EROFS investigation and diagnostic publications are complete at
`7f023225c3f5a2f0c0a66202259ca3bb1eb162e6` and
`ce979c8b2045280715424b7e2c823fb409e74aff`. Their publication journals are
`publication-erofs-investigation` and `publication-erofs-diagnostics` under the
same continuation scratch directory; do not replay either completed upload.
The results publication uses `publication-erofs-results`. Recover the exact
source and both failed hosted attempts from the committed
[EROFS evidence](local-evidence/erofs-backing-2026-12-04/README.md), including the
initial log-retrieval limitation and reconciled diagnostic receipt. The later
user-authorized Linux 7.3 VM supplied the relevant capability-profile change.
The current authority implementation and correction publications are complete
in `publish-erofs-authority-server`, `publish-erofs-authority-root`,
`publish-erofs-authority-server-fix` and `publish-erofs-authority-root-fix` under
`/workspace/scratch/38e1d250c8b3`; do not replay them. The final results plan is
`publish-erofs-authority-results`. Recover the passing source and both authority
attempts from the committed evidence.

## Remaining roadmap and boundaries

The earlier directory-backed protected reader, validation-only startup handoff
and transaction are implemented. That dormant transaction completes effective/filesystem identity
changes and non-dumpability before opening a protected generation, then retains
that confinement through the permanent real/saved-ID drop and handoff. Its
failure paths after mutation retire captured input and terminate. Focused
evidence includes 45 modeled transaction controls, 28 actual reader/native
ordinary-preflight controls and 17 existing modeled-capsule ownership controls.
Its recorded normal build confirmed composition. Its separate actual native
fixture qualified that capture/drop component on its observed host and six-entry input.
All 23 captured descriptors retired, the wrong-digest child exited 71, the
private fixture was removed and both children were reaped. This does not prove
full-image descriptor capacity or arbitrary startup signal-handler discipline.

Production selection is still empty and activation remains `EOPNOTSUPP`.
The dormant EROFS and Composefs authorities now pass their fixed Linux component
profiles using one retained root per generation; do not grow the old per-entry
descriptor strategy. The new Composefs capture/drop factory reuses the fixed
native preparation and passes its 12-entry actual native profile above. The
dormant startup owner and checked parent-only transfer before Server workers are
implemented. Its fixed fixture launches/reaps the helper, closes temporary
source descriptors and completes capture/drop in the existing instance namespace
while a launchd-like child waits. The completed five-case lifecycle and bounded
cleanup of each case and the shared outer fixture are recorded in the
[startup results](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md). Full production startup
is not inferred from the fixture or direct syntax checks.

Retirement belongs to the last process and namespace reference, not merely
server exit. Keep the selected image object, registration and unique data pinned
through that attached lifetime, then allow upstream GC after retirement while
preserving other selected/shared data. A namespace descriptor deliberately extends
that lifetime. Keep per-case fixture cleanup bounded and required for acceptance.
The plain-EROFS investigation remains its own control. Capture hashes regular
payloads before readiness; later opening proves descriptor retirement and
reopening, not first-ever access or full-image startup performance.

The strict source-FD helper component now passes its own
[native profile](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md), including all three
injected refusals and fresh lifetime/cleanup evidence. The next production
admission work is the fixed protected installed helper coordinator, protected
ancestry/runtime ownership and trusted selection. Keep the independent native
trace controls alongside the helper's enforced policy. Preserve image-writer exclusion,
ordinary sibling/guest denial, and existing mount identity. The empty-generation
branch still restores dumpability one and must never handle a populated immutable
owner. The component uses private propagation; live slave propagation, retained
startup directories and actual launchd descendants remain unqualified. Compare
a maintained supervisor only if a concrete retirement requirement demands one.

Complete actual startup through the existing parent-only initialization boundary,
then implement one authenticated guest open/read
slice using the shared Process/Thread credential and lifetime checks. Development
handles do not constitute a guest FD ABI. A separate EROFS-lower OverlayFS
comparison must establish identity, alias/copy-up and upper permissions.
See the [specific backing and selector handoff](PROTECTED-AUTHORITY-NEXT-2026-12-03.md).
Complete installation authoring, trusted boot/image selection, authenticated
filesystem/descriptor routing, native fork/exec delivery and independent
saved-ID guest controls remain required. Full-image scale and trusted startup
signal/failure discipline remain explicit requirements.
Unchanged sudo/PAM/policy/PTY behavior and actual delivery/package lifecycle
remain subsequent acceptance gates.

The last full installation census is still the earlier measured **9,691 authored
of 11,847 paths, with 2,156 undeclared**. The later 305-path resource addition,
456 declarations and 62-entry XZ family have separate focused evidence. The upstream merge
also changes producers; no new global total or completion percentage is inferred
without an installation. Private service/account resources still require their
distinct ownership and path policy; no blanket root-ownership fallback was added.
The last real guest ledger remains candidate18: **9 passed / 10 failed / 5 not
run**. See the [protected reader/resource checkpoint](PROTECTED-GENERATION-RESOURCES-2026-12-03.md)
for that component's original scope.

Keep all development on the user's forks. Preserve `integration/sudo-replacement`
at `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
`e90c7efd507719a14f83a31f6870991bb04a01ad`. The separately held libkqueue receipt
and native StackPool failure-handling drafts remain excluded. Existing explicit
installation policy and privilege boundaries still apply. No AWS instance was
used. The bounded native component investigations used the existing public GitHub
runner and `ci-approval` environment, with no caches or artifact uploads. Keep
later justified hosted execution within the same approved cost constraints.
