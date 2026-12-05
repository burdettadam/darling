# Initial Mach-O and guest shared-memory result

[Run 47501638776](https://github.com/burdettadam/darling/actions/runs/47501638776),
attempt 1, job `145616771581`, completed successfully. The original 46,822,039-byte
job log was fetched once successfully, then recovered without another hosted run.
Its SHA-256 is
`ec1810d0403c05d3442ab01e5c84916cd632901cd56d2e6c20b710f2f03544b9`.

| Component | Executed commit |
| --- | --- |
| Root | `1b4c9af3c257840072ab0eaf3c92b25ddd612860` |
| Server | `64388d5dbba57438e75cb25397245da0fefca998` |
| XNU | `2c536a0321dc5a6cbb997212bccdaee1666d585c` |

The signed case produced the expected root guest credential line and passed
zero-filled shared views, requested alignment, forward/reverse shared writes,
mapping release and named-entry port release. Unsigned and tampered cases were
refused without either guest output line. Each case completed the required
startup, signing, lifetime, GC and cleanup observations.

`verification.json` is the unchanged successful receipt from the executed
`initial-macho/recover.py`. Its SHA-256 is
`b8f5f70ec4f1497f6f155566202e98673f454347eb8b85289e28f0bad69db7dc`.
The verifier independently rehashed 9,455 native source entries and bound
847 actual compiled project inputs. The separately recorded core build covers
171 repositories, 361,869 source entries and 8,648 compiled project inputs.
Those core records are hash-bound observations; the verifier explicitly does
not claim independent rehashing of every core blob, reproduced binaries or
preserved executable bytes.

## Bounded publication and complete recovery

`publication.json` records every extracted original's size and SHA-256, the
retained original receipts, the complete archive identity and the retention
scope. `guest/native.json.gz.b64` losslessly preserves the exact native receipt:
base64-decode its single line, then gzip-decompress and verify the original
size/hash in the publication index. The other retained receipts are unchanged.

The 40,264,381-byte core inventory and 2,014,128-byte native build inventory are
not duplicated in this source commit. Their complete original bytes remain in
the GitHub job log and the saved
`Darling_Initial_MachO_Evidence_2026-12-05.zip` archive. The archive contains that
full log, exact workflow metadata, successful verification receipt, member
hashes and recovery instructions. Its raw log includes all transported evidence
groups, including both inventories. This keeps recovery independent of job-log
retention without another large upload through chat or source history.

Run the pinned recovery script against the archived log and metadata, with
fresh work/evidence directories and the exact root/Server commits above. Source
blobs must be materialized before the verifier runs: it deliberately disables
lazy Git fetching. The native dependencies include the pinned upstream
bootstrap_cmds and libpthread commits as well as XNU and Server. No build or
guest execution is needed to repeat this recovery.

The first local recovery attempts refused missing promised blobs and absent
native source dependencies. Materializing the exact required objects resolved
those input-availability failures; no verifier condition or runtime receipt was
changed. Original failed hosted attempts 1–3 remain in their existing directories.

## Qualification limits

This result qualifies the bounded initial Mach-O/shared-memory profile.
Public managed file routing, general app installation, launchd, fork/exec
inheritance, managed exec and unchanged upstream sudo remain unqualified.
The historical broader guest ledger stays 9 passed / 10 failed / 5 not run.

Provenance: existing project-owned source, production build graph and runtime,
actual hosted execution and the exact source-pinned recovery validators. No
restricted Apple source or Apple binary inspection was used.
