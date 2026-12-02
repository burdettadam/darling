# Direct Mach-O source-object handoff

This increment follows the [version-1 lifecycle work](LIFECYCLE-TRANSITIONS-2026-12-02.md).
It connects the existing shared `ReadableObject` to checkout and loader input,
using matched protocol version 2. The covered fact is object continuity: the
loader reads the main source file retained for that exact exec attempt, even
when its pathname is replaced or removed. This is not guest ownership,
immutable content, signature validity or privilege authority.

The matched public component revisions are server
[`890d3afa2d65f13e408395e79b7725bc048bfb78`](https://github.com/burdettadam/darlingserver/commit/890d3afa2d65f13e408395e79b7725bc048bfb78)
and XNU
[`982963053d716597ef27548d7cb6be2c42e36764`](https://github.com/burdettadam/darling-xnu/commit/982963053d716597ef27548d7cb6be2c42e36764).
The root candidate carries the loader and controls and pins those exact commits.

## Implementation

The XNU wrapper keeps the read-only descriptor that supplied direct Mach-O
classification bytes. Scripts and native images retain their existing routes;
the classified script file is not substituted for its interpreter. The direct
source is transferred alongside the cancellation pipe through the existing
SCM_RIGHTS transport, and is kept locally for native exec. Returned failures
cancel the invocation and close the image once. Its descriptor flags are read
and updated explicitly to preserve every flag except close-on-exec, so the
owned source survives the loader's pre-registration retries.

Checkout pins an independent `ReadableObject` before publishing the attempt.
Pending attempts now retain their source reference; the existing script route
has no such reference and makes no binding claim. The loader receives one strict
private `__mldr_exec_fd` field alongside its versioned Process/attempt tuple.
The descriptor number is canonical decimal, including zero, bounded by INT_MAX.
Malformed, duplicate or tuple-less image carriers fail startup. User-provided
private carriers are replaced by the wrapper's own values on managed handoff.

The loader validates the inherited source as a readable regular file and seeks
it to zero because classification advanced the shared open-file offset. A
`load_from_fd` helper borrows that source for magic/fat selection and existing
image loading. The outer `load` owns it, closes it after the top-level load and
clears the stored descriptor slot. A bound image has no pathname fallback. The
original pathname remains available for diagnostics and existing guest-visible
image metadata.

Before task replacement publication and main-image mapping, ExecCheckin transfers
the loader's original source descriptor. The server pins that presented input
and compares it against the held source while both references remain open. A
missing required descriptor or unexpected descriptor on the unbound route
returns EINVAL; a different held object returns ESTALE. Native metadata errors
remain errors. Identity and attempt checks are repeated after native inspection,
so concurrent cancellation or cohort retirement cannot select a stale operation.

The selected source remains owned through replacement staging and completion.
Cancellation extracts its pending node; cohort retirement swaps its records;
completion and Process death move the active reference out of shared state.
Final release occurs outside the Process locks. Failed staging leaves the active
source alive until the failed loader's Process dies, preserving the distinction
between returned native exec failure and failure after address-space replacement.

## Descriptor transport correction

The new checkout carries two input descriptors. Message's existing
`extractDescriptorAtIndex` indexes its remaining descriptor vector; taking the
first descriptor therefore changes the second descriptor's index. The generated
constructor now snapshots the original vector before transferring ownership
when a call has multiple input descriptors, then extracts by the corresponding
native descriptor value. Snapshot allocation happens before any transfer.

This keeps Message's existing FIFO/index contract and its single-input call
path intact. Reversed wire indices retain their intended objects; repeated
indices cannot create a second owner. Missing descriptors remain absent and
unclaimed inputs remain Message-owned. A focused control executes the actual
generated constructor/destructor with the real Message implementation and native
SCM_RIGHTS; client wire-layout tests alone would not establish this property.

## Scope decisions

| Boundary | Decision in this increment |
|---|---|
| First target | Existing x86_64 Root launcher with an ordinary guest caller and matched server/XNU/loader. |
| Native metadata capability | The bound route requires the fields already required by ReadableObject, including statx mount ID. Missing capability returns its explicit native error; there is no weaker identity or pathname fallback. Older-host execution is not qualified here. |
| Opened source bytes | Mutable, as before. Holding an object does not freeze its bytes or metadata. |
| Code-signing enforcement | Preserve the existing sealed mapping snapshot. Its descriptor and metadata remain distinct from the original source. |
| Initial launch | Existing pathname route and lifetime-first registration. |
| Scripts | Existing interpreter route, without claiming the script or interpreter source is bound by this direct-image change. |
| Dyld and later libraries | Existing independent loading; main-image identity does not qualify their provenance. |
| Native ELF handoff | Existing forwarding and lifecycle behavior. |
| Filesystem metadata policy | No persistent format, trusted installation-domain registration, host-owner projection or overlay option is selected. |
| Privileged execution | No new set-ID grant or saved-ID rule. Shared authoritative guest ownership and executable provenance are still prerequisites. |

Linux documents mount-ID reporting from 5.8 and permits mutable statx fields to
reflect different sampling moments. The host capability requirement therefore
must not be described as support for the older lifetime-pipe branch, or as an
atomic ownership/content snapshot. See [statx(2)][statx].

The whole original file is retained for fat-image selection; architecture and
slice offset remain separate values. The descriptor survives the existing
layout and architecture re-exec paths before registration. Source-level retry
handling does not qualify i386 or other architectures.

Under the existing enforce policy, `mldr_snapshot_image` creates a separate
sealed memfd whose contents are used for signature checking and mapping. That
memfd is not the original source object; its native owner and writable open
description cannot stand in for the source owner or ReadableObject input. This
increment preserves that policy and does not claim that prior classification,
source metadata, copying and the selected image chain were one atomic event.

## Validation boundary

The existing required `darlingserver_exec_attempts`,
`darlingserver_exec_protocol_transport`, `mldr_exec_transition` and
`mldr_xnu_exec_transition` registrations are extended; no original assertion or
guest prerequisite is replaced. The server attempt fixture links the real
ReadableObject, filesystem-object and FD sources for descriptor observations.
The caller/loader controls use real native file references, pathname replacement,
unlink, hard links, descriptor zero/reuse, returned failures and retries. Native
file mutation demonstrates the documented mutable-content limit.

The component documents preserve exact-source comparisons, controlled boundaries
and reproduction commands:

- [Server attempt and wire controls](../../src/external/darlingserver/tests/exec-protocol.md).
- [Loader startup and source-image controls](../../tests/mldr/exec-transition.md).
- [XNU caller controls](../../tests/mldr/xnu-exec-transition.md).
- [Readable-object contract](../../src/external/darlingserver/tests/readable-object.md).

Focused controls for the connected increment produced these results:

| Control | Current source | Comparison |
|---|---|---|
| Server Process/RPC and real readable objects | 110/110; ASan/UBSan pass | Published server `041e85ed`: 110 checks, 28 failures. |
| Actual generated client and carrier parser | 67/67; ASan/UBSan pass | Published server `041e85ed`: 48 checks, 2 failures; the image protocol is absent there. |
| Generated Checkout constructor and real Message/SCM_RIGHTS | 57/57; ASan/UBSan pass | Controlled protocol-2 variant with only the descriptor-vector snapshot correction reverted: 57 checks, 6 failures. This variant is not a published baseline. |
| Loader startup and source-image loading | 60/60 startup plus 28/28 native-image checks; ASan/UBSan pass | Published root `9bddae11`: 87 checks, 37 failures; the new source-slot assertion is unavailable there. |
| Actual XNU exec caller | 84/84; ASan/UBSan pass | Published XNU `c9cfaaeb`: 84 checks, 14 failures. |

The constructor variant still passes all 67 client/parser controls, demonstrating
why client wire tests alone would miss the receiving ownership problem. Tests
execute actual extracted implementation bodies and the identified real native
components, with controlled RPC, task, mapping and signature boundaries as
documented. Sanitizers use `detect_leaks=0` in this executor. Historical
protocol-1 fixtures and their different comparison counts remain recorded
separately; they are not replaced by these later assertions.

The bounded standalone server CMake regression selection passed 12 of 16 cases:
both exec registrations, all eight Call cases, reply-FD transport and Message
credentials. Four unchanged Message tests failed their native socket prerequisite
in this executor: `socket(AF_UNIX, SOCK_DGRAM|SOCK_NONBLOCK|SOCK_CLOEXEC)` returned
`EPERM`, followed by the fixtures' `bind` diagnostic `EBADF`. Native socketpair
and the real SCM_RIGHTS constructor controls succeeded. Those four failures
remain recorded; their unchanged sources and the previous candidate's passing
full runner execution do not make this local invocation a pass. The next exact
composition must execute the complete required host suite on its runner.

Complete matched-source compilation, installation and guest execution require
an exact composed candidate. The 142 named host cases and all existing guest
acceptance gates remain required. No successful native control substitutes for
privileged guest entry, actual fork/exec credential boundaries, sudo policy/PAM,
delivery or package lifecycle qualification.

The [fifteenth composed candidate](FIFTEENTH-CANDIDATE-RESULTS.md), root
`769fb7ec53f695f84de32f4bc176f64e457ff788`, subsequently completed full source
compilation/installation and both 32-case unchanged-sudo recipes. It passed
141/142 host tests, including the four unchanged Message cases whose local
native socket prerequisite was blocked. The exec transport fixture passed its
67 client/parser checks, then the runner's Clang rejected `-Wl,--wrap=close` in
the compile-only Message command. Its 57 constructor controls did not execute
there. The failed host gate and unchanged guest prerequisites yield 8 passed,
11 failed and 5 not-run gates. The later correction moves only the linker
argument to the link invocation; its composed result belongs to the next
candidate, not this historical execution.

The driver-only correction is published at server
[`514e05890d8881adbbbdbfc4d29fb07c65b0513d`](https://github.com/burdettadam/darlingserver/commit/514e05890d8881adbbbdbfc4d29fb07c65b0513d).
The original driver reproduced the exact failure with native Clang 19.1.7;
the corrected driver passes all 67 transport and 57 constructor controls with
both Clang 19.1.7 and GCC/G++ 14.2.0. Strict warnings, close wrapping, generated
source and every assertion remain intact. These ordinary compiler checks are
separate from the earlier sanitizer runs and the next full composed execution.

The remaining native fork mechanism constraints are recorded separately in the
[fork birth assessment](credential-completion/FORK-BIRTH-ASSESSMENT.md).

## Provenance

Independently implemented using existing Darling path/open/loader/RPC and shared
filesystem-object interfaces, plus public native descriptor, positioned-read,
statx and exec contracts. The descriptor carriers and operation records are
private matched-runtime mechanisms, not undocumented Darwin behavior. No
restricted source, Apple binary inspection, external implementation copying or
new dependency was used.

[statx]: https://man7.org/linux/man-pages/man2/statx.2.html
