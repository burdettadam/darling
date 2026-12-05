# Explicit final-symlink policy through the private open path

This continuation starts from recovered root
`c821a3eafb2951322096f9d6fedee3bcbda4f176`. It carries the existing recorded
resolver's final-component policy through authenticated RPC and the dormant
XNU adapter. The actual native Server gate and frozen-source recovery pass
for executed root `a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c`.
Public Darwin descriptor routing and unchanged upstream sudo remain
**NOT_QUALIFIED**.

## Shared implementation

The original `readonly_filesystem_open` remains an absolute, read-only,
final-follow operation with its original wire layout. The appended
`readonly_filesystem_open_policy` takes the same bounded path plus a private
32-bit policy: Follow=0 or Reject=1. Protocol version stays 1. Capability 512
advertises this operation, bringing the implemented mask to 1023. All 132
previous schemas remain unchanged; prior layout and prototype controls remain
in place.

Both handlers share validation and select the same authenticated Thread and
Process. The Process passes a typed `PathFinalSymlink` to its existing open
preparation, recorded resolver, permission check, description and lease
publication. Reject returns `ELOOP` for a final symlink and still permits
symlinks in preceding directories. Invalid policy values fail before selection
or lease reservation. There is no lstat/reopen sequence or second resolver.

The new dormant adapter entry negotiates capability 512 and forwards the
policy through the appended RPC. Existing adapter entries retain their
historical requirement of 511 and their old open RPC. An unsupported capability,
malformed reply, permission denial or symlink refusal is terminal. Success
alone publishes the owned close-on-exec inert writer and recorded metadata.

These are internal policy values. Public open flags, relative directory
anchors, complete guest stat fields, sequential guest copyout, cancellation,
managed exec and descriptor inheritance remain separate work.

## Focused controls and native acceptance

[Run 47493625695](https://github.com/burdettadam/darling/actions/runs/47493625695),
attempt 1, job `145591692638`, executes root
`a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c`, tree
`c244eb3f415ca46ceb987cbccaa139a13e542ba5`, selecting Server
`9c15691198741caf00cbc71effa090d8e668f9b2` and XNU
`6e9166f393ecc50cb5a8957bc740ff90e9055b86`.

The actual Server fixture passes **380 assertions and 44 positive transport
observations**, including all five explicit policy observations. The native
counted-memory, adapter and ordinary-pipe controls pass **30, 114 and 23
checks** respectively, each with zero failures. All 16 startup cases, seven
component joins, 32 sibling denials and required lifetime/GC/cleanup checks
pass. CI additionally passes 36 VM, 48 startup, 14 Server, 32 build, 11
dependency and 19 source-FD contract tests, plus 71 coordinator and 18 startup
filesystem assertions.

Frozen-source recovery checks **9,241 tracked source entries and 843 compiled
project inputs**. Its
[verification receipt](local-evidence/final-symlink-policy-2026-12-04/native-attempt-1/verification.json)
has SHA-256
`26caa1cf7d57878a43bc64ea015403dbbf5c807e48464fd5a31c6b19e822831e`.
The [native evidence index](local-evidence/final-symlink-policy-2026-12-04/native-attempt-1/README.md)
preserves original receipts and lossless bounded inventories. The full job log
was fetched once, and the successful run was not repeated.

Host controls use the real generator, generated client, extracted production
handlers, Message/FD ownership, dispatcher and Process filesystem code:

| Control | Result |
| --- | --- |
| Generator schema/layout/prototype controls | 13 tests pass |
| Generated client | 374 checks pass |
| Provider without atomic CLOEXEC support | 7 checks pass |
| Actual extracted handlers | 170 checks pass |
| Native queue / registration | 24 / 24 checks pass |
| Process filesystem | 394 checks pass; baseline 392 |
| Dormant adapter | 114 checks, with the same 8 local EPERM memory-copy failures as baseline 102 |
| Server receipt / authored fixture / startup contracts | 14 / 9 / 48 tests pass |
| EROFS VM contracts | 11 tests pass |
| Frozen recovery contracts | 27 tests pass, covering historical 12-entry and current 14-entry fixtures |

The local adapter failures are preserved as failures. All added policy controls
pass, and the separate native run above passes every adapter and memory check.
The first root contract invocation also preserves its missing-install-helper
failure from the sparse checkout; materializing the existing tracked helper
allowed the unchanged import chain to run.

The actual native Server fixture now exercises Follow through `/config-link`,
Reject on a regular file, successful prefix traversal through
`/private-link/config`, and final-link refusals for relative, absolute and
parent-containing link targets. It checks the target's authored metadata,
inert writer ownership, returned file bytes, unchanged outputs on failure,
legacy final-follow behavior and permission denial after a guest credential
drop. The real dormant adapter participates in the same native chain.

The shared authority-only fixture declares two additional links. The ordinary
backing comparison inputs retain their original membership. Recovery derives
actor entry counts from the executed source's frozen authoring function, so
historical 12-entry and new 14-entry profiles keep their own exact expectations.
Receipt validation requires all five new policy observations; omitted or false
observations cannot qualify the candidate.

## Source and qualification boundaries

The paused push-reply acknowledgment source retains SHA-256
`222063a51cb3bf8e7a1444e5dc027306aff6196657d08976af0ed1eb66f68347`.
The selected-startup exec guard and production activation defaults remain in
place. The native fixture uses its existing Linux RPC provider and does not
qualify the XNU guest receive path or public `open(O_NOFOLLOW)`.

The separate initial Mach-O investigation runs from root
`c821a3eafb2951322096f9d6fedee3bcbda4f176` in
[run 47491650747](https://github.com/burdettadam/darling/actions/runs/47491650747).
That source includes the repaired kernel-async fixture and read-count width
correction. Its core build passed those targets, then failed because core
omitted the D-Bus wrapper required by mDNSResponder; no guest ran. The current
root includes the [component correction](initial-macho/local-evidence/core-component-repair/README.md)
and preserves the original failure. This later work does not change that run's
executed source.

The final-component behavior follows the public
[Apple open contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html).
This implementation uses the existing project resolver and private protocol;
no restricted source, Apple binary inspection or application-specific path
handling is introduced.
