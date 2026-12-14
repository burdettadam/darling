# Recover one installed-selector native run

`recover-selection.py` is an offline recovery driver for the six-component,
sixteen-case installed-selector profile. It fetches nothing, starts no native
process or mount, changes no Git repository, and publishes nothing. Supply the
one decoded Actions job log after completion and the compact workflow metadata
used by the preceding coordinator recovery.

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/recover-selection.py \
  --raw-log /absolute/recovery/run-RUN-job-JOB.log \
  --workflow /absolute/recovery/workflow.json \
  --checkout /absolute/darling \
  --root-commit FULL_EXECUTED_ROOT_COMMIT \
  --server-commit FULL_EXECUTED_SERVER_COMMIT \
  --work /absolute/recovery/selection-attempt-1 \
  --evidence /absolute/darling/tools/upstream-sudo/local-evidence/composefs-selection-2026-12-04/attempt-1 \
  --expected-vm-tests REVIEWED_VM_COUNT \
  --expected-startup-tests REVIEWED_STARTUP_COUNT \
  --expected-coordinator-checks REVIEWED_COORDINATOR_COUNT
```

The work and evidence directories must initially be absent or empty. The
default `--stage all` extracts and verifies once. `--stage extract` can preserve
the original bytes and report the initial outcome first; `--stage verify`
subsequently verifies those same bytes without repeating extraction. Exactly
four existing Python CI suite summaries are required, followed by the existing
coordinator assertion summary. Dependency and source-FD counts default to
11 and 19; change their explicit options only when reviewed suites change.
The VM, startup and coordinator counts have no implicit verification defaults.
Local authoring, selector and recovery tests are not additional CI summaries.

The driver reuses the unchanged extractor and pure workflow, CI, source-FD,
qualification and actor checks preserved under
`../local-evidence/composefs-coordinator-2026-12-04/recovery-tools`. It does not
modify those helpers or historical evidence. It replaces the old freezer's
whole workflow with a small exact-Git-source reconstruction step, because the
old workflow inspected GC details before expanding the new receipt format.

Every declared root/server source is read from the requested Git object and
checked against its recorded SHA-256. The root tree, server tree and exact
gitlink must match workflow metadata. Only those reconstructed sources supply
the native, guest, lifecycle, selector, dependency and source-FD validators.
The exact six outcome names and sixteen native case names must match; an older
five-join coordinator receipt is refused, not reevaluated with current code.

The original compact `guest/native.json` bytes remain unchanged. The frozen
`startup.expanded_details()` verifies the content digests, reference membership
and expansion bounds before the driver examines per-case selector and GC
details. Success requires all six component joins through host, guest, native
and namespace reports, all sixteen native lifecycle cases, actual authorer
publication and protected record observations, helper/image/launcher bindings,
each record's generation ID and manifest digest matched to the independent
outer policy-A selection (including the deliberate image-B capture refusal),
the exact negative native selector outcomes, strict source-FD controls, original
authority and sibling denials, cleanup and stable source/runtime inventories.
Broader qualifications and unchanged sudo admission remain false.

When delayed retirement fills the startup detail table and the aggregate
still exceeds its budget, the producer can store the remaining inline
command lists in `command_lists`. Only command lists move. Case status,
cleanup and qualification stay inline. The frozen decoder checks the
compressed list digest and restores each named list once in case order.
The compact receipt must fit 160 KiB both before and after restoring the
lists. The same flat table, reference and allocation checks then apply.

All seven transported guest outputs are compared with their original transport
lengths and hashes, both in the extracted work tree and the compact preserved
files. Identical inventories are deduplicated only under the original extractor's
byte-equality check. The verification records the full log hash, source counts,
build/helper identity, component results, preserved-file hashes and the exact
recovery-tool hashes. It does not claim to inspect binary bytes absent from the
retained evidence.

A native failure remains a native failure even when source/transport recovery
passes. A malformed or incomplete transport, missing source object, altered
receipt or incompatible profile refuses verification; the original log and
extracted data remain available. A generated verification file is never
overwritten with different contents. Full logs and reconstructed sources stay
in recovery scratch, and the compact original evidence plus verification can be
committed with the results. No Actions cache or artifact is required.

The small offline controls run with:

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-selection-recovery.py
```

They test older-profile refusal, replacement of the independent policy selection,
actual transported-file tampering, compact
failure-detail expansion and digest refusal, unsafe log paths, and preservation
of a previously generated failed result. They do not establish native execution
or verify an unexecuted future run.
