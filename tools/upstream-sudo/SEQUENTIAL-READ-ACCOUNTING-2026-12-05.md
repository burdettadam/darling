# Prepared sequential-read accounting

5 December 2026. This increment separates a prepared file read from its cursor
progress. **It does not implement guest-memory delivery. Unchanged upstream sudo
remains NOT_QUALIFIED.**

## Frozen Server source

Published Server [commit `04d080d0b3844bab07d86b6eb70f68fc33d05cdf`](https://github.com/burdettadam/darlingserver/commit/04d080d0b3844bab07d86b6eb70f68fc33d05cdf)
on `work/sudo-sequential-read-accounting` has tree
`748a81d15721cf1db882bfd8e8d63cef1e4ed7b9`, identical to locally tested commit
`ada9ff0a39f10b19bee62c54114b049143f22bfe`. Its parent is the previously selected
Server `64388d5dbba57438e75cb25397245da0fefca998`. The
[source/results receipt](local-evidence/sequential-read-accounting-2026-12-05/source-and-results.json)
binds the changed files, unchanged publisher inputs, commands and output hashes.

## Production change

The existing private `RegularOpenDescription::PreparedOperation` retains its
shared-description mutex throughout preparation, progress selection and commit.
It now provides `prepareRead(requested, bytes)` and `acceptRead(transferred)`:

- Preparation reads the actual file at the shared starting offset and records
  the available byte count without advancing the staged cursor.
- Acceptance selects one count no larger than those available bytes. It stages
  exactly that increment, including zero. A repeated acceptance is refused;
  an oversized count leaves the pending read available for a valid correction.
- Read preparation cannot be mixed with seek or flag mutation in one operation.
  Refusals happen before another native operation. Existing nonread sequencing
  remains unchanged, and staged status remains inspectable.
- Dropping an uncommitted operation preserves the shared state. Committing an
  unaccepted read also preserves it. Once accepted, publication uses the same
  allocation-free commit and description lock as before.

Both existing trusted-vector readers explicitly accept the complete prepared
vector before their existing commit/publication step. Their behavior remains
unchanged. The readonly Process path still revalidates admission before commit;
the development path retains its existing already-admitted operation semantics.
No new RPC, memory-copy primitive or client acknowledgment was added.

Implementation is confined to the Server's
[`filesystem-open-description.hpp`](../../src/external/darlingserver/internal-include/darlingserver/filesystem-open-description.hpp),
[`filesystem-open-description.cpp`](../../src/external/darlingserver/src/filesystem-open-description.cpp)
and [`process-readonly-filesystem.cpp`](../../src/external/darlingserver/src/process-readonly-filesystem.cpp).
The two existing host fixtures exercise the private operation without making it
a public API.

## Evidence scope

Controls use actual native `pread`, real shared descriptions and the existing
root image publisher. The fixture explicitly supplies accepted counts;
**partial acceptance is not evidence of an actual partial guest-memory copy**.
Existing Process/Thread test seams remain identified as such.

The original description baseline passes 218/218 controls. The isolated Process
baseline initially stopped because its root publisher path was not supplied;
that output is retained. With `DSERVER_IMAGE_PUBLISHER_ROOT` set to the existing
root checkout, the unchanged baseline passes 394/394 controls. Baseline and
candidate receipts are retained in the evidence directory below. The candidate
passes **282/282 description controls** (64 added) and **394/394 Process controls**.
Both suites compile with strict warnings; source whitespace checks pass. All
original local outputs remain byte-identical:
[`local-evidence/sequential-read-accounting-2026-12-05/`](local-evidence/sequential-read-accounting-2026-12-05/).

The focused hosted workflow selects the exact Server gitlink, runs the
description and Process publication suites, and checks unchanged sources before
and after. It uses the existing public GitHub runner and `ci-approval`
environment, with no caches or artifact uploads. It does not build or execute a
Mach-O guest, full Server fixture or Composefs VM.

## Hosted native result

[Run 47545616491](https://github.com/burdettadam/darling/actions/runs/47545616491),
attempt 1, job `145753447876`, passes **282/282 description controls and 394/394
Process controls**. All nine job steps succeeded. The executed root is
`13b3572c6ec4cc0e3b95765427f833978812ae43`, tree
`7abf92c9fed6868fc59e999607461c656407fefd`, selecting the exact Server commit
above. Branch `test/sudo-sequential-read-accounting-native` retains that source;
this result-only update does not change the executed revision.

The [verification receipt](local-evidence/sequential-read-accounting-2026-12-05/hosted-attempt-1/verification.json)
binds both complete-count lines, the selected Server source, workflow/job
metadata and all successful steps. The original decoded job log is 105,562 bytes,
SHA-256 `a76b6ed6e921900fc50d0ec04c8b8499b05ec5d1a6d409292769e463e4b17e3d`,
and is preserved unchanged with those metadata files. The workflow checks clean
tracked sources before and after execution. This verifies the stated native
accounting controls and does not qualify actual guest-memory delivery.

## Remaining delivery and lifetime gate

The current `Process::writeMemory` returns a Boolean and loses positive short
counts. Its native `process_vm_writev` targets a numeric PID after a liveness
check. Holding a Server `Process`, its pidfd, or managed publication locks does
not establish that this separate numeric-PID lookup targets the same native
address space across exit or exec. Admission rechecks after a copy cannot undo
bytes already delivered, and therefore cannot discard matching positive cursor
progress. `Thread::runBlocking` also permits caller-stack retirement, so future
delivery state and its completion must survive that retirement.

Before connecting this primitive to guest delivery, establish a stable target
and image-lifetime boundary, preserve actual native transfer counts, and define
irrevocable cursor publication and cancellation/restart behavior. The accepted
count is a private trusted input, not an untrusted receipt protocol. Abandoning
an accepted preparation is safe only while no irreversible delivery depends on
it; this preparation-only implementation does not provide that delivery owner.

Public routing, the held push-reply acknowledgment path, managed exec and
descriptor inheritance remain unchanged. The previous Mach-O and guest-pathname
results remain tied to their original executed sources. The broader guest
ledger remains 9 passed / 10 failed / 5 not run.

## Public contract provenance

Apple's public [read(2) manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/read.2.html)
ties sequential offset progress to bytes actually read into the destination and
keeps positional reads independent of the shared offset. The
[Linux process_vm_readv/writev manual](https://man7.org/linux/man-pages/man2/process_vm_readv.2.html)
specifies numeric-PID targeting and count-preserving partial transfers. The
[pidfd_open manual](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)
describes a separate task handle and its liveness notifications. The need for a
stronger delivery/lifetime boundary above is an engineering conclusion from
those contracts and the inspected implementation, not a claim that this batch
qualifies guest behavior.
