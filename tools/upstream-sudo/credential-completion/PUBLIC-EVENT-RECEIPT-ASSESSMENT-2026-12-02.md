# Public process-event receipts: source assessment

## Finding and evidence level

The proposed ordinary managed-exec witness cannot yet treat a successful-looking
public modification receipt followed by an empty drain as proof that no earlier
event exists. The pinned client has error paths that return failure without
establishing a nonzero errno, while the common receipt path uses errno as the
event's error value. This is a source-derived finding. No native public-client
regression or guest reproduction has executed for it.

This assessment uses libkqueue commit
`472cd5020841035546d6658fb713c6dc8e30811d`, tree
`fdb0b2564513cc663c1845c2aba7227e1843df9b`. The separate
[server queue control](../../../src/external/darlingserver/tests/kqchan-ordering.md)
does not execute this public client and cannot supply the missing result.

## Public contract and inspected paths

Apple's public [kevent manual][manual] distinguishes successful change receipts
from failed changes through their error value. With receipt output space, a
failed change reports its system error in the returned event. Without that
space, it reports failure and errno. Zero receipt data represents success.

The relevant project paths are:

| Inspected path | Source behavior and implication |
|---|---|
| [`evfilt_proc_knote_modify`][proc] | An unexpected reply kind or nonzero server reply code returns `-1` without assigning errno. The receive result is checked for a negative value, but EOF and a complete reply size are not established before header access. |
| [`kevent_copyin_one`][kevent] | A failed filter modification propagates to the common change-processing path. |
| [`kevent_copyin`][kevent] | A failed change takes the current errno as its status. With output space it places that status in an `EV_ERROR` event. Without output space its failure return depends on status being nonzero. |
| [`kevent64_impl`][kevent] | A produced change receipt returns before the ordinary event-wait/drain path. |
| [XNU kevent adapter][adapter] | Failed implementation calls return negative errno. Event-list receipt data is not separately converted. |

If an unsuccessful modification leaves errno at zero, the common path can
produce the same receipt shape used for success. Diagnostics or a particular
caller may leave another errno value; that does not establish correct error
propagation. The possibility must be tested with the actual public client.

An earlier server notification can be consumed by the modification's receive.
The server acknowledgement can still be pending. Consequently, observing a
successful-looking receipt and then an empty immediate drain is not by itself
a causal observation of event absence. This particular scheduling case remains
an unexecuted hypothesis, not a measured result.

## Repair and validation boundary

A general repair belongs in the client error/transport path, preserving the
documented receipt contract. It must retain failed syscall errors, establish
message completeness before using fields, report protocol failures with a
nonzero target error, and handle unexpected ancillary data without leaking
resources. Earlier notifications must not be discarded and retried into an
event-free result.

Raw server reply codes and the caller-visible errno domain are different.
The existing [Linux-to-BSD converter][conversion] provides a bridge, but its
input must be validated before negation; unchecked minimum signed values are
not a valid conversion input. This assessment selects no new public symbol or
undocumented Darwin error rule.

The necessary regression should preserve the actual public entry, change and
process-filter bodies, use native packet transport, and retain explicit queue
lookup/lifetime and channel-open seams. It must exercise zero and nonzero
initial errno, with and without receipt output space, successful empty and
event-bearing cases, and failed or incomplete replies. A corrected error
receipt alone would still not prove the complete target-RPC/event causal fence,
cancellation retirement, or credential-state publication.

## Work status

An isolated implementation draft changed only `src/linux/proc.c`. An automated
review then stopped the delegated repair/control task with a possible
cybersecurity-risk flag. No compiler, fixture, sanitizer, baseline regression or
guest test ran; no component commit or publication occurred. The draft is not
included in the eighteenth candidate or any qualified result.

The retained [witness design](EXEC-WITNESS-DESIGN-2026-12-02.md) therefore remains
planned and unqualified. The 33-check native server queue control remains valid
only for its own measured segment; it is not evidence that this client finding
has been repaired.

## Provenance

This record reads the pinned project's public client and syscall adapter source
and Apple's public API documentation. It does not inspect binary instructions,
use restricted implementation material, or add a compatibility quirk.

[manual]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/kevent.2.html
[proc]: https://github.com/darlinghq/darling-libkqueue/blob/472cd5020841035546d6658fb713c6dc8e30811d/src/linux/proc.c
[kevent]: https://github.com/darlinghq/darling-libkqueue/blob/472cd5020841035546d6658fb713c6dc8e30811d/src/common/kevent.c
[adapter]: https://github.com/burdettadam/darling-xnu/blob/bcf98d81d4448ff867017d0b255425fbf9101a22/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/kqueue/kevent.c
[conversion]: https://github.com/burdettadam/darling-xnu/blob/bcf98d81d4448ff867017d0b255425fbf9101a22/darling/src/libsystem_kernel/emulation/src/conversion/errno.c
