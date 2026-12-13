# Owned standard-descriptor repair preparation

**The shared descriptor-plan builder and direct credential-plan controls are
implemented and published.** This completes the owned-resource preparation
portion of closed standard-slot repair. Restricted startup and production
activation remain **OFF**; native descriptor-table authority and observer
retirement remain separate requirements.

## Source and behavior

[Server 6210b70](https://github.com/burdettadam/darlingserver/commit/6210b70b0135b9a22d83ce9367322d5deb42cbb0)
on `work/sudo-standard-repair-server-20261212` builds from
[9a942fe](https://github.com/burdettadam/darlingserver/commit/9a942fe49ebcada9f6f06bff04ae7aa980152f43).
Its six-file change includes two production files and the existing focused
test sources/registration. No public protocol or credential implementation
changes are included.

`ExecStandardPlan` now has one private transactional builder:

- `PreserveExisting` owns the received descriptors without changing their
  open-file-description state or filling closed slots. The ordinary production
  Admit path explicitly selects this mode with no null-device authority.
- `RepairClosed` duplicates only absent sources from the exact retained
  startup `NativeNull`. It preserves open inputs and never reopens a pathname.
  The plan retains that private-issued owner, including when no slot needs repair.
- Preparation records the repaired native metadata and status flags on the
  existing blocking lane. Later status and confirmation checks make no native
  inspection calls while Process locks are held.
- Confirmation requires the prepared repaired metadata, zero guest descriptor
  flags, the exact retained null owner and the expected slot classification.
  Existing slots preserve their previous observations. Process separately checks
  the session, attachment, image, attempt, supervisor phase and lifetime.
- Invalid mode/authority combinations and occupied outputs are refused. Partial
  preparation or reply-duplication failures retire candidate descriptors and
  preserve the output transaction.

No RPC selects repair mode. The builder supplies owned resources, not evidence
that the native descriptor table is quiescent or that old observers have retired.
All existing set-ID and restricted-admission refusals remain in place.

## Focused validation

| Control | Result | Wall time |
| --- | --- | ---: |
| Real credential exec plans against exact prior implementation | 35/35 passed | 0.57 s |
| Same credential controls against this candidate | 35/35 passed | 0.27 s |
| New descriptor controls against the old API | Expected compiler rejection: builder absent | 2.12 s |
| Candidate descriptor/admission controls | 109 passed | 3.33 s |
| Complete modified `Process::execStartup` caller | 31/31 passed | 4.28 s |

The credential controls link the real `task-credentials.c` with the existing host
task container and run under UBSan. Distinct real/effective/saved IDs establish
read-only planning, effective-to-saved updates on application, stale-baseline
refusal, token consistency and notification after unlocking. That production
implementation is unchanged, so its pass/pass result is added coverage.

The descriptor controls use actual pipes, a privately captured native null
resource and real descriptor operations. They check preserved OFD state,
null read/write behavior, retained-owner identity, flags, and cleanup after real
bounded descriptor exhaustion in preparation and reply duplication. The prior
API's compile failure establishes the new builder's absence; it is not a
demonstrated native runtime defect.

Process classification and phase ownership use the existing component model.
The partial-preparation control explicitly borrows a supervisor receipt as
scaffolding. The complete ExecStartup caller is extracted and compiled, while
its admission gates are modeled and its final credential gate refuses. These
results do not establish native slot installation or privileged guest execution.
All 2,677 tracked candidate inputs and the 83 selected prior inputs stayed
unchanged during the recorded checks. Independent source review found no blocker.

## Separate guest attempt

[Run 49070410176](https://github.com/burdettadam/darling/actions/runs/49070410176)
selected only the returning-exec profile at root
[cb3ce1a](https://github.com/burdettadam/darling/commit/cb3ce1a4069275fbf76496c971e3a138fd2b3830),
which pins the earlier Server **9a942fe**. Its seven modeled returning controls
and five actual native-return observer controls passed. The core build then
failed in two host fixture targets: their shared Process model used an unsigned
pending-map value, while the retained-image helper compares actual image owners.
No guest case ran. This attempt did not contain the later descriptor builder.
The complete failed log and original diagnostics are retained. The model
correction and any subsequent guest result are recorded separately.

[Server c33fc3d](https://github.com/burdettadam/darlingserver/commit/c33fc3da5dce40b26d6ab0ae5de174dff38d88c2)
corrects the shared host Process map to the actual retained-image value type and
changes thirteen membership-only entries to null image owners. The exact-image
helper and every existing assertion remain unchanged. Complete filesystem,
loader-delivery and open-description test translation units reproduce the same
old type error and then pass syntax compilation with the correction in 1.17,
0.72 and 1.28 seconds. These are local GCC 14 compilation checks, without a
link or runtime claim; independent review found no blocker.

The new explicit `[ci returning-exec]` marker, or dispatch `profile=returning`,
selects that single profile. The default managed-exec marker/dispatch still
selects the existing ordinary, inverse and refusal profiles. Five focused
workflow controls passed in 0.130 seconds, including preservation of the
bounded returning records; YAML, embedded shell and Python syntax checks passed.

The composed retry,
[run 49071460906](https://github.com/burdettadam/darling/actions/runs/49071460906)
at root
[8e5d547](https://github.com/burdettadam/darling/commit/8e5d54729c313212bdfe8091561d76cbd98c34e8)
/ Server **c33fc3d**, successfully built the production core and passed both
native message-queue CTests. Its retained guest summaries report all four
preceding controls completed, including ordinary replacement through the new
`PreserveExisting` builder by source-route inference. Its separate returning
case failed at a fixture observation check. The whole profile therefore failed;
it does not qualify cancellation/retry, `RepairClosed` or privileged startup.
See the [guest attempt record](GUEST-EXEC-RETURN-CANCELLATION-2026-12-12.md) for
the retained evidence and limits.

## Bounded diagnostic follow-up

The failed run exposed an evidence-export gap: a bounded initial result can
still be truncated inside its larger native report. A returning-only diagnostic
group now prints the complete canonical format-15 result within its existing
48 KiB limit, with the exact result and enclosing-report byte counts and hashes.
Its separate input reader uses the existing 2 MiB producer bound. Missing,
malformed or oversized input produces an explicit unavailable record. Existing
case summaries, raw head/tail diagnostics, default profiles and runtime acceptance
are unchanged.

One regression executes the actual workflow logger with three modeled scenarios:
a complete result inside a report larger than 1 MiB, oversized-result refusal,
and unchanged ordinary-profile behavior. The old workflow reproduced the two
missing-export failures; the candidate passed all scenarios in 0.360 seconds.
Syntax checks and independent review passed. This follow-up was not in the
composed guest run and does not establish any additional guest execution.

Full unchanged sudo remains **NOT_QUALIFIED**. The historical candidate-18 ledger
is still **9 passed / 10 failed / 5 not run** and is not rescored by these controls.

Provenance: AI-assisted development using existing project source and the public
[execve contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html).
No restricted material was used. The retained-null repair choice is the existing
project startup policy, not a claim about private Apple implementation details.
