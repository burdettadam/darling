# Owned native exec evidence for the ordinary fixture

This increment connects the ordinary fixture's retained image-memory owners to
actual Linux exec events and stopped descriptor samples. It is an explicitly
selected fixture path. It does not enable restricted startup, selected native
fork, Mach observer retirement or production use. Unchanged sudo remains
**NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.

## Source boundary

The root source builds on `96e9d37b4d73eaf2035273df0372fa42bacb2c9b`, an empty
validation marker for the ordinary descriptor-plan source at
`820fb24d3d971ec774c7f9b4f139dffd94f004e7`. The Server and XNU gitlinks remain
`5abcdb3fb892dd009f71305d1a469899603b3b9f` and
`96b5c80398cfea7bf3055ef350c2bbe5cfdf0393`. This increment changes the root
fixture, supervisor helpers, source inventory, diagnostics and focused controls.
It changes no Server RPC, ENV1 layout, guest API or privilege transition.

## Event and ownership flow

The fixture attaches its own observer to its retained original child before
releasing that child. Attachment requires the original pidfd, the selected
single-threaded supervisor, its existing default SIGCHLD disposition and an
unshared SIGCHLD mask. The observer uses a retained signalfd and services only
the selected child. It refuses an existing native tracer. It never reads or
changes tracee registers or memory.

Each successful native exec must arrive as a real `PTRACE_EVENT_EXEC` for the
original main thread. The existing retained source owner checks the executable
and outer process identities while stopped. Same-source loader layout retries
remain distinct kernel generations; they do not invent guest image sequences.
The initial and replacement memory captures each consume a fresh generation.

Admit and Confirm retain their existing independent standard-slot samples, now
obtained during an owned interrupted stop of the captured replacement
generation. A newer exec invalidates the phase. Confirm detaches only this
observer's own attachment and restores the original signal mask before the
positive reply. The Actor unregisters the retired signal source from its
selector. Request and channel-retirement waits also pump owned trace events,
so the initial exec stop cannot deadlock the first memory request.

Signal-delivery stops forward the original signal and kernel siginfo. Group
stops use `PTRACE_LISTEN` until an external continuation; sampling does not
silently resume a stopped child. Timeouts and abort cleanup are bounded and
retain failure diagnostics. Incomplete observations never issue a successful
detached receipt. Abort applies only to this fixture's owned child.

Public contracts: [Linux ptrace](https://man7.org/linux/man-pages/man2/ptrace.2.html)
and [Linux signalfd](https://man7.org/linux/man-pages/man2/signalfd.2.html).

## Receipts and diagnostics

The ordinary result advances from format 8 to **9**. Its new format-1
`native_exec_observation` joins exact child/source identities, ordered real
exec statuses, both memory captures, Admit/Confirm stopped samples, successful
owned detach and signal-mask restoration. The validator rejects stale or
unconsumed events, mismatched identities, missing phases and false qualification
claims. Existing initial-only formats, binding format 7, memory formats 1/2,
capture count, image sequence and supervisor format 3 remain unchanged.

The hosted diagnostic projection retains a digest and bounded event/capture/
phase/detach summary even when the full native report exceeds raw log limits.
Missing or malformed evidence stays null. The projection neither reconstructs
the original receipt nor changes the stage outcome.

## Validation at source publication

Local results: 43 existing Server contracts, 59 startup contracts, four focused
ordinary receipt controls and 53 VM contract controls pass. The latter execute
the actual workflow diagnostic script against oversized reports and malformed
records. A separate real attach-refusal cleanup check confirms original signal
mask restoration and no retained child or descriptor leak.

All ten authored native controls were attempted, but this execution environment
returns `EPERM` for `PTRACE_SEIZE`, including bare attachment to the direct test
child. That attempt is retained as **blocked**, not passed. No synthetic kernel
events substitute for it. The separate short `Ordinary native exec observer
controls` workflow uses the existing `ci-approval` environment, only the user's
fork/branch and a disposable GitHub-hosted runner. It does not build a VM or
upload artifacts. Its real event/signal results remain a separate gate.

The earlier exact-source descriptor-plan guest validation is
[run 48813012830](https://github.com/burdettadam/darling/actions/runs/48813012830),
job 150081146111, pinned to root `96e9d37b4d73eaf2035273df0372fa42bacb2c9b`
and result format 8. At this source preparation it had passed focused contracts
and was building the production core. It does not contain or qualify this new
format-9 observer. Record the final result separately without rewriting its
source attribution.

## Remaining gates

Run the real native controls, then the exact-source ordinary guest fixture.
Owned sample stops do not prove continuous descriptor quiescence. Detaching
this fixture observer does not retire Mach task/thread observers or guest
tracers. Restricted disposition and null repair still require their own
authoritative transaction. Selected child lifecycle, unchanged sudo/plugins
and production delivery acceptance remain outstanding.

## First hosted native result and targeted correction

[Run 48818937497](https://github.com/burdettadam/darling/actions/runs/48818937497),
job 150102170280, executed the unchanged ten authored native controls at marker
`831b205f77b36a6ef4024bf3ec406f5aac57758f`, source tree
`cc06e460fde50f64a25cb8f6777284580872519a`. Nine passed. The queued-signal
control refused a real `PTRACE_EVENT_STOP` during ordinary dispatch after its
sample returned. A delayed interrupt stop after a competing signal is the
inference from the failing branch and documented Linux behavior; the first
diagnostic did not retain the precise status/interleaving. This failed run and
its complete provider log are retained.

The targeted correction separates issued-interrupt history from the current
sampling request. An exact child's genuine delayed control stop can resume or
be held as appropriate, without becoming exec evidence. Existing signal and
group-stop rules still apply, and phase generation matching is unchanged.
Bounded diagnostics retain pending/issued state and the observed status. The
failing control and all other native controls remain unchanged. Independent
source review passed; the corrected kernel result remains a separate hosted
gate.
