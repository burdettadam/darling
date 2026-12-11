# Latest sudo development checkpoint

**A second substantial native-work feature batch is written and manually
reviewed. Both v36 and v37 are UNTESTED. Tests remain prohibited until approval;
no tests, builds, compiler or syntax checks, linters, guest runs or runtime probes
were run by this continuation, and no CI was requested. Restricted startup and
production activation switches remain OFF. Unmodified sudo remains NOT_QUALIFIED:
9 passed / 10 failed / 5 not run.**

Read [native work checkpoints and interruptible admission](NATIVE-WORK-CHECKPOINTS-2026-12-11.md)
for this increment. The preceding
[accepted-work implementation report](ACCEPTED-WORK-LIFECYCLE-2026-12-11.md)
remains unchanged, and its complete latest-checkpoint text is preserved in
[accepted-work history](CHECKPOINT-HISTORY-THROUGH-ACCEPTED-WORK.md).
Earlier checkpoint history, evidence, failed runs and assertions remain intact.

## Current implementation

The accepted-work lifecycle now reaches selected lower lock waits and native
operation boundaries. A retained token-only context distinguishes cancellation
and deadline expiry from ordinary native errors. Controlled description,
authority, capture and maps/smaps admission uses cooperative timed-mutex slices
capped at 25 milliseconds. Deep guest work observes lifecycle retirement while
excluding `ExplicitRequest` from that predicate.

Each capture or supervisor-observation call shares one existing 15-second
budget across mutex admission, transport retries, validation and local
publication. A pre-send stop preserves the transaction; any stopped uncertain
send retires the channel. Descriptor cleanup and exact response association
remain required before a result can be published.

Read retries, directory enumeration/encoding, executable preparation, sealed
payload copying and hashing now check retirement within their lower work.
Process maps typed stops through its authoritative publication status. Actual
delivered read prefixes and the existing records-plus-cookie directory commit
boundary remain intact. Cancellation still does not mean a callback completed,
and no callback drain or blanket join was added.

## Source

Use `work/sudo-managed-exec` on the user's forks. This root increment descends
from `5ea9060944217961f8a3c6c6c65b622512ead327`; the Server baseline is
`4fdc70dd911a68827e2b3e7f386b6ead580b69bd`.

The published Server is `b090e57c6c636c3db4eb58e6ac9c54ab1d3fe62a`, tree
`5772c5823c61f3ac0cfc607b96a973f482810e71`, with the Server baseline above as
its parent.

The other component pins remain unchanged:

| Component | Commit |
| --- | --- |
| XNU | `96b5c80398cfea7bf3055ef350c2bbe5cfdf0393` |
| dyld | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| lowercase Libc | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

Production RPC/exec/startup/memory/supervisor formats are unchanged. No fixture,
contract, result-format, test assertion or CI workflow was modified. Both source
commits use `[skip ci]`; no workflow dispatch or opt-in CI marker is authorized by
this continuation. The latest no-test instruction supersedes the older
validation authorization recorded in historical checkpoint documents.

## Evidence boundary

The last validated runtime is still
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, with Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).
That run passed the five-case Task/Thread own-reference lifecycle gate and its
existing supporting checks. It does not validate either recent untested batch.

The new batch has source inspection only. Existing fixture adaptation and
compile/runtime validation remain deferred. Legacy path resolution, some
bounded record searches, native syscalls already executing and Process-lock
waits remain outside the new cooperative checkpoints. Selected timed admission
is not a whole-callback completion guarantee. Final predecessor destruction,
all-old-work completion, observer retirement, restricted activation, selected
native fork and full sudo/plugin execution remain unfinished milestones.

## Continuation

Keep tests, builds, compiler/lint checks, guest execution and CI paused until
explicit approval. Further feature work may continue by source inspection.
Preserve both untested source batches separately from the validated runtime and
retain all prior history.
