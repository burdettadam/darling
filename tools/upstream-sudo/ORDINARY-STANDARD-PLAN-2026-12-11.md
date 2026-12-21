# Ordinary standard-descriptor plan — 2026-12-11

This increment connects ordinary selected execution to a bounded
preserve/apply/Confirm transaction for native standard descriptors 0, 1 and 2.
The trusted startup producer explicitly enables it. Server issues a plan from
the exact received references, the pre-guest native loader applies it, and a
separate independent supervisor observation must match before completion.

Restricted startup, executable privileges and selected native fork remain
inactive. Unchanged upstream sudo remains **NOT_QUALIFIED: 9 passed / 10 failed /
5 not run**, and production stays off. The result is a locally validated ordinary
transaction; exact-cohort guest validation remains separate.

## Source cohort and private contracts

This checkpoint descends directly from root
`c78647f7bbc97b62c07e176d4c20eeebcb52de6e` on the user forks' existing
`work/sudo-managed-exec` branches. The unfinished ordinary plan was recovered
from the v30 workspace and integrated with Dot's later CI and bounded-evidence
changes. The Server and XNU commits below are published and readback-verified;
their trees exactly match the recovered locally tested candidates.

| Component | Published dependency commit |
| --- | --- |
| darlingserver | `5abcdb3fb892dd009f71305d1a469899603b3b9f` |
| darling-xnu | `96b5c80398cfea7bf3055ef350c2bbe5cfdf0393` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

The matched private exec protocol advances to **6**, and startup contract to
**3**. RPC 162 keeps its existing source/environment/attempt transaction and adds
optional owned plan replies plus Confirm phase 3. Old matched-runtime versions
must negotiate the current cohort before replacement. No public Darwin API is
introduced.

The sealed environment layout **ENV1** and memory capture formats **1/2** are
unchanged. The existing private supervisor format **3** remains a **40-byte
request and 160-byte response** with no descriptor rights. Admit and Confirm use
separate phase receipts; format-2 memory capture counts and image sequences are
not repurposed.

## One attempt-owned transaction

```mermaid
flowchart TD
    O["Exact received objects"] --> A["Ordinary Admit plan"]
    B["Independent Admit sample"] --> A
    A --> L["Loader installs plan"]
    L --> C["Confirm comparison"]
    D["Independent Confirm sample"] --> C
    A --> C
    C --> E["Ordinary completion"]
```

The diagram shows the trusted ordinary option. Restricted startup remains gated;
neither sample is independent proof of the earlier native exec event.

| Stage | Work performed | Retained result |
| --- | --- | --- |
| Bind | Validate the existing prepared source, sealed environment, ordinary credential plan and predecessor snapshot | Existing startup owner; no native installation plan |
| Admit | Inspect current received objects, obtain the independent phase-2 sample and classify both through the existing Process table | Immutable ordinary plan with exact received sources, accepted snapshot, capture/memory receipt and native lifetime |
| Loader application | Validate the complete reply, stage owned references above 2 and apply the existing native installer | The same open descriptions occupy the prescribed open slots; closed slots remain closed |
| Confirm | Recheck the same image, environment, attempt and runtime root; obtain a separate phase-3 supervisor sample | Immutable confirmation bound to the exact issued plan and matching slot snapshot |
| Complete | Require that exact plan and confirmation before the existing ordinary credential/signing completion | Published ordinary image; attempt-owned endpoint references retire outside native locks |

The new trusted option requires the existing observation option. It is fixed on
the retained capture capability; guest data cannot enable it. Memory-only and
observation-only startup retain their existing behavior. In opted preservation,
open slots must match a known NativePipe, ReadonlyLease or previously granted
NativeNull in the current Process table, and their post-exec CLOEXEC flag must
be clear. Unknown native objects remain unsupported in this mode. Closed slots
are valid and remain absent from the open mask.

`ExecStandardPlan` owns the exact SCM_RIGHTS objects accepted at Admit. Returned
references duplicate those sources instead of reopening a pathname or a
metadata-matched table entry. Thus the operation preserves the original open
file descriptions and their shared state. NativePipe identity pins remain
endpoint-free, and no second persistent descriptor registry is introduced.
The plan's endpoint references are bounded to the active attempt and any
in-flight reply work.

Existing `StartupWork` owns every input, candidate, expected plan, receipt,
memory owner and native lifetime before its blocking operation. Publication
repeats the Process, Thread, session, source, attempt, image and credential
checks and all expected owner identities. Received-object and supervisor rows
use the existing classifier and `sameObservation` comparison. Refusal leaves
reply outputs unchanged. Completion, cancellation and death retire the phase
owners outside Process/task locks.

Each accepted phase is immutable. Repeated successful Admit returns the same
plan with fresh owned duplicates; repeated successful Confirm reuses its own
accepted receipt. Confirm cannot replace the Admit receipt or apply another
plan with equivalent numeric metadata. The checked Admit receipt stays retained
through the blocking Confirm exchange. Negative loader admission is terminal;
unpublished or expired observations are not resampled. A channel error prevents
further exchanges while leaving previously accepted memory ownership distinct.

## Native application and failure behavior

XNU Bind accepts no plan and performs no predecessor slot installation. The
native loader applies a plan only on its selected post-check-in startup path,
before guest environment restoration and guest entry. On the actual successful
Linux exec path, the kernel has unshared the descriptor table and removed the
other predecessor threads. The loader uses a native signal-mask guard around
plan reception, application and Confirm, then restores its previous mask.
These Linux contracts inform the implementation; the Server transaction does
not independently attest that earlier native exec event.

The shared installer stages all owned inputs at descriptors at least 3 and
validates the full plan before any `dup2`. This accommodates received rights
that temporarily occupy formerly closed standard slots. It retires incoming
aliases before installation, then the loader verifies the closed-slot complement
and current flags before Confirm. Returned rights are consumed or closed on
every path. A refusal after installation starts is terminal to the replacement
loader; it cannot resume the predecessor image with a partial plan.

The optional-reply generator accepts only canonical absent fields or dense
present descriptor indices. It validates the complete bounded reply before
transferring ownership, and failure replies carry no rights. Confirm must return
no further plan and the exact admitted runtime-root bytes.

This increment does not repair closed slots with null descriptors. It does not
reset tracers, task rights or exception observers, and it does not authorize a
restricted credential transition. Ordinary guest credentials, supplementary
groups, saved-ID rules, sticky taint and observer behavior are preserved. The
existing restricted `ExecAdmission` refusal remains in force.

## Local validation and evidence

| Scope | Result |
| --- | --- |
| Process policy, plan and confirmation controls | 84 passed, including the final transport-refinement rerun |
| Existing exec-attempt lifecycle regression | 165 checks, 0 failures |
| Native supervisor transport | 33 passed after the final lifetime refinement |
| Bounded wire controls | 463 passed |
| Native reply/constructor controls | 57 passed |
| RPC generator controls | 26 passed |
| Actual loader transition controls | 65 passed |
| Existing initial-image controls | 32 passed |
| Native descriptor application controls | 44 passed |
| Actual XNU exec caller controls | 154 passed |
| Python native observation/channel controls | 10 passed |
| Existing memory-owner compatibility controls | 4 passed |
| Ordinary receipt controls | 3 passed |
| Production Server target | Initial and final incremental builds passed |
| Actual initial Mach-O harness translation unit | Compiled successfully with production flags; not linked or run |

The Process baseline passed 55 phase controls and 165 lifecycle checks before
the changes. The expanded phase fixture uses real native message credentials,
separate Admit/Confirm exchanges, actual descriptor duplicates, shared status
flag checks and pipe EOF after final plan retirement. Its local self-memory
owner models a completed capture; it does not execute a native replacement or
qualify restricted startup.

All failed first attempts remain retained. Existing protocol, generator and
native fixtures initially contained stale matched-version or descriptor-count
expectations; those expectations were updated without weakening the tested
contracts. The new Process fixture initially accessed a private attachment field
directly; its compile failure is preserved and the control now uses the existing
friend fixture. The final passing results are distinct from those attempts.

Process evidence is under
`repos/darling/validation/ordinary-standard-disposition/`, including
`process-receipt.json`, both baseline logs, `process-phase-attempt1.log`,
`process-phase-attempt2.log` and `exec-attempts-final.log`. Consolidated evidence
uses `validation/post-exec-standard-plan/` for transport, wire, generator,
production Server and harness compilation, its `native/` subdirectory for the
loader/XNU controls, and `validation/ordinary-standard-plan/python/` for the
Python checks. Component receipts retain exact commands and source hashes.
Final refinement results are in `transport-final.log`, `process-phase-final.log`
and `native-server-final.log` under the consolidated directory. The successful
harness compile is recorded by `initial-harness-attempt1.json` and its log.
Its unchanged source SHA-256 is
`9cbf450ccfe5fa7875cea926fa2a909ada9069d3750556da8eb6868de61b7e94`.

No full guest-core link, harness link, guest execution, hosted CI or VM run was
performed for this increment. Dot's newer
[run 48801677219](https://github.com/burdettadam/darling/actions/runs/48801677219),
job 150041069306, passed signed, unsigned-refusal, tampered-refusal and ordinary
replacement cases at root `1c39b2f9a71f417876d9d92c22a28c19b6b893d2`,
Server `190830bca9c9a03bd14e9dbbbe2a004f7af13ec0`, and
XNU `88f5f634e3cef71205f17a7313cd0538e4063538`. Its full provider log and
terminal metadata are preserved in recovery. That observation-only cohort
precedes this preserve/apply/Confirm transaction and does not qualify it.

Recovery verified the recorded source hashes and repeated the incremental
production Server build successfully. Loader controls (65 transition, 32 image,
44 standard descriptors) and 154 XNU caller controls passed again in the merged
checkout. Dot's later diagnostic projection originally expected a flat
observation; it now records separate bounded Admit and Confirm summaries, keeps
legacy support, and exposes missing or malformed phases without inferring
success. Local controls exercise the actual embedded workflow summary with
large reports and confirm that private detail stays out of the projection.

## Provenance and implementation pointers

The native behavior follows public Linux interface documentation:

- [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): successful exec, descriptor-table unsharing, thread replacement and CLOEXEC handling.
- [dup(2)](https://man7.org/linux/man-pages/man2/dup.2.html): duplicated open descriptions, shared status/offset state and atomic destination replacement.
- [sigprocmask(2)](https://man7.org/linux/man-pages/man2/sigprocmask.2.html): native signal-mask operations and the separate kernel ABI.

Existing project mechanisms supply the implementation: Server
`src/process.cpp` (`Process::execStartup` and completion gates),
`internal-include/darlingserver/exec-standard-plan.hpp`, the existing
`exec-standard-descriptors.hpp` classifier, `retained-image-memory.cpp`,
`native-standard-descriptors.h` and RPC generator; root
`src/startup/mldr/mldr.c`; XNU's existing `process/execve.c`; and the existing
Composefs supervisor and initial-Mach-O fixtures. No restricted source,
application-specific exception or new public syscall contract informed this
change.

## Remaining gates

Independent native-exec event attestation and the required observer transition
remain separate work. Authoritative restricted slot disposition, including any
closed-slot null repair, must join that complete policy before executable
privileges can be considered. Exact-cohort guest validation is still required.
Selected native fork additionally needs authenticated child birth and its own
memory and replacement-channel owners. Unchanged sudo/plugin behavior and
delivery acceptance remain later gates; the historical 9/10/5 ledger is not
altered by these local controls.

The preceding LATEST is preserved exactly in
[supervisor observation history](CHECKPOINT-HISTORY-THROUGH-SUPERVISOR-OBSERVATION.md).
The [current checkpoint](LATEST-CHECKPOINT.md) keeps the qualification scopes and
publication constraints separate. No upstream PR or production activation follows.
