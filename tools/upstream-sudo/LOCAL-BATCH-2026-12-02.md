# Metadata and returned-exec batch — 2 December 2026

The user asked to continue all remaining work in larger compatible batches,
using short local tests to avoid repeated long CI runs. This batch composes
explicit installation coverage, a production declaration reader/object binder,
and acknowledged managed-exec cancellation with native failure rollback.

**This is a locally validated development checkpoint. Replacement remains
NOT_QUALIFIED.** No full source build, installed runtime, guest transition or
new CI run was executed for these changes. Candidate 18 remains the latest
complete execution: root `092e31bc8e46d751a4eddfbeb335c1da5c266bf7`,
146/146 hosts, both 32/32 sudo recipes, and the unchanged 9 passed / 10 failed /
5 not-run gate ledger. This new batch requires 147 host names in a future
complete composition; its local results do not revise the earlier ledger.

## Source boundary and publication

| Item | Revision |
|---|---|
| Recovered root parent | `4bd6ba858db0cd83713f825db48cd80a61564edd` |
| Published server | `e33db46bc39b24a2bba6ff68b34412c5b8a2e9ed` |
| Server parent | `e4438b6346ae1fdc39b0e4a086221b8649f8de6e` |
| Published XNU | `188465085ecb5ec10b94e9cafe28b8f2baba1006` |
| XNU parent | `539e2b986b55c1e9a6f389de0f0c9252424745a7` |
| Unchanged Libinfo | `52801f36331f16328d8c532684b207933196ff8a` |
| Unchanged upstream sudo | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |

The root composition is published on `work/sudo-metadata-exec-batch`. It does
not advance the full-CI branch. Server and XNU use their existing user-fork work
branches. No upstream submission/message, paid infrastructure, cache, artifact
upload or Daybreak action is part of this batch.

The local checkout from the preceding session had expired. Recovery restored
the exact published root and component parents before editing. Tests ran
against the composed working bytes; their source manifests retain those old
HEADs and the actual changed-file hashes. Publication verifies the remote
parent/tree/changed paths and every reviewed file byte and mode before updating
the local index. A working-byte test is not presented as an executed full
runtime image.

## Production changes

### Deliberate installation metadata coverage

Both ordinary framework helpers now declare explicit intended guest ownership
and modes for their known physical payloads, directories, current-version
aliases and listed regular resources. Nested, private, custom-root and
iOSSupport layouts follow the installation's actual names and components.
The separated helper uses the actual installed basename, including its
non-current version suffix.

The launchd, launchctl, launchproxy, shellspawn, vchroot, mldr/mldr32 and selected
CLI/GUI installation paths now declare their intended values explicitly.
The old sudo shim is ordinary mode 0755; this does not declare a qualified
upstream-sudo set-ID payload. Native installation commands and permissions
are unchanged.

Coverage remains partial. Excluded frameworks, parent shared links, implicit
ancestors, known symlink resource sources and other undeclared install paths
receive no inferred metadata. A non-current separated-framework test exercises
the actual layout/install blocks with an inert artifact; it does not repair or
qualify that helper's pre-existing duplicate slice-alias compilation issue.
See [the producer contract](../../cmake/guest-metadata.md).

### Server reader and held-object binding

After receiving startup's retained directory references, Server loads the
compiled ordinary-install catalog directory. The strict, bounded reader
validates the entire component set before publishing immutable parsed values.
One malformed, duplicate, conflicting, unreadable or misnamed catalog rejects
the candidate snapshot. Missing startup/catalog inputs retain explicit
unavailable states and native errors.

Binding resolves only a declared physical lower name against the held lower.
It refuses intermediate symlinks and mount crossings, retains the final object,
checks its type and verifies literal symlink text through the same descriptor.
Held-object comparisons survive aliases, rename, replacement and unlink.
Native owner/mode observations never supply the intended guest values.

This is a connected production reader, **not admitted filesystem authority**.
Catalog authentication/freshness, installation generations, upper provenance,
conflicting hard-link declarations, copy-up persistence and shared operation
authorization remain incomplete. No stat-only remap, access grant, host-owner
projection or set-ID activation is introduced.
See [the reader contract](../../src/external/darlingserver/tests/guest-metadata.md).

### Acknowledged exec cancellation and native rollback

Matched protocol 3 adds `exec_cancel` on the caller's authenticated Process.
The immutable incarnation and issued attempt select only that Process's pending
entry. Retirement occurs under the existing lock; extracted ownership is
released after unlocking and before acknowledgement. Delayed monitor callbacks
and repeated cancellation are idempotent. Active selected replacements, foreign
incarnations and unissued IDs cannot be cancelled by this operation.

On returned failure, XNU notifies the existing listener, closes owned references,
restores the caller's prior signal mask and requests exact-attempt cancellation.
The original exec errno survives server/transport failures. If signal-mask
restoration fails, the pipe fallback remains and no synchronous request waits
under the temporary mask. Close-on-exec lifetime writers use an owned
inheritable duplicate, preserving the borrowed descriptor's original flags.

An acknowledgement means that exact issued attempt is absent from pending
state; it cannot restore an old image, reverse completed credentials or assert
that separately retained image references have all closed. Matched
server/XNU/loader components and a prefix restart are required.
See [the cancellation contract](../../src/external/darlingserver/tests/exec-cancellation.md).

## Short local verification

The combined command ran on 2 December, 21:32:17–21:32:32 America/Denver
(3 December 04:32 UTC), using GCC/G++ 14.2.0 and CMake 4.5.1 on Linux 6.18.64.
All nine drivers passed in **14.439 seconds total** with two independent
drivers at a time. Before/after source manifests were identical.

| Actual-source driver | Result | Wall time |
|---|---|---:|
| Declaration and actual staged-install cases | 33/33 | 8.427 s |
| Server catalog reader and object binding | 130/130 | 5.762 s |
| Startup directory references | 78/78 | 1.625 s |
| Native filesystem object controls | 46/46 | 0.668 s |
| XNU resolved-object metadata | 335/335 | 0.930 s |
| Process/RPC exec-attempt controls | 133/133 | 4.547 s |
| Generated transport and constructor controls | 96/96 plus 57/57 | 3.678 s |
| XNU returned-exec caller | 142/142 | 0.621 s |
| Loader transition and source-image controls | 61/61 plus 28/28 | 0.923 s |

Additional targeted checks:

- New reader: 130/130 under ASan/UBSan.
- XNU caller: 142/142 under ASan/UBSan.
- Leak checking was explicitly disabled for both sanitizer controls.
- Actual new CTest registration: 1/1 passed in 4.45 seconds.
- Acceptance ledger: 71/71 passed, including missing-name rejection for the
  new required host case.
- The preceding XNU caller body executed the same current 142 assertions with
  24 failures. This comparison uses the current shared header and adapters;
  it is not a historical matched-runtime execution.
- Independent reviews found and corrected the CMake suffix case mismatch,
  separated-framework basename, symlink-resource declaration and local-runner
  tool/input coverage issues before the combined run.

The [fast local entry point](LOCAL-CHECKS.md) is reusable:

    python3 -I tools/upstream-sudo/run-local-checks.py --cmake /absolute/path/to/cmake

It runs the real standalone drivers, preserves failures and logs, bounds each
driver, records tools and selected source bytes, and rejects an overall pass if
those bytes change during execution. It always reports full-build, guest and
runtime qualification as false.

## Durable evidence

The [evidence index](local-evidence/metadata-exec-2026-12-02/index.json) records
all retained log/report hashes. The
[combined report](local-evidence/metadata-exec-2026-12-02/report.json) has SHA-256
`3c5b104c2bf5a363d5062c10b176b4a054d5597aff84c4cb07db80914376016d`.
The identical before/after source snapshots have SHA-256
`7fe8e70c18f6777d4a40293e3ae6e2c4165a9e5b738960f9013282734edf3689`.

The recorded scopes and hashes are useful recovery evidence, not a complete
toolchain manifest. They exclude system headers/linker internals and make no
claim about arbitrary external symlink targets, a full installed image or
guest execution. The failing before-comparison log is retained with the passes.

## Remaining work and existing constraints

1. Authenticate and admit installation generations, complete explicit coverage
   where required, distinguish existing/setup-created upper objects, and select
   persistent alias/copy-up semantics. Connect one coherent metadata authority
   to query, search, access/open, creation and mutation, with native host
   boundaries preserved. The successful bounded native lower-map experiment
   still does not supply general guest-root backing authority.
2. Establish legitimate privileged guest entry, actual native-fork snapshot
   installation and independent managed-exec transaction evidence. Protocol 3
   supplies a production retirement acknowledgement; actual runtime observation,
   unequal-credential discrimination and a complete public event fence remain.
3. Keep the separate paired saved-ID target rule unresolved until permitted
   evidence and explicit maintainer approval satisfy AGENTS sections 3 and 10.
   The public Apple contracts do not supply the missing formula, and importing
   another platform's formula conflicts with the retained observations.
4. Execute unchanged sudo, policy/PAM account/credential/session/authentication,
   command/terminal and genuine package-manager lifecycle gates after their
   prerequisites pass. Require all gates on one exact full candidate.

The previously automatically rejected libkqueue receipt repair remains paused.
This batch neither retries that action nor publishes its untested draft.
The rejection was reported as possible cybersecurity risk; no new automatic
review failure occurred in this batch.

The protected integration ref remains
`c5a461469684328fa5fb47a4b9c9c4e192cbf0ba`, and the branch behind PR #2831
remains `e90c7efd507719a14f83a31f6870991bb04a01ad`.

## Provenance

Project-owned installation/lifecycle contracts and the accepted explicit
metadata source decision informed the changes. Parsing and native descriptor/
signal behavior use RFC 8259 and public Linux manuals, linked in the component
records. No restricted Apple source, instruction inspection, copied external
implementation, application-specific workaround or undocumented saved-ID rule
was used.
