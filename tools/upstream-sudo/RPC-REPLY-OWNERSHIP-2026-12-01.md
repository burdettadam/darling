# Received RPC descriptor ownership qualification

This candidate repairs descriptor ownership in the existing generated RPC
client and pairs it with native truncation-flag definitions. It also preserves
complete successful host CTest output. **Sudo replacement remains NOT
QUALIFIED.** Its first full integration run failed compiling the independent
native-loader RPC provider. Host and guest tests were not reached. The focused
host and compile results below do not substitute for that failed full build.

## Exact candidate and execution boundary

| Input | Exact revision |
|---|---|
| Main integration | `cd5ec1b8dd8141c322af3224a5d97c72068d94a4` |
| Main tree | `ef58636da01dbe7426e02269290b331a003818b5` |
| darlingserver | `27efd2912b7300b735f766d66019c5d5d1beea86` |
| Server tree | `fea9ee829fe571b83baf7fde79092ad090a4bd2a` |
| XNU | `0ad86bde13f5dad1e2f206be48f75a502f030c3a` |
| XNU tree | `1b03ecff2fe334d384f02ec2f3ed9db8f803c81d` |
| Libc | `9f761b94f48513692bb0dd7c30b948ceb7bd6843` |
| libutil | `1f2161f28aef245bb54d8fa2b1d7f8d4f8f99955` |
| Unchanged sudo 1.9.17p2 | `d1b48c651cec19fe37d1f0d3299d2283fb0f88e4` |

[Run 46786835410][run], job `143138874710`, began December 1, 2026 at
6:23:37 PM MST (`2026-12-02 01:23:37 UTC`). It uses the existing `ci-approval`
environment, public `ubuntu-26.04` GitHub-hosted runner and unchanged workflow.
The build records recursive committed gitlinks and verifies the installed
runtime images. No moving component branch selects a dependency during the run.
The failed run completed at 6:28:48 PM MST (`2026-12-02 01:28:48 UTC`).

The main candidate is also retained on
`burdettadam/darling:test/sudo-rpc-reply-ownership`. The production changes remain
independently published on these fork branches:

| Component | Public fork branch | Checkpoint |
|---|---|---|
| Generated client ownership | `darlingserver:fix/rpc-reply-descriptor-ownership` | [27efd291][server] |
| Native flag provider | `darling-xnu:fix/rpc-reply-truncation-flags` | [0ad86bde][xnu] |
| Complete successful CTest logs | `darling:fix/ci-complete-host-test-output` | [264e550d][logging] |
| Completed token-run evidence | `darling:docs/sudo-token-coherence-results` | [448e8a6b][token-results] |

The logging and completed-result commits are separate parents of the composed
candidate. All development, reviews and CI stay on public forks. No cache,
artifact upload or paid infrastructure is added. The branch backing PR #2831
remains outside this work.

## General defect and repair

The old generator already rejected an out-of-range descriptor index, but short,
wrong-size and wrong-number replies could leave received descriptors open.
Unexpected rights could be ignored, duplicate body indices could alias or close
one descriptor twice while leaking another, and push-back replies leaked the
original received references after forwarding.

The [server component][server-evidence] builds a separate inventory only after
a nonnegative receive-hook result, including a zero-byte datagram. Its ancillary
walk is bounded by returned control length and original capacity, and copies
headers and integers without alignment assumptions. It validates truncation,
ancillary shape, complete reply layout and unique, exhaustive index mappings
before assigning outputs or forwarding. Unclaimed entries are closed once;
successful outputs transfer ownership. Existing atomic wrappers complete this
work before restoring their signal mask.

Negative and interrupted receives do not grant ownership of stale bytes. In
particular, the XNU hook can consume and close an S2C descriptor before a later
error. The generated wrapper does not close reused descriptor numbers from
those old bytes. Outgoing caller-owned descriptors remain untouched.

The push hook borrows a fully validated message. The wrapper closes the original
received descriptors after the hook returns; successful native `sendmsg` queues
its own references. Ordinary receive flags, valid negative-as-absent indices,
nonzero server statuses with valid descriptors and public returned FD flags are
unchanged. The generated public/internal protocol headers are byte-identical:
no RPC number, wire layout, signature or server packing changed.

The [matching XNU component][xnu-evidence] adds only the explicit Linux conversion
header dependency and two result-flag constants. It does not alter the native
receive invocation, S2C dispatcher or push acknowledgement implementation.

## Preserved failing controls and focused verification

The original 27 fixture assertions remain in the appended suite. It exercises
real Linux socketpairs, pipes, `sendmsg` and `recvmsg`, observes actually received
FDs and checks cleanup before unmasking. Invalid synthetic ancillary metadata
checks parser bounds; it is not represented as native kernel output.

| Source or validation | Observed result |
|---|---|
| Original `8c56af43` generator, same appended fixture | Exit 1; 113 of 151 checks pass, with 38 failures retained. |
| Candidate generator, ASan/UBSan | Exit 0; 148/148 checks pass. Independently repeated. |
| Actual CMake/CTest 3.13.2 registration | Selected CTest passes with the 20-second test timeout. |
| Actual debugger provider and generated client | Compile passes; existing `always_inline` warning remains. |
| Actual XNU provider and generated client against source SDK | Baseline and candidate Mach-O x86_64 objects compile with the project's existing warning policy. |
| Generated public/internal headers | Baseline and candidate match byte-for-byte. |

Three additional baseline checks execute inside a forwarding hook only because
the old generator incorrectly forwards three invalid replies. The repaired
generator rejects those replies before calling the hook. This accounts for
151 versus 148 executed checks; no failing assertion was removed or waived.

The forwarding fixture uses real queued SCM_RIGHTS references but models the
borrowing hook. It does not run XNU's acknowledgement wait. Cleanup handles
reachable structurally valid rights blocks, without inventing descriptors from
impossible corrupt-hook lengths or partial payloads.

Initial local fixture/compile invocations remain recorded separately: the hidden
SCM_CREDENTIALS macro, unsupported CMake option and missing existing
`-Wno-error=int-conversion` flag. The successful provider build uses that flag
because it is already part of the main project's source-SDK build; it does not
remove the underlying warning. Local sanitizer runs disable only LeakSanitizer
under ptrace. ASan/UBSan, CI configuration and all failure gates remain enabled.

The reviewed generated-wrapper source has SHA-256:

```text
681ddf545cdfd26b147aaabef38421c4d6c6374275a9e11910713de1ad66629a
```

## Complete matched runtime result

The first [full run][run] failed at the native loader's `mldr_dserver_rpc`
compile target. The new generated client requires the two truncation-result
constants, but `src/startup/mldr/resources/dserver-rpc-defs.h` did not define
them. The compiler reported `Missing definitions`, followed by undeclared
`DSERVER_RPC_HOOKS_MSG_TRUNC` and `DSERVER_RPC_HOOKS_MSG_CTRUNC`.

This is a missed provider in the composed change. The previous focused debugger
and source-SDK XNU compilations did not exercise the loader's independent host
provider. The complete build exposed that gap before installation or runtime.

| First-run gate | Observed result |
|---|---|
| Runner preparation and recursive source checkout | Pass |
| Complete CLI build | Fails at `mldr_dserver_rpc`; exit 2 |
| Host CTests and unchanged-sudo recipe | Not reached |
| Guest IPC, group, file and privilege contracts | Skipped by existing readiness prerequisites |
| Direct sudo and bootstrap diagnostics | Skipped by existing readiness/shutdown prerequisites |
| Reporting and post-checkout cleanup | Pass |

Only `build-integration.status: 2` was produced. There was no installed test
runtime, fresh-prefix execution or runtime shutdown result in this run. The
preceding [token run][token] passed 127/127 host CTests while retaining the guest
failures; none of those earlier results qualifies this new pair.

The complete decoded job log has SHA-256:

```text
bc44ffef999d70f32b1d03934d77a3c77266018e64fbfe4f2afe3f6b8c6d5717
```

The correction is a separate two-definition loader component: map the generated
constants to `MSG_TRUNC` and `MSG_CTRUNC`, supplied by the existing
`<sys/socket.h>` include. The shared provider header serves both `mldr` and
`mldr32`; the focused check below is x86_64 only. Native receive/send flags remain
zero, and no error check or test is relaxed.

A complete source search identifies four distinct hook providers in the
selected main/server/XNU cohort: native loader, server debugger, server host
fixture and XNU. The other three already supply both constants. The real
`27efd291` generator and production `rtsig.c` were used to compile the actual
loader provider locally with GCC 14.2, `-std=gnu11 -D_GNU_SOURCE -O2 -g`:

| Loader source | Focused generated-client compile |
|---|---|
| Original `cd5ec1b8` header | Exit 1; the same missing-definition/undeclared-constant errors. |
| Two native constant aliases | Exit 0; ELF x86_64 object produced. |

The existing generated-header `always_inline` warning remains. This compiler
control preserves the failed baseline and demonstrates the narrow correction;
a new complete matched runtime run is still required. The failed run and its
exact source branch remain published.

## Remaining qualification and provenance

This repair does not activate private fork authority, add atomic CLOEXEC
receipt, validate S2C messages or repair push-acknowledgement/lifetime behavior.
The later [fork activation design][fork-design] remains the protocol reference:
mutation exclusion must cover the actual native fork boundary, and registration,
sender lifetime and per-reservation completion need independent enforcement.
The inactive reservation primitive alone does not establish these properties.

The unchanged [replacement acceptance gate](SERIES.md#replacement-acceptance-gate)
also requires trusted set-ID/clean-exec behavior, persistent ownership and access
authority, reviewed paired-ID contracts, real PAM/account/policy/session behavior
and normal-path packaging. The recovered [group, fork and storage checkpoints](CREDENTIAL-COHORT-2026-12-01.md#recovered-design-checkpoints)
remain preserved. This component does not select a storage backend or adopt
unreviewed saved-ID observations. Host tests and shim bootstrap do not qualify
replacement.

Implementation reuses the existing Darling generated protocol and providers.
Its ownership contract comes from the public Linux [recvmsg][recvmsg] and
[Unix-domain socket][unix] manuals. No external implementation, restricted Apple
source, binary inspection, dependency or application-specific behavior is added.

[run]: https://github.com/burdettadam/darling/actions/runs/46786835410/job/143138874710
[server]: https://github.com/burdettadam/darlingserver/commit/27efd2912b7300b735f766d66019c5d5d1beea86
[server-evidence]: https://github.com/burdettadam/darlingserver/blob/27efd2912b7300b735f766d66019c5d5d1beea86/tests/rpc-reply-descriptor-ownership.md
[xnu]: https://github.com/burdettadam/darling-xnu/commit/0ad86bde13f5dad1e2f206be48f75a502f030c3a
[xnu-evidence]: https://github.com/burdettadam/darling-xnu/blob/0ad86bde13f5dad1e2f206be48f75a502f030c3a/darling/tests/rpc-reply-ownership.md
[logging]: https://github.com/burdettadam/darling/commit/264e550d1a6235ae575332667e84c0021a1474f0
[token-results]: https://github.com/burdettadam/darling/commit/448e8a6bdcc3d6cc9d4db1ddd1c6d38fbcee14a3
[token]: TOKEN-COHERENCE-2026-12-01.md
[fork-design]: https://github.com/burdettadam/darlingserver/blob/5d09c138fb3cea84988f7ffeeaa805a91142d354/tests/fork-activation-design.md
[recvmsg]: https://man7.org/linux/man-pages/man2/recvmsg.2.html
[unix]: https://man7.org/linux/man-pages/man7/unix.7.html
