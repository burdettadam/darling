# Fork-only sudo replacement development

The integration target is an unchanged upstream sudo running as Darling's guest
sudo. All development, reviews and CI for this series stay in `burdettadam`'s
forks. Do not open upstream pull requests, issues or comments, request upstream
reviews, or update branches backing existing upstream pull requests as part of
this work. Upstream submission waits for an end-to-end replacement and the
owner's review of the complete scope and the proposed split.

The [recovered continuation](CONTINUATION-2026-12-02.md) includes milestone 1
ownership and lifecycle implementation together with milestones 2–6, following
the user's explicit 2 December instruction. The other conversation supplied
maintainer questions and proposed answers; it was not a separate implementation
owner. The current combined candidates run on `test/sudo-milestones-2-6` and
select changed components through exact published gitlinks.

Develop the component branches in parallel and qualify their exact revisions
together on that test branch. Preserve the existing
`integration/sudo-replacement` head and the branch backing upstream PR #2831.
A passing component test does not qualify the replacement. The initial
eight-way split was a review plan, not a limit on the number of fixes the
experiment may uncover. Current execution and remaining work are tracked in the
recovered continuation; the checkpoints below preserve the earlier history.

## Active development plan for work/sudo-managed-exec

[Run 297](https://github.com/burdettadam/darling/actions/runs/51383967303)
on `34584ea3` recorded 10 passed, 10 failed and 4 unrun gates. The indexed
hard-link case passed. In the separate direct prefix, all 11 pathname and
descriptor observations agreed, yet 10 guest UID/GID pairs differed from the
declared values. The mounted catalog and home checks passed across restart.
Credential fixture metadata matched while all three set-ID group cases
observed ordinary entry. Keep these findings separate when assigning work.

### First changes, in parallel

1. **Profile and lifecycle.** Let the workflow select a named startup profile
   and the phase runner record requested and observed modes for each prefix.
   Keep one owner for start, verified stop, cleanup and restoration. Exercise
   legacy and indexed profiles on the same revision in separate prefixes.
   Report a missing or mismatched profile explicitly. Compare results only
   within a profile. Preserve the legacy result and current release defaults.
2. **Ownership reporting.** Extract a read-only fixture comparison from
   `run-direct-contracts.sh` using `pam_fixture_metadata.py`. Begin with one
   inert regular file, one home directory and an unchanged control. Compare
   the installer expectation, backing observation, guest pathname and held
   descriptor separately, before and after restart. Include a negative test
   where both APIs agree on the wrong owner. Expand to all 11 rows once
   the small case passes. Report refusals separately from matches.
3. **Execution lifecycle.** Keep process state, execution admission and
   completion evidence independently testable. Use the existing Server
   credential, admission and completion controls. Report ordinary entry,
   rejected replacement and guest transition results separately. Retain the
   [execution review](EXECUTION-IDENTITY-REVIEW-20261221.md) and
   [two-case transition requirement](credential-completion/TRANSITION-BOUNDARIES.md).
   A standalone fork result cannot close the combined gate.

### Ownership of decisions and evidence

| Owner | Sole responsibility | Independent check |
|---|---|---|
| Account installer | Declare intended metadata and manage install/restore transactions | Round-trip a stopped fixture and detect replacement |
| Mounted observer | Relate a declared object to the mounted view | Detect changed or unlisted objects across restart |
| Guest filesystem reporting | Return metadata through ordinary guest APIs | Check each API against declared values and also against its peer |
| Credential state | Maintain coherent identity and group observations | Check unchanged state after refusal and child independence |
| Process lifecycle | Account for preparation, cancellation and completion | Require the existing fork and exec cases on one runtime |
| PAM and sudo suites | Exercise account, authentication, policy and command behavior | Separate entry failure from a transaction that actually ran |
| Acceptance collector | Verify phase evidence and compute the existing gate outcomes | Replay a missing, stale or conflicting observation and retain failure |

### Short feedback loop

- Keep shell orchestration responsible for sequencing and child exit status.
  Move repeated log interpretation into one tested reader per producer.
  Preserve raw logs. Reject missing, duplicate or malformed observations.
  Give each observation a source revision, runtime, prefix, phase and case
  identity. Keep expected metadata independent of observed values.
- Start with a replay of run 297 and synthetic disagreement cases. Then run
  the smallest affected native or ordinary guest suite. Focused results are
  diagnostic only. Report the first unmet prerequisite beside each dependent
  failure without changing the original gate status or denominator.
- Rejoin the tracks in a full run after a focused result changes or a shared
  runtime change requires integration coverage. Require all existing gates
  on the same candidate, including authentication, commands, rollback and
  package lifecycle. Use standard free public runners only.

### First implementation checkpoint

The direct runner now sources separate lifecycle and ownership functions.
The acceptance entry point delegates to eight read-only evidence modules
under `sudo_evidence/` while retaining the existing public ledger interface.
The installed-metadata probe records each pathname and descriptor observation
independently. Its reader checks the complete row inventory and compares
each value with the independent fixture expectations. An API agreement can
therefore be reported alongside incorrect ownership without passing the
guest metadata gate. Refusals and unavailable values remain distinct.
The report is sealed with the direct phase. The native negative controls
use ordinary files and directories, with no ownership or credential changes.

This is the first diagnostic and orchestration extraction. It does not
activate a different guest ownership backend or authorize privileged
entry. The actual runtime transition and persistent ownership qualification
remain open until a matched integrated candidate passes all gates.

### Production record and execution boundaries

The server pin now selects [the record and execution extraction](https://github.com/burdettadam/darlingserver/commit/42354bdb0ccd621e2b4b5e43b7967a7777094042).
The record model, codec and native publication code are separate private
implementations. The original build input remains the aggregation point so
existing native test drivers and consumers retain their interface. Read-only
exec admission checks are separated from completion and cancellation in the
existing Process implementation. Neither extraction changes a credential
transition, persistent record format or privilege decision.

The independent native driver passed 67 codec/graph and 26 storage controls,
and the full 93-control record run matched the original output. All 299
controlled exec attempt checks also matched their original output. Run 256 on
the earlier root commit passed 42 of 43 host suites. Its one failure was the
PAM input control extracting a function from its old location. The control
now sources the actual ownership module and passed all 29 local PAM input
tests. Free hosted CI must requalify the new pinned candidate.

### Independent metadata binding and guest suite sequencing

[Host run 257](https://github.com/burdettadam/darling/actions/runs/51403695011)
on `f9fefb61` passed all 43 standalone recipe suites and the server's
67 codec/graph, 26 storage, 299 exec attempt and 129 startup checks.
[Full run 301](https://github.com/burdettadam/darling/actions/runs/51403695049)
on that same candidate passed preflight and is building the matched runtime
as of this checkpoint.

The next [server revision](https://github.com/burdettadam/darlingserver/commit/5dae48e1ff127cef100a7467aa2a8c5bb041e1a6)
separates the guest metadata declaration schema from binding and native I/O.
Its native driver now runs schema and binding controls separately: 105 and
134 assertions, respectively. The combined native output is unchanged.
The CMake producer/protected installation environment remains a separate
integration check. Declaration semantics and production authority are unchanged.

The direct runner now owns sequencing while a shared suite module owns
configuration, CTest execution and individual result files. Independent
local controls exercise configuration and test failures, account staging
and authentication outcome propagation. The ownership observer also records
a separately sealed restart snapshot when the existing restart lifecycle is
reached. The reader distinguishes initial and restart observations without
changing any prerequisite or acceptance decision. Local controls passed
54 ledger, 29 PAM input, 14 runner and 9 ownership observation assertions.
The new candidate needs its own hosted and integrated qualification; the
earlier full run cannot qualify the newer pin.

[Host run 258](https://github.com/burdettadam/darling/actions/runs/51405718272)
on `d3cb17a2` passed the new server controls and all 43 recipe suites.
An additional restart extraction lets a valid staged ownership fixture take
an ownership-only restart if authentication preparation fails. It keeps the
authentication failure unchanged, does not start if account staging failed
or no ownership evidence is available, and does not run either observer
after a rejected startup. Six local orchestration controls exercise these
boundaries; the actual guest restart remains an integration requirement.
The restart's status and startup log are sealed separately from the
authenticated startup.

[Host run 259](https://github.com/burdettadam/darling/actions/runs/51406691004)
on `d8ff7694` passed all 43 standalone recipe suites, 129 startup,
67 record codec/graph, 26 record storage, 105 schema, 132 binding
and 299 exec attempt controls. Two environment-specific binding assertions
ran locally but not on the hosted environment; neither run supplied a full
protected root-installed fixture. The next full acceptance is requested
with this same code and the recorded server pin. No earlier run substitutes
for this candidate.

The next production qualification must distinguish the protected generation
publication, startup selection and mounted query from writable account
metadata publication and guest descriptor/stat dispatch. The repository's
native image-generation publisher and capture fixture provide bounded
component controls, not a complete installed CLI image. A protected legacy
candidate needs a validated generation identity/digest, a matching mounted
lower, and a matched installed server receipt before invoking guest
contracts. Writable-account metadata needs its own authority and restart
check even when that lower is correctly selected. Only then can set-ID
entry and actual PAM authentication close their independent gates.

Persistent guest ownership and actual privileged entry remain unresolved.
Use the separate evidence to identify the first divergent production
boundary rather than weakening a prerequisite or counting diagnostic
agreement as a successful transition.

The earlier branch inventory below is retained for historical context.

## Parallel tracks

| Track | Fork and branch | Scope and dependency |
|---|---|---|
| Existing sudo identity fix | `darling:fix/sudo-identity-setup-failures` | Preserve the already-published shim fix independently of replacement work. |
| PTY declarations | `darling-libutil:fix/pty-declarations` | Reuse `<util.h>` through `<libutil.h>`; unchanged sudo and the include-order probe must compile and link. |
| Fork checkout | `darling:fix/fork-submodule-checkout` | Resolve unconfigured sibling submodules upstream while retaining recorded SHAs and explicit component forks. |
| Reusable sudo build | `darling:build/upstream-sudo` | Build and sign unchanged sudo against a recorded, matching SDK/runtime; select the existing matching LibreSSL libraries. |
| Server credential state | `darlingserver:feature/guest-credential-state` | Add six-ID storage and coherent snapshots while preserving the legacy protocol during preparation. |
| Typed credential operations | `darlingserver:feature/guest-credential-operations` | Single-ID permission checks and transitions, serialized with task replacement. Paired operations remain unsupported pending reviewed evidence. |
| Credential client | `darling-xnu:feature/server-backed-credentials` | Distinct real/effective getters, four typed setters, no client credential cache. Selected only with its matching server for experimental qualification. |
| Native Darwin evidence | `darling:test/darwin-credential-contracts` | Independently observe public paired-ID calls on disposable macOS runners; saved-ID observations require review before adoption. |
| Credential activation | Coordinated server/XNU/Libc branches | Token readers, fork-time inheritance, exec, groups, taint and the legacy thread-identity interface remain gates. Activate as one tested cohort. |
| Guest token coherence | `darlingserver:fix/guest-token-coherence` | Project guest token IDs from authoritative credentials and reserve kernel role for explicit startup; preserve the activation fixture and stale-token authorization regressions. |
| RPC reply descriptor ownership | `darlingserver:fix/rpc-reply-descriptor-ownership` and `darling-xnu:fix/rpc-reply-truncation-flags` | Validate received rights before output or forwarding, release rejected/unclaimed descriptors exactly once, and use matching native truncation flags. |
| Basic file attribute requests | `darling-xnu:fix/getattrlist-basic-metadata` | Support owner, group and mode in legacy requests through the existing metadata source and shared scalar packing; test both request forms independently of ownership authority. |
| Guest shell receipt | `darling:fix/sudo-runtime-shell-receipt` | Include the invoked guest `/bin/sh` image and its in-prefix target in the existing runtime input receipt. |
| Ownership and access contracts | `darling:experiment/guest-file-metadata` | Reproduce the guest ownership, private-file access, set-ID exec and native-host boundary independently of sudo. |
| File object lifetime | `darling:feature/guest-file-identity` | CTest for descriptors, hard links, rename, unlink/name reuse, mutation failures and mode enforcement; independent of the backend choice. |
| Ownership input errors | `darling-xnu:fix/ownership-input-validation` | Validate descriptors, paths and supported flags through existing stat/resolver code; ownership and access authority remain separate. |
| Ownership backend | Component branches after the backend is selected | One persistent object model for metadata queries, creation, ownership changes, descriptors, hard links, rename and copy-up. |
| Prefix ownership | Server component branch after the backend is selected | Seed guest system ownership, preserve a host-manageable writable prefix and specify existing-prefix migration. |
| Set-ID execution | Coordinated loader/server/XNU changes | Use the executed object's validated identity and mode; preserve real IDs, commit saved IDs only after successful exec and implement taint rules. |
| Authentication and policy | Packaging and guest API fixes identified by tests | A real PAM service and account backend, positive and negative authentication, sudoers checks and session handling. |

The last tracks are work identified by the replacement goal, not claims of
implemented functionality or a predetermined number of upstream PRs. The
integration manifest records the exact component revisions actually being
tested. Branch names alone must never select a moving dependency during a run.

### Published checkpoints

- Fork checkout: [a2bda165](https://github.com/burdettadam/darling/commit/a2bda165b8b4ba7880b978bd7416a917fc1b2cf7).
- Reusable build recipe: [8fd27b1e](https://github.com/burdettadam/darling/commit/8fd27b1ef901e6765c4dff66537f9111bdb2789d).
- Ownership and privilege diagnostics: [4793ce65](https://github.com/burdettadam/darling/commit/4793ce65c6207b5575cfaae996471a2d5d32f301).
- PTY header fix: [1f2161f2](https://github.com/burdettadam/darling-libutil/commit/1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955).
- CLI dependency fix: [41436185](https://github.com/burdettadam/darling/commit/41436185eced37b0de1ddc1adf2fc392db05d9c2). The first full build failed linking `hdiutil` because the CLI selection omitted its existing DiskArbitration dependency.
- Server state and task lifetime preparation: [a9587102](https://github.com/burdettadam/darlingserver/commit/a958710280fc2da4bdfd59d01eedd9fcbd409e92).
- Server typed operations and exec serialization: [11b2d93c](https://github.com/burdettadam/darlingserver/commit/11b2d93cd6ab27cadacac144fa46e7dcb1714355). Host regressions include a forced task-replacement race that fails before the serialization fix.
- Credential client and 31 host assertions: [ac9f35ea](https://github.com/burdettadam/darling-xnu/commit/ac9f35ea22914a3584202dc331134c55651d81a8).
- Native paired-ID suite: [9efd83b5](https://github.com/burdettadam/darling/commit/9efd83b54e060646aa3397c78b994aba024e4d40), [runner evidence](https://github.com/burdettadam/darling/actions/runs/46716686067). This does not qualify Darling or authorize an undocumented credential rule.
- File object lifecycle suite and backend assessment: [0e50469e](https://github.com/burdettadam/darling/commit/0e50469e243c3edc3240f30475471984ec3177ee).
- Coherent token readers: [d25c6fab](https://github.com/burdettadam/darlingserver/commit/d25c6fab8bd59e26dca0d9390c65cb9fad7aff9a), branch `fix/credential-token-readers`.
- Inactive fork snapshot/reservation foundation: [075b701d](https://github.com/burdettadam/darlingserver/commit/075b701d611e4e157057a7106f69998a4d69d68f), branch `feature/fork-credential-reservations`.

GitHub access to the component forks is confirmed and the checkpoints above are
published. The completed baseline runs used the original server/XNU/Libc and
the PTY header fix. They did not test the new credential components. This
branch now selects a matching server/XNU cohort for an experimental full build
and guest run; selection is not qualification. The component fork URLs are
explicit so checkout cannot resolve their fork-only commits against upstream.

| Selected component | Exact revision |
|---|---|
| darlingserver | `27efd2912b7300b735f766d66019c5d5d1beea86` |
| XNU | `e61ed455cde64a992715ccc09afd2657d1eb9211` |
| Libc | `9f761b94f48513692bb0dd7c30b948ceb7bd6843` |
| libutil | `1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955` |

The cohort also includes these independently reviewable checkpoints:

| Component change | Published checkpoint | Boundary |
|---|---|---|
| Legacy UID/GID RPC closure | [90f69d27](https://github.com/burdettadam/darlingserver/commit/90f69d2777328810e8d45486a6c3221a90503426) | Reject unchecked legacy writes; keep an error-aware effective-ID query. |
| Ordinary Mach transport | [c62b7fb7](https://github.com/burdettadam/darlingserver/commit/c62b7fb794fc5c26887fc7ec5e25cff506b8f699) | Decline shared-queue attachment globally and reuse the existing RPC path. |
| Stored credential taint | [e1d6824a](https://github.com/burdettadam/darlingserver/commit/e1d6824a96a893ac27bf62a8e172afa789366a66) | Retain taint through identity restoration; exec behavior remains incomplete. |
| Fork snapshot taint | [8d2c2172](https://github.com/burdettadam/darlingserver/commit/8d2c217273a9372e92e4e77897392bf42776abbb) | Capture taint with IDs/tokens/groups in the inactive reservation foundation. |
| Taint RPC | [08d1da9b](https://github.com/burdettadam/darlingserver/commit/08d1da9be75228fb2bd21db89406633440cbe3ab) | Read the current task's stored taint through the credential boundary. |
| Security-token task info | [fb451224](https://github.com/burdettadam/darlingserver/commit/fb4512245a6860d02f30e258d299c7665654c80b) | Implement the public flavor with the coherent token reader. |
| Identity authorization readers | [0d143193](https://github.com/burdettadam/darlingserver/commit/0d1431933d1344b5318c2c49e308a9f890b400b0) | Release native locks before a credential wait and propagate unavailable identities. |
| Complete process-memory transfers | [2a7964ac](https://github.com/burdettadam/darlingserver/commit/2a7964accae6aa0f5313def463c1f79ba9bc3325) | Reject short copies instead of accepting partially read objects or written replies. |
| Unsupported thread identity | [ab20d1ad](https://github.com/burdettadam/darling-xnu/commit/ab20d1ad3435131caf9fbed11f4e4eb9105dd096) | Return the public unsupported error rather than altering process identity. |
| Server-backed `issetugid` | [f2d607ed](https://github.com/burdettadam/darling-xnu/commit/f2d607ed426c6343187f21f05b7f2943ec5dcf4b) | Query current stored taint without a client cache. |
| Ordinary IPC guest tests | [d6cca508](https://github.com/burdettadam/darling/commit/d6cca508bf88b3c3b82bddec35495fdddcda466b) | Four failure-preserving CTests before the independent file and privilege suites. |
| Ownership input validation | [fc162968](https://github.com/burdettadam/darling-xnu/commit/fc16296851a5f996594903721659131ab476719c) | Reuse typed stat64 helpers for input errors; no native ownership mutation or guest-root authority. |
| Group coverage details | [ca130b45](https://github.com/burdettadam/darling/commit/ca130b4565846521d39913fead6b8a2b1f32b613) | Keep successful lane identities and initial counts visible in logs without changing any assertion. |
| Fortified resolver fixture | [af37aec1](https://github.com/burdettadam/darling-xnu/commit/af37aec15dbb18f6c9fdf94e466011d5b7a62328) | Allocate and bound the fixture's realpath result; retain every resolver assertion and hardening. |
| Complete failed CTest logs | [303fae62](https://github.com/burdettadam/darling/commit/303fae62a4e74e9642b6a6bf02c58f3fea6d8498) | Print full failing suite output so early assertions are not lost in a final tail. |
| Guest token coherence | [8c56af43](https://github.com/burdettadam/darlingserver/commit/8c56af43dcbd83b88e25368744043c5ca3af6016) | Explicit trusted kernel construction, coherent guest initialization/internal updates, unchanged failing activation fixture and reviewed preparation-test migration. |
| Received RPC descriptor ownership | [27efd291](https://github.com/burdettadam/darlingserver/commit/27efd2912b7300b735f766d66019c5d5d1beea86) | Validate a separate received-FD inventory and complete reply mappings; close malformed, ignored and borrowed-forwarded descriptors exactly once. Preserve negative/EINTR ownership and wire layouts. |
| Native RPC truncation flags | [0ad86bde](https://github.com/burdettadam/darling-xnu/commit/0ad86bde13f5dad1e2f206be48f75a502f030c3a) | Define the generated client's result-flag constants through the existing Linux conversion header; ordinary receive flags and S2C/push behavior are unchanged. |
| Loader RPC truncation flags | [aa8e82e1](https://github.com/burdettadam/darling/commit/aa8e82e1546435c629cb1f1dd6ebc00d6222c2d0) | Supply the same two required result constants from the native socket header for mldr/mldr32; retain the failed full build and unchanged native receive flags. |
| Complete successful CTest logs | [264e550d](https://github.com/burdettadam/darling/commit/264e550d1a6235ae575332667e84c0021a1474f0) | Print all host and sudo-recipe CTest rows on success as well as failure, preserving commands, statuses and other log tails. |

The recursive gitlink receipt in each run records the exact composed server,
XNU and remaining component commits. No dependency is selected by a moving
branch name. The supplementary-group adapters have completed focused host
review and tests; their ordinary and real set-ID guest lanes are now wired
into this cohort and remain runtime gates. Pre-fork activation, paired-ID
operations, set-ID/clean-exec transitions, filesystem authority and real PAM
remain open work. Separate task identity reads also do not yet make a
cross-process authorization/grant atomic across exec. The old shim's bootstrap
diagnostics can now fail when they request an unchecked identity change; such a
failure is retained, never used to justify reopening the legacy setter.

The integration runner stages the ordinary file-object test, records its
independent result, and retains sudo's generated credential feature macros.
The real memory-transfer regression cannot run in the restricted local executor
because even self-directed `process_vm_readv`/`process_vm_writev` returns
`EPERM`; it remains a required host CTest on the standard hosted runner.

The [ordinary Mach IPC project](ordinary-ipc/README.md) adds four short CTests
before the file and privilege suites, with a separate failure status. It reuses
the existing port-set and out-of-line fixtures and checks payloads, trailers,
timeouts and a child-to-parent message. It requires the public security-token
task-info query. Public API success alone does not establish shared-queue
refusal; that conclusion also requires the recorded server's unconditional
refusal implementation and its host regressions. No IPC path override is used.

## Replacement acceptance gate

All of the following must pass on the same recorded source/runtime cohort:

1. A clean build of the complete CLI dependency closure, including the native
   launcher/server, dyld, libSystem, shell, libutil, PAM and matching TLS libraries.
   Build upstream sudo from the pinned public source without source patches.
2. Normal install, fresh-prefix startup, startup of an existing prefix, bounded
   shutdown, and no surviving processes from the run. Guest launchd ownership
   checks remain enabled.
3. Real, effective and saved IDs, group state, task tokens, concurrent callers,
   fork-time inheritance, failed exec and successful exec follow their public
   contracts. Native host credentials remain those of the invoking host user.
4. The ownership matrix passes through both stat ABIs and `getattrlist`, and
   ownership remains stable across identity changes, descriptors, hard links,
   rename, copy-up and restart. Creation and `chown` use the same object model.
5. An ordinary guest user directly executes upstream sudo. The old sudo shim is
   not used to bootstrap this acceptance case. Set-ID execution and privileged
   file access are tested with general-purpose fixtures as well as sudo.
6. `visudo` accepts the valid policy and rejects invalid policy. Allowed commands
   execute with the requested guest identity. Disallowed commands, bad passwords,
   locked/unknown accounts and unsafe policy ownership/modes are rejected. A
   module-loading or conversation error is not a successful password-rejection
   test.
7. Authentication, account checks, credential establishment and session teardown
   use the real guest PAM/account implementation. Test credentials are disposable
   guest fixtures, never host-account credentials. A `NOPASSWD` policy can be an
   additional policy test; it does not satisfy authentication coverage.
8. Command arguments, environment handling, PTY/non-PTY execution, signals and
   command exit status work through the replacement. Repeat the relevant checks
   with the upstream binary installed at Darling's normal guest sudo path and
   with a documented rollback. Packaging must include the policy, service and
   runtime dependencies.

Missing cases, timeouts, lost guest exit status, incomplete matrices and skipped
required tests keep the replacement unqualified. CTest registration is required
for reusable regression suites. Full guest tests remain necessary even when all
host CTests pass.

## Historical component evidence and outstanding dependencies

The following paragraphs preserve the component checkpoints leading to the
`c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` baseline. Test counts and pending-run
statements belong to the checkpoint discussed in each paragraph. The current
continuation and its recorded runs are summarized in
[MILESTONES-2-6.md](MILESTONES-2-6.md).

The current candidate adds the independently reviewed
[basic file attribute component](https://github.com/burdettadam/darling-xnu/commit/e61ed455cde64a992715ccc09afd2657d1eb9211),
[guest shell receipt](https://github.com/burdettadam/darling/commit/1cbb7df518acd905076c8e5d62172637b05fd631),
and [ordinary attribute CTest integration](https://github.com/burdettadam/darling/commit/b36fe781f09d4e5dcf40fa903ca13292e460079e).
The metadata fixture exercises the actual production adapters and preserves its
original-source failures. The corrected host component passes 2,779 live-file
checks and 42 labelled synthetic field-order checks; the standalone recipe
passes all six host CTests. These are focused results. The selected cohort still
requires its complete build and guest execution. Every existing group, file,
privilege, shutdown and direct-sudo gate remains required. The acknowledgement
and storage work is excluded from this follow-on.

The preceding RPC candidate pairs the separate RPC descriptor-ownership server
component `27efd291` with its XNU flag provider `0ad86bde`. The
[server evidence](https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/tests/rpc-reply-descriptor-ownership.md)
retains 38 failures from the original generator against the same appended
fixture. The repair passes all 148 reached checks with ASan/UBSan, including
real socket and forwarding ownership cases, and the registered CTest has a
20-second timeout. Its public/internal protocol headers remain byte-identical.
The [matching native provider](https://github.com/burdettadam/darling-xnu/blob/0ad86bde13f5dad1e2f206be48f75a502f030c3a/darling/tests/rpc-reply-ownership.md)
and generated client compile against the source SDK. These are component and
compile results. The [first full run of the pair](RPC-REPLY-OWNERSHIP-2026-12-01.md)
failed compiling the independent native-loader provider because it lacked the
two new truncation constants. Host and guest tests were not reached. Preserve
that failure. This candidate now includes the separately published loader
provider correction `aa8e82e1`. The actual generated loader client fails before
the correction and compiles afterward; all four distinct providers were audited.
The full corrected cohort still requires its own matching runtime result.
The successful-CTest logging component now exposes individual test rows.
Private fork activation, atomic CLOEXEC receipt, S2C validation and push
acknowledgement/lifetime behavior remain separate work. No guest contract,
native identity change, ownership shortcut or saved-ID observation is adopted.
The [updated fork prerequisite audit](https://github.com/burdettadam/darlingserver/blob/d884cf7492cd5e4bca103b7b042cd990f0e1ff16/tests/fork-activation-prerequisites.md)
records already-repaired request sizing/server reception and the remaining
mutation, authenticated-lifetime, registration and per-fork completion gaps.
It preserves the later activation design and explicitly flags legacy-test
migration; no fork protocol or storage backend is selected by that audit.

The completed token candidate selected the separate guest token-coherence
component at `8c56af43`. Its [review and focused evidence](https://github.com/burdettadam/darlingserver/blob/8c56af43dcbd83b88e25368744043c5ca3af6016/tests/credential-token-coherence.md)
preserve the original four-assertion activation fixture byte-for-byte, record
its three baseline failures and current host pass, and retain deliberate stale
token/read-side-mutation controls. The actual construction functions pass 33
checks, including the distinction between kernel attachment and zero-NSID guest
creation, through CMake/CTest 3.13 with sanitizers and fortification. These host
results now have a [completed matching integration run](TOKEN-COHERENCE-2026-12-01.md)
at main `30a92d90`: all 127 host CTests, eight unchanged-sudo recipe tests and
four ordinary guest IPC cases pass. The 98-check file suite still has two
failures; group lanes retain 0/2/1/2 failures and privilege lanes retain
6/7/9/14 failures. Direct sudo still rejects guest-visible ownership. Both fresh
prefixes shut down cleanly. Guest behavior and sudo replacement remain
unqualified. XNU, Libc, libutil, all guest contracts and the public-runner
workflow are unchanged from the preceding cohort.

The [credential cohort report](CREDENTIAL-COHORT-2026-12-01.md) records the
latest completed run before token coherence, `95b284c7`, and preserves the
preceding credential/group runs.
Full CLI build/install, all 8 unchanged-sudo recipe tests and all 4 ordinary IPC
cases passed. Required host CTests passed 125/126; the enabled token-activation
fixture retained three failed assertions, now visible in full CI output. The
fortified resolver and new ownership-input fixtures passed.

The unchanged 98-check guest file suite now retains two ownership failures;
the three invalid descriptor/path assertions repaired by general input
validation pass. The 24 directory-descriptor assertions also pass. The ordinary
group lane passed 22 checks with an explicitly empty core group list; missing
set-ID transitions keep root mutation and changed-list inheritance unqualified.
Privilege lanes retain 6/7/9/14 failures out of 57 checks, and direct sudo still
rejects guest-visible ownership. Both fresh prefixes shut down cleanly.

The report preserves the shellspawn startup diagnosis, recovered group/fork/
storage checkpoints and separate component review evidence. It also links the
documentation-only token-policy audit, which identifies conflicting historical
preparation expectations and the trusted kernel/guest initialization boundary.
No host pass, shim bootstrap or unreviewed saved-ID observation is replacement
qualification. That report remains evidence for the exact tested `95b284c7`
source; it does not describe the selected token-coherence candidate's results.

The [2026-12-01 matched runtime run](INTEGRATION-2026-12-01.md) completed the full
CLI build/install and unchanged sudo build. The latest baseline passed all 105
existing host CTests after the separate packaging repair and all 7 sudo recipe
CTests. The new ordinary file suite ran 74 checks with 5 failures; the four
privilege fixtures repeated their 14/22/24/28 failed assertions. Both fresh
prefixes shut down without survivors. The report distinguishes passing build
gates and the still-unqualified guest behavior from the as-yet untested cohort.

The [earlier experiment](FINDINGS.md) built upstream sudo v1.9.17p2, commit
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`, against the pinned older Darling runtime.
It did not replace the installed shim and did not reach successful authentication.
The [credential findings](CREDENTIALS.md) and the retained ownership regression
remain the baseline; their failures have not been waived.

The native-owner stat candidate remains rejected. Its full-core and host CTest
results did not prevent a fresh-prefix boot failure: mirrored system directories
have different native and guest ownership requirements. Never re-enable that
candidate as a shortcut or bypass launchctl's ownership guard.

Current source inspection adds these requirements to the original split:

- Guest `execve` executes the native loader for a Mach-O image, so the Linux
  kernel does not apply the Mach-O file's set-ID mode to guest credentials.
- Guest file opens and access checks reach Linux under the invoking host IDs.
  Correct-looking metadata alone cannot make a host-root-only policy readable
  by guest root, nor enforce guest ownership for host-user-readable files.
- The current child check-in takes a parent snapshot after the host fork. The
  activation protocol must preserve the state at fork even if the parent changes
  IDs or exits before check-in.
- The current client credential cache has a process-local lock and no matching
  fork reset. Server-backed getters without a client cache are the initial
  correctness option; a later cache needs an explicit invalidation protocol.
- The pinned OpenPAM package installs only `pam.d/other`, with `pam_deny` for
  every facility. It builds an OpenDirectory module but does not install a sudo
  service. A compiled PAM library is not evidence of working authentication.

These are source findings until an independent runtime test records the actual
result. They guide tests and general API fixes; they do not justify an
application-specific exemption.

## Development and cost boundary

Use only standard GitHub-hosted runners in the public fork. Keep the existing
`ci-approval` environment. Do not allocate paid runners or cloud machines, change
other environments, save Actions caches or upload CI artifacts. Keep results in
job logs/summaries and commit concise findings with their exact run/commit links.

Keep the historical diagnostic workflow on its experiment branch. The clean
build-recipe branch must not contain that workflow replacement or temporary
launchctl instrumentation. Production component changes must not contain
application-specific checks, authentication bypasses or debugging probes.

## Provenance

The implementation contract comes from public manuals linked in the individual
tests and design notes. The source findings above were obtained from the existing
public Darling checkouts: server `b116ade177273bb4edbf8d717cd234a8b87d1191`, XNU
`721dad4c7d1d5f7b95ad7a74d7b7148deb97ea73`, Libc
`9f761b94f48513692bb0dd7c30b948ceb7bd6843`, OpenPAM
`8362545bac04032fcf59287cd66e6f4662a3692b` and root
`285b513a8c7650d8d665d2f9b29ac850c92f36cc`. No Apple binary inspection or restricted
source is needed for this work.

## Protected legacy lower and indexed acceptance (2026-12-23)

[Integration run 301](https://github.com/burdettadam/darling/actions/runs/51403695049)
reached guest contracts, but the legacy first start was unindexed and
unprotected. It lost the hard-link indexed startup evidence from the prior
qualification. PAM catalogue and home observers passed; protected metadata,
persistent writable ownership and the restricted execution transition remain
separate acceptance gates.

The active branch now defaults **acceptance** to indexed first start on public
hosted runners, for both push and manual dispatch. Legacy startup remains
selectable by `[ci legacy-startup]` or the manual ownership profile. This does
not change the production default or claim a protected generation is installed.

The pinned server introduces the independent protected legacy lower projection
boundary: the private generation remains the metadata authority; a separate
public runtime lower is admissible only when a native-root mount proof and
complete graph, content, alias, mode and origin checks agree. See the server
`tests/legacy-lower-projection.md`. Its native mounted test is separate from
ordinary startup and sudo-host checks. Complete signed-off publication/selection
of the matched installed generation, the writable authority store, and
restricted exec observer/descriptor completion still require qualification.

[Full run 304](https://github.com/burdettadam/darling/actions/runs/51407146379)
on `ecdad7a9` finished with the matched CLI built and installed, but repeated
the unindexed lower's hard-link failure and the missing real set-ID entry.
Single-object persistence/copy-up passed; 10 of 11 guest metadata rows agreed
between path and descriptor but were wrong. PAM catalogue/home observers
passed before and after restart, but the extended PAM entry failed at the
ordinary-to-root transition. Delivery and package gates remain blocked.

[Fast run 261](https://github.com/burdettadam/darling/actions/runs/51411235339)
qualified the protected lower on native hosted Linux: 17 ordinary projection,
3 real mounted projection and 19 actual startup filesystem checks passed.
The parallel host lane passed 41/43 suites; the two failing controls were the
expected mount log text and the saved-ID development source binding. This
checkpoint updates the tests to require all three mount flags and tests
manual dispatch scope. It refreshes only the hash of the changed acceptance
orchestration; the approved saved-ID rules, prior observations, review
scope and false runtime/native qualification flags are unchanged.

[Host run 262](https://github.com/burdettadam/darling/actions/runs/51413229788)
passed the corrected host suite. [Full run 306](https://github.com/burdettadam/darling/actions/runs/51413229735)
uses the corrected indexed acceptance default; it is a separate cohort.

### Installed-image coverage diagnostic

The protected public-lower projection has a verified native fixture, but
the CLI installer still emits **partial** catalogs during the ordinary
build. The complete-image option requires explicit ancestor, payload and
alias declarations; seeing an installed inode is not a guest ownership
declaration. The new read-only image-coverage module uses the same bounded
catalog parser and physical namespace inventory as generation publication.
It separates unlisted names, missing declarations, missing declared
ancestors, types, targets, external hard links, alias partition, projected
native mode and private/partial-execute guest declarations. The report is
bounded and ranks unlisted subtrees for repair. The normal CLI installation
is observed before guest fixtures change it; if a separately authored plan
is available, the report compares it without modifying or selecting it.

Seven independent real-file tests cover matching structure without
admission, missing/extra entries, alias partition and external links,
private modes, literal symlink changes and mode mismatches, type/catalog
changes, and the plan's catalog digest. CTest and the host lane both run
these controls. The observation cannot validate payload bytes or authorize
ownership, privileges, or authentication. The next full run must report
the actual installed CLI coverage, then explicitly repair the authored
installation graph and qualify private objects using managed access.

[Host run 263](https://github.com/burdettadam/darling/actions/runs/51414197099)
passed the coverage module fixtures and existing host suite.

### Writable store continuity

The server pin now keeps the private record directory's identity/owner/group
and verifies the mode and exact membership on each read and publication.
The retained active record cannot silently be replaced by another inode,
even with identical bytes. The native publication path checks the pending
and active objects immediately before rename and the final named record
after directory sync. Pre-rename refusal and indeterminate-after-rename
outcomes remain distinct; recovery is never implicit. Local tests passed 67
codec/graph and 36 storage controls, including ten new lifetime/refusal
controls. The separate ownership-store CI job exercises the full native
authority component, not the guest. Ordinary native ownership is still not
a security boundary against the owning account: protected writer isolation
and production guest registration are not yet enabled.
The complete local native component driver also passed 103 record checks,
2 account, 1 separate resume, 188 actual-native authority and 30 accumulated
path-bound controls without changing the authority implementation.

[Host run 264](https://github.com/burdettadam/darling/actions/runs/51415505816)
passed both the ordinary sudo-host lane and the separate writable ownership
authority lane (103 record, 2 account, 1 resume, 188 actual-native authority and
30 accumulated path controls).

### Native installed-prefix envelope bridge

The ordinary envelope producer could copy only an ordinary-UID installation,
while the native publisher requires a root-controlled complete stage. The new
explicit native-installed-prefix copy validates actual native root context,
protected code, source, author/plan and stage ancestry, same-owner/mount
objects, and whole authored graph, payload and alias checks. It copies
independent private objects and never publishes or selects the generation.
Native writable source data/parents fail before traversal. The only exception
is a root-owned mode-1777 explicitly authored sticky empty leaf with no
declared descendants and no observed children (no child is opened); it is
copied as a private directory. This covers the existing authored temporary
directory leaves while retaining the stricter public runtime projection.

Four ordinary controls and eight installed-image coverage controls passed
locally. The public hosted native fixture copies the protected installed
prefix, checks writable backing/plan, nonempty sticky leaf and changed payload
refusals, and invokes the actual production publisher on the complete stage.
This is not the full installed CLI, a selected generation, or a credential
grant. The updated installed coverage diagnostic separates sticky empty
staging leaves from public projection mismatches and other writable blockers.

### Actual CLI protected image publication qualification

The public fork's explicit `[ci full-acceptance] [ci native-legacy-plan]`
full-build lane generates the matched CLI plan and checks the installed
namespace, then runs root-protected native staging and publication before
guest fixtures. It refuses missing or incomplete coverage rather than
inferring guest metadata. A successful unselected publication is an
independent milestone only; it neither activates protected legacy stat
nor qualifies writable ownership, guest set-ID, PAM or delivery.


[Integration run 310](https://github.com/burdettadam/darling/actions/runs/51419444504)
generated the actual six-catalog CLI plan successfully. Of 12,696 physical
entries, 12,694 were declared; the two gaps were the newly selected native
Accelerate and DMG probe libraries in `lib/`. No missing declared path,
ancestor, type, symlink target, external hard link, alias partition or native
staging writable blocker was observed. Indexed single-object, copied-up and
hard-linked persistence passed again; account metadata and restricted PAM
entry remained unqualified. This checkpoint authors both native ELF adapter
files in the same `core_native` component as their install rules, with explicit
guest 0:0/0644 and matching native install mode. Independent CMake packaging
controls exercise both together, each alone, component filtering and standalone
builds without a metadata catalog. The actual CLI must still be staged and
published. Its private account database and non-public/partial-execute
metadata must not be made public to satisfy the legacy projection gate.

Fast run 267 passed all 43 standalone recipe tests, the three native-adapter
packaging controls (both selected, independently selected, standalone), and the
previous native envelope and coverage controls. Full run 312 independently
qualifies the two-adapter fix against an actual CLI installation.

### Public projection compatibility and private partition investigation

The installed-image observation in run 310 reported 275 native public-mode
mismatches, with many framework binaries in its sample. Both framework install
helpers now explicitly install the binary as 0755, matching the pre-existing
guest declaration while leaving data resources, private declarations, and
ownership intact. The actual component fixture checks both native modes and
authored modes for regular and separated framework binaries.

The coverage report now distinguishes direct non-public declarations from their
lexically protected descendants, identifies topmost restricted roots and any
cross-partition authored alias group, and groups mismatches of the remaining
public candidates by authored/native mode and object type. This is a diagnostic
for designing separate private-data mediation; it does not authorize a partial
public lower, expose private account records or relax the current complete
projection verifier. The actual full CLI must requalify these changes.

Fast run 268 confirmed 13 framework resource/mode checks, 12 coverage checks,
all three native-adapter install tests, the native envelope controls and all
43 standalone recipe tests.

### Record-store exact byte continuity

The server record component now retains the validated active native stamp and
canonical checksum for the open session, verifies exact active bytes before
replacing them, verifies the authored candidate bytes before rename and after
directory sync, and withholds the active observation on indeterminate
post-rename failure until explicit reopen. A valid alternate checksum in the
same inode, or in the pending object before its first metadata observation,
cannot silently replace the retained expected record. The record encoding and
ownership model are unchanged. Local independent controls passed 109/109
record, 2/2 account, 1/1 resume, 188/188 actual-native authority and 30/30
path-bound checks. This is bounded continuity, not protection from the same
ordinary native owner after reopen. The root-isolated writer, authenticated
request ownership and production connection remain separate prerequisites.

### Matched private native installation

[Full run 312](https://github.com/burdettadam/darling/actions/runs/51432155644)
confirmed exact complete authored namespace coverage: 12,696/12,696 paths,
no graph/alias differences and no writable staging object other than the
explicitly permitted empty sticky leaves. Native publication refused an
unprotected ancestor in the shared hosted installation. The private native
publication gate now independently installs the exact same completed CLI
build under a fresh native-root-owned DESTDIR, using its existing logical /usr
prefix and a controlled umask. It compares both generation and payload manifest
hashes with the live integration install, then rechecks the entire independent
installation and its protected ancestry through the existing envelope and
publisher. It never chmods/chowns shared /usr or promotes a copy from the
unprotected install. Directory refusals identify the offending physical
ancestor and mode. The protected root fixture includes a writable-ancestor
negative control. This still requires a real hosted full run.

Indexed single-object and hard-link ownership persistence passed again on
run 312; ten guest metadata rows continued to report the wrong native IDs,
and PAM entry was refused at the protected execution boundary. The successful
coverage observation does not qualify either guest-private access or activation.

### Independent writable ownership storage

The root-controlled record writer candidate is now a separate least-privilege
native identity with a private writer-owned directory, explicit namespace pins,
no capabilities, no supplementary groups, no-new-privileges, and nondumpable
state. The storage wrapper validates ancestry and retained directory identity
before and after operations; post-rename failure poisons the open session.
The existing record format and fault handling are reused. The ordinary guest
cannot open the writer storage; a disposable public runner tests actual seed
and reopen under a distinct numeric identity, without creating host accounts.
This is not a production writer provisioning or authenticated request channel,
and restricted execution, PAM, and protected guest ownership remain gated.

[Fast run 270](https://github.com/burdettadam/darling/actions/runs/51444132583)
passed native-prefix envelope and sudo host qualification on f061403.
[Fast run 271](https://github.com/burdettadam/darling/actions/runs/51445319106)
passed the isolated native writer and ordinary record authority controls on
2e22f65: an independent writer process reloaded the persisted owner, published
a new sequence, denied a competing writer, and the guest native UID had no
read or modify access. That qualifies the independent backing boundary only.
The next production work is to provision the dedicated writer from trusted
startup, authenticate requests against a retained supervisor process lifetime,
and connect validated graph operations without giving the guest a writer FD.
Old Mach task rights/exception observers, guest tracer exclusion, authoritative
native descriptor disposition and credential commit must be qualified separately
before changing either ordinary-only execution gate. Full run 315 on f061403
is still running; require full acceptance on this writer-pinned candidate too.

### Authenticated writable authority backend candidate

The independently confined record writer now receives only sequence-checked
sealed snapshots on a private kernel-credential-enabled channel bound to
native startup-retained peer pidfds. Same-native-UID processes are not
interchangeable peers. The existing mutable authority's validated inventory,
record mutation and clean close use the same internal storage interface for
the ordinary store and the typed protected writer channel. The production
activation status remains fail-closed; the normal guest overlay data authority
and startup selection are not replaced by this fixture join.

Local ordinary record and authority checks passed: 109 record, 2 account,
1 independent resume, 188 real native authority and 30 path-bound controls.
The new two-identity native fixture exercises actual writer channel admission,
stale snapshot refusal and hard-link ownership mutation/restart through that
same mutable authority. Hosted independent qualification is required.

[Fast run 273](https://github.com/burdettadam/darling/actions/runs/51447797772)
passed the actual native channel and mutable authority join on 1587578.
An authorized chown changed the shared hard-link record, clean close published
it through the writer, and a newly created native authority/writer pair
resumed the exact owner without changing the backing native UID. Stale
sequences, different volume, mismatched pidfd and a distinct same-UID process
holding an inherited endpoint were refused. Production selection remains
explicitly gated.

### Restricted replacement observer exclusion

The restricted replacement task candidate now drops all exception send rights
copied by ipc_task_init (including the guest-privileged ones) before IPC
enablement or native registry insertion; ordinary replacement keeps its
existing inheritance, and the candidate retains the previous credential
baseline and taint. The constructor uses the selected credential plan and
requires the old task to belong to the same Process and NSID. Local task
construction controls passed 40/40 and extracted execution-attempt controls
passed 299/299. This establishes candidate exclusion, not previous-task
rights retirement, authoritative native std slot disposition, or restricted
credential activation. Both ordinary-only admission guards remain enforced.


### Actual CLI envelope receipt and host regression

[Full run 318](https://github.com/burdettadam/darling/actions/runs/51445679459)
built and installed the complete CLI and passed the unchanged upstream sudo
recipe. Host CTest passed 374/375; the sole failing declaration test still
expected the obsolete native separated-framework mode 0644. The corrected
fixture checks actual native 0755, explicitly changes only its disposable
fixture to 0644, and verifies the authored guest mode is still 0755.

The independent protected DESTDIR installation again matched both manifest
digests and the complete 12,696-entry catalog. The envelope was successfully
written and atomically renamed into staging, with no generation selected or
runtime admission. Its receipt was rejected because qualification incorrectly
required publication_attempted=false even on successful staging rename. The
shared receipt checker now requires the completed staging state, exact
staging ID, manifest digests and count, then independently checks the root
generation publisher receipt. Ordinary fixtures exercise positive and
negative receipt controls; the root fixture separately qualifies actual
publication. This is not production selection or protected writable startup.
Run 318 still failed the guest privileged set-ID, direct sudo, and PAM
contracts; ordinary direct sudo reports effective UID not zero. No admission
guard or runtime activation claim has changed.

Fast run 274 exposed a fixture-only AddressSanitizer use-after-free: the
native task construction fixture discarded its allocated proc records but
kept the previous registry head across independent server-lifetime cases.
The teardown now detaches the registry before freeing the simulated objects.
The 40 task construction checks pass locally with address and undefined
behavior sanitizers enabled (local leak sanitizer is unavailable under
ptrace); require hosted sanitizer qualification without disabling leaks.

### Native startup writer and root-private writable backing

[Fast run 276](https://github.com/burdettadam/darling/actions/runs/51450823282)
passed both host and protected publication qualification.
[Full run 322](https://github.com/burdettadam/darling/actions/runs/51450823363)
passed all 375 host tests, unchanged sudo recipe and actual CLI native
publication (12,696 authored entries). The generation remains unselected;
the build configuration left protected legacy startup unset. Indexed
ownership persists, but ten guest metadata rows have incorrect UID/GID
and guest credential and sudo/PAM contracts fail.

Native startup now has a reusable writer handoff that creates the actual
private authenticated channel in the parent after the guest clone,
isolates the writer's descriptor table, permanently drops the separate
native writer identity and confirms peer/store readiness before returning.
Only the same confined parent can adopt the handoff, once.

The root-captured private writable backing owner verifies an inaccessible
root-only physical parent and exact data/stage siblings. The typed
authority join replaces the ordinary ancestry traversal only with that
root-captured sibling proof, rechecks it during operations and publication,
and keeps the existing independently validated graph and protected record
channel. It does not provide a multi-volume mount registry, grant guest
routing or select an already-mounted legacy overlay. The actual private
native storage test drives the same startup writer, inaccessible backing,
hard-link chown and restart. Local host execution controls passed 303/303;
ordinary filesystem authority and path controls passed. Native root
qualification remains required.

Restricted replacement now retires the exact predecessor task's IPC
space through existing task-death retirement outside native Process and
Thread locks, before setting replacement readiness. Its attempt-local
receipt is a necessary completion condition. Outstanding observers and
native standard descriptor disposition are not yet independently proven,
so the existing ordinary-only admission guards remain intact.

### Consolidation staging: selected replacement capture preflight

Selected startup replacement now rejects a non-native-x86_64 target, missing
capture authority, or invalid retained lifetime descriptor under both lock
acquisitions, before publishing the attempt or retiring the predecessor image.
The capture admission matrix passed 16 cases in a standalone C++17 UBSan host
run. This is a prerequisite and not a new supported managed architecture;
legacy credential policy, selected startup validation, and the existing late
capture checks remain intact. The managed i386 and restricted credentials
remain blocked pending real guest qualification.

Reconciled with the latest restricted task construction and isolated fixture
teardown. The production beginExecReplacement method passes 305 host fixture
checks, including six selected preflight refusal paths (three unsupported target
architectures, absent capture, absent lifetime, and loss of capture during the
unlocked preparation window). Refusals preserve the predecessor task, image
sequence, pending exact attempt, credential plan and its cancellation domains.
The standalone 16-case matrix also passed under UBSan. These controls stub
selected startup authorization and cannot establish actual guest privilege.
Full run 317 on 238a686 failed the obsolete framework mode assertion and the
set-ID/ownership/PAM gates. Reconciliation carries the active branch's corrected
framework fixture and protected staging receipt checks. Run the focused host
qualification on consolidation-next without cancelling GUI run 3; full guest
qualification remains mandatory before merging the consolidated image.

### Development consolidation merge

Host consolidation run 15 passed the native/PowerPC tests, framework metadata
regression and selected replacement controls on 225227b. GUI run 3 built and
installed both architectures and passed the x86_64 guest qualification, but
failed the managed i386 admission lane. Full sudo integration run 324 remained
unqualified on the active branch. The user requested a development merge now
because the shared runtime is being restructured. This merges the eight
consolidation branch tips and the selected replacement check without changing
ordinary-only credential gates or claiming privileged execution, PAM, guest
ownership or delivery acceptance. The reconciled server fixture passed 309
checks locally and the 16-state UBSan admission test passed. Continue the
remaining runtime qualification on the active sudo branch.
