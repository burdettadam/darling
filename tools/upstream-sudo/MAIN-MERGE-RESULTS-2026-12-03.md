# Upstream main integration and remaining sudo work

3 December 2026. The development branches now incorporate the reviewed upstream
default branches through real two-parent merges. Root's upstream branch is named
`master`; the server, XNU and Libinfo upstream branches are named `main`.
**Unchanged upstream sudo remains NOT_QUALIFIED.** This checkpoint completes the
merge integration and its focused local controls; it does not activate protected
filesystem authority or replace the installed sudo.

## Source and publication

| Repository | Development branch | Published component | Incoming upstream parent |
| --- | --- | --- | --- |
| Root | `work/sudo-metadata-exec-batch` | Recover this checkpoint's published root tree. | `1afb443bc60b6fdcc67ec8afbbdad891d7226462` |
| Server | `work/sudo-runtime-foundations` | `04fca0b245fa390097d953e4212bb5284856433d` | `36ca2097a522915409b871af976c695dca2bcde0` |
| XNU | `work/sudo-owner-denial` | `70339e50e7926448f75f7591e5b5723b8c06b8e5` | `ebcb58c17d188c896d9181e669fa0c4a1f13bea7` |
| Libinfo | `fix/cold-account-initialization` | `0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8` | `7e9027281f09a74717e8a09b764cdbd6bac5c6d4` |

Root retains ordered parents `db8e943651d6d0407481b6401b5c73d8870c0de5`
and `1afb443bc60b6fdcc67ec8afbbdad891d7226462`. The final local implementation
scope is `784cccc30a49f49cb583a809a46abecd651bcb96`, tree
`14869ff9e975da5e83e3d042e5a1f98908b73c2a`. Later root checkpoint changes are
reports and compact evidence. The local scope is preserved for test provenance;
read the live fork branch for the canonical published root commit.

The libutil pin advances to `423b1cc3da30228714511ba1deca8d228401a697`.
Its tree is identical to the previous selected PTY-declaration fix, so a
redundant content merge was unnecessary. PCRE remains at
`6f67e33869a2b08da9465034c41e64e16fc7faf9`.

The server and XNU publications match their reviewed local trees and exact
ordered parents. Libinfo's API upload was refused with HTTP 403 before any
batch acknowledgment. At the user's request, the connected browser's
**Sync fork → Update branch** action merged upstream into the same work branch.
GitHub readback confirmed tree `fac7f995440453a2dfc1dfbaa5b2c1d1d9b0c202`
and parents `52801f36331f16328d8c532684b207933196ff8a`, then
`7e9027281f09a74717e8a09b764cdbd6bac5c6d4`, exactly matching the local merge.
The temporary root-level Libinfo link bridge was removed. The old API plan is
superseded and must not be replayed; its unadvanced journal is preserved honestly.

## Integration changes

The root merge retains the authored resource hooks while adopting upstream's
core build units. Imported core units omit the associated producer declarations.
The real mDNSResponder client replaces the old DNS-SD shim, and its root-owned
guest declaration retains mode `0755`. Native installation remains owned by the
upstream producer. Its controlled native fixture installs mode `0644`; that
observation is kept separate from the authored guest policy.

The loader retains the managed exec-completion gate after successful loading,
stack construction and image metadata. Upstream's pointer-authentication result
is now obtained before the apple vector is built. The local fixture checks this
new order and signature while retaining its historical-source adapter.
The XNU exec fixture also models the new restartable signal and verifies exact
restoration when that signal was already present in the caller's mask.

The XNU merge preserves held-parent path resolution through both linear and
indexed case-insensitive lookup. Process-info retains a single credential
snapshot and uses the public `PROC_FLAG_LP64` value. Both ends retain the merged
credential and process-info interface alongside upstream's client-owned
out-of-line memory handshake.

The server merge incorporates upstream blocking memory-query work, region-hole
handling, IOSurface limits and task guards while preserving prepared Process,
Registry and Call publication. Integration required additional lifetime fixes:

- Accepted blocking waits are owned outside discardable microthread stacks.
- Queue admission and wake ownership are prepared before acceptance.
- Result ownership moves into callable captures and remains held while the
  caller copies the result through a completion token.
- A stale completion retires its exact Work identity, so a reused stack address
  cannot detach a replacement call's wait.
- Cleanup takes retirement ownership under the Thread lock, then unlocks and
  destroys captures before releasing the suspension gate. It does not reacquire
  that native lock after the microthread can migrate.

Managed exec invalidates smaps state instead of waiting to close a descriptor
while the offloaded scan owns its mutex. Independent review and the focused
controls found and corrected the stack-reuse and final lock-handoff issues.

The existing fork workflow remains unchanged. Both jobs in the incoming WebKit
workflow are restricted to `darlinghq/darling`, preserving the user's fork CI
constraints. No upstream PR, protected integration branch, held libkqueue receipt
or held native StackPool failure-handling draft was changed.

## Focused local verification

| Scope | Observed result |
| --- | --- |
| Root resource producer hooks | 3 cases passed, including the selected 6,557-path family namespace. |
| Installed-library and terminfo integrations | 6 cases passed after adapting the real producer boundaries. |
| Loader exec and source controls | 61 exec checks and 28 image checks passed. |
| XNU path, index and credential/process-info controls | 5 focused groups passed. |
| Server merge controls | 11 configurations passed; four actual production translation units also compiled with normal Clang. |
| Merge-aware publication helper | 11 local tests passed using actual Git repositories and controlled connector responses. |
| RPM packaging | 9 text checks passed; parsed checks were unavailable because `rpmspec` was absent. |
| Normal production targets | All five targets compiled and linked under the final `784cccc3` configuration and generated Git header. |
| Normal selected CTests | All 11 have passing results across the recorded unchanged runtime sources and the repaired test adapter. |

The normal build reuses the existing Clang 19 configuration, two jobs and a
continuously monitored 3 GiB reserve. The 26 additional selected provider checkouts
were synchronized exactly alongside the published server, XNU and Libinfo pins. Unselected Swift, WebKit, Metal and iokitd providers
were excluded from this build scope. The selected mDNSResponder sparse checkout
was expanded to its actual client and daemon sources; its DBus dependency was
already available. `HOST_CC` is bound explicitly to normal Clang for paired XNU
CTest compilation.

Native Git fetching of libnetwork was blocked. Approved connector reads supplied
only six missing Git objects: one blob, three trees and two commits. Every object
matched its requested Git hash before import. No synthetic commit, altered
authentication or different network endpoint was substituted.

The first normal lane configured successfully, built all five production targets
and five test executables, then passed eight selected CTests. The XNU exec fixture
failed to compile because its signal stand-ins lacked the newly used constant;
two paired XNU tests had not started. The fixture-only repair was committed as
local scope `d750c6a7ea0fa76b92c2755592706051ebfa4a07`. Only the failed test
and those two unstarted tests were then run; all three passed. The initial failure
and intervening source-sync preflight stops remain recorded rather than being
relabeled as successful test runs.

The final scope `784cccc3` replaces the temporary build bridge with the published
Libinfo merge. Its separate final configuration passed in 24.034 seconds; the Libinfo and
DNS-SD build/link passed in 4.757 seconds. The remaining three production targets
were refreshed in 22.788 seconds because `darling-config.h` embeds the root
commit identifier. All five final artifacts are hashed. Minimum observed free
space was 4,859,318,272 bytes, above the required 3 GiB reserve. No additional CTest replay
is needed for that dependency-location and generated-header change. The published
checkpoint's later report-only changes do not claim a new binary build revision.

Server host controls use UBSan trap mode where supported; this Clang installation
lacks ASan runtime archives. Stack-switching controls are unsanitized. Forced
stack-address reuse is an explicit fixture model, and the allocation sweep does
not qualify first-use native worker bootstrap. Some initial server failure outputs
were overwritten by their final reruns; the server README states that limitation.
Actual final stdout, source hashes and exact commands are retained.

See the [evidence index](local-evidence/main-merge-2026-12-03/README.md),
[server evidence](local-evidence/main-merge-2026-12-03/server/README.md),
[normal build evidence](local-evidence/main-merge-2026-12-03/normal/README.md), and
[publication contract](CHECKPOINT-PUBLICATION.md). The one larger build log is
stored as six ordered, lossless UTF-8 parts with its original full hash, keeping
the existing 256 KiB transport cap without dropping output.

## Remaining roadmap

| Gate | Current position and remaining work |
| --- | --- |
| Current integration and recovery | The upstream merges, selected dependency tuple and bounded merge-aware publisher are integrated. Continue using coherent commits and compact source-bound evidence. |
| Complete installation policy | Resource families and protected readers are implemented. The merged full installation still needs complete authored metadata, including unresolved service-owned private paths and other undeclared producers. |
| Trusted native startup | Production protected-image selection remains empty and activation remains `EOPNOTSUPP`. Trusted selection and uninterrupted capture-to-drop protection are required before native-root qualification. |
| Runtime authority and delivery | Authenticated public filesystem/descriptor routes, native fork/exec delivery and independent saved-ID guest behavior still require completion and real execution. |
| Sudo replacement acceptance | Unchanged sudo/PAM/policy/PTY behavior and real package/delivery lifecycle must pass on the exact complete runtime. |

The last full installation census remains the older measured scope: **9,691
authored of 11,847 paths, with 2,156 undeclared**. The subsequent 305-path resource
addition has separate focused evidence. Upstream introduces further installation
changes, so this merge does not extrapolate a new total or completion percentage.

The last real guest ledger remains candidate18: **9 passed / 10 failed / 5 not
run**. No guest qualification, full CLI installation, historical log-validation
run, AWS instance, hosted test job or production activation was performed here.
Protected root branches remain `integration/sudo-replacement` at
`c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
`e90c7efd507719a14f83a31f6870991bb04a01ad`.
