# Image callback accounting across exec admissions

## Source and validation status

Runtime [fcb6135934c6607299b65d66fadddeb598567341](https://github.com/burdettadam/darling/commit/fcb6135934c6607299b65d66fadddeb598567341),
tree `2970eab5d3aa40930d180a4f48b624bff862adc9`, selects Server
[4892354235180329b2dcea62e228e77542724e91](https://github.com/burdettadam/darlingserver/commit/4892354235180329b2dcea62e228e77542724e91),
tree `242889bc5068ba6a6144acc93afa7e2df392a1d3`. The root change selects that
gitlink only. Its parent is reporting checkpoint
`1dac45d97113c4dd31aa35a27fca4f3903a8e3a2`; all other selected components,
workflow commands and receipt/time limits are unchanged.

Server implementation
[6b5adcb4d93882579002374bdf28db6f5d63c5b1](https://github.com/burdettadam/darlingserver/commit/6b5adcb4d93882579002374bdf28db6f5d63c5b1)
extends `af721e8252e6f1bd0089197a263cbdb04da89ad3`. Its final follow-up adds
14 preprocessor guard lines to the host fixture only, preserving comparisons
with older source capabilities while retaining every current control. Both
commits are on `work/sudo-image-lifetime-20261212` in the user's Server fork.

Both hosted profiles completed successfully in
[run 48987124843](https://github.com/burdettadam/darling/actions/runs/48987124843),
attempt 1. Ordinary job `150673079163` and inverse job `150673079594` bind the
exact runtime source above. This reporting checkpoint changes Markdown only;
its source identity is separate from the tested executable runtime.

## Stable image lineage

Previously, the Process's current admission domain rotated at checkout. A
canceled checkout left retained callbacks under an older domain, so observing
only the current domain could miss work belonging to the same image.

The Process now owns a stable `_blockingImageLifetime` parent. Every admission
domain for that image is a sibling beneath it. The parent aggregates enrolled
callbacks even when several checkout attempts have failed or been canceled.
Canceling one admission child does not cancel its later siblings. A retained
selection that enrolls after rotation still reaches its original image parent.

Selected checkout captures the parent with the prepared selection, preallocates
the next child and pending entry outside locks, and revalidates that exact
parent with the existing image/session/attempt tuple before credential planning.
Legacy checkout creates the child under its final Process lock, where it already
allocates the pending map entry. Allocation-before-validation error precedence
is preserved. Neither path introduces a retry or guest refusal class.

`beginExecReplacement` prepares a new parent and child before the irreversible
selection boundary, then publishes both with the image sequence under the
Process lock. It requests retirement through the old parent and releases both
retired local domain owners before capture or later native work can suspend.
Process death likewise invalidates current publication before requesting
cancellation through the current image parent. Earlier admission children of
that image inherit the request through their retained lineage.

| Work family | Membership |
| --- | --- |
| Reads, directory delivery, loader path and mapping/residency work | Selected target Process's admission child and image parent |
| Initial capture and executable preparation | Same selected image lineage |
| Replacement capture and startup/Bind work | Independent exact-attempt domains |
| Legacy/null-domain offloads, kernel cleanup and other direct native work | Outside the image aggregate |

The source inventory contains 12 production typed submission sites: ten use
image lineage and two use exact-attempt lineage. This counts call sites, not
all possible native operations. No second callable registry or public API was
added. See the Server
[accounting contract](https://github.com/burdettadam/darlingserver/blob/4892354235180329b2dcea62e228e77542724e91/tests/blocking-offload.md)
and [exec controls](https://github.com/burdettadam/darlingserver/blob/4892354235180329b2dcea62e228e77542724e91/tests/exec-attempts.md).

## Local controls and independent review

| Recorded stage | Outcome |
| --- | --- |
| Existing exec-attempt controls, plain GCC | 199 checks, zero failures |
| New controls against unchanged previous production bodies | 232 checks, 14 behavioral failures |
| Updated exec-attempt controls, plain GCC | 234 checks, zero failures |
| Final fixture capability-guard follow-up | Same 234 checks and identical successful log |
| Ordinary lifetime, GCC UBSan | 12 checks, zero failures before and after |
| Region lookup, GCC UBSan | 46 PASS lines, including setup; no failures |
| Process filesystem, GCC | 625/625 controls passed |
| Actual changed Process translation unit | GCC syntax check passed before and after |

The final fixture has two more checks than the preserved 232-check failure
snapshot because review expanded replacement allocation coverage from five to
all six preallocations. The original failure log and source hashes remain
unchanged. The final fixture guard correction was source-reviewed and reran the
current controls; no additional historical extraction run is claimed.

The selected-checkout fixture now extracts the real checkout function, with
explicit metadata, admission and credential-planning seams. Real host callbacks
exercise production domain/control accounting through a synchronous adapter.
These controls do not authenticate guest authority or simulate native Thread
scheduling. Weak-owner expiration is observed before legacy native creation;
release before selected capture is additionally established by source review.

The original ordinary-lifetime default-sanitizer attempt is preserved:
LeakSanitizer reported that it cannot run under ptrace. The matching before/after
UBSan runs passed. Exec-attempt and
filesystem checks are plain GCC controls, not sanitizer runs. Actual-source
syntax checking is not a link or guest execution claim.

Independent review verified all ten final Server file bodies against their
frozen hashes and the published Git tree. No production seal caller, wait,
credential authority change or new guest error policy was added.

## Hosted regression evidence

| Gate | Ordinary profile | Inverse profile |
| --- | --- | --- |
| Shared focused controls | 32 groups passed | Intentionally run once in ordinary |
| Actual production core, `stubs: false` | Built | Built independently |
| Native message CTests | Both passed | Both passed |
| Ordered VM cases | 5/5 completed | 4/4 completed |

Each profile executed `darlingserver_message_recv_reuse` and
`darlingserver_message_send_stall` once. These are four executions of two named
tests; their successful output does not expose internal assertion counts.

The ordinary profile completed signed execution, unsigned and tampered refusal,
ordinary replacement, and replacement with stderr closed. Expected child wait
statuses were `0, 256, 256, 0, 0`. Both replacement cases observed exact
predecessor native Task/Thread frees at `before-guest-resume`, with forwarding,
retained negative controls and replacement-current survival. Every case passed
its cleanup observations.

The inverse profile completed the first three controls and
`ordinary-replacement-inverse-lifetime`, with statuses `0, 256, 256, 0`.
All 18 required inverse controls were true. The current pair's first combined
free observation was `after-guest-exit`; the predecessor pair's was
`after-current-free`, followed by separate C++ Process/Thread weak expiration.
These phases do not timestamp each individual free relative to guest exit or
order Task versus Thread within a pair. All cleanup observations passed.

These unchanged guest cases provide integration regressions. Direct assertions
about the newly shared callback parent are the host controls above; no new
guest accounting observer or all-native completion claim was introduced.

## Retained evidence and receipt limits

The complete available decoded logs and nine byte-complete printed reports
from each job are retained, along with every bounded case projection. All
existing producer, pipe and diagnostic bounds remain unchanged.

| Quantity | Ordinary | Inverse |
| --- | ---: | ---: |
| Full available decoded job log bytes | 1,495,936 | 1,169,633 |
| Reported native body bytes | 269,757 | 258,171 |
| Native head/tail bytes printed | 65,536 | 65,536 |
| Unavailable native middle bytes | 204,221 | 192,635 |
| Initial result bytes / limit | 41,049 / 49,152 | 29,495 / 32,768 |
| Namespace producer bytes / limit | 253,561 / 256,000 | 241,975 / 256,000 |
| Actual namespace pipe bytes / limit | 253,561 / 262,144 | 241,975 / 262,144 |
| Namespace after parent augmentation | 253,585 | 241,999 |

Producer headroom is 2,439 bytes in ordinary and 14,025 in inverse. Initial
result headroom is 8,103 and 3,273 bytes. These are actual measurements from
this run. Pipe headroom is 8,583 and 20,169 bytes; the parent-augmented
diagnostic sizes are separate. Preserve the bounds and the separate four-case
inverse profile.

Missing native middle bytes were not reconstructed; full-body digests are
telemetry rather than independently recomputed hashes. Complete allocator-link
projections are available, but full build inventories and ELF/object bytes are
not independently recovered. Deeper generated-input, inventory and
built-to-packaged joins are source-bound live CI validation, not an independently
replayed binary build. The decoded log SHA-256 values are:

- Ordinary: `33bf53cc5437665e30e89489f0f92be8820806adb333875d8f2369b6cfc4ccd7`.
- Inverse: `a65e624423fe619d46c205aaf7025d2e1db47f3abee3ca7f3bbfd9bdf6220d4d`.

## Qualification boundary and continuation

Cancellation never completes accepted callback activity. Each accepted callback
remains counted until it returns or throws. Parent activity can also briefly
include admission reservations, rolled back if enrollment is refused. Activity
can reach zero before Thread completion, wake publication or capture destruction.
Image-parent idle therefore does not
establish entire-image quiescence or authorize native teardown. The accounting
primitive's permanent seal still has no production caller.

The next increment is an explicit internal submission outcome that retains
owners on refused enrollment, beginning with the two read-delivery helpers.
Production enforcement still needs a defined result for otherwise-current
refusal and a proven failed-handoff recovery contract. Cancellation
acknowledgment alone does not establish that the predecessor resumed.

Full unmodified sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.
Production activation and restricted startup remain **OFF**. Broader native
retirement, Mach-observer/reset, selected-fork and application/privilege gates
remain separate. PR #2831's branch remains at
`e90c7efd507719a14f83a31f6870991bb04a01ad`; this increment opens no upstream PR.

Provenance: AI-assisted implementation and independent source/evidence review
of project-owned contracts. No external implementation code, restricted Apple
material or application-specific behavior informed this increment.
