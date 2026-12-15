# Returning reply-boundary correction — 13 December 2026

The returning fixture now observes Bind before the sending Thread lock and
delivers its sent notification from the native polling loop. The correction is
in [root f30ce2c](https://github.com/burdettadam/darling/commit/f30ce2c5a1c0b888b53dbd78145920d5079539d2).
Its repaired guest execution remains unverified. Production activation and
restricted startup remain off; unchanged upstream sudo remains NOT_QUALIFIED.

## Latest actual run

[Run 49116889495](https://github.com/burdettadam/darling/actions/runs/49116889495),
attempt 1, used root `8e47a3f84070914228472ecc50e8a768dc0cc413` and Server
`c33fc3da5dce40b26d6ab0ae5de174dff38d88c2`. The production core built in
708.245 seconds. Both production message-queue CTests passed, as did seven
modeled returning controls and five native syscall-return controls.

The complete format-15 result is now retained: 34,405 bytes, SHA-256
`c0f5c1eb612801178ad0194c3acc7f0e03b267e67f4c5b36aa17a0f9cf5ee58e`.
The existing validator correctly rejects its failed status. Signed, unsigned,
tampered and ordinary replacement cases report completion; the signing refusals
are expected. The returning case still fails, with empty accepted control stages.

The first observer diagnostic is `ObserverException` (13). Attempt A records one
authenticated request and sent reply each for Checkout, Bind and Cancel, but all
stage counters remain zero and retry is unreleased. The exact last actor record
is the guest RETURN marker naming E2BIG. The independent native return observer
remains idle with zero return stops, so that guest marker is not an accepted
native return/cancellation/retry witness. Earlier failed runs remain preserved.

## Source finding and correction

Source review found that the ordinary `Thread::pushCallReply` route retains its
exclusive Thread lock through immediate message sending. The old send observer
then called `Thread::isDead`, which attempts shared ownership of that same mutex,
before reaching the Bind gate. This lock-ownership violation is consistent with
the recorded exception and zero stage counters. The old BindSent callback also
read Thread state under the sender locks; removing only the first read would
leave the complete route incorrect. The retained runtime diagnostic contains no
C++ exception message or stack, and no completed behavioral reproduction is
claimed.

The fixture-only forwarding wrapper now checks the exact authenticated Call and
reply, pending attempt, source identity and live owners at reply entry. It drops
temporary observation ownership before the bounded controller wait, then
forwards the original arguments and message. Production Thread reply, interrupt
and defer ordering are unchanged.

The send wrapper performs wire validation and counts only replies accepted by
the kernel. Accepted Bind queues one notification. The existing polling loop
delivers BindSent once with a fresh liveness snapshot outside sender and queue
locks. The controller retains its child hold until that notification, and the
cancellation checkpoint also requires its delivery.

## Link evidence and short checks

Format-2 link evidence binds the additional wrapper to exact source, object
definitions, external relocations and final calls. It accepts either a direct
ExecStartup call or one exact generated reply-helper hop, with the helper
defined in the corresponding Call object. Production must call the real target;
the fixture must call the forwarding wrapper. Recovery validates the same
requirements. New route fields retain only the three relevant canonical symbols;
full disassembly hashes remain recorded within the existing 64 KiB proof limit.

Both changed C++ translation units passed actual-header syntax checks in about
3.46 and 3.70 seconds, with 106 stable inputs. Eleven focused link methods and
four offline recovery methods passed; the final bounded projection received an
additional focused recheck. The link controls compile and inspect authored ELF
graphs without executing them. Recovery controls use model inventories. Neither
supplies actual observer or guest execution evidence. Independent source reviews
checked ownership, locking and producer/recovery agreement.

Future returning builds run the short link and selected recovery checks before
the core rebuild. The separately published
[build selection change](RETURNING-BUILD-SELECTION-2026-12-13.md) also excludes
unselected host tests while retaining both required native message tests. No
speedup is claimed before measurement.

## Remaining acceptance

No second guest run was launched in this cycle. A native behavioral regression
result and the complete repaired guest return/cancel/retry witness remain
outstanding. All original authentication, source, ownership, order, failure and
qualification requirements remain in force. Descriptor installation, observer
retirement, unequal-ID saved-ID timing, privileged recovery and full unchanged
sudo acceptance remain separate gates. The historical candidate-18 ledger stays
9 passed / 10 failed / 5 not run and has not been rescored.

Provenance: AI-assisted development using existing project source and public interfaces.
