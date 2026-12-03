# Process credential completion contracts

Three independent guest cases cover behavior not established by the paired-ID
fixture or the ordinary host credential tests:

* `concurrent` creates four observer threads and primes their ID getters. After
  each completed effective-ID change or rejected unrelated-ID request, all four
  threads must observe the new process state. Six transitions repeat sixteen
  times. Synchronization deliberately avoids treating separate getters as one
  atomic snapshot while another thread changes the credentials.
* `fork-activation` defers the child's first explicit credential query until
  after the parent changes its own IDs. It requires the child to retain the
  original state, then checks independent changes in both processes. Sixteen
  children exercise the same ordering. This checks independence after child
  registration; it does not establish when the snapshot was captured.
* `exec-transitions` checks successful ordinary and set-ID execs, failed missing
  and malformed binary images, and a valid ordinary image with an argument
  larger than the public `_SC_ARG_MAX` limit. The three returning failures must
  preserve real/effective IDs and the previously saved privilege. Each
  successful exec runs the same independently staged image and checks the
  documented saved-ID effect of replacement.

The source is written from the public
[effective-ID contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/seteuid.2.html),
[exec contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html),
[argument-limit query](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/sysconf.3.html),
[POSIX fork contract](https://pubs.opengroup.org/onlinepubs/9799919799/functions/fork.html)
and [pthread interfaces](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/pthread.3.html).
No Apple implementation code is used. These cases do not assert an undocumented
`setreuid`/`setregid` saved-ID rule, adopt the native observation matrix, prove
all possible concurrent interleavings, or complete the separate saved-ID review.

The ordinary launcher must execute the root-owned mode-6755 `privileged` image.
The suite does not call Darling's sudo shim. The `ordinary` image has mode-0755;
`invalid` is a root-owned mode-6755 regular file containing a deliberately invalid
binary header. The production runner writes eight nonprintable bytes, starting
with `00 01 02 03`, then compares the installed bytes with its input. This file
matches neither a supported Mach-O header, ELF, nor a shebang. Both executable
probes are built from the same source with the source-tree SDK and signed by the
source-built signer. Staging occurs only while the disposable guest is stopped.

## Architecture boundaries still requiring evidence

Process is the logical authority for credentials. Existing task UID/GID fields
and Process group storage may remain in place, but fork must capture one coherent
state at the actual native fork boundary and install it before the first guest
operation. The selected [XNU fork path][fork] waits for child check-in before the
parent returns from `fork()`. Since this fixture changes the parent only after
that return, it cannot reject a snapshot incorrectly deferred until check-in.
It also does not exercise a concurrent parent setter across that boundary. The
separate [fork-only producer](../credential-boundaries/README.md) implements a
controlled native-fork experiment, whose eighth-candidate invocation failed its
required set-ID entry before tracing. An unordered race cannot prescribe one
expected snapshot, and this completion case cannot replace that experiment.

For managed-image exec, preparation and early replacement main-thread
registration must leave committed credentials intact. Completion of that exact
attempt, after image, code-signing and stack preparation and before guest entry,
applies the documented ordinary-exec saved-ID effect. Registration alone is not
completion; see the accepted [transition boundary](TRANSITION-BOUNDARIES.md) and
[connected source-object handoff](../EXEC-IMAGE-HANDOFF-2026-12-02.md).
The failed-exec assertions retain their original `ENOENT`/`ENOEXEC` return
checks and add `E2BIG` for oversized arguments to the valid ordinary image.
The fixture queries `_SC_ARG_MAX`, rejects an unavailable/nonpositive limit or
one above 8 MiB, and allocates a NUL-terminated argument whose byte count already
exceeds that entire limit. It does not guess a Darwin constant or accept an
unbounded allocation. Every returning failure retains the real/effective ID
checks and saved-ID recovery checks. When they pass,
they establish observable state after a rejected call, not every intermediate
protocol state.
In particular, the unrecognised binary uses a non-managed checkout in the
selected [exec path][exec-source]; it does not exercise cancellation after a
pending managed-image checkout. The valid-image `E2BIG` case is intended to
exercise that failure path in the selected source, but it has no independent
checkpoint witness. Its returned error and preserved state cannot establish
that preparation was actually reached, or the internal cancellation ordering.
Successful ordinary/set-ID exec observations likewise cannot establish the
precise internal commit point. None of these cases fills the separate
`credential-transition-boundaries` gate.

The former invalid fixture was printable text beginning with `Deliberately`.
The selected exec path classifies four printable leading bytes as a shell script
and routes it through `/bin/sh`. That input could therefore replace the image
instead of returning through the failure assertions. The new binary makes the
intended unrecognised-format case unambiguous. Apple's [exec contract][exec]
specifies `ENOEXEC` for an executable-access file whose format is unrecognised.
The text fallback is a source finding, not an adopted Darwin compatibility rule.

These boundaries are independent of the unresolved paired-setter rules in the
[saved-ID review](../credential-pairs/SAVED-ID-REVIEW.md). No new saved-ID formula
or runtime acceptance result is introduced by this fixture correction.

## Evidence and host controls

Each case has its own CTest result, and the preparation/execution status is
recorded separately from every other primitive suite. The existing credential,
group, ownership and host-boundary tests remain required.

In the [eighth candidate](../EIGHTH-CANDIDATE-RESULTS.md), source-SDK preparation
passed, including the new argument-limit lane. All three real guest cases then
observed IDs `1001:1001:1001:1001`, expecting `1001:0:1001:0`, and returned before
dispatching their bodies. No valid-image `E2BIG` guest call or later transition
assertion ran. Both full 29-test recipes passed the host control suite; those
passes do not change the failed guest entry result.

Fourteen host controls use actual threads, pipes, fork, exec and wait with an explicit
synthetic credential model. They require the fixture to reject stale
per-thread IDs, incorrect fork inheritance, unauthorized setters, state changes
on a failed setter/exec, and retained saved privilege after ordinary exec. They
use the production writer's malformed binary for the failed-exec lane. The
oversized argument reaches the actual native `execv`; controls reject a wrong
returned error, effective-ID mutation or lost saved IDs specifically after
`E2BIG`, as well as unavailable and excessive argument limits. The model stages
the next image's synthetic IDs in its environment and leaves committed IDs
unchanged on a returning call. These are fixture controls, not proof of the
guest transaction. Three
additional controls execute that writer without the runner's installation or
runtime body, check its binary-format invariant, reject the former text input,
and confirm native `exec` returns `ENOEXEC` for the produced bytes. That native
check is fixture sanity only, not evidence of Darwin credential semantics.
All seventeen controls are submodule-independent, do not alter host IDs, and never
fill a guest acceptance gate. Run them with `python3 tests.py` in this directory.

[fork]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/fork.c
[exec-source]: https://github.com/burdettadam/darling-xnu/blob/e61ed455cde64a992715ccc09afd2657d1eb9211/darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/impl/process/execve.c
[exec]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html
