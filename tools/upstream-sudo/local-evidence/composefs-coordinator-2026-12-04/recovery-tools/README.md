# Offline Composefs coordinator evidence recovery

These tools preserve the reviewed recovery procedure for the protected Composefs
startup checkpoint. They read an already downloaded, decoded UTF-8 job log and
its workflow metadata, recover the original evidence bytes, and verify them
against explicitly selected local Git objects. They do not fetch logs or Git
objects, change source files or refs, build or run native programs, mount
filesystems, or publish anything.

| File | Purpose |
| --- | --- |
| `verify-composefs-coordinator.py` | Replay entry point; extraction, frozen validation, cross-layer checks, and compact verification. |
| `recover-composefs-attempt3.py` | Original-byte log extractor. Its historical filename does not select or constrain a workflow attempt. |
| `verify-startup-recovery.py` | Reconstruct exact root/server source blobs and import validators only from those frozen copies. |
| `selfcheck-coordinator-recovery.py` | Synthetic recovery controls; no native execution or real-run qualification. |

Keep these files together: the driver resolves both helpers relative to its own
location, independently of the caller's working directory. Use Python 3 with
`-I -B`. `/usr/bin/git` must support `--no-lazy-fetch`; Git reads also disable
optional locking and replacement objects. Missing local objects cause refusal.
See the [Git command documentation](https://git-scm.com/docs/git.html).

## Inputs

Supply a local Darling checkout with the root commit and the matching
`src/external/darlingserver` submodule commit already available. Both source IDs
must be **full 40-character lowercase hexadecimal commit IDs** from the reviewed
run. Do not substitute moving branches, abbreviated IDs, or the current worktree
contents. The root commit's server gitlink and every inventoried source blob are
checked before frozen validators are imported.

Two separate files are required:

- `--raw-log`: the complete decoded job log, retaining its evidence groups and
  CI test summaries. A ZIP archive, API envelope, or truncated excerpt is not a
  decoded log.
- `--workflow`: the preserved metadata JSON for that exact run and job. It must
  include `format: 1`, `repository`, `workflow`, `head_branch`, `head_sha`,
  `head_tree`, `server_commit`, `server_tree`, `run_id`, `run_attempt`, `status`,
  `conclusion`, and the one native job in `jobs` with its ID, name, status,
  conclusion, and step results. The metadata identifies
  `burdettadam/darling`, workflow `Composefs authority on Linux 7.3`, branch
  `test/sudo-composefs-authority-linux73`, and job
  `linux73_composefs_authority`.

The tools do not create missing workflow facts or retrieve missing inputs.
A build failure before the required native evidence groups exist cannot produce
a complete native recovery verification.

## Replay

In the commands below, set `coordinator_tools` to this directory; `checkout` to
the local repository; `decoded_log` and `workflow_metadata` to the two preserved
input files; `root_commit` and `server_commit` to the reviewed full source IDs;
and `recovery_work` and `recovered_evidence` to separate fresh output directories.
Choose a work directory outside the source checkout. The evidence directory may
be the intended checkpoint destination.

Extract first when an early native-failure summary is useful. Test-count arguments
are deliberately unnecessary for this stage:

```sh
python3 -I -B "$coordinator_tools/verify-composefs-coordinator.py" \
  --stage extract \
  --raw-log "$decoded_log" --workflow "$workflow_metadata" \
  --checkout "$checkout" \
  --root-commit "$root_commit" --server-commit "$server_commit" \
  --work "$recovery_work" --evidence "$recovered_evidence"
```

Then verify those same inputs and extracted bytes. Set each `reviewed_*` count
from the exact run's reviewed tests; do not use an earlier checkpoint's counts:

```sh
python3 -I -B "$coordinator_tools/verify-composefs-coordinator.py" \
  --stage verify \
  --raw-log "$decoded_log" --workflow "$workflow_metadata" \
  --checkout "$checkout" \
  --root-commit "$root_commit" --server-commit "$server_commit" \
  --work "$recovery_work" --evidence "$recovered_evidence" \
  --expected-vm-tests "$reviewed_vm_tests" \
  --expected-startup-tests "$reviewed_startup_tests" \
  --expected-dependency-tests "$reviewed_dependency_tests" \
  --expected-source-fd-tests "$reviewed_source_fd_tests" \
  --expected-coordinator-checks "$reviewed_coordinator_checks"
```

`--stage all` performs extraction and verification once, using fresh output
directories and the same full arguments. VM, startup, and coordinator counts are
mandatory for verification; dependency and source-FD counts remain overridable
with their reviewed defaults of 11 and 19. Successful recovery of a failed native
run retains `runtime_outcome: failed`; it does not turn failed components into
passes or qualify production startup or unchanged sudo.

The driver places exact source copies under `--work/frozen-source` and passes
that explicit path to the freezer. No checkout-parent directory convention or
abbreviated-commit directory name is used. Matching existing frozen files may be
reused; mismatched files are refused. Extraction requires fresh output directories,
and an existing different `verification.json` is refused. Preserve prior output
directories and use a fresh pair when changing inputs, source IDs, or tool versions.

The final evidence retains 11 original compact files plus `verification.json`.
The verification binds the raw log hash, workflow/source tuple, seven guest
transport files, source inventories, helper identity, component outcomes,
cleanup, qualification flags, CI counts, and the three recovery tools' hashes.
The full raw log, native binaries, and frozen source copies remain outside that
compact evidence set; retain the two input files separately if later replay is
required.

## Synthetic selfcheck

```sh
python3 -I -B "$coordinator_tools/selfcheck-coordinator-recovery.py"
```

This checks CI-count enforcement, permitted prerequisite skips, unsafe evidence
path refusals, and image/GC subject binding. It writes
`verify-composefs-coordinator-selfcheck.json` beside the tools. That receipt
explicitly records that no native execution, log fetch, or future run validation
occurred.
