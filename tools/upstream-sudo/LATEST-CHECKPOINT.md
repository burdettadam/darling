# Latest sudo development checkpoint

**Unchanged upstream sudo: NOT_QUALIFIED — 9 passed / 10 failed / 5 not run.
Production switches remain OFF.** The fifth run is the last verified initial
baseline. Ordinary selected replacement is implemented. The eighth run reached
a producer capture response but failed without retaining a completed replacement receipt;
the reviewed EOF correction awaits the next exact-source validation.

Earlier next steps are superseded. The previous LATEST is preserved exactly in
[managed-exec history](CHECKPOINT-HISTORY-THROUGH-2026-12-10-MANAGED-EXEC.md).
[December 6 history](CHECKPOINT-HISTORY-THROUGH-2026-12-06.md) remains intact.

## Active source

Use **`work/sudo-managed-exec`** in the user's darling, darlingserver,
darling-xnu, darling-dyld and darling-Libc forks. The current candidate is the
root commit containing this checkpoint. It adds the EOF correction to the eighth
validation source **`d4c8fe05ceec7b0a5f0f909f27ec3d94408e6e1f`**; dependency
pins are unchanged. Identify the next hosted run by its exact commit binding.

| Component | Root-pinned commit |
| --- | --- |
| Server | `24a347f9f87de5b502e6ca65b24349b227de03f1` |
| XNU | `181f806ed80e40b83495a7ff011a9b6dd9eea93e` |
| dyld | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| Libc | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

Verify live heads/gitlinks before resuming. Run 5's Server pin differs.

## Reuse completed implementation

Reuse the authority/resolver, guest metadata, Process tables, descriptions/
cursors and public path-query adapters already present.

- Ordinary exec connects immutable preparation/admission, checkout/cancel,
  owned-image mldr loading and source-bound signing/credential completion.
  Fresh memory ownership uses the optional authenticated replacement channel.
- Inheritance preserves shared descriptions, offsets/cursors, process cwd and
  namespace; CLOEXEC is per native alias. Thread cwd overrides clear on exec.
  Native pipe identities retain the 256-entry Process-lifetime bound.
- Protocol 4/RPC 162 binds and admits the sealed ENV1 guest environment. mldr restores
  it separately from native environ; matching dyld consumes the admitted runtime
  root through a size-checked callback. Earlier schemas remain.
- Ordinary credentials preserve real IDs/groups, update saved IDs and retain
  conservative taint. Trusted set-ID stays dormant. Libc paired-ID wrappers
  forward once to existing private kernel entries; Server owns atomic changes.
- Dormant fork reservations install captured credentials/groups/filesystem and
  child-owned lease monitors. Selected public fork refuses before native birth.

Selected exec currently requires ordinary direct thin x86_64 Mach-O up to
64 MiB, the original main thread and configured startup/memory/loader inputs,
under `DARLING_TEST_PUBLIC_PATH_QUERIES && !VARIANT_DYLD`. Production defaults
remain OFF. Scripts, execute-only/set-ID images, other forms and non-main-thread
selected exec remain outside this route.

## Verified fifth baseline

[Run 48658158027](https://github.com/burdettadam/darling/actions/runs/48658158027)
**passed all stages** on root
`4acd88bb83f3208e1c591d8e2e564424673a1b94`, Server
`814755e7323361f9f98480845603ddc1d7dd56fa`, and the XNU/dyld/Libc pins above.
Core: 474.864 seconds. Linux `7.3.7-070307-generic` passed initial stat, streams,
files, directories, enumeration and path queries. Receipts agree on source,
five profile flags and core reference;
`macho_initial_execution_qualified=true`.

The intact signed receipt includes `MACH_PATH_QUERIES`, `credentials=1`,
`groups=1` and owner/stream/child/namespace/fixture cleanup. Unsigned refusal
passed with zero stdout. The aggregate includes the tampered case, but its
individual receipt crosses the provider excerpt and was not reconstructed.
QEMU exited zero and was reaped; host mounts were unchanged.

Run 5 includes earlier fixture-linkage and Libc paired-ID wrapper fixes;
no group-memory authority change was needed. Failure sources/limits remain
in the history.

## Ordinary replacement fixture and current validation

Opt-in `--ordinary-replacement` retains three initial cases and adds signed
`/bin/replacement` (`501:502, 0755`), starting before credential mutation.
Existing barriers/observations require same Process/PID, attempt/image one,
one fresh capture, idle completion, accepted signing, ordinary credentials,
arguments/environment and cleanup. It adds no production API/RPC.

Opt-in limits: 32 KiB and one extra 240-second case. Defaults remain three
cases/24 KiB; the namespace cap stays 250 KiB. Focused controls and 567 Process
filesystem checks passed; guest replacement remains unqualified.

| Run | Exact root source | Result |
| --- | --- | --- |
| [6: 48664076234](https://github.com/burdettadam/darling/actions/runs/48664076234) | `2614c669222fe7d30232a792c6c57a6c1654e356` | 12 focused commands and full core/target passed; startup receipt 168,621 > 163,840 bytes. |
| [7: 48671890008](https://github.com/burdettadam/darling/actions/runs/48671890008) | `5c518d536c0c9370019dcc5208933b1a93f77ae7` | 13 focused commands and full core/target passed; startup receipt 168,606 > 163,840 bytes. |
| [8: 48678416425](https://github.com/burdettadam/darling/actions/runs/48678416425) | `d4c8fe05ceec7b0a5f0f909f27ec3d94408e6e1f` | 13 focused commands/core passed; startup transport and three initial cases passed; ordinary replacement failed during memory-channel receipt handling. |

Runs 6–7 stopped before actual Server/initial/replacement cases; cleanup passed.
Run 6 hid individual startup outcomes. Run 7 records `prior_status=completed`,
no prior error, `cases_bytes=124655`, `detail_table_bytes=43210`: lifecycle
checks completed before aggregate refusal. Its complete 64,783-byte native
report contains no initial cases. Neither run exercised selected exec.

Run 7's additional pass did not resolve the observed overflow. Current source
uses versioned lossless zlib/base64 for the flat table only above 160 KiB and
when the whole receipt shrinks. Fitting reports and inline lifecycle flags stay
unchanged. Bounded canonical decoding retains digest/location, 4,096-entry,
depth-64 and 1 MiB expansion guards. All 17 `ExactDetailCompaction` methods
passed in run 8. Its explicitly modeled budget shrank from **168,670 to 129,218
bytes** (43,298-byte flat table; 124,655-byte inline cases). This was real hosted
Python execution of a synthetic fixture, not a replay of the native aggregate.
The actual startup report passed its unchanged gate; its precise margin was
not retained.

## Eighth runtime result and EOF correction

The full core/target passed in **610.137 seconds**. Actual startup and Server
validation completed. The bounded projection independently retains passing
signed, unsigned and tampered initial cases, including owner retirement,
stream EOFs, children, namespace and fixture cleanup. The two refusal cases
produced no guest stdout. The four-case aggregate nevertheless remains failed:
`macho_initial_execution_qualified=false` for this exact opted-in profile.

The ordinary replacement case failed with `fixture memory request has invalid framing,
descriptors or sender credentials`. Its projection records
`replacement_capture_count=1`. Source increments that counter only after
validating the request, opening the fresh source-checked owner and sending its
complete response; this does not establish Server acceptance or completion.
Children and prefix/root fixtures retired, while the case did not confirm
namespace retirement. The projection contains no completed native receipt.
The full ordinary subobject and last-capture proof cross the 252,007-byte native
report's excerpt limit; the failed receive flags were not logged. Do not invent
that missing proof. QEMU exited zero/reaped and host
mounts were unchanged. The complete provider log is 1,236,232 UTF-8 bytes.

Source review found a definite EOF integration defect consistent with that
failure: Linux preserves the requested `MSG_CMSG_CLOEXEC` output bit, but the
replacement receiver required zero flags even for empty, control-free EOF.
The correction permits only that known echo on otherwise exact EOF. Existing
data-frame sender/size/descriptor/lifetime checks, initial one-shot refusal and
truncation refusal stay intact. The failed receive tuple itself was not observed.
The behavior is visible in the pinned [Linux recvmsg implementation](https://github.com/torvalds/linux/blob/v6.12/net/socket.c)
and [CPython socket implementation](https://github.com/python/cpython/blob/v3.12.0/Modules/socketmodule.c);
the focused native socket control will verify the executing host.

The next focused stage adds four selected channel controls, including a real
local sequenced-packet socket test of EOF flags and retirement without another
capture. All **14 focused commands** precede the full core/VM stages. Framing
errors retain bounded counts/flags without packet contents or identity values.
CI also projects the existing last-capture and channel/source retirement proof
under its unchanged eight-case/8,192-byte-per-case diagnostic limits. Independent
source review found no blocker; no new local execution is claimed during the
workspace outage. The next run must establish completed replacement and cleanup.

## Qualification and next work

| Scope | Current gate |
| --- | --- |
| Composed initial execution | Qualified for exact fifth source/profile only. |
| Ordinary selected replacement | One producer response observed; complete native handoff/cleanup proof pending. |
| Restricted startup / executable privileges | Not activated or qualified. |
| Selected native fork / child execution | Dormant installer exists; native lifecycle remains gated. |
| Broad managed exec / sudo/plugins / production | Not qualified; ledger and defaults unchanged. |

1. Run the reviewed EOF correction through the 14-command focused stage, full
   core and VM fixture; preserve new failures. Require the complete handoff,
   fresh capture, completion and cleanup receipts before ordinary qualification.
2. Complete standard-descriptor disposition and existing tracing/task-observer
   policy before restricted startup or executable privilege activation.
3. Connect selected fork only after native birth and separate child-memory/
   replacement-channel ownership are complete. Reuse the dormant installer.
4. Wider forms/transitions and unchanged sudo/plugins need separate runtime
   qualification; initial execution or component tests cannot promote them.

## Recovery, publication and constraints

Workspace execution is unavailable; GitHub holds current source/evidence.
Physical worktrees last aligned to root `2614c669222fe7d30232a792c6c57a6c1654e356`;
inspect before updating. Recovery ZIP **v27** has fifth success, sixth source
and initial sixth-run metadata, not later terminal logs or repairs. Preserve
failures and excerpt limits; do not present that ZIP as current.

Follow [bounded publication](CHECKPOINT-PUBLICATION.md): verify parent/tree,
retain receipts, publish dependencies before root gitlinks, use an expected-head
lease and verify readback. Immutable Git/API publication provides outage
continuity. Use `[skip ci]` for documentation-only updates; preserve the eighth
failure when recording the next exact-source outcome.

The user authorized validation/fixes for this run, superseding implementation-only.
Use public user forks, `ci-approval` and the hosted workflow
[managed-exec-validation.yaml](../../.github/workflows/managed-exec-validation.yaml)
on `work/sudo-managed-exec`. No paid infrastructure, caches, artifact uploads,
CI identity overrides or recurring-CI authorization.
Keep old test branches, `integration/sudo-replacement`, PR #2831's branch and
protected-runtime unchanged. No upstream PRs or disclosure of private findings.

Use installation-supplied explicit guest UID/GID/mode as the ownership
authority. Follow existing layers and clean-room/provenance rules.
Separate review, component checks, guest execution and sudo qualification. Keep
transfers bounded and inspect source before repeating work.
