# Process pathname and resource metadata continuation — 3 December 2026

**The recovered upload is published, the Process pathname component is
published, and the six-family resource implementation is independently
reviewed. The sudo replacement remains NOT_QUALIFIED.** This report records
the recovered work and the new bounded component checks. Normal-image and
guest observations remain tied to their own source tuples.

## Publication recovery

The interrupted root candidate was local `2effebe9cffea0ccbe00191fbfe8bd3e90f050b8`,
with parent `c91f648f8e7427407c8f36ced06da10fe126c350`. Its publication plan
contained 1,478 changed files in 176 JSON batches totaling 72,176,902 bytes.
The saved journal had completed 136 batches. Most transfer volume was retained
development evidence, not new production implementation.

The remaining batches were resumed from the recorded partial tree. The final
remote tree exactly matches the frozen candidate:
`31ff5ef196da041d4e3a6b05ad8ddc7554cf8181`. Root commit
[`e45e7d9926521fafac71371f3d42b189257b99c7`](https://github.com/burdettadam/darling/commit/e45e7d9926521fafac71371f3d42b189257b99c7)
is published on `work/sudo-metadata-exec-batch`; the expected-parent update and
remote readback succeeded. Local branch metadata was aligned to that identical
tree without modifying the subsequent uncommitted resource work.

The screenshot establishes a conversation-length interruption, not a GitHub
payload rejection. Recovery also observed a separate command-output ceiling:
a 1,099,095-byte payload was truncated after 1,048,576 output bytes, invalidating
its JSON. Reading it as bounded 100,000-character transport segments and
reassembling the payload in tool orchestration resolved that limit. This did
not split or change the repository file. Final Git tree equality verified the
complete transfer.

For continuation, keep source and full logs in files. Read immutable prepared
payloads into orchestration variables without printing them; use bounded reads
for large files. Save the next batch and returned tree after every successful
upload, verify the final expected tree, create the commit, and update the ref
with its expected parent. Verify the ref afterward. A fresh conversation can
resume from these receipts without replaying code through chat.

The new [preparation helper](prepare-checkpoint-publication.py) also reuses
blobs already present in the published parent and sends each new blob's
contents once before referring to it from additional paths. It replays every
plan into a private Git index and requires the exact candidate tree before
writing a resumable payload set. Preparing the same recovered candidate reduced
serialized payload volume from 72,176,902 to 61,012,818 bytes. This is a transport
optimization; the repository contents and retained evidence are identical.

The [publication receipts](local-evidence/pathname-resource-composition-2026-12-03/publication/recovery-method.json)
retain the exact observations. Direct Git reads work in this environment;
the dry-run push lacked username authentication. The connected GitHub tools
provided the authorized write path. No GitHub payload-size rejection was
observed.

## Process pathname component

Server commit
[`b29c2f45acc64e306f4753814829a24d3c818f01`](https://github.com/burdettadam/darlingserver/commit/b29c2f45acc64e306f4753814829a24d3c818f01)
adds the recovered Process-owned pathname and retained-handle methods. They
delegate to the existing resolver and authority for status, readlink, access,
metadata changes, truncate and namespace changes. Link and rename select both
directory anchors within one Process/Thread/current-credential admission.
Absolute operands independently ignore their directory argument. Namespace-only
creation consumes no Process handle-table entry.

The completed tests distinguish real-ID access, current supplementary groups,
explicit final-link handling, retained writable grants, pathname permission
checks, unchanged shared offsets, revision accounting, read-only refusal and
admitted operations that finish after close or exec checkout. No second
permission engine or rollback of completed native effects was introduced.

| Observation | Result |
| --- | --- |
| Unmodified recovered draft, old controls | 146/146 passed |
| Completed ordinary pathname controls | 214/214 passed; source stable |
| ASan and UBSan controls | 214/214 passed; source stable; leak detection disabled |
| Deliberately separate two-anchor admissions | 212/214; the two expected coherent-admission assertions fail |
| Actual production-header compilation | `process-filesystem.cpp` passed |
| Independent review | Five frozen file hashes verified; no required correction |

The [component receipt](local-evidence/pathname-resource-composition-2026-12-03/process-pathname/completion.json)
binds source hashes and scope. Ordinary, sanitizer and negative-control logs,
source manifests, the negative-control patch and production compile receipt
are preserved. They qualify this host component and translation unit, not
guest execution or the linked server as a complete replacement.

## Explicit resource declarations

One common root CMake wrapper and verifier author the following fixed,
source-bound installation families through their existing producers:

| Family | New declared paths |
| --- | ---: |
| Vim runtime and related resources | 2,017 |
| zsh shared functions and help | 1,259 |
| libc locale data | 1,683 |
| curl manuals | 497 |
| groff static resources | 405 |
| file magic and manuals | 325 |
| **Total** | **6,186** |

The normal installation additionally gains three explicit shared manual
directories through its existing core owner, bringing this unit to **6,189
new declarations**.

Guest UID/GID are explicitly `0:0`. Directories use `0755`, data files `0644`
and literal links `0777`. Eleven named groff scripts explicitly use `0755`.
Native ownership and permissions do not select these policies. The existing
component choices, copied bytes and links remain unchanged, including Vim's
inherited component and the locale/file executable-selection conditions.

Nine focused methods pass using actual unchanged producer install clauses.
The private fixture has 6,195 entries including nine existing parents, and
checks component-only installation, preserved native output, changed-source
refusal and its completed envelope. The exact predecessor's integration hooks
produce five expected missing-declaration assertions, with zero setup errors:
6,186 overall, 1,683 core, 1,259 system, 2,017 Vim and 1,227 CLI.

A subsequent comparison against the real installed namespace found that
`usr/share/man/man3`, `man5` and `man7` lacked production owners. The initial
fixture had supplied them itself and therefore did not expose the gap. The
existing core directory owner in `src/launchd/CMakeLists.txt` now installs and
declares them as `0:0/0755`. The root fourteen-directory list is unchanged.
The corrected fixture consumes that actual owner and contains **6,199**
entries, including thirteen shared directories. Its nine methods and all
**71 declaration methods** pass, with seventeen scoped input files unchanged.
The exact earlier owner plus current resource code fails its complete-image
configuration on the missing explicit `man3` ancestor. That expected failure
is preserved. Independent review verified the corrected thirteen-file freeze
and identified no further required change.

The initial prepared file-magic family exceeded the draft's 2 MiB source bound:
its pinned database contains 6,649,560 bytes. That failure and source are
retained. The corrected verifier separates the 2 MiB inventory bound from an
8 MiB individual-source bound, with exact declared sizes and hashes and a
64 MiB total per family. Whole-image capacity is unchanged. Independent review
verified all eleven frozen files, all six commit/tree pins and every producer
mapping without a required correction.

The [policy](../install/resource-family-metadata.md) explains the contracts and
limits. The [frozen file receipt](local-evidence/pathname-resource-composition-2026-12-03/resource-metadata/freeze-manifest.json)
and compact evidence retain complete failures and summaries. Routine successful
installation logs are explicitly labeled excerpts with full raw-output hashes,
byte counts and retained local paths. They are not represented as complete logs.

## Composition and remaining gates

The resource driver is registered in CTest, the focused metadata profile and
the acceptance ledger. The focused runner binds the real resource producer
inputs and removes test-only source/evidence overrides. Before the shared
manual-owner amendment, the combined cohort passed **57/57** drivers with
**10,122 unchanged scoped input files**. The owner correction then passed the
affected resource and declaration drivers described above; the earlier cohort
is retained at its own exact source hashes. Normal installation is a separate
measurement.

The last completed full normal CLI installation remains the earlier
`c91f648`/`e71d4d8` tuple with 678 authored paths out of 11,847. Published
terminfo/MIG policy projected 3,451 authored paths. This new batch projects
9,640 including the shared-parent correction; an exact-source normal stage must measure that number and report any
duplicate, missing or mismatched declarations.

Process lifecycle integration, actual native fork/exec boundaries, admitted
production image construction and public XNU/RPC routing remain separate
gates. No current host result supplies guest saved-ID qualification, PAM,
sudo policy/command/PTY qualification or complete delivery acceptance. The
historical independent guest result remains candidate18: **9 passed / 10
failed / 5 not run — NOT_QUALIFIED**.

All work stays on the user's forks. The protected integration ref and PR #2831
branch are unchanged. The separately held libkqueue and native StackPool units
were not reopened. No hosted workflow, paid infrastructure, Actions cache or
artifact upload was used in this continuation.

Provenance: public Darling producer rules, fixed public resource inventories,
existing filesystem contracts and the public API/standards cited in the
component documentation. No restricted Apple implementation or binary
inspection was used. Implementation, recovery, review and verification were
AI-assisted.
