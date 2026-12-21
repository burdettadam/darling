# Latest sudo development checkpoint

**Checked native null-resource ownership, shared standard-descriptor
installation and private exec-carrier relocation are implemented. Focused host
controls, the production Server build and initial harness translation-unit
compile pass, together with focused inventory checks. Restricted startup remains
inactive. Unchanged upstream sudo remains NOT_QUALIFIED: 9 passed /
10 failed / 5 not run. Production switches remain OFF.**

Read the [current increment report](NATIVE-STANDARD-RESOURCES-2026-12-10.md) for
implementation, validation scope and remaining gates. The preceding LATEST is
preserved exactly in
[startup preparation history](CHECKPOINT-HISTORY-THROUGH-STARTUP-PREPARATION.md).
The earlier ordinary-replacement history and all other histories are unchanged.

## Source and branches

Use **`work/sudo-managed-exec`** on the user forks. This root checkpoint descends
from `b2fb897bc88b360aea43f48a0aee5b8e0e6686b3`. The published dependency trees
match the locally tested candidates; verify the final root and gitlinks before
continuing and preserve unrelated work.

| Component fork under `burdettadam` | Published dependency commit |
| --- | --- |
| darlingserver | `b777af13644abac9572015b83c7a12e75cecfd07` |
| darling-xnu | `88f5f634e3cef71205f17a7313cd0538e4063538` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

Private exec protocol **5**, startup contract **2** and sealed environment
format **ENV1** are unchanged. Version mismatches remain refused.

## Current increment

The explicit selected-startup producer captures a checked private native null
resource. Initial attachment transfers its ownership into the existing Process
filesystem state, outside the 256-entry handle/pipe table. Startup and guard
references retire through their existing lifetimes. Ordinary exec retains the
resource; the dormant fork installer refuses its propagation.

The existing startup pipe handoff now uses a shared native installer that
prepares and validates owned descriptors before applying their fixed-slot
mapping. XNU keeps its private exec carriers above standard slots and preserves
closed slots through checkout and returned native failure. The optional
ordinary harness uses the producer and binds its inputs through the existing
exact source inventory.

Native-null classification remains an observation. The installer executes an
authorized plan but supplies neither actual-slot authority nor native
descriptor-table quiescence. Restricted requirements, executable privileges and
selected native fork remain gated. Ordinary credentials, taint and observer
behavior are unchanged.

Completed local results are **34 descriptor, 19 startup, 14 installer,
133 coordinator and 154 actual XNU caller controls**, plus a successful production
Server build and an initial harness translation-unit compile with production
flags. Two native null-inventory and three existing ordinary receipt/profile
controls also pass. The harness was not linked or executed. No full guest-core
build, actual selected Bind RPC, current-cohort
guest execution or sudo qualification is claimed. No new hosted CI/VM run was
dispatched.

## Qualification ledger

| Scope | Current state |
| --- | --- |
| Current cohort | Focused host controls, production Server build, initial harness translation-unit compile and bounded inventory controls passed. Published dependency trees match the tested candidates; guest validation remains a separate gate. |
| Prior bounded ordinary replacement | Passed in [run 48684239372](https://github.com/burdettadam/darling/actions/runs/48684239372), job 149642713258, at root `2f610fba0ca9b76748e15c4b5ef58c8e211bcd75`. Exact old-source result only. |
| Restricted startup / executable privileges | Resource prerequisites advanced; not activated or qualified. |
| Selected native fork / child execution | Dormant installer exists; native lifecycle remains gated. |
| Broad managed exec / unchanged sudo and plugins / production | Not qualified; sudo 9/10/5 and production OFF unchanged. |

Next: independent standard-slot authority and serialized native disposition;
observer transition before credential changes; exact-cohort guest checks;
selected native birth with separate child-memory and replacement-channel
ownership; unchanged sudo/plugins and delivery acceptance. Reuse existing registries, tables,
preparation, capture, startup and fixture mechanisms.

## Recovery and constraints

The local workspace has been restored from the published forks. The root,
Server and XNU checkouts are the active cohort; inspect other historical
worktrees before using them. Prior terminal CI evidence, including run 9's
success and runs 6–8 failures, has been recovered. Current local receipts and
publication manifests accompany the recovery checkpoint. In the v29 archive,
read `CURRENT-RECOVERY.md` first; it supersedes the preserved historical
`RESUME.md` and `LATEST-RECOVERY.md` entry points. All v28 entries remain
unchanged. The current index and source-ref manifest identify the saved version;
older source notes are historical and must not be treated as current.

Follow [bounded publication](CHECKPOINT-PUBLICATION.md): verify parents and trees,
retain receipts, publish dependencies before gitlinks, update with the expected
head lease and verify readback. This increment has local validation only. The
previous run-specific CI approval is not recurring permission.

Use only the user's forks. Keep old test branches, `integration/sudo-replacement`,
PR #2831's branch and protected-runtime unchanged. No upstream PRs or private
findings disclosure. Preserve failed evidence and unrelated work. Explicit
installation guest UID/GID/mode remains authoritative. No paid infrastructure,
caches, artifact uploads or CI identity overrides. Follow existing layering,
clean-room and provenance rules; keep transfers bounded.
