# Dormant guest pathname acquisition

This increment acquires a bounded guest pathname before entering the existing
private read-only open path. **Focused hosted native validation passes.**
It qualifies neither actual guest execution nor public descriptor routing.
Unchanged upstream sudo remains **NOT_QUALIFIED**.

## Source scope

| Component | Exact source |
| --- | --- |
| XNU baseline | `2c536a0321dc5a6cbb997212bccdaee1666d585c`, tree `58c140117abb3bb61a8e8cfc7f57c3df58c4d5e8` |
| Published XNU implementation | [`ccbd9d44206c66caae9cace748a7f132de9d311c`](https://github.com/burdettadam/darling-xnu/commit/ccbd9d44206c66caae9cace748a7f132de9d311c), tree `72299078f208ecdd3cc05f53d56ad5c30e1bf407` |
| Matching unchanged Server | `64388d5dbba57438e75cb25397245da0fefca998` |

The local implementation commit `61e521ec43af88c5f24846f2a0282477b61fc525`
and published commit have the same reviewed tree. The
[source receipt](local-evidence/guest-pathname-2026-12-05/source-and-results.json)
binds all eight changed files, preserves the original failure comparison and
records unchanged public open/read/pread and acknowledgment source hashes.

## Shared implementation

`darling_copyinstr` uses the existing counted copyin primitive, with each request
ending at the native page boundary or remaining capacity. It inspects only bytes
actually copied and stops at the first NUL. A positive short prefix succeeds
only when it contains NUL; an incomplete prefix returns `EFAULT` without retry.
Missing NUL within capacity returns `ENAMETOOLONG`. Invalid page size or
unrepresentable capacity returns `EINVAL`; wrapping declared ranges return
`EFAULT` before copying. Native errors otherwise propagate unchanged.

The caller supplies the actual native page size as trusted internal information.
The helper adds no runtime initialization dependency and makes no atomic-snapshot
promise across page copies. Its internal destination may contain a prefix after
failure. Capacity includes NUL; success returns the length excluding NUL.

`darling_readonly_open_absolute_policy_guest` validates its internal arguments,
captures the pathname, then reuses the existing final-symlink negotiation and
close-on-exec descriptor adoption. Empty guest strings return `ENOENT`. Failed
acquisition performs no RPC or adoption and leaves operand/metadata outputs
unchanged. The existing private 4096-byte limit is not a new public `PATH_MAX`.
Trusted-path entry points retain their existing behavior.

## Preserved local evidence

Both affected fixtures compiled with strict warnings; `git diff --check` passed.
The local host rejects actual `process_vm_*` transfers with `EPERM`. All original
failures remain present, and the added failures are the new real-copy controls.
No case was skipped, converted into a pass or rerouted through unchecked copying.

| Fixture | Original baseline | Candidate local attempt | Complete native target |
| --- | --- | --- | --- |
| Common memory | 30 checks, 18 failures | 39 checks, 24 failures | 39 checks, zero failures |
| Dormant adapter | 114 checks, 8 failures | 126 checks, 17 failures | 131 checks, zero failures |

Five in-peer assertions are reached only when the added guest copies succeed,
accounting for the adapter's different local and complete-native totals. Original
[baseline memory](local-evidence/guest-pathname-2026-12-05/memory-baseline.log),
[baseline adapter](local-evidence/guest-pathname-2026-12-05/adapter-baseline.log),
[candidate memory](local-evidence/guest-pathname-2026-12-05/memory-attempt-1.log)
and [candidate adapter](local-evidence/guest-pathname-2026-12-05/adapter-attempt-1.log)
outputs are retained byte-for-byte with their adjacent command/status JSON files.

Controls cover protected-page terminators, exact capacity, short prefixes,
interruption, integer bounds, mutation of the guest pathname during RPC, and
refusal before output publication. A strict test observer refuses cross-page
iovecs in full; accepted requests still perform real native copies. This is a
deliberately stricter control, not a claim that Linux iovecs are indivisible.
An independent source/test review found no correctness blocker and confirmed
the unchanged public and acknowledgment boundaries.

## Hosted native result

[Run 47542020019](https://github.com/burdettadam/darling/actions/runs/47542020019),
attempt 1, job `145742182182`, executed root
`74432d276bf9b9af12a21793ff916ac1469f4010`, tree
`c12a350f56b14c1f681a0750cf6f77fc5597e5c4`, selecting the exact Server and XNU
commits above. Both affected production modules compiled with strict warnings.
The actual native suites passed **39 memory checks and 131 adapter checks, zero
failures**, on their first hosted attempt. The workflow verified selected commits
and clean source worktrees before/after execution. No VM/core rebuild, cache,
artifact upload or paid infrastructure was used.

The [unchanged decoded job log](local-evidence/guest-pathname-2026-12-05/hosted-attempt-1/job.log),
[workflow metadata](local-evidence/guest-pathname-2026-12-05/hosted-attempt-1/workflow.json)
and [verification receipt](local-evidence/guest-pathname-2026-12-05/hosted-attempt-1/verification.json)
preserve the actual outcome. The local EPERM failures above remain unchanged.
These controls use actual native memory transfers with the existing host RPC
fixture; they do not execute a Mach-O guest or qualify public guest routing.

## Remaining gate and provenance

The focused hosted result establishes this dormant helper's native-copy controls. This dormant entry also supplies no
public open flags, relative anchors, complete metadata layout, sequential guest
delivery, cancellation contract, descriptor inheritance or managed execution.
Public routing and production selection remain inactive; the paused push-reply
acknowledgment boundary remains unchanged.

The common mechanism follows the existing Darling counted-copy interface and
the public [Linux process_vm_readv contract](https://man7.org/linux/man-pages/man2/process_vm_readv.2.html),
including its guidance for unknown-length strings. Current Linux documentation
describes partial transfers at remote-page granularity, including within an
iovec; page-bounded acquisition avoids requiring an inaccessible later page.
[Apple open documentation](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html)
and [syscall error documentation](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/intro.2.html)
inform the pathname error meanings. No external implementation was copied, and
no restricted Apple source or binary inspection informed this work.
