# Normal CLI integration results — 3 December 2026

The published combined revision completed the normal CLI build, a fresh private
installation and all nine affected registered test suites. Its installed
metadata measures **9,691 authored paths of 11,847 (81.80%)**, with **2,156
undeclared paths** remaining. The unchanged-sudo replacement remains
**NOT_QUALIFIED**; these are native build, installation and host test results.

## Exact source and execution

| Input | Revision |
| --- | --- |
| Tested root | `e65a6e6dc961880e1a5a0b1b9bc9481cc1138df5` |
| Tested root tree | `33a6d11068ae60bdcdd873de454690c92743273c` |
| Server | `784117e35ef90fc66fadfd5258495ccf94efb86e` |
| Server tree | `faadd202c4a8c5d946d1c4834629c53022878a69` |
| XNU | `59c72a5cbc6a9e666aa321ad0177ed15878c06eb` |
| PCRE | `6f67e33869a2b08da9465034c41e64e16fc7faf9` |

This report checkpoint adds documentation and compact evidence above that
tested root. It changes no implementation, test, build input or dependency pin.
All 147 selected repositories were exact and clean for the recorded lane.

| Operation | Result |
| --- | --- |
| Normal configuration | Passed, 23.853 seconds |
| Complete normal CLI build | Passed, 83.435 seconds |
| Fresh private DESTDIR installation | Passed, 8.854 seconds; zero CMake installation warnings |
| Nine affected registered CTests | 9/9 passed; 37.41 seconds reported by CTest |
| Bounded CTest runner including verification | Passed, 38.975 seconds |

The configuration remains CLI, x86_64, Release and `/usr`, with Swift and Metal
disabled, using Clang 19.1.7 and CMake 3.31.6. The build used the existing native
build directory incrementally; it was not a clean-from-empty build. Commands
used two jobs, the existing 3 GiB disk reserve and 1,200-second execution bounds.
Installation went only to a new private stage. No installed executable or guest
runtime was launched.

The unchanged 4 GiB installation preflight initially refused before copying
files. Removing the verified clean PCRE feature checkout recovered sufficient
space; its commit `5fd7e5a7`, tree, branch, test evidence and compressed fixture
archive remained reachable or intact. Both older successful stages and failed
normal lanes were preserved. No AWS instance, paid resource or hosted workflow
was required.

## Measured installed namespace

| Observation | Count |
| --- | ---: |
| Nonroot guest paths | 11,847 |
| Directories | 993 |
| Regular files | 9,578 |
| Literal symlinks | 1,276 |
| Unique native objects including the root | 11,848 |
| Authored paths | 9,691 |
| Undeclared paths | 2,156 |
| Declared paths absent from the stage | 0 |
| Duplicate declarations | 0 |
| Object-kind or literal-link mismatches | 0 |
| Declared regular-file payloads recorded by the installer | 7,859 |

The [PCRE component](PCRE-METADATA-RESULTS-2026-12-03.md) contributes the 51
additional declarations relative to the measured `a7eac2af` stage. The earlier
9,691 / 2,156 projection is now an actual installation observation for the exact
source above. Guest UID/GID and mode policy remain explicit authored inputs;
native ownership observations are not used to invent guest policy.

The namespace has no added or removed paths relative to `a7eac2af`. Two guest
payloads changed hash, while retaining their sizes: `usr/lib/dyld` and
`usr/lib/system/libsystem_kernel.dylib`. The complete two-path delta is preserved
in the evidence. Equal path counts do not establish byte-identical images.

The installed native server exactly matches the build output: **2,971,424 bytes**,
SHA-256 `9d3f4afdba431c7f85aa68325c5ccfa626528af14e0e6febacd7887d9afd2ea0`.
It was not executed. The installer payload-manifest SHA-256 is
`ddd986efe0a291f8344f8547f842a7162e436db3888dd887030c7d077d374900`.

## Registered controls and preserved failures

The nine exact tests were `darlingserver_ordinary_lifetime`,
`darlingserver_exec_attempts`, `darlingserver_process_filesystem`,
`darlingserver_open_file_description`, `darlingserver_fork_snapshot`,
`darlingserver_fork_reservation`, `darlingserver_fork_completion`,
`guest_resource_metadata` and `guest_metadata_declarations`. They ran through
the actual normal build's registration with its selected compiler. All passed.
The [complete CTest summary](local-evidence/normal-cli-integration-2026-12-03/affected-ctest.log)
and source-bound receipt are retained; the detailed successful log and JUnit
output are hash-bound in the local evidence directory.

Two earlier full normal attempts exposed fixture integration problems. Root
`8b6bd96` / server `39f22ce6` found an ordinary-lifetime stand-in missing the
new filesystem member. Root `8775f60` / server `851ce5df` then found the unused
intrusive link under the normal Clang warning policy; checking related targets
also found an exec fixture class-tag mismatch. Small server commits `851ce5df`
and `784117e3` corrected those stand-ins. Production behavior, warning policy
and existing assertions were preserved. The complete failed logs, reproduced
diagnostics and focused correction controls remain in the
[lifecycle report](PROCESS-LIFECYCLE-RESULTS-2026-12-03.md) and its evidence.

This successful lane closes the previously pending normal build, private stage
and affected registered tests for the combined source. It does not turn the
internal lifecycle protocol into authenticated native child registration or
public guest filesystem routing. Earlier focused lifecycle, sanitizer and
predecessor controls keep their original source and fixture scopes.

The separate synthetic acceptance-ledger suite passed **76/76**. Its seven
recorded source inputs still match this source checkpoint. Those tests exercise
ledger behavior; they are not 76 guest acceptance results.

## Recovery and bounded publication

The upload shown as interrupted in the old conversation had already completed
at root `a7eac2af`, tree `97249f9a83e7a8d7b3d76dd88990de61ef15043f`.
Recovery verified that tree and reused it. Neither the old approximately 72 MB
plan nor the separate approximately 61 MB preparation proof was replayed.

Through the tested source tuple, the new work was published as **10 commits in
25 verified batches**, totaling **866,943 serialized bytes**. The largest
payload was **74,579 bytes**. These figures exclude the old recovered upload
and this final report commit. The
[publication summary](local-evidence/recovery-publication-2026-12-03/publication-summary.json)
records every component commit, parent, tree, plan fingerprint and completed
journal/readback observation.

The committed Python preparer and JavaScript orchestrator keep payloads inside
bounded file reads and tool variables. Each 8,192-byte read is reassembled and
digest-checked before transfer; every intermediate tree is checked before the
atomic journal advances. Commit receipts bind the destination repository and
branch, and the final update requires the expected parent followed by remote
readback. The nominal 64 KiB batch target is soft because a Git blob stays whole.
Explicit hard caps refuse oversized entries before a plan is written.

Four real-Git helper tests passed. Independent orchestrator review closed three
guards: destination-bound receipts, encoded branch URL segments and a validated
plan/journal identity. The three refusal checks ran against the actual factory
with nonmutating connector stand-ins; the corrected factory then performed the
real authorized publications. These controls and the source audit are retained
in [compact recovery evidence](local-evidence/recovery-publication-2026-12-03/evidence-manifest.json).
Use [LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md) to recover the working state and
[CHECKPOINT-PUBLICATION.md](CHECKPOINT-PUBLICATION.md) to resume transfers.

## Evidence and remaining gates

The [final native receipt](local-evidence/normal-cli-integration-2026-12-03/final-results.json)
binds source pins, tool identities, full local logs, catalogs, per-path inventories,
the stage delta and preservation checks. Large successful logs and inventories
remain at their recorded local paths with byte counts and hashes. Complete
negative evidence and compact source-bound results are committed without
duplicating entire source trees.

Complete authored installation input still requires the remaining 2,156 paths.
Coherent protected image admission, authenticated public filesystem/descriptor
routes, native fork/exec delivery, independent saved-ID guest controls, unchanged
sudo/PAM/policy/PTY behavior and delivery/package lifecycle remain open. The last
full independent guest ledger remains candidate18: **9 passed / 10 failed /
5 not run — NOT_QUALIFIED**.

The protected integration and PR #2831 branches remained at their recorded
commits. The separately held libkqueue receipt and native StackPool
failure-handling drafts remain excluded. This work used existing public Darling
contracts, the pinned public PCRE producer and actual local observations; no
restricted Apple implementation or binary inspection was used. Implementation,
review, execution and reporting were AI-assisted.
