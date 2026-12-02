# Eighth milestones 2–6 candidate: NOT QUALIFIED

Candidate: [`9aa282ff908d92fd0134ac85f9d697834c6ee7fe`](https://github.com/burdettadam/darling/commit/9aa282ff908d92fd0134ac85f9d697834c6ee7fe),
tree `dec67acc87216fa50af68a4ae863118beb79a0ce`.
Evidence: [public fork run 46903583888](https://github.com/burdettadam/darling/actions/runs/46903583888),
[job 143539505817](https://github.com/burdettadam/darling/actions/runs/46903583888/job/143539505817),
attempt 1, completed 2 December 2026. The acceptance ledger concluded
**NOT_QUALIFIED: 7 passed, 11 failed and 6 not-run gates**, across the same
24 required gates as the seventh candidate.

The expanded ordinary-account suite passed **all eight real guest cases,
185 checks and zero failures**. Its two new cases add concurrent reentrant
lookups and insufficient-buffer/error/retry coverage through the selected
Libinfo path. Both unchanged-sudo recipes passed **29/29 CTests**, and all
**128 baseline host CTests** passed.

The new fork-boundary fixture compiled, was signed and staged, and ran as the
ordinary caller. It rejected its first required set-ID entry state, recording
`not_reached` with a failed status and completed cleanup. No fork ordering was
observed. The valid-image argument-limit exec case also compiled but did not
reach its transition body. Delivery and candidate archive preparation remained
blocked by the existing failed or absent prerequisites. None of these results
qualifies a sudo replacement.

## Observed changes from the seventh candidate

| Area | Eighth candidate result | Scope |
|---|---|---|
| Complete matched CLI and baseline host tests | 128/128 passed. | Original required component regressions retained. |
| Isolated unchanged upstream sudo | 29/29 recipe CTests passed. | Adds the native fork-controller control suite to the prior recipe set. |
| System unchanged upstream sudo | 29/29 recipe CTests passed. | Build and inspection passed; normal-path replacement remains blocked. |
| Early native controller controls | All 28 passed: 19 actual native fork/socket/ptrace controls and nine protocol/output/source controls. | Host test-machinery evidence; separate from real guest fork qualification. |
| Ordinary accounts | Eight cases, 185 checks, zero failures. | The six earlier cases retained their 150 checks; the two additions passed 35 checks. |
| Partial fork experiment | Source-SDK build status 0; runtime status 1, report `not_reached`. | Required effective root entry failed before attachment or fork observation. |
| Credential completion and new `E2BIG` lane | Fixture build status 0; all three cases failed initial privileged entry. | No transition body or new argument-limit guest assertion ran. |
| Ordinary IPC and file attributes | Four IPC cases and 2,773 attribute checks passed. | Both existing gates retained their passes. |
| Ordinary installed groups | 22 checks passed. | Three privileged lanes still failed; the complete group gate failed. |
| Ordinary ownership persistence | 27 preparation and 16 post-restart checks passed. | Copy-up still stopped at its lower-ownership precondition. |
| Existing direct policy/PAM/authentication/commands | All 24 existing cases were attempted and failed. | Ownership/privileged-entry prerequisites still prevent intended behavior. |
| Normal delivery and Debian archive preparation | Explicit blocked preflights. | No normal-path replacement or genuine candidate package work began. |

The required gate statuses match the seventh candidate. Their coverage is not
identical: the account gate now requires eight cases instead of six, and both
recipe gates require 29 cases instead of 28. An older six-case account result
cannot fill the expanded gate. All selected component pins remain equal to the
seventh candidate; this increment changes test, controller, package-preparation
and orchestration code in the root fork.

## Eight ordinary-account cases

The four-source fixture built against the actual source-tree SDK and linked
CoreFoundation, OpenDirectory and PAM. The signed ordinary image is staged at
`/opt/darling-account-contracts/account-contract`, mode 0755. All cases require
real/effective UID and GID **1001** and unchanged installed groups before and
after their work.

| Case | Checks | Observed result |
|---|---:|---|
| `guest-accounts.lookup` | 16 | Public user lookup and bounded enumeration passed. |
| `guest-accounts.groups` | 14 | Group lookup, enumeration and actual membership discovery passed without installing groups. |
| `guest-accounts.opendirectory` | 64 | Real local/search-node public attributes and membership agreed with the fixture records. |
| `guest-accounts.pam-same-user` | 14 | The ordinary caller's real account-only PAM transaction passed. |
| `guest-accounts.pam-denied-shell` | 21 | A valid positive transaction passed first; denied shell then returned the expected account rejection. |
| `guest-accounts.pam-unknown` | 21 | A valid positive transaction passed first; the reserved unknown identity then returned the expected account rejection. |
| `guest-accounts.reentrant-concurrent` | 15 | Four threads completed 256 calls across the four reentrant passwd/group APIs; retained public records stayed within independent caller storage. |
| `guest-accounts.reentrant-buffers` | 20 | All four APIs returned `ERANGE` for both insufficient nonzero capacities, preserved exterior guards and succeeded on full-buffer retry. |
| **Total** | **185** | **Eight passing cases; zero failed checks.** |

The concurrent case logged 64 successful calls with retained results per API across
four threads, completed the bounded rendezvous, joined all created workers and
released synchronization objects. The buffer case established each existing
record before its negative attempts. It does not assert unspecified record
contents after an error. Neither case inspects or prints password members.

These are bounded public-API observations. They do not establish every Libinfo
initialization interleaving, returned-vector alignment, integer-width boundary,
database update behavior or general thread-safety property. The separate
[Libinfo follow-up](account-contracts/LIBINFO-FOLLOWUP.md) records source findings
and meaningful additional tests; those findings are not runtime failures or
implementation fixes supplied by this run.

### Input and cleanup binding

`account-fixture-build.status`, `account-contracts.status`, `pam-inputs.status`
and `direct-runtime.status` were all **0**. All four direct-prefix startup
statuses were 0. The account gate reports eight tests, no problems, matching
before/after real inputs and the same source/runtime cohort.

| Input | SHA-256 |
|---|---|
| Runtime receipt | `a098216fa3635001e74a315abc1882a9499f96b72312abb857eec4be27e2565e` |
| Ordinary account image | `5ee4e28587b2e5b26ec0892ba3db7ab2b0707104f97f1c627dec5fbb3c63b670` |
| PAM input receipt, before and after | `cb37170a3c6b167cd479e78acc0ea5a7bc9914b71a3b6069a2e4bad2f5a6ec93` |
| Staged account manifest | `23a00f8479edcdc499d64463809484fa5e61183abaa811f56374dc198063bc2d` |
| Account JUnit | `62f44d25619e2a0baad0aade774bda1c909b1beb2834802d8afa7fc085b1c9df` |

Original account objects were restored after verified shutdown. This cleanup
does not fill normal-path rollback, native package rollback or the independent
milestone 1 lifecycle gate. Account-only PAM results continue to label password
authentication and sessions as unqualified.

The five account-only PAM transactions recorded exact results 0 for success,
7 for denied shell and 13 for unknown user. Both negative cases first completed
a successful positive transaction. All starts and ends succeeded, with no
authentication-token request or failed conversation callback. The strict
installed-group snapshots are compared completely but not numerically dumped;
the launcher's displayed directory-group view is not substituted for them.

## Actual fork-boundary experiment

The new image is an x86_64 Mach-O executable built with the actual source SDK.
The successful preparation path includes signing, native root-owned mode-6755
installation and byte comparison before prefix startup. Its SHA-256 is
`3129d5b3d870e953196107fedb23f8705b4ddb7c1ba09c1e1e8a6ebe93985185`.
The native loader recorded in its report is
`ba7b71d526d33f1d70efb9ae4ffa330fddc4189cecdc3b2c1903c814bf719018`.
Those hashes and the six producer-source hashes are bound to this candidate's
runtime receipt.

| Partial report field | Recorded value |
|---|---|
| `status` | `not_reached` |
| `stage` | `connect` |
| `elapsed_seconds` | `0.135094` |
| `launcher_status` | `1` |
| `fork_qualified` | `false` |
| `full_transition_qualified` | `false` |
| `exec_boundary_qualified` | `false` |
| `cleanup.completed` | `true` |
| `cleanup.problems` | Empty list |
| `events` | Empty list |
| `native_exits` | Empty map |

The fixture's stage-1 error record reports real/effective UID and GID all
**1001**, with PID and main-thread ID both 130. It requires ordinary real IDs
and effective UID/GID **0**. That failed prerequisite is processed during the
initial endpoint receive, before successful native identity binding, attachment,
fork observation, parent credential changes or child activation. Cleanup here
establishes the prompt entry-failure path; it does not qualify held-child guest
cleanup or fork-time inheritance.

The packet uses normalized error 22 for this failed assertion, while the guest
stderr prints the original zero errno. This is not an observed failing syscall
with `EINVAL`. The error packet's empty group list is also not a completed
installed-group observation. The JSON has no `trace_started` field; absence of
tracing follows from the reached branch and empty events, not a literal false
value in that field.

`credential-fork-boundary-build.status` is **0** and
`credential-fork-boundary.status` is **1**. The log contains the partial report
and guest output. The producer writes its failed one-case JUnit before returning,
and the declared primitives inventory seals the partial build/status/report/XML/
log outputs. The final ledger validates that phase seal. The raw partial XML and
raw seal inventory are not reproduced in the job log, so this report does not
claim a separate byte-level inspection of those unavailable documents.

The complete transition gate correctly remains `not_run`: both its separate
status path and two-case JUnit path are absent. A partial fork report, including
a future passing one, cannot supply the still-missing managed-exec transaction
case. See [credential-boundaries/README.md](credential-boundaries/README.md) and
[TRANSITION-BOUNDARIES.md](credential-completion/TRANSITION-BOUNDARIES.md).

## Argument-limit exec coverage and first controller attempt

The credential-completion image compiled successfully, with SHA-256
`637e7b9cdb520799dff7883f6b3a33c62dab73338ea3a871d8a7e4afb4d37da1`.
All three cases then rejected initial IDs `1001:1001:1001:1001`, expecting
`1001:0:1001:0`. Their bodies, including the new valid-image `E2BIG` call and
its unchanged-ID/saved-ID recovery assertions, did not execute. The local
17-control suite and recipe pass validate the machinery, not those guest effects
or an independent pending-exec preparation/cancellation witness.

This increment's earlier [run 46903186921](https://github.com/burdettadam/darling/actions/runs/46903186921)
tested candidate `e3639412ad64d1e7284df5f435a0fda636462b43`, tree
`166a425ebf0b20d458e93f12a494103d0fe5d827`. All 19 actual native controller
controls passed, but one of nine pure/source controls failed. Its host syntax
adapter force-included a pthread header before the strict POSIX group source,
creating conflicting feature definitions on Ubuntu 26.04. Source preparation,
the full build and guest execution were never reached in that attempt.

The correction compiles the strict group translation unit with its own feature
selection; only the main source receives the declaration-only Darwin adapter.
Warnings and strict-group rejection assertions remain enabled. The corrected
candidate reran all **28 controls successfully in 1.840 seconds** before its
full build. Both full 29-test recipes also passed the controller suite.

## Preserved ownership, privilege and direct-sudo failures

The reached primitive failures match the seventh candidate. The 98-check
file-object case retains two failed ownership give-away assertions: descriptor
and alternate-name operations return success where the ordinary caller must
receive `EPERM`. The four 57-check set-ID/access lanes retain 6, 7, 9 and 14
failures. The ordinary group lane passes 22 checks; three privileged group lanes
and the paired-ID entry case remain failed.

Ordinary ownership persistence again passes 27 preparation and 16 post-restart
checks. Copy-up preparation and verification each report three checks with one
failed lower-ownership prerequisite: guest **1001:1001/0666** versus expected
**0:0/0666**. The test returns before write/truncate. The absent upper object is
therefore a consequence of not reaching mutation, not independent evidence of
a failed attempted copy-up.

All **32 direct cases** were attempted: the eight ordinary-account cases passed
and the original 24 cases failed. Eleven policy cases failed their common
positive direct-root prerequisite after sudo rejected guest-visible ownership.
The raw-PAM driver recorded one failed check at set-ID entry; its password,
account/session body did not run. Each of five sudo-authentication cases passed
its fixture-identity check and failed privileged entry, leaving passwords and
sessions untested. Seven command drivers exercised their transport/reap paths,
but sudo rejected ownership before running the target probes.

`pam-fixture-build.status` and `sudo-auth-build.status` are 0, while
`pam-guest-metadata.status` is 1. There is no new account compile/link/load
failure in this run. An early ownership or entry failure still cannot qualify
a negative policy, password or account rejection case. The account-only PAM
pass remains independent of these privileged failures.

The filesystem configuration again selects `overlayfs`. That selection does
not establish actual Root launcher mode, mounted-backend identity, or complete
ownership semantics. The artifact report explicitly leaves observed startup
mode null. Rootless and NonRoot remain unqualified separate scopes.

## Delivery and combined native Debian preparation

System inventory and host file rehearsal both return status 0. The inventory
contains **81 entries and 87 inspected images**: 13 staged images and 74 runtime
images, with no blockers. The production `sudo` PAM service is present, and the
dependency/signature inspection completes. Its receipt retains
`authentication_qualified=false` and `guest_execution=false`.

The implemented artifact increment now uses the existing combined Debian binary
recipe, requiring a real amd64 native package alongside the guest packages. It
derives a compatible six-package CLI subset from finished dependency metadata
and creates a separate archive-derived runtime expectation. Rebuilt runtime
bytes cannot rewrite the original source-installed receipt or inherit its guest
results. The focused local package-artifact suite passed **55 controls**, and
the registered 55-control runner passed as a CTest in both complete recipes.
The successful CTest transcript does not separately print its unittest total.
These are controls of the preparation/inspection machinery; the genuine combined
package recipe did not run here. See [PACKAGE-ARTIFACTS.md](PACKAGE-ARTIFACTS.md).

Normal delivery records **15 unsatisfied prerequisites** and both runtime and
restoration statuses `blocked`. Artifact preparation records the same blockers
plus normal delivery, for **16 prerequisites**. Its printed report includes:

| Field | Value |
|---|---|
| `status` | `blocked` |
| `commands` | Empty list |
| `guest_execution` | `false` |
| `installation_changed` | `false` |
| `package_manager_qualified` | `false` |
| `generation_scope` | Combined Debian binary packages, native amd64 and x86_64 guest slices |
| `runtime_receipt_sha256` | `a098216fa3635001e74a315abc1882a9499f96b72312abb857eec4be27e2565e` |

The blocked branch stops before source copying, candidate package building or
archive inspection. No Darling candidate package installation, upgrade, removal
or rollback was invoked. The blocked path and report supply no successful
archives receipt; the log does not provide a separate final archive-directory
listing. The phase
wrapper verified the original source revisions, recursive gitlinks and installed
runtime hashes before and after the blocked command. The reserved native
`packages` phase was not invoked; its lifecycle status/JUnit remain absent.

## Provenance, seals and remaining gates

All six invoked phase seals validate against the exact source/runtime receipt.
Their recorded command outcomes remain distinct from seal validity:

| Phase | Command status | Meaning |
|---|---:|---|
| `build` | 0 | Complete CLI, baseline host tests and isolated sudo recipe passed. |
| `system` | 0 | System recipe, inventory and host file rehearsal passed. |
| `primitives` | 1 | Existing failures and the new fork entry failure retained. |
| `direct` | 1 | Eight account cases passed; existing 24 cases failed. |
| `delivery-runtime` | 1 | Intended blocked preflight before replacement. |
| `package-artifacts` | 1 | Intended blocked preflight before candidate package work. |

The unchanged upstream sudo revision is
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. Selected component pins equal the
seventh candidate, including darlingserver `27efd291…`, XNU `e61ed455…`,
Libinfo `7e923de2…`, Libc `9f761b94…`, libutil `1f2161f2…`, OpenPAM
`8362545b…` and PAM modules `241bbee0…`. The completed acceptance receipt
records their full revisions.

The six absent gates remain actual fork/managed-exec boundary qualification,
reviewed saved-ID transition rules, active policy rejection, normal-path
fresh/upgrade/persistence/rollback, native package lifecycle and milestone 1
prefix lifecycle. The saved-ID review retains its explicit unresolved status 2.
No new saved-ID formula, host-root bootstrap or test exception supplies a pass.

Milestone 1 retains ownership/backend and prefix lifecycle implementation. This
track still owns the independent M2 state/transition observations and saved-ID
review, M4 authentication/session/command qualification and general Libinfo
follow-ups, and M5 native package lifecycle. A real prior baseline, dependency
resolution and execution against the actually installed package set remain
necessary for that lifecycle work.

The later documentation-only review commit
[`e3dbce1`](https://github.com/burdettadam/darling/commit/e3dbce1f848f50eb0797e7bbf281937e1764ced2)
records the Libinfo source findings and current-Process observer prerequisites.
It does not change this frozen candidate or supply runtime evidence. The
observer review distinguishes coherent current-state reads from the separate
missing, attempt-bound preparation/commit/cancellation witness.

All implementation commits, review updates and both executions stay in the
public user fork. The test branch remains the exact runtime candidate; report
updates advance only the separate review branch. The milestone 1 integration
branch and PR #2831 branch are not moved by this work. No upstream submission
or maintainer communication is part of the result.

The implementation uses public contracts, the supplied architecture and
selected permitted project source. The native controller uses public process,
socket and tracing interfaces without reading process memory, registers or
instructions. No restricted Apple implementation or copied external code
informed this increment. Subsequent component changes require a fresh composed
candidate and matching execution; this report preserves every failed or absent
gate.
