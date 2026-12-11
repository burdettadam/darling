# Latest sudo development checkpoint

**An optional ordinary standard-descriptor plan now connects selected Admit,
trusted loader installation, independent Confirm observation and exec completion.
Focused local controls pass, the production Server builds, and the actual initial
harness translation unit compiles. Restricted startup remains inactive. Unchanged upstream sudo
remains NOT_QUALIFIED: 9 passed / 10 failed / 5 not run. Production switches
remain OFF.**

Read the [current increment report](ORDINARY-STANDARD-PLAN-2026-12-11.md) for the
implementation, exact validation scope and remaining gates. The preceding LATEST
is preserved byte-for-byte in
[supervisor observation history](CHECKPOINT-HISTORY-THROUGH-SUPERVISOR-OBSERVATION.md).
Earlier checkpoint histories are unchanged.

## Source and branches

Use **`work/sudo-managed-exec`** on the user's forks. This root checkpoint
descends directly from `c78647f7bbc97b62c07e176d4c20eeebcb52de6e`. It recovers
the unfinished ordinary plan from the earlier v30 workspace and preserves Dot's
three intervening commits. Dependency commits and trees below are published
and readback-verified. Verify the final root and gitlinks before continuing.

| Component fork under `burdettadam` | Published dependency commit |
| --- | --- |
| darlingserver | `5abcdb3fb892dd009f71305d1a469899603b3b9f` |
| darling-xnu | `96b5c80398cfea7bf3055ef350c2bbe5cfdf0393` |
| darling-dyld, unchanged | `ed99f0760749bc4eaadf92b3af58ee90db5ea0a9` |
| darling-Libc, unchanged | `ce064518c001bd6ed28266b86ce5465cd3aeb83c` |

The matched private exec protocol is **6** and startup contract is **3**. Existing
RPC 162 gains optional owned plan replies and Confirm phase 3. The sealed
**ENV1** layout, memory formats **1/2**, memory capture count and image sequence
are unchanged. Supervisor format **3** keeps its **40-byte request / 160-byte
response** and separate Admit/Confirm phase receipts. No public Darwin API is
added.

## Current increment

A second explicit trusted startup option, which requires supervisor observation,
enables ordinary preservation. Admit compares received kernel objects with the
independent supervisor sample and existing Process table, then retains those
exact received references in one immutable attempt-owned plan. It returns a
three-slot open mask and private owned duplicates. Closed slots stay closed;
unknown native objects and post-exec CLOEXEC aliases are refused only in this
opted mode. Default ordinary behavior remains unchanged.

The native loader guards the receive/install/Confirm interval with its native
signal mask. It stages all incoming references above slots 0/1/2, validates the
complete plan and uses the existing installer. Confirm obtains a distinct
supervisor sample and must match the same source, environment, runtime root,
plan and slot observations. Completion requires the accepted confirmation before
its existing ordinary credential commit. Descriptor references retire with the
attempt outside Process/task locks. Only accepted phase repeats are idempotent;
failed or expired unpublished observations are not resampled.

This completes an ordinary preservation transaction. It does not independently
attest the native exec event, establish observer retirement or authorize
restricted startup. Authoritative restricted disposition and null repair remain
separate gates. Existing guest credentials, taint, observer behavior and selected
native-fork refusal are preserved.

Local results include **84 Process controls, 165 lifecycle checks,
33 native transport controls,
463 wire controls, 57 constructor controls, 26 generator controls,
65 loader controls, 32 initial-image controls, 44 descriptor controls,
154 XNU caller controls, 10 Python native/channel controls,
4 memory compatibility controls and 3 receipt controls**. The final transport
and Process reruns and incremental production Server build passed. The actual
harness translation-unit compile also passed. No full core link, harness link,
guest run or hosted CI run is claimed for this new transaction.
The recovered loader and XNU controls passed again after integration. Dot's
bounded log projection now retains distinct Admit and Confirm summaries while
keeping the historical flat observation format; its focused local controls pass.
Failed first attempts remain retained with their corrected fixture expectations.

## Qualification ledger

| Scope | Current state |
| --- | --- |
| Current cohort | Focused local controls, production Server build and actual harness translation-unit compile passed. Exact-cohort guest validation remains separate. |
| Latest observation-only guest baseline | Dot's [run 48801677219](https://github.com/burdettadam/darling/actions/runs/48801677219), job 150041069306, passed all four cases at root `1c39b2f9a71f417876d9d92c22a28c19b6b893d2`, Server `190830bca9c9a03bd14e9dbbbe2a004f7af13ec0` and XNU `88f5f634e3cef71205f17a7313cd0538e4063538`. This precedes the preserve/apply/Confirm transaction. |
| Restricted startup / executable privileges | Ordinary preserve/apply/Confirm implemented; independent native-exec attestation, observer transition and authoritative restricted disposition remain gated. |
| Restricted standard-slot repair | Trusted null resource and shared installer exist; this increment preserves existing slots and does not fill closed slots. |
| Selected native fork / child execution | Dormant installer exists; authenticated native birth and child-owned memory/channel lifetime remain gated. |
| Broad managed exec / unchanged sudo and plugins / production | Not qualified; historical sudo 9/10/5 and production OFF unchanged. |

Next: independent native-exec event binding and observer transition; complete
restricted slot disposition; exact-cohort guest checks; selected child lifecycle;
unchanged sudo/plugins and delivery acceptance. Reuse existing registries,
source preparation, captures, descriptor tables and transaction owners.

## Recovery and constraints

Recovery retains the failed and successful local receipts with source-reference
manifests. Read `CURRENT-RECOVERY-v31.md`, identified by the ZIP comment,
first, then verify its root and component pins. The v30
`CURRENT-RECOVERY-v30.md`, v29 `CURRENT-RECOVERY.md` and earlier recovery entries
remain historical records. Restore repository sources from their pinned forks;
receipts and references do not replace the source cohort.

Follow [bounded publication](CHECKPOINT-PUBLICATION.md): verify parents and trees,
publish dependencies before gitlinks, update with the expected head lease and
verify readback. This increment has local validation only. Prior run-specific CI
approval is not recurring permission.

Use only the user's forks. Keep old test branches, `integration/sudo-replacement`,
PR #2831's branch and protected-runtime unchanged. No upstream PRs or private
findings disclosure. Preserve failed evidence and unrelated work. Explicit
installation guest UID/GID/mode remains authoritative. No paid infrastructure,
caches, artifact uploads or CI identity overrides. Follow existing layering,
clean-room and provenance rules; keep transfers bounded.
