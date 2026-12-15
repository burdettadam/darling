# Recover one actual native Server continuation

`recover-server.py` verifies a completed decoded Actions job log for authority
input format 4. It preserves the six existing component joins and sixteen
startup lifecycle cases, then verifies the separately bound native Server
build and continuation. Format 3 continues to use `recover-selection.py`.
Neither recovery driver fetches logs, builds code, executes a native fixture,
mounts a filesystem, modifies a Git repository or publishes evidence.

## Read the managed-exec returning diagnostic

The returning profile exports the format-15 initial result separately from
the excerpt of the native report. From this directory, read one decoded
job log stored outside the repository.

```sh
python3 -I -B read-returning-result.py --raw-log /private/job.log
```

The reader prints the reported status of each case, the last recognized
returning marker if recorded, and the size and SHA-256 of the canonical
result. It checks a single complete diagnostic group, the 48 KiB limit,
the header and the five case names in order. The reported statuses are
claims from the log. A successful read establishes no guest or sudo
qualification.

- `marker_source` identifies the actor diagnostic or the saved replacement
  output. The actor may have seen a marker before rejecting a later record.
  When the actor marker is absent, the reader accepts only an exact ordered
  prefix of the returning output. An unknown explicit marker stays unknown.
- `case_errors` and `cleanup_errors` list the cases with each error field.
  The same case can appear in both. Error text stays private.
- `returning_retirement` reports the returning case's child, namespace and
  fixture cleanup flags. Missing or nonboolean fields appear as `null`.
  A reported `DONE` marker does not establish successful cleanup.
- Add `--check-sizes` when the log also contains one complete
  `Initial Mach-O case summaries` group. The reader checks the report
  reference, profile, transport limits and each case's name, status and
  canonical size against the export. `receipt_sizes` reports case sizes
  and bytes left under the 48 KiB initial and 250 KiB namespace limits.
  Only the pre-parent size counts toward the namespace limit. A missing
  parent observation leaves that measurement and its remaining bytes
  `null`. Without `--native-report` the namespace sizes are claims from
  the log. With it, the reader recomputes both namespace measurements.
  A size mismatch stops the read before writing an output file.
- If the namespace supervisor refuses an oversized report, its failure
  message gives the original namespace size and component sizes. When
  startup regrouping ran, `smallest_attempt_bytes` gives the smallest
  verified namespace size tried, including the other components. With
  `--check-sizes`, the reader reports the excess over 256000 bytes when
  the workflow records a missing authority result and one complete failed
  native report. A supplied `--native-report` must match the logged bytes.
  The command still fails and writes no result. These measurements cannot
  recover missing case data or qualify a run.
- On Linux, add `--check-stages` for a separate `returning_checks` summary.
  This uses the existing format-15 fixture validators on saved records.
  It starts no actor. The order is `bind`, `bind_sent`, `cancelled`,
  `native_return`, then `retry`. Bind and cancellation require their
  saved guest markers. The native return needs an ordered syscall pair
  reporting E2BIG. The retry must agree with the native observations,
  including the new attempt and later generation.
- A `matched` entry means the records agree for that check. A `missing`
  entry identifies an absent stage record. Malformed or conflicting
  evidence gives `inconsistent`. After the first gap, later entries say
  `not_checked`. Read these alongside the reported status and cleanup
  flags. A late failure can retain five matching records. The exit code
  still reports whether the diagnostic could be read.
- Add `--native-report /private/native.json` only with the complete original
  file. The reader checks its size and SHA-256 against the header and compares
  its initial result with the export. Without this file,
  `native_report_matched` stays false.
- Add `--output /private/initial-result.json` to preserve the exact result in
  a new file. The reader refuses to overwrite a file. Keep the result private.
- Missing, unavailable, duplicated or truncated groups fail. An excerpt
  cannot reconstruct a missing result. The two hashes in a log alone cannot
  establish its provenance.

## Verify a native Server continuation

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/recover-server.py \
  --raw-log /absolute/recovery/run-RUN-job-JOB.log \
  --workflow /absolute/recovery/workflow.json \
  --checkout /absolute/darling \
  --root-commit FULL_EXECUTED_ROOT_COMMIT \
  --server-commit FULL_EXECUTED_SERVER_COMMIT \
  --work /absolute/recovery/server-attempt-1 \
  --evidence /absolute/evidence/server-attempt-1 \
  --expected-vm-tests 27 \
  --expected-startup-tests 48 \
  --expected-server-tests 14 \
  --expected-build-tests 27 \
  --expected-coordinator-checks 71 \
  --expected-startup-filesystem-checks 18
```

The counts above identify the reviewed milestone's suites. Supply the counts
actually reviewed for the executed commit; the driver has no implicit defaults
for these six options. Existing dependency and source-FD counts default to 11
and 19 and can be supplied explicitly. The exact CI order is VM, startup,
Server contract, native build, dependency, source-FD, coordinator assertions,
then startup-filesystem assertions. The original source-FD allowance for one
observed optional strace/ptrace prerequisite skip remains explicit in the
verification output. The other Python suites must report no skips.

Work and evidence directories must be absent or empty on extraction. The
default `--stage all` extracts and verifies once. `--stage extract` preserves
the original bytes first; `--stage verify` verifies those bytes without
repeating extraction. Verification refuses a differing existing output instead
of replacing an earlier result.

## Original evidence remains unchanged

The driver imports the existing selection recovery and historical pure helpers
without modifying them. The historical extractor still reconstructs and
reconciles exactly seven guest output files:

- `guest-report.json`
- `native.json`
- `native.stderr`
- `sources-before.json`
- `sources-after.json`
- `tools-before.json`
- `tools-after.json`

Source/tool inventories retain the existing exact-byte deduplication. The
format-4 source receipts still contain root source files plus the authority
source binding; the optional Server build is bound in the invocation and report
fields instead of adding another transported guest output.

Three additional host log groups are preserved as original files:

- `server-startup/build-inventory.json`
- `server-startup/build-receipt.json`
- `server-startup/runtime.json`

Verification compares each of these files with both its extracted work copy
and the actual corresponding log group. The compact invocation binding must
match its byte count and SHA-256. Full build inventory JSON is bounded at
16 MiB, the compact build receipt at 16 KiB, and the runtime manifest at 1 MiB.
The original canonical bytes are never reformatted to fit a log or publication
limit. A separate lossless publication representation, if necessary, must
reassemble those exact bytes and preserve their original digest; that is not
permission to truncate the inventory or omit its source entries.

The format-4 host-group parser recognizes one timestamp prefix at the start of
a log line, optionally preceded by a single UTF-8 byte-order mark from an
Actions log chunk. It removes only that transport prefix. A mark inside the
payload, repeated prefixes, malformed separators and non-ASCII host payloads
are refused. No payload whitespace is trimmed and no JSON is reserialized.

The historical extractor still reads the original raw log and reconciles the
seven guest outputs. Before host build groups are promoted, the format-4 parser
reconstructs their bytes independently and checks all three original byte-count
and SHA-256 bindings in `guest-input.json`. If the historical extractor retained
chunk framing in a host group, that fresh work copy is preserved under
`work/historical-build-groups/` before the verified bytes are written to the
normal work and evidence paths. The raw log, its extraction identity and all
previous failed recovery directories remain unchanged. Verification repeats
the independent parse and exact-byte comparisons.

## Exact source and native build closure

The requested root and server commits must match the workflow metadata, actual
Git trees and root's server gitlink. The driver reconstructs only the declared
root/server validator inputs from those Git objects, checking every SHA-256.
The reconstructed format-4 VM, lifecycle, source-FD, selector, dependency and
Server validators then validate the receipts. Current working files are never
substituted for executed source bytes.

The full native build inventory has a separate, larger source closure. Its
builder declares the root build support, native adapter and required SDK include
trees, plus complete Darling server, bootstrap commands, XNU and libpthread
repository trees. Recovery verifies the frozen builder's exact declared closure
contract and enumerates those trees from the selected commits. The bootstrap,
XNU and libpthread commits must match the exact root gitlinks; all five recorded
tree IDs must match their Git objects.

Git source names permit a literal `@`, as required by the six tracked
`osfmk/console/art/ProgressBar*@2x.png` filenames in the pinned XNU tree.
This allowance applies only when enumerating Git source objects. Generated
and frozen validator paths retain their existing grammar. All relative names
remain bounded and reject absolute paths, empty components, `.` and `..`,
whitespace, control characters and backslashes.

Every declared regular file is checked against its Git blob's byte count and
SHA-256. Every declared symlink is checked against the tracked target string and
digest. Missing unused files, additional files, changed file kinds, substituted
symlink targets and coherent but foreign source maps are refused. Git blobs are
read in bounded batches and are not materialized as executable build inputs.

The actual compiler-input map must be a matching subset of that complete
source map and include the real Server, Process, Thread, startup join, production
main, fixture, generated-client hook, duct-tape and native bootstrap inputs.
The builder records resolved project header inputs separately from the tracked
SDK symlink map, so an unbound external header cannot become a project input.
Recovery also requires the generated RPC files, MIG tool, generated configuration
and signal header, compiler command inventory and native target/link metadata.

For an executed frozen Server validator that declares read-only transport,
recovery additionally requires its complete native transport observation record
and the compiled Process implementation, dispatch, Message, inert-pipe, lease
and protocol headers. Missing observations or source inputs refuse qualification.
Older frozen validators retain their original startup-only scope; their receipts
cannot acquire the new native transport qualification merely by being recovered
with a newer driver. Public Darwin descriptor ABI and fork/exec inheritance stay
outside this native qualification.

The preserved receipt and compact binding must agree on source counts, full
inventory hash, source digest, runtime manifest, actual production and fixture
binary identities, and built-versus-packaged stages. The configuration must
build exactly `darlingserver` and `server-startup-test` from the pinned adapter
with native Clang and the explicit inactive credential-token option. The build
receipt must state that it uses no replacement stubs and has not executed or
qualified a guest runtime.

The runtime manifest retains both binaries' `ldd` observation hashes. Every
declared native Server library, including the dynamic loader, must be present
with the same identity in the actual VM runtime payload's inventory. System
headers, build tools and generated files remain separately identified and
bounded; they do not acquire Git-source provenance.

These are **hash-bound build observations**. Binary files, system headers and
generated build-file bytes are not included in the recovered evidence and are
not reproduced by this driver. The host producer rehashes them before and after
the VM invocation. Offline recovery verifies that recorded chain and the exact
Git source closure; it does not claim a reproducible build or recover missing
binary bytes.

## Native Server proof and retained qualification limits

The existing frozen startup validator checks all sixteen lifecycle cases,
including the stronger selected owner and original-child pidfd fields. Its
compact detail table is validated and expanded only for inspection; original
`guest/native.json` bytes remain unchanged.

The additional compact proof lives at
`native.authority.server_startup`. The frozen
`server.validate_result(proof, binding)` verifies actual Server construction
and loop observations, generated check-in and credential RPCs, kernel Process
authentication, actual registered Process/Thread objects, selected-origin and
pidfd observations, internal Process reads/open descriptions, permission
denials, repeated check-in state, child and registry retirement, supervisor
teardown, mount lifetime and cleanup. The executed fixture and its original
build receipt must match the host's compact binding.

Recovery independently matches the Server case's selector generation and
manifest to the outer policy-A selection, the helper to the invocation, and
the image/GC lock observations to the selected image digest. The original six
outcomes remain unchanged; `server_startup_joined` is a separate format-4 flag
checked across host, guest, native and namespace reports.

A valid failed run remains failed. A partial failed Server proof cannot retain
its join or expand any frozen qualification flag. A successful recovery only
means the preserved evidence passed its exact validators. The final
`verification.json` reports native Server continuation separately from all
broader limitations: no launchd execution, no Mach-O guest execution, no public
Darwin filesystem syscall route, no production main execution and no sudo
qualification. Production `darlingserver` is built and its identity recorded;
the native fixture executes the shared production Server code with its own
bounded supervisor.

## Focused offline controls

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-server-recovery.py
```

These controls use temporary Git repositories and deliberately invented JSON.
They test exact commit/tree/gitlink/blob and symlink binding; coherent source
substitutions; the pinned XNU image names with synthetic contents; unchanged
path and generated-input refusals; omitted conservative inputs; compiler and
generated-input escape refusal; binary and runtime identity; immutable original log-group extraction;
anchored chunk framing, payload-tamper refusal and preserved historical work copies;
all seven unchanged guest outputs through the actual historical extractor;
independent policy/GC joins; failure preservation; duplicate JSON keys; and the
six Python/two C++ CI summaries. They run no compiler, native fixture or guest,
and their model acceptance is not native execution evidence.
