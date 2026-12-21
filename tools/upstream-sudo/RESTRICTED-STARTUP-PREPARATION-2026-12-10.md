# Restricted-startup preparation — 2026-12-10

This increment connects standard-descriptor observations to the existing exec
attempt and records the requirements for later restricted startup. The matched
Server, XNU and mldr changes pass focused host controls and a production Server
build. Restricted startup and selected native fork remain inactive. Unchanged
upstream sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

## Matched source cohort

The root checkpoint descends from `cb91038173d0c0be1cb51930eae67297ffce6647` and
pins these commits on the user forks' `work/sudo-managed-exec` branches:

| Component | Published commit |
| --- | --- |
| [darlingserver](https://github.com/burdettadam/darlingserver/commit/2fa6666c7296915b598bef65f8686f949b3a09e6) | `2fa6666c7296915b598bef65f8686f949b3a09e6` |
| [darling-xnu](https://github.com/burdettadam/darling-xnu/commit/8286a0b85a984b3cdc6f497d63f9d498049545ed) | `8286a0b85a984b3cdc6f497d63f9d498049545ed` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

The Server and XNU published trees exactly match the locally tested candidate
trees. The root commit contains the matching loader and producer controls.
Exec protocol **5** and startup contract **2** must be used together; old versions
are rejected. The sealed environment format remains ENV1. These are private
runtime contracts, not new public Darwin APIs.

## What changed and why

### Standard descriptors have an attempt-owned record

The actual XNU Bind producer and mldr Admit producer inspect native slots 0, 1
and 2 using `F_GETFD`. Closed slots are represented explicitly; per-alias
`FD_CLOEXEC` is carried independently. Interrupted observations retry. Other
errors preserve the caller's output and follow existing failure handling.
The producers borrow the original descriptors and send available references in
fixed stdin, stdout and stderr positions.

Server classification uses the existing Process filesystem table to identify
known native pipes and read-only leases. Closed and unsupported native objects
remain distinct observations. Metadata inspection uses the existing blocking
lane. Duplicated input references and Process/Thread/source ownership survive
suspension; exact phase, session, image, attempt and credential state are checked
again before publication.

Bind and Admit retain separate immutable snapshots with their own image
identities. Same-phase retries must agree with the accepted observation. Begin
joins the Bind record; completion joins both phase records. Existing object
references supply provenance without introducing another registry or retaining
an extra native endpoint after observation. The lifetime controls explicitly
retire phase records before expecting the session to detach.

These observations do not establish authority over native descriptor slots.
Ordinary replacement retains its existing behavior for closed and unsupported
standard descriptors. No implicit host null-device opening was added.

### Admission retains requirements without activating restricted startup

An immutable admission object binds the Process, attempt and complete
credential plan. Ordinary exec keeps its existing saved-ID behavior,
conservative taint and observer state. A future trusted set-ID transition
requires both observer reset before credentials and authoritative standard
slots. Those requirements currently return `EOPNOTSUPP`.

The change does not claim that creating a new task retires old observer rights.
There is no observer reset, ptrace/task-port policy change, native-slot authority,
restricted route, selected native fork or executable-privilege activation in
this increment.

### Transport reuses the existing generator and queue

A bounded request-only optional descriptor type extends the existing RPC
generator. Missing descriptors have a canonical representation; present rights
use dense indices while image and environment descriptors remain required.
The existing schema validator checks the new form, including all-optional
requests. Earlier RPC schemas and layouts retain their existing controls.

Ancillary send length follows the actual number of rights sent. Receive
capacity remains a declared bound, enforced by the shared queue before message
publication. This keeps ownership and cleanup in the existing transport layers.

## Validation

All final commands below exited zero. These are focused host controls and a
production **darlingserver** build, not a full guest-core build or a guest exec
qualification run. The native build used Clang 19.1.7 and the existing
`tools/upstream-sudo/server-startup` CMake target.

| Scope | Final result |
| --- | --- |
| Production Server target | Built successfully |
| Admission requirements / shared phase validation | 34 controls passed |
| Existing exec-attempt lifecycle | 165 checks, 0 failures |
| Standard-descriptor classification and lifetime | 22 controls passed |
| Exec wire and generated constructor ownership | 285 + 57 checks, 0 failures |
| RPC generator schema | 26 tests passed |
| Read-only wire, fallback and dispatch | 1008 + 9 + 675 checks, 0 failures |
| Production queue and registration | 28 + 24 checks, 0 failures |
| Actual loader exec body and image controls | 63 + 32 checks, 0 failures |
| Actual producer helpers and loader Admit body | 22 checks, 0 failures |
| Actual XNU caller body | 149 checks, 0 failures |
| Diff whitespace | Passed |

Producer controls exercise all eight open/closed standard-slot combinations,
per-alias flags, interruptions and failure preservation with real descriptors.
The loader Admit controls use controlled RPC/environment-reader boundaries.
They do not qualify environment sealing or actual guest execution. The XNU
caller fixture keeps the selected route disabled; its capture helper is tested
separately. The actual selected Bind RPC was not executed by these host controls.
Both callers reject the immediately preceding protocol version.

The final evidence includes `native-build-final.log`,
`readonly-wire-complete-final.log`, `mldr-reviewed-final.log`, `xnu-final.log`,
`wire-final.log`, and `standard-descriptors-final.log`, plus admission and attempt
receipts. Earlier failed transport/schema/queue controls and the descriptor
fixture's initial lifetime-cleanup failure are retained with the recovery
evidence. Existing assertions were preserved; corrections addressed the sender,
shared capacity enforcement, expected matched schema and fixture lifetime.

No new hosted CI or VM validation was dispatched for this increment. Publication
commits use `[skip ci]`. Restored native build dependencies were verified and
extracted into a user-owned tool directory; no system installation was required.

## Relationship to the prior ordinary replacement result

[Run 48684239372](https://github.com/burdettadam/darling/actions/runs/48684239372),
job 149642713258, passed the bounded ordinary selected-replacement fixture at
root `2f610fba0ca9b76748e15c4b5ef58c8e211bcd75` with the older matched protocol.
That result remains valid for its exact source. It does not validate this new
protocol/source cohort. Its initial, replacement, memory-owner, capture and
cleanup evidence remains preserved, along with all earlier failures.

The prior complete checkpoint is retained byte-for-byte in
[ordinary replacement history](CHECKPOINT-HISTORY-THROUGH-ORDINARY-REPLACEMENT.md).
The updated [current checkpoint](LATEST-CHECKPOINT.md) distinguishes the two
validation scopes.

## Remaining gates toward unchanged sudo

1. Establish authoritative standard-slot disposition, including the selected
   null-device authority needed for any closed standard slots; reuse existing
   Process tables and descriptor ownership.
2. Implement and qualify observer retirement/reset before credential changes.
   The immutable admission requirements added here are the integration point.
3. Qualify the next matched cohort in an actual guest fixture before assigning
   it any native replacement result. Restricted startup needs its own checks.
4. Connect selected native fork to child-owned memory and replacement-channel
   lifetime, reusing the dormant installer and registries.
5. Exercise unchanged upstream sudo and its plugins through the completed guest
   interfaces. Host controls and ordinary fixture results do not replace that
   acceptance gate.

Installation-authored guest UID/GID/mode remains authoritative; host backing
ownership does not supply guest privileges. Production switches stay off.

## Provenance

The general descriptor inheritance contract was checked against Apple's public
[execve manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html).
Implementation follows Darling's existing Process, filesystem, exec-attempt,
RPC and message-queue layers. Tests are independently written against those
contracts. No restricted Apple source, corecrypto implementation, disassembly,
application-specific workaround or external copied implementation was used.
No upstream PR or public issue was opened for this work.
