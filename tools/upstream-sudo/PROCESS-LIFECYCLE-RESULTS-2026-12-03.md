# Process filesystem lifecycle — 3 December 2026

The recovered development filesystem lifecycle component is reviewed and
published on the user's fork as
[`39f22ce6`](https://github.com/burdettadam/darlingserver/commit/39f22ce6af250c0d472cb68c26cae3b26670d8d3).
It carries prepared internal state across fork reservation and exact successful
exec completion, and retires the Process attachment on death. Ordinary startup
still has no attachment. **The sudo replacement remains NOT_QUALIFIED.**

## Source identity and behavior

The published parent is `b29c2f45acc64e306f4753814829a24d3c818f01` and the
exact tree is `81d7f5b794ab8329693f351cc49f53bba544da34`. The locally tested
candidate was `62a4ca823dcf190aa6871075ebd671164805d6b2`; the connector-created
commit has the identical tree. Eighteen changed files were frozen and checked
before independent review. The native fork registration handshake remains
inactive; this is a prepared-state component for later integration.

| Boundary | Implemented internal behavior |
| --- | --- |
| Fork capture | Copy cwd, creation mask, handle table and descriptor flags with the credential snapshot; retain shared open descriptions, offsets and status flags |
| Child installation | Bind the consumed completion to the child PID, install once with the child's Process identity and a fresh attachment epoch, and preserve caller output on refusal |
| Failed child preparation | Cancel completion on allocation, lifecycle, occupied-attachment or epoch-exhaustion refusal |
| Exact successful exec completion | Retire close-on-exec and unpublished reserved entries plus predecessor thread cwd overrides; preserve process cwd, root, mask and surviving descriptions |
| Failed, cancelled, foreign or stale exec | Preserve the previous managed state |
| Process death | Withdraw the attachment under the Process lock and retire its ownership afterward |

Fork capture refuses reserved slots for retry. A stored thread-specific cwd
refuses with `EOPNOTSUPP`: this inactive protocol has no authenticated forking
Thread from which to choose that state. The component does not guess an
undocumented inheritance rule. Retired owner storage is prepared outside native
locks; references leave those locks before destruction.

The implementation reuses the existing Process, authority, description and
reservation layers. The standalone and registered targets now link the same
production capture/reservation units and share extraction of the actual exec
completion body. The sibling open-description target is included in that wiring.

## Verification

| Observation | Result and scope |
| --- | --- |
| Six affected registered CTests | 6/6 passed in 4.88 seconds |
| Process filesystem driver | 280/280 controls |
| Same driver with ASan/UBSan | 280/280; LeakSanitizer explicitly disabled |
| Open-description controls | 218/218 |
| Exec-attempt controls | 147, zero failures |
| Fork snapshot, reservation and completion | Passed; completion has 37 controls |
| Actual production-header Clang checks | 4/4 complete translation units |
| Independent source review | All 18 frozen files matched; no required correction |

The translation-unit checks use normal-build flags and actual generated headers
for `process.cpp`, `process-fork.cpp`, `process-filesystem.cpp` and
`fork-reservation.cpp`. The host adapters still substitute native registration
and scheduling. These checks do not establish a newly linked full runtime or
native guest fork/exec delivery.

The unchanged predecessor fork body fails the new managed-state capture check.
The predecessor exec body fails retirement-storage, close-on-exec and old-cwd
checks, then retains handles that prevent detach. Those complete failure logs
are preserved. An earlier predecessor run let a fault-injection flag reach
assertion formatting and stopped with `std::bad_alloc`; its original log,
source hashes and small reconstruction patch remain separate from the corrected
behavioral controls. No failed expectation was weakened.

The [compact evidence](local-evidence/process-lifecycle-2026-12-03/final-results.json)
binds source, successful summaries, complete failed controls, the independent
review and publication receipt. Full successful output and the recovered draft
remain in the recorded local evidence directory with byte counts and hashes;
this checkpoint does not copy full source trees or repeated successful logs.

## Publication and remaining integration

This component was uploaded in **nine sequential batches**, totaling 393,474
serialized bytes. The largest was 74,391 bytes. Each file-to-orchestrator read
was at most 8,192 bytes; full payload digests and every intermediate Git tree
were verified before advancing the persistent journal. Final tree equality,
expected-parent ref update and remote readback all succeeded.

The preceding [normal CLI census](NORMAL-CLI-METADATA-CENSUS-2026-12-03.md)
built and privately installed `a7eac2af` with server `b29c2f45`, before this
lifecycle component. Its measured 9,640 authored paths out of 11,847 remain
bound to that source tuple. A later composed full build and stage require their
own receipt.

Authenticated native child lineage and full child credential installation,
public guest descriptors, protected image admission, native fork/exec delivery,
Thread teardown, unchanged sudo/PAM/policy/terminal execution and delivery
qualification remain open. The last independent guest ledger is still
9 passed / 10 failed / 5 not run. The held libkqueue and native StackPool units,
protected integration branch and PR #2831 were not changed.

Provenance: existing public Darling component contracts and Apple's public
[execve manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html).
No restricted Apple implementation or binary inspection was used. Implementation,
source review and validation were AI-assisted.

## Enclosing normal-build fixture correction

The subsequent exact root `8b6bd96` / server `39f22ce6` normal build failed after
10.904 seconds at `dserver_ordinary_lifetime_test`. Its older stand-in compiled
the real updated Process death body but lacked the new `ProcessState` forward
declaration and `_developmentFilesystem` shared-pointer member. This was a real
registered-target compile failure that the earlier six focused targets did not
exercise. No stage or CTest ran in that failed lane.

Server commit
[`851ce5df`](https://github.com/burdettadam/darlingserver/commit/851ce5df2307289d3b3b0cf3a71e359110e6017e)
adds only those fixture declarations. Production files, extraction rules and
all existing assertions remain unchanged. Its tree is
`353c55ec99f716c942bdbbd9b22d63165f6e8309`. The exact parent target failure
reproduced in 1.194 seconds; the corrected target built in 2.195 seconds, its
registered CTest passed, and all nine existing ASan/UBSan controls passed with
leak scanning disabled. Normal-build Clang flags also passed syntax checking.

The [correction receipt](local-evidence/ordinary-lifetime-fixture-2026-12-03/fixture-results.json)
and complete [native build failure](local-evidence/ordinary-lifetime-fixture-2026-12-03/normal-build-failure.log)
are preserved along with the reproduced target failure and successful focused
outputs. A complete normal build and stage for the corrected source tuple are
still pending at this checkpoint; earlier native and host results keep their
original source identities.

## Normal-Clang fixture completion

The next exact root `8775f60` / server `851ce5df` normal build advanced past the
ordinary-lifetime target and failed after 16.947 seconds while compiling the
process-filesystem fixture. Its adapter owned individual prepared cleanup nodes
but never referenced the real intrusive `_next` field; normal Clang rejected
that unused private field under the existing `-Wall -Wextra -Werror` settings.
Checking all related host suites with that compiler also found that the exec
adapter declared `struct Thread` while the production header declared
`class Thread`. Neither failed lane reached staging or registered tests.

Server commit
[`784117e3`](https://github.com/burdettadam/darlingserver/commit/784117e35ef90fc66fadfd5258495ccf94efb86e)
changes only those two fixtures. Both adapters now require the individually
owned cleanup node to be detached before execution. The exec adapter matches
the production class tag and keeps explicit public member access; both include
`<exception>` directly for `std::terminate`. The tree is
`faadd202c4a8c5d946d1c4834629c53022878a69`. Production source, compiler warning
policy and existing test controls are unchanged.

The original filesystem and related exec compiler failures were reproduced and
preserved before editing. Exact normal-Clang filesystem syntax passed; all six
affected CMake binaries built with that compiler and the shared normal warning
flags, and all seven related CTests passed in 4.951 seconds. After the final
explicit-header adjustment, the affected exec suite was recompiled and passed
all 147 controls in 5.156 seconds. Independent read-only review matched both
frozen files and found no material issue.

The [compact receipt](local-evidence/process-filesystem-clang-fixture-2026-12-03/checkpoint-summary.json)
binds the source, complete compiler failures, seven-suite output and publication.
The [complete failed normal build](local-evidence/process-filesystem-clang-fixture-2026-12-03/normal-build-failure.log)
and its source-bound summary remain separate from those passing host controls.
This two-file component was uploaded in two batches totaling 75,629 serialized
bytes; the larger complete source-file payload was 74,579 bytes. Both trees and
the final leased branch update were verified. The corrected enclosing normal
build and private stage are the next gate; no guest qualification is claimed.

## Completed enclosing normal lane

The final exact root `e65a6e6` / server `784117e3` completed normal configuration,
the full incremental CLI build in 83.435 seconds, a fresh private installation
in 8.854 seconds and all nine affected registered CTests in 37.41 seconds.
The registration includes ordinary lifetime, exec attempts, process filesystem,
open descriptions, all three affected fork suites and both metadata suites.
The installed server exactly matches the newly built executable. All 147
selected repositories were exact and clean for that lane.

The [final integration report](NORMAL-CLI-INTEGRATION-RESULTS-2026-12-03.md)
records measured coverage of 9,691 / 11,847 paths, exact binary identities and
the compact evidence. This closes the previously pending native build and
stage observations in the earlier sections; their original failed and focused
results remain intact. No installed program or guest runtime was executed,
and authenticated native fork delivery and sudo replacement remain unqualified.
