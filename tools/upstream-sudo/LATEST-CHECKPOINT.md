# Latest sudo development checkpoint

**The bounded ordinary selected-replacement fixture passed in hosted run
48684239372. Unchanged upstream sudo remains NOT_QUALIFIED: 9 passed /
10 failed / 5 not run. Production switches remain OFF.**

Earlier next steps are superseded. The preceding LATEST is preserved exactly in
[pre-result history](CHECKPOINT-HISTORY-BEFORE-RUN-48684239372-RESULT.md).
All earlier histories, including December 6, remain unchanged.

## Exact source and branches

Use **`work/sudo-managed-exec`** in `burdettadam/darling` and its four
component forks below. Validated root source:
**`2f610fba0ca9b76748e15c4b5ef58c8e211bcd75`**. A subsequent docs-only commit
does not change that validation source. Verify live branch heads and gitlinks
before continuing; preserve unrelated work.

| Component fork | Root-pinned commit |
| --- | --- |
| darlingserver | `24a347f9f87de5b502e6ca65b24349b227de03f1` |
| darling-xnu | `181f806ed80e40b83495a7ff011a9b6dd9eea93e` |
| darling-dyld | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

All listed forks are under `burdettadam`.

## Ninth validation: completed successfully

[Run 48684239372](https://github.com/burdettadam/darling/actions/runs/48684239372),
job **149642713258**, binds the exact root above. All **14 focused commands
exited zero**, including four memory-owner-channel controls. The full production
core and replacement target built in **478.584 seconds / 8,680 project inputs**.
Linux **`7.3.7-070307-generic` x86_64** completed four cases:

| Case | Verified outcome |
| --- | --- |
| Signed initial | Composed stat, streams, files, directories, enumeration and path queries passed. |
| Unsigned initial | Expected signing refusal passed. |
| Tampered initial | Expected signing refusal passed. |
| Ordinary replacement | Same-Process replacement, fresh capture, completion and cleanup passed. |

All four projected cases completed with native success, owner retirement,
stream EOFs and child/namespace/prefix/root cleanup. The native validator and
QEMU exited zero and were reaped; host mounts were unchanged. Complete host
and guest reports record `macho_initial_execution_qualified=true`.

Ordinary native/capture projections join **child 355, Process identity 1,
image 1, memory [26, 9865]**; attempt = last-attempt = capture count = **1**.
Signing is valid and enforced, generation **2 → 3**. Fresh owner, idle completion,
both owners' retirement and transport EOF/memory/source/channel retirement are
observed. Reused FD/inode numbers do not prove freshness; the owner/capture/image
join does. All six guest IDs remain zero, groups empty and taint clear.
Pre/post/done markers verify PID, arguments, environment and inherited streams.
The target's authored `501:502, 0755` metadata does not change ordinary guest IDs.

Scope: **ordinary-selected-replacement**. Broad `managed_exec_qualified`,
`public_guest_file_syscalls_qualified`, restricted, fork and sudo flags remain
false. Raw native output (253,995 bytes) is excerpt-truncated; required ordinary
projections are intact. Aggregate `ordinary_replacement_qualified` was not
visible: the fixture pass is observed, that separate flag is not. Exact
transport margin was not retained.

## Earlier results remain evidence

The [fifth run](https://github.com/burdettadam/darling/actions/runs/48658158027)
passed only the composed initial baseline: root
`4acd88bb83f3208e1c591d8e2e564424673a1b94`, Server
`814755e7323361f9f98480845603ddc1d7dd56fa`, other pins as above.
Keep its aggregate and intact signed/unsigned receipts; its tampered-case
excerpt was incomplete. Earlier linkage and Libc forwarding fixes remain;
no group-memory authority change was needed.

| Failed run | Preserved result; exact old source pins remain in history |
| --- | --- |
| [6: 48664076234](https://github.com/burdettadam/darling/actions/runs/48664076234) | Focused/core passed; startup 168,621 > 163,840 bytes. Later Server/initial/replacement cases not reached. |
| [7: 48671890008](https://github.com/burdettadam/darling/actions/runs/48671890008) | Focused/core passed; 168,606 > 163,840 bytes. Prior lifecycle status completed/no error; later cases not reached. |
| [8: 48678416425](https://github.com/burdettadam/darling/actions/runs/48678416425) | Startup transport, Server and three initial cases passed. Ordinary channel framing failed after one producer response; no completion receipt. |

Current table transport compresses only oversized receipts when the whole result
shrinks. Fitting reports stay unchanged; digest/reference, 4,096-entry, depth-64,
1 MiB expansion and 160 KiB wire limits remain. Synthetic hosted controls are
not native-receipt replays. The EOF fix allows only `MSG_CMSG_CLOEXEC` on empty,
control-free EOF, preserving all data-frame and initial/truncation checks.
Run 9 passed the real socket control and full fixture; run 8's exact failed
receive tuple remains unobserved.

## Reuse completed layers

Retained authority/resolver, Process tables, descriptions/cursors and path-query
adapters exist. Explicit installation guest UID/GID/mode is authoritative;
native backing ownership is not.

Ordinary exec joins immutable admission, checkout/cancel, owned-image mldr,
exact-source signing, atomic credentials and authenticated fresh-memory capture.
Protocol 4/RPC 162 binds and admits sealed ENV1; mldr separates guest/native
environments and matching dyld receives the admitted runtime root via a
size-checked callback.

Inheritance preserves descriptions, offsets/cursors, process cwd and namespace.
CLOEXEC is per alias; thread cwd overrides clear. Pipe identity capacity remains
256 per Process. The fixture covers streams, not every descriptor case.
Ordinary credentials preserve real IDs/groups, update saved IDs and retain
conservative taint; trusted set-ID stays dormant. Libc delegates paired-ID
changes to existing private kernel entries.

Dormant fork installs captured credentials/groups/filesystem with child-owned
lease monitors; public selected fork refuses before native birth. Reuse this
installer and the existing registries.

Candidate scope: ordinary direct thin x86_64 Mach-O up to 64 MiB, original main
thread, configured startup/memory/loader, and
`DARLING_TEST_PUBLIC_PATH_QUERIES && !VARIANT_DYLD`. Scripts, execute-only,
set-ID, other forms and non-main-thread selected exec remain unsupported.
Explicit replacement gets four cases/32 KiB plus one 240-second case;
defaults remain three cases/24 KiB and the namespace cap stays 250 KiB.

## Qualification ledger and next gates

| Scope | State |
| --- | --- |
| Composed initial execution | Exact ninth profile passed; fifth baseline preserved. |
| Bounded ordinary selected replacement | Ninth fixture passed with native/capture/completion/cleanup proof. |
| Restricted startup / executable privileges | Not activated or qualified. |
| Selected native fork / child execution | Dormant installer exists; native lifecycle remains gated. |
| Broad managed exec / unchanged sudo/plugins / production | Not qualified; sudo 9/10/5 and production OFF unchanged. |

Next gates: standard-descriptor disposition and tracing/task-observer policy
before restricted startup/privileges; native birth and separate child-memory/
replacement-channel ownership before selected fork. Wider forms, transitions,
descriptor cases and unchanged sudo/plugins require their own qualification.
Reuse completed preparation, capture, startup and fixture mechanisms.

## Recovery, publication and constraints

Workspace execution is unavailable. GitHub holds current source and hosted
evidence. Physical worktrees last aligned to root
`2614c669222fe7d30232a792c6c57a6c1654e356`; inspect before updating.
Recovery ZIP **v27** has fifth success, sixth source and initial sixth-run
metadata, not later terminal logs, repairs or ninth success. Cloud execution
stores reset; terminal metadata/logs were fetched afresh. Do not present older
local or ZIP state as current.

Follow [bounded publication](CHECKPOINT-PUBLICATION.md): verify parent/tree,
retain receipts, publish dependencies before gitlinks, use the expected-head
lease and verify readback. Git/API publication provides outage continuity.
Docs-only commits use `[skip ci]`; retain failed evidence.

The user authorized validation/fixes for this run, superseding implementation-only.
Use public user forks, `ci-approval` and
[the hosted workflow](../../.github/workflows/managed-exec-validation.yaml) on
`work/sudo-managed-exec`. No paid infrastructure, caches, artifact uploads,
CI identity overrides or recurring-CI authorization. Keep old test branches,
`integration/sudo-replacement`, PR #2831's branch and protected-runtime unchanged.
No upstream PRs/private-findings disclosure. Follow existing layers and
clean-room/provenance rules, keep transfers bounded and preserve unrelated work.
