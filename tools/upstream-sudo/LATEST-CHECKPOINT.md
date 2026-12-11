# Latest sudo development checkpoint

**A substantial accepted-native-work feature batch is written and manually
reviewed, but untested. The user explicitly prohibited tests until approval.
No tests, builds, compiler checks, linters, guest runs or CI were executed for
this batch. Restricted startup remains inactive and production switches remain
OFF. Unmodified sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.**

Read [the feature and ownership report](ACCEPTED-WORK-LIFECYCLE-2026-12-11.md)
for the implementation, inspection findings and remaining limits. The entire
preceding checkpoint is preserved in
[context-lifecycle history](CHECKPOINT-HISTORY-THROUGH-CONTEXT-LIFECYCLE.md).
Earlier evidence, failed runs and assertions remain intact.

## Current implementation

The new Server source records native callbacks independently of their caller's
stack, distinguishes queued/running/completed execution from cancellation,
and retains exact Process, Thread, image, admission, attempt and startup-phase
provenance. Cancellation domains cover late queue admission as well as already
accepted work. Snapshot/count APIs describe accepted work without claiming a
sealed admission set or all-image completion.

All eleven native-work consumers are integrated: scalar/vector reads, directory
delivery, executable preparation, loader-path delivery, initial/replacement
memory capture, startup phases, residency scans, mapping lookup and next-region
traversal. Mapping fast paths now share the tracked worker with their text
fallbacks. The initial Checkin call chain transfers owners into accepted capture
work before suspension. Existing read-prefix and directory commit rules remain.

Checkout, replacement, attempt retirement and Process/Thread death request
cancellation after invalidating the corresponding authoritative state. Bind has
a separate child domain; retiring it leaves replacement/Admit/Confirm work on
the current attempt. Mapping observations refuse known transition windows until
the existing replacement readiness point. No callback drain is added to exec,
and no cancellation request is treated as completed native execution.

## Source

Use `work/sudo-managed-exec` on the user's forks. This root increment descends
from `9caf9e11e3f1e494a4effd035050758a35ca6fb1` and advances the Server gitlink to
`4fdc70dd911a68827e2b3e7f386b6ead580b69bd` (tree
`dd9e20d41ae3edfab2e9cd87f9bc0a97e29a1be0`).

The other component pins remain unchanged:

| Component | Commit |
| --- | --- |
| XNU | `96b5c80398cfea7bf3055ef350c2bbe5cfdf0393` |
| dyld | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| lowercase Libc | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

Production RPC/exec/startup/memory/supervisor formats are unchanged. No fixture,
contract, result-format, test assertion or CI workflow was modified. Both source
commits use `[skip ci]`; no workflow dispatch or opt-in CI marker is authorized
by this continuation. The latest no-test instruction supersedes the older
validation authorization quoted in historical checkpoint documents.

## Evidence boundary

The last validated runtime is still
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, with Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).
That run passed the five-case Task/Thread own-reference lifecycle gate and its
existing supporting checks. It does not validate this new Server source.

The new batch has source inspection only. Existing host stubs and source
extraction fixtures still require adaptation to the new overload and private
mapping signatures when validation is approved. Native syscalls and locks can
remain unbounded; cooperative cancellation is not a completion-time guarantee.
Final predecessor destruction, all-old-work completion, observer retirement,
restricted activation, selected native fork and full sudo/plugin execution
remain unfinished milestones.

## Continuation

Keep tests, builds, compiler/lint checks, guest execution and CI paused until
explicit approval. Further feature work may continue by source inspection.
The private recovery checkpoint records the exact untested source separately
from the validated runtime and retains all prior history.
