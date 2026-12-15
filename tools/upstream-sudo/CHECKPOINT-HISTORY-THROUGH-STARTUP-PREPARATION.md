# Latest sudo development checkpoint

**Standard-descriptor observation and immutable admission requirements are
implemented and locally validated. Restricted startup remains inactive.
Unchanged upstream sudo remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run.
Production switches remain OFF.**

Read the [current increment report](RESTRICTED-STARTUP-PREPARATION-2026-12-10.md)
for implementation, exact validation scope and remaining gates. The preceding
LATEST is preserved exactly in [ordinary replacement history](CHECKPOINT-HISTORY-THROUGH-ORDINARY-REPLACEMENT.md).
All earlier histories remain unchanged.

## Source and branches

Use **`work/sudo-managed-exec`** on the user forks. This root checkpoint descends
from `cb91038173d0c0be1cb51930eae67297ffce6647`; verify the live root and gitlinks
before continuing and preserve unrelated work.

| Component fork under `burdettadam` | Root-pinned commit |
| --- | --- |
| darlingserver | `2fa6666c7296915b598bef65f8686f949b3a09e6` |
| darling-xnu | `8286a0b85a984b3cdc6f497d63f9d498049545ed` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

Private exec protocol **5** and startup contract **2** form a matched cohort.
Version mismatches are rejected. The sealed environment format remains ENV1.

## Current increment

XNU Bind and mldr Admit capture standard-slot presence and per-alias CLOEXEC.
Server uses its existing Process tables and blocking lane to classify available
references, then retains immutable, attempt-owned Bind and Admit observations.
Phase publication and completion revalidate the appropriate owner and image.
These observations are not native-slot authority and do not restrict ordinary
replacement solely because a slot is closed or unknown.

Immutable admission requirements preserve ordinary credentials/taint/observer
behavior. Future trusted set-ID requirements for observer reset and authoritative
slots explicitly remain unsupported. The shared RPC generator handles bounded
optional request descriptors; transport sizing and queue capacity use existing
ownership and cleanup mechanisms.

The final production Server build and focused admission, lifecycle, descriptor,
RPC, queue, loader and XNU controls pass. The report lists exact counts and
limitations. Failed attempts remain evidence. No full guest-core build, actual
selected Bind RPC, restricted startup or sudo qualification is claimed for this
cohort. No new hosted CI/VM run was dispatched.

## Qualification ledger

| Scope | Current state |
| --- | --- |
| Current protocol/source cohort | Focused host controls and production Server build passed. Guest validation pending. |
| Prior bounded ordinary replacement | Passed in [run 48684239372](https://github.com/burdettadam/darling/actions/runs/48684239372), job 149642713258, at root `2f610fba0ca9b76748e15c4b5ef58c8e211bcd75`. Exact old-source result only. |
| Restricted startup / executable privileges | Requirements recorded; not activated or qualified. |
| Selected native fork / child execution | Dormant installer exists; native lifecycle remains gated. |
| Broad managed exec / unchanged sudo and plugins / production | Not qualified; sudo 9/10/5 and production OFF unchanged. |

Next: authoritative standard-slot disposition and selected null-device authority;
observer retirement/reset before credential changes; exact-cohort guest checks;
selected native birth with separate child-memory and replacement-channel
ownership; unchanged sudo/plugins acceptance. Reuse existing registries, tables,
preparation, capture, startup and fixture mechanisms.

## Recovery and constraints

The local workspace has been restored from the published forks. The root,
Server and XNU checkouts are the active cohort; inspect other historical
worktrees before using them. Prior terminal CI evidence, including run 9's
success and runs 6–8 failures, has been recovered. Current local receipts and
publication manifests accompany the recovery checkpoint. Its own latest index
and source-ref manifest identify the saved version; old v27 source notes are
historical and must not be treated as current.

Follow [bounded publication](CHECKPOINT-PUBLICATION.md): verify parents and trees,
retain receipts, publish dependencies before gitlinks, update with the expected
head lease and verify readback. This increment uses `[skip ci]` commits and local
validation. The previous run-specific CI approval is not recurring permission.

Use only the user's forks. Keep old test branches, `integration/sudo-replacement`,
PR #2831's branch and protected-runtime unchanged. No upstream PRs or private
findings disclosure. Preserve failed evidence and unrelated work. Explicit
installation guest UID/GID/mode remains authoritative. No paid infrastructure,
caches, artifact uploads or CI identity overrides. Follow existing layering,
clean-room and provenance rules; keep transfers bounded.
