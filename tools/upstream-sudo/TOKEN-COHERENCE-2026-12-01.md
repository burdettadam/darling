# Guest token coherence qualification

The candidate fixes the remaining known host token-activation failures through
general guest task initialization and credential updates. The complete matched
integration run passed all 127 host CTests, all eight unchanged-sudo recipe
tests and all four ordinary guest IPC tests. **Sudo replacement remains NOT
QUALIFIED:** the retained guest ownership, privilege and direct-sudo gates fail.
Focused host results below remain distinct from guest results.

## Exact candidate

| Input | Exact revision |
|---|---|
| Main integration | `30a92d908b8fe397e22c3abc102542a1bbd11b91` |
| Main tree | `dd97552f8a2dfe8d5a597b3231f4effe1be69552` |
| darlingserver | `8c56af43dcbd83b88e25368744043c5ca3af6016` |
| Server tree | `a3397fb4d7b3c44d1eb0aa1ad4c31208828ec0fc` |
| XNU | `625ede4977af783d58729b985982a60b9d32d786` |
| Libc | `9f761b94f48513692bb0dd7c30b948ceb7bd6843` |
| libutil | `1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955` |
| Unchanged sudo 1.9.17p2 | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |

[Run 46781422600][run], job `143120323716`, began December 1, 2026 at
5:44 PM MST (`2026-12-02 00:44 UTC`). It uses the existing `ci-approval`
environment and standard public `ubuntu-26.04` GitHub-hosted runner. The workflow,
guest assertions, required activation gate, timeouts and failure propagation are
unchanged. No paid infrastructure, Actions cache or artifact upload is added.
The run completed with overall failure at 6:16 PM MST
(`2026-12-02 01:16:12 UTC`).

The server change is published independently on
`burdettadam/darlingserver:fix/guest-token-coherence`; the exact main candidate is
also retained on `burdettadam/darling:test/sudo-token-coherence`. All writes and
execution remain on public forks. The branch backing PR #2831 remains outside
this work.

## Cause and repair

The preceding [completed cohort][previous] selected server `f49bb609` and passed
125/126 host CTests. The required activation test reported three failures:

```text
FAIL an initial guest task reports its root UID and GID in its security token
FAIL security-token effective IDs follow the process credentials
FAIL audit-token real IDs follow the process credentials
```

Its effective-ID audit assertion already passed. The source audit traced these
failures to the preparation initializer and internal legacy helper preserving
stale token fields. The passing preparation fixture deliberately expected that
earlier policy, while the activation fixture required coherent fields.

The [separate server component][component] now uses one projection helper for
guest security effective IDs and audit effective/real IDs. It preserves unrelated
audit fields, assigns a new task's own audit PID, uses the existing task lock for
published mutations and keeps notification outside that lock. Reads do not
repair state. Typed permission rules, sticky taint and saved-ID behavior remain
unchanged; guest legacy RPC writes remain rejected.

Kernel role is selected only by the private startup route. The general task
creator always constructs a guest, including with NSID zero or no parent. The
tagged kernel Process attaches once to the already-created kernel object and
takes its original owning reference, without allocating or acquiring another
reference. The distinguished kernel-token constant is unchanged. This is a
structural role separation, not a claim that the previous server's registered
NSID-zero path demonstrated a guest takeover.

## Failed tests preserved and preparation migration reviewed

The original `tests/host/task_credential_tokens_test.c` remains byte-for-byte
unchanged. Its SHA-256 is:

```text
f68582c3f148aafc162c8dc99bf25d7acfe461197176dceaf6406bc89973eb18
```

Before the production edit, that fixture again produced the three known failures.
Afterward, all four assertions passed locally. The obsolete passing preparation
expectation was explicitly migrated to coherent guest tokens. The kernel-token
assertion was preserved, and the stale-root authorization regression now injects
its adversarial token directly instead of relying on a broken writer.

Independent review covered six-ID authority, lock and publication boundaries,
kernel attachment ownership, guest inheritance and unchanged exec behavior.
The [server evidence][coherence] records 327 passed assertions across ten focused
ASan/UBSan modes, including groups, fork snapshot, taint, process serialization,
legacy write rejection and token readers. These are host component checks.

Two temporary source mutations retained the tests' failure sensitivity:

| Deliberate negative control | Retained result |
|---|---|
| Use a stale security-token UID for authorization | Two token-reader assertions fail. |
| Repair token fields during typed GET | Three operation assertions fail. |

Neither mutation is present in production. No failing assertion was disabled,
inverted, waived or marked `WILL_FAIL`.

## Actual construction-path regression

The [construction fixture][construction] executes the complete actual creation
block from `task.c` together with real `task-credentials.c`, using the same host
task container. It checks explicit initialization and attachment, guest creation
before and after kernel startup, the unattached-kernel interval, inheritance,
replacement creation, IPC-enable ordering and allocation failures.

| Source and configuration | Result |
|---|---|
| Previous production at `48ab1ff6`, same production as `f49bb609` | Exit 1; 15 failures among 22 executed checks. |
| Candidate, same fixture and ASan/UBSan | Exit 0; all 33 checks pass. |
| Actual CMake/CTest 3.13.2 registration, `-O2 -D_FORTIFY_SOURCE=3`, ASan/UBSan | Target builds; 1/1 selected CTest passes, including all 33 checks. |

Three unexpected old-path panics terminate only their individual test cases;
unreached assertions are not counted as passes. Native IPC/VM objects, scheduler
and reference machinery are host stand-ins. The test does not establish real
Process registration, production teardown or a complete guest fork/exec.

Initial local compiler-path and LeakSanitizer invocation failures were retained.
The successful local sanitizer runs disable only leak detection because the
executor is ptraced. ASan and UBSan remain enabled. The committed runner and
public CI sanitizer configuration are not weakened.

## Full runtime result

The full CLI build/install and unchanged sudo build passed. The completed
[candidate run][run] records these results against the previous `95b284c7`
cohort:

| Gate | Previous cohort | Token-coherence candidate |
|---|---|---|
| Required host CTests | 125/126 pass; three activation assertions fail | 127/127 pass |
| Unchanged-sudo recipe | 8/8 pass | 8/8 pass |
| Ordinary guest IPC | 4/4 pass | 4/4 pass |
| Supplementary groups, ordinary | 22 checks, zero failures | 22 checks, zero failures |
| Supplementary groups, setuid | Two checks, two failures | Two checks, two failures |
| Supplementary groups, setgid | 22 checks, one failure | 22 checks, one failure |
| Supplementary groups, combined set-ID | Two checks, two failures | Two checks, two failures |
| Guest file identity | 98 checks, two failures | 98 checks, two failures |
| Privilege lanes: ordinary / setuid / setgid / combined | 57 checks each; 6/7/9/14 failures | 57 checks each; 6/7/9/14 failures |
| Fresh-prefix shutdown and survivor checks | Pass | Pass |
| Direct unchanged sudo | Fails ownership check | Fails ownership check |

The new total includes the additional construction CTest. The required
activation option and registration are unchanged. This run's successful host
output is still tailed, so the early activation and construction rows are not
individually visible in its job log. The observed CI result is the aggregate
127/127; the four activation assertions and 33 construction checks above are
separate, retained local evidence. A separate logging-only component will expose
all successful CTest rows in subsequent runs.

Exactly two of the 21 retained status files changed: `build-integration.status`
changed from 1 to 0, and `darling-ctest.status` from 8 to 0. All other status
values match the previous cohort. The assertion comparison finds no new guest
failure messages. No assertion, prerequisite, nonzero wrapper status or timeout
was removed to obtain the host pass.

The two file failures still report success when an ordinary owner attempts to
give a file to another UID, both through a descriptor and through another name
for the same object. They return zero instead of `-1`/`EPERM`, while object
metadata remains unchanged. The normal and setgid group lanes start with an
empty core list and report maximum 16; the other lanes stop before that query.
Missing real set-ID transitions keep root-only mutation and changed-list
inheritance unqualified. Reached helpers preserve native supplementary groups
`4,100,112,999,1001`; the native real/effective/saved UID and GID values remain
1001. These facts do not establish unexecuted nonempty-list fault or short-buffer
cases.

The native sudo binary and policy are staged as `0:0:4755` and `0:0:440`, while
guest stat reports `1001:1001:104755` and `1001:1001:100440`. Direct sudo returns
launcher status 1 and guest status 1 after rejecting guest-visible ownership.
All seven shim/bootstrap, policy, command and credential diagnostic cases stop
when the shim's UID-zero request receives `EPERM`. PAM, policy acceptance and
successful command execution are not reached or qualified. Both fresh prefixes
shut down with successful survivor checks.

The complete decoded job log has SHA-256:

```text
e07780d9a779ff31787bbc6175e7f74db9870b87a28bf94025659ab340149a66
```

The published job log is the runtime record; local extracted logs and focused
sanitizer output are supplemental evidence. No Actions artifact was uploaded.

## Remaining replacement work

The [full acceptance gate](SERIES.md#replacement-acceptance-gate) still requires
fork-time state and authenticated registration, paired-ID contracts and matching
Libc wrappers, trusted set-ID/clean-exec behavior, persistent guest ownership
with matching access enforcement, real PAM/account/policy/session behavior and
normal-path packaging. This component does not change host Linux credentials
or filesystem authority.

The previous report retains the [published group, fork and storage checkpoints](CREDENTIAL-COHORT-2026-12-01.md#recovered-design-checkpoints).
Native saved-ID observations remain unapproved for implementation. The earlier
native-owner stat shortcut remains rejected. Shim bootstrap, host passes and
correct-looking metadata are not replacement qualification.

## Provenance

This change reuses existing Darling task, credential, token and Process code,
public token layouts and the public manuals linked in the component's evidence.
It introduces no application-specific behavior, external implementation,
restricted Apple source, binary inspection or new saved-ID rule.

[run]: https://github.com/burdettadam/darling/actions/runs/46781422600/job/143120323716
[previous]: https://github.com/burdettadam/darling/blob/30ad3cb3f45e74e5e3fcd9fcced1c64381da7598/tools/upstream-sudo/CREDENTIAL-COHORT-2026-12-01.md
[component]: https://github.com/burdettadam/darlingserver/commit/8c56af43dcbd83b88e25368744043c5ca3af6016
[coherence]: https://github.com/burdettadam/darlingserver/blob/8c56af43dcbd83b88e25368744043c5ca3af6016/tests/credential-token-coherence.md
[construction]: https://github.com/burdettadam/darlingserver/blob/8c56af43dcbd83b88e25368744043c5ca3af6016/tests/task-construction.md
