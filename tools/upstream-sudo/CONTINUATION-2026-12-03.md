# Recovered continuation and completed development batches — 3 December 2026

**Historical checkpoint:** the subsequent user approval and development work
are recorded in the [approved development continuation](CONTINUATION-APPROVED-DEVELOPMENT-2026-12-03.md).
The approval requirements and component versions below describe this earlier
checkpoint; they are not a request to repeat the later authorization.

**Replacement remains NOT_QUALIFIED.** The interrupted work has been recovered,
checked and published on the user's public forks. This checkpoint adds ordinary
Thread registration rollback, fixed native payload observations, and package
lifecycle input preparation. It does not replace the last full guest ledger:
candidate 18 remains **9 passed, 10 failed and 5 not run**.

The user's instruction is to recover the previous **Integration Results Review**
history and proceed with all remaining work. The screenshot's 150-host-test
checkpoint was followed by a partially completed local batch. The recovered
checkout contained that later work and its evidence. The [previous continuation](CONTINUATION-2026-12-02.md)
preserves the longer history; this document is the current continuation entry.

## Published work and exact sources

| Work | Exact source or evidence |
| --- | --- |
| Retained installed payload capture | Server `ff079c642447956adaa60c7666fb3d48b0268cc6` |
| Shared-owner-first Process registration and prepared cleanup | Server `c0942ccd003b181db7ab389539a8e9e7914df695` |
| Recovered root payload, installation and uninstall composition | Root `30894011962c417b842d238dc365ab071edbd70e` |
| Native protected-payload control implementation | Root `ec9842fad4cb224f9b0905573cc4a022995f06e1` |
| Executed native-control composition | Root `60111e1c62422bba8848904039d02a117fa0e420`, server `c0942ccd003b181db7ab389539a8e9e7914df695` |
| Ordinary Thread registration and rollback | Server `1eb530e41636204ab30dba69f90b4844464667a6` |
| Root package preparation, test registration and final evidence | The root checkpoint containing this document, on `work/sudo-metadata-exec-batch` |
| Unchanged XNU component | `25f43c3bf5ae3bbc837f00470883e3bafe9e48b1` |
| Unchanged Libinfo component | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged upstream sudo source | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |

The server development branch is `work/sudo-runtime-foundations`. The native
test commit retains its own test-branch history and exactly the root source tree
of `ec9842f`; it contains neither the later Thread fix nor package preparation.
No native result is attributed to those later changes.

## Recovered interrupted batch

The [payload and Process lifecycle report](PAYLOAD-LIFECYCLE-BATCH-2026-12-03.md)
records full-install payload size/SHA256 observations, a retained protected
snapshot and readable source, and an installer-matching sealed copy. The copy
does not upgrade the caller's access to the source. Installation still supplies
explicit guest UID/GID/mode declarations; native ownership remains a backing
constraint rather than a replacement declaration source.

Process registration now obtains a shared owner before native acquisition and
uses a prepared cleanup worker/queue on rollback. CMake's installation order
places shutdown and aliases before component payloads and metadata finalizers.
The direct uninstaller preserves the explicit selected prefix across elevation,
requires shutdown and removes only bounded known metadata before its launcher.
The missing report/index and previously ignored root tests were included in the
published recovery.

That batch's **19 focused drivers passed in 39.983 seconds**, with 865 source
objects stable before and after. Its original evidence remains separate from
the larger local composition below.

## Ordinary Thread registration

The [Thread ownership record](https://github.com/burdettadam/darlingserver/blob/1eb530e41636204ab30dba69f90b4844464667a6/tests/thread-lifetime-ownership.md)
describes the production change and the exact scope of its controls.

`Thread::prepare` creates shared ownership and the prepared cleanup job before
native Thread or semaphore acquisition. The existing native identity discovery
remains in the resource-free constructor. Registry preparation reserves an
identity before initialization; native acquisition checks each failure, and
Process-list insertion is the last fallible initialization step. The pending
owner commits only after Registry publication.

Rollback destroys acquired semaphores and releases the native object through
the existing narrow cleanup lane. A self-reference remains until actual native
disposal, including when another native reference survives the initial release.
Disposal matches the exact current native object. Process-list retirement
compares owner identity, so an old same-ID Thread cannot erase its successor or
fail merely because that successor retired first.

The unchanged prior source executes 25 common controls with **16 behavioral
failures**. The new source passes **35/35** controls under UBSan and separately
under ASan/UBSan with leak scanning disabled. The initial baseline compilation
failure and the unsuccessful LeakSanitizer attempt remain in the evidence;
LeakSanitizer reported its ptrace environment limitation. Neither is recast as
a passing run.

The Call ownership controls pass **16/16**; the cleanup worker passes **6/6**
including 14 startup allocation refusals; and the existing exec-attempt controls
pass **146/146**. Both changed CMake/CTest targets build and pass. Complete
production `thread.cpp` and `call.cpp` also pass bounded GCC syntax checks with
their real headers and generated RPC/RT-signal headers. There was no complete
server link, real dtape teardown or guest execution in these local controls.

Kernel bootstrap, native identity discovery, credentials and parent selection
are unchanged. General `kernelAsync` allocation/exception behavior and normal
Process-death dispatch remain separate lifecycle work.

## Native payload result

The [native payload report](NATIVE-PAYLOAD-RESULTS-2026-12-03.md) records successful
[run 47066108124:1](https://github.com/burdettadam/darling/actions/runs/47066108124),
job `144113402203`, on the approved standard public Ubuntu runner. Its workflow
timestamps span 60 seconds. All 21 mandatory PASS observations and cleanup
completed; the optional FUSE fixture remains `NOT_RUN`.

An ordinary native reader opened its own readable source after dropping
privilege, captured the expected installed bytes into a distinct sealed copy,
retained that copy across snapshot-owner release, and refused malformed,
unprotected or wrong-generation records. The fixed same-object, same-length
source-byte change caused `ESTALE`; restoring the source allowed a later
positive capture. All four copy seals were observed and write/grow/shrink
attempts were refused. All children were reaped and the fixture was removed.

This demonstrates protected input handling and immutable matching copies on
that native configuration. It explicitly does not make the installed source
immutable. All eight guest/runtime qualification fields remain false. The
retrieved raw workflow log, original grouped files and verified hashes are in
the [native evidence index](local-evidence/protected-payload-2026-12-03/hosted/index.json).

## Package lifecycle preparation

The new [package lifecycle preparation](PACKAGE-LIFECYCLE.md) consumes actual
same-run acceptance, a sealed package-artifact result, the current `.changes`
and archives, and the fixed previously downloaded historical baseline ZIP.
It re-inspects native archive metadata/content, checks real Debian version
ordering, binds input hashes and rechecks the source/runtime and input cohort
before publishing a plan. Bounds, output exclusivity and deadlines fail closed.

The exact migration is the five historical `amd64` CLI components to five
`all` components plus `darling-core-native:amd64`, including native-file ownership
transfer and its reverse during rollback. All 20 local controls pass with real
native archive builders/readers and version comparison. Prior guest/live
qualification and release pins are modeled only inside those test fixtures.

Successful preparation still means **NOT_EXECUTED** and
`execution_ready=false`; every runtime/package/rollback qualification remains
false. It installs nothing and writes no lifecycle success status, JUnit cases
or package phase seal. Three concrete execution requirements remain:

1. A transaction-capable private package root with actually installed native
   dependencies, bounded owned-process cleanup and unchanged outer runtime.
2. An ordinary package configuration path that finalizes the declarations and
   payload generation for the actual installed package set, including partial
   upgrades and removals.
3. Independent package-state and guest witnesses for fresh install, authentic
   baseline upgrade, native removal and actual rollback to that baseline.

The second item is a newly documented packaging gap: `debian/rules` stages
individual CMake components, while the full-install generation and payload
finalizers intentionally skip component installs. The qualification runner must
not invent authority metadata absent from normal package installation. The
existing isolation control's fixed read-only package query does not implement
a general package transaction supervisor.

## Final local composition and future test cohorts

The [combined evidence index](local-evidence/thread-package-2026-12-03/index.json)
binds all reports, source inventories and logs. The final focused runner passed
**22/22 direct drivers in 47.278 seconds**, with **885 source objects** identical
before and after. The expanded acceptance controls passed **71 tests**.

These runs used the recorded working-tree bytes before publication, based on
root `ec9842f` and server `c0942ccd`. The hashed source files were verified
against the published server and final root working tree. The later commit
identities are publication checkpoints, not a claim that those refs themselves
were the HEADs at test execution.

Future complete compositions require **155 unique host test names** and
**33 unique sudo recipe names per layout**. The new names are
`darlingserver_thread_registration` and `upstream_sudo_package_lifecycle`.
The actual standalone recipe CMake configuration registers 31 names with its
two opt-in input/build tests disabled, as intended. These are required cohorts
for a future full run, not a claim that all 155/33 ran in this continuation.

The latest full guest execution remains [candidate 18](EIGHTEENTH-CANDIDATE-RESULTS.md),
root `092e31bc8e46d751a4eddfbeb335c1da5c266bf7`, run `47006150795:1`, job
`143911697024`. Its 146 host cases and both 32-case sudo recipes passed. Its
unchanged guest ledger is **9 passed / 10 failed / 5 not run — NOT_QUALIFIED**.
Privileged entry and trusted-lower ownership still fail their preconditions;
downstream credential, sudo/PAM and copy-up behavior remains unqualified.

## Remaining work and preserved review boundaries

The complete filesystem authority still needs coherent query, access and
mutation behavior, trusted installed ownership, persistent prefix origin,
ordinary write/copy-up, alias consistency and restart observations. The actual
fork-boundary credential installation and independent managed-exec completion
witness remain unfinished. Early registration is not completion, and modeled
host ownership does not establish a guest credential transition.

Two previously stopped delegated tasks remain paused. Automatic approval review
rejected the XNU ancestor-resolution implementation with the stated reason
**“flagged for possible cybersecurity risk.”** It also stopped the libkqueue
public process-event receipt repair/control. Neither was retried, redirected
or included in these published batches; the latter's isolated untested draft
remains outside this composition.

The saved-ID target contract separately needs permitted evidence and explicit
maintainer approval under [AGENTS.md sections 3 and 10](../../AGENTS.md).
Recovered proposed answers are not that approval. Preserve the unresolved
diagnostic and missing guest gate until both the decision and its independent
runtime test exist.

Once those prerequisites are met, execute unchanged sudo, policy, PAM
password/account/credential/session and command/terminal controls; then finish
normal-path delivery and real native package install, upgrade, removal and
rollback. Keep positive controls for every rejection case. All independent
gates must pass on one exact candidate before replacement qualification or any
upstream submission is considered.

## Fork and resource constraints

All implementation, review and publication remain on `burdettadam` forks. No
upstream issue, PR, comment or message was created. The protected root refs were
re-read remotely on 3 December and remained:

| Protected ref | Preserved commit |
| --- | --- |
| `integration/sudo-replacement` | `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` |
| `fix/sudo-command-listing-path-iteration` (upstream PR #2831) | `e90c7efd507719a14f83a31f6870991bb04a01ad` |

Continue with short scoped local checks and coherent component commits. Use
only the existing `ci-approval` environment and standard public GitHub-hosted
runners for justified native/full executions; no paid infrastructure, Actions
caches or artifact uploads are authorized. This continuation ran one additional
bounded native control and no new complete Darling build or guest experiment.
