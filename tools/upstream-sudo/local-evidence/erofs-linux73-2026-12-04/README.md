# Linux 7.3 EROFS investigation evidence

4 December 2026, America/Denver. The complete final workflow passed. These
receipts qualify only the fixed native comparison described in the
[results report](../../EROFS-LINUX73-RESULTS-2026-12-04.md); unchanged upstream
sudo remains **NOT_QUALIFIED**.

| Attempt | Tested source | Run / job | Workflow / native |
| --- | --- | --- | --- |
| [1](attempt-1/report.json) | `0d7091e8b7ee8b492b8ce0db78b78a146d4b87a6` | [47317694671](https://github.com/burdettadam/darling/actions/runs/47317694671) / `144988826593` | Failed before VM preparation; native not launched. |
| [2](attempt-2/report.json) | `3dfb720d459a9b390d83e58a430fb35590d5c7d4` | [47318035059](https://github.com/burdettadam/darling/actions/runs/47318035059) / `144990011759` | Workflow failed on guest result-file mode; native passed. |
| [3](attempt-3/report.json) | `042f41aaa3efb138af79e00f5f6c2186aa96f6be` | [47318980355](https://github.com/burdettadam/darling/actions/runs/47318980355) / `144993237889` | Workflow, preparation, host, guest and native all passed. |

The first failure was incomplete ordinary host inspection of Ubuntu's split
image/modules packages. It occurred after both signed manifests and all three
committed download hashes were verified. The second failure was inherited
umask `0000`: native stdout/stderr were created as `0666` in the private output
directory, and the guest wrapper rejected their file modes after native
completion. The corrected launch creates them as `0600` and restores the
inherited mask. The original native probe and its fixture policy did not change.

## Final receipts

- [Host report](attempt-3/report.json): source, invocation and tool bindings;
  KVM configuration; actual guest kernel; exact extracted-file hashes; host
  mount stability; base/kernel/initramfs/config stability; QEMU exit/reaping.
- [Preparation report](attempt-3/prepare-report.json): pinned artifacts,
  required configuration, authenticated package commands and inventory,
  artifact hashes, staging-root removal and normal unmounts.
- [Guest report](attempt-3/guest/guest-report.json): actual uname and ext4 mount,
  kernel artifact provenance, source/tool stability, native output hashes and
  cleanup observations.
- [Native result](attempt-3/guest/native.json): original comparison, directory
  controls, source-FD EROFS mount, four actor cases, sibling denials, FIDs,
  mappings/execution, remount identity and cleanup.
- [Input contract](attempt-3/guest-input.json), [host source inventory](attempt-3/sources-before.json),
  [guest source inventory](attempt-3/guest/sources-before.json), and their
  after inventories preserve the separate eleven-file native and seven-file
  VM recipe maps. Every hash matches its exact tested Git commit.
- [Retrieval reconciliation](attempt-3/retrieval.json) and
  [independent verification](verification.json) record the evidence checks.

The final native stdout is **34,354 bytes**, SHA-256
`179ce93bc09eeeef20c23f05c21866664c16a6c2f3ed0e6a95fdfc726fab5caa`.
Native stderr is empty. Both hashes match the host and guest receipts. All seven
extracted guest files match their host transport sizes/hashes. Final host and
guest source/tool inventories agree before/after; their respective cleanup
observations passed. All ten wider qualification fields remain false.

Attempt 2's exact native stdout also reconciles with its guest and transport
hashes. Its host stability fields were never reached and remained at initial
values. Its host `native_launched=false` was likewise an incomplete diagnostic
after the failed validation, rather than evidence that native execution did not
occur. The separate guest and native receipts preserve the actual execution.

## Complete logs and recovery

Each attempt includes the retrieved job log in `job.log.gz.b64`, plus
`workflow-run.json`, `retrieval.json` and the available compact receipts.
`commands.json` records the host command arguments, bounded output hashes,
deadlines, statuses and process reaping. Full host-command and preparation logs
are retained in the compressed job log under `erofs-linux73/...` groups; they
are not duplicated as dozens of repository files.

To decode a log without executing it:

```python
import base64
import gzip
from pathlib import Path

path = Path("attempt-3/job.log.gz.b64")
raw = gzip.decompress(base64.b64decode(path.read_bytes()))
print(raw.decode("utf-8"), end="")
```

`retrieval.json` records the uncompressed retrieved-log byte count/hash and
each recovered group's byte count/hash. Group recovery removes GitHub's line
timestamp prefixes and exactly the one newline added by the preservation step.
Nine curl progress stderr streams per attempt have different hashes after
GitHub's carriage-return rendering; each mismatch is recorded. The key
verification output, preparation logs and exact native/structured outputs are
separately reconciled. No missing or masked text was guessed or rebuilt.

Only the bounded serial-console tail was printed by the workflow. The host
report records the full console's size/hash; that hash cannot be recomputed
from the retained tail. The passing result relies on the independently
extracted and reconciled disk receipts, not on the console tail.

The disposable raw disk was journal-replayed offline as an ordinary user
before extraction. That does not qualify full filesystem consistency,
power-loss recovery, production admission, guest authorization or continuous
integrity. No VM/kernel/rootfs binary is stored in this evidence directory.

## Local and review scope

Local checks covered Python/JSON/workflow/shell syntax, actual ordinary-user
refusals before launching privileged work, daemon-free public-key
inspection/conversion, ordinary command lifetime/output handling, and the
observed umask regression including restoration on launch error. A replay of
the actual failed attempt-2 receipt confirmed the improved host diagnostic
still refused the failed guest result. None of those local checks is presented
as a privileged native execution.

Independent review covered boot integration, source/input bindings, preparation
cleanup, independent process deadlines, fixed offline extraction and the final
actual native/host/guest receipts. The only hosted executions for this Linux
7.3 continuation are the three attempts above. No further native job was run
after the complete pass; subsequent changes are documentation and evidence.
