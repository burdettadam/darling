# Native fork birth and admission assessment

Date: 2 December 2026. This is a source-based follow-on assessment, not an
activated protocol or a runtime qualification result. The accepted direction
remains short Process-owned logical coordination, with no native mutex held
across RPC or native fork waits.

A subsequent separate native-only experiment completed five fixed cases. Its
[exact results](FORK-BIRTH-NATIVE-RESULTS-2026-12-02.md) record the modeled
callback dependency cycle, a narrower successful fixture ordering and the lost
event message after early parent death. The assessment below is retained as
the initial design analysis; no production observer has been selected.

## Existing boundaries

The [native bridge](../../../src/startup/mldr/elfcalls/native_fork.c) holds the
socket-bitmap lock around native libc `fork`, then performs parent/child cleanup.
It has no exposed hook after every native prepare callback and immediately
before kernel creation. The XNU wrapper performs its child registration and
parent wait after that bridge returns. Existing `vfork` delegates to this fork
route; `posix_spawn` uses it except for SETEXEC and chooses its own guest
callback behavior. Those facts do not qualify native VFORK or every CLONE path.

The [independent controller](../credential-boundaries/controller.py) authenticates
one live main-thread parent, requires no existing tracer, observes a kernel fork
event, holds the newborn, resumes the parent and requires a completed parent
mutation before releasing the child. Its current binding requires the live
parent and matching child PPid. It supplies no orphan guarantee.

The server's coherent snapshot and per-reservation completion foundations do
not yet bind their capture to that native boundary. A retained Process pointer,
late PPid lookup or transferable descriptor cannot supply a missing birth record.

## Candidate mechanisms and limits

| Candidate | Useful property | Unresolved condition |
|---|---|---|
| Admit only owner-thread setters across libc prepare callbacks | The owner's callback mutations can be included before observed birth. | A callback may wait for a mutex held by another thread whose setter admission has parked. This creates a dependency cycle. |
| Trace syscall entry through the fork event | Could begin admission after native prepare callbacks, then capture before creation and bind the actual child. | Requires exact creation-call/restart/error coverage, correct thread/operation binding, and a tracer coexistence design. |
| Record kernel-observed birth and retain child lifetime | Can preserve an already-recorded relationship after reparenting. | Parent death before event extraction/recording is a separate case; pidfd acquisition does not recreate a lost event. |

These are internal design inferences from the current source and public native
interfaces. They do not select a new setter error or change the documented guest
fork contract. Returning `EBUSY` from arbitrary callback setters would require
its own contract justification and is not an escape from the dependency proof.

Native atfork callbacks run in the calling thread, with specified prepare and
parent/child ordering; registering another callback does not prove that it
brackets all existing callbacks. See [pthread_atfork(3)][atfork]. Replacing libc
fork with a raw creation syscall would also discard library obligations.

A Linux tracer controls particular native threads. Fork events can expose the
new task, while syscall-entry observation may provide a narrower coordination
interval. A trace stop does not prevent SIGKILL. An already traced thread cannot
simply acquire another tracer; permission changes do not establish multiple
tracer ownership. See [ptrace(2)][ptrace].

That last condition is a concrete integration constraint: a production observer
would compete with the unchanged independent controller for the same TID. Native
debuggers and crash handlers also need a coexistence policy. Production reports
must not silently replace the independent witness in the acceptance ledger.

## Bounded next experiment

Before activation, a separate native experiment around the actual bridge should
exercise owner callback mutation, cross-thread callback dependencies, concurrent
forks with distinct operation/TID identities, and deliberately reordered child
completion. Include native creation failure, child death, parent death before
event extraction, and parent death after a recorded birth. Existing-tracer
refusal and bounded cleanup must remain explicit outcomes.

The experiment may compare a syscall-entry-to-birth interval with the broader
prepare-callback interval. It must preserve the guest gate and must not install
credentials or describe successful native observations as guest inheritance.
Thread authority, complete inherited-state capture and child registration remain
separate obligations: architecture, vchroot, code-signing/image state and special
ports cannot be inferred from a credential snapshot alone.

This initial assessment did not activate an implementation. The later
native-only measurement is linked above and preserves its model/guest boundary.
No public API quirk, production tracer, new launch mode or altered acceptance
witness is introduced by this document.

## Provenance

Based on the linked existing Darling bridge/controller, server snapshot and
completion interfaces, and public Linux manual pages. Independently reasoned;
no restricted source, binary inspection or external implementation copying.

[atfork]: https://man7.org/linux/man-pages/man3/pthread_atfork.3.html
[ptrace]: https://man7.org/linux/man-pages/man2/ptrace.2.html
