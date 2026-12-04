# Native EROFS investigation evidence

4 December 2026, America/Denver. See the
[results and development decision](../../EROFS-BACKING-RESULTS-2026-12-04.md).

**Overall result: native comparison blocked, both hosted workflows failed.**
The image producer/checker and two directory controls completed. The diagnostic
run proved that the approved runner rejected direct EROFS source-FD input
before mounting. No EROFS runtime or guest qualification is claimed.

The [final verification record](verification.json) checks recovered log bytes,
all extracted groups, exact committed source bindings and the explicit result
limits. Its attempt-1 hash caveat remains separate from the reconciled
diagnostic receipt.

| Attempt | Source | Run | Job |
| --- | --- | --- | --- |
| [Initial](attempt-1/retrieval.json) | `7f023225c3f5a2f0c0a66202259ca3bb1eb162e6` | [47302942957](https://github.com/burdettadam/darling/actions/runs/47302942957) | `144938744134` |
| [Diagnostic](attempt-2/retrieval.json) | `ce979c8b2045280715424b7e2c823fb409e74aff` | [47304125564](https://github.com/burdettadam/darling/actions/runs/47304125564) | `144942697537` |

Each attempt preserves its ordinary controller report, native receipt, before
and after source/tool inventories, compiler and native stderr/stdout files,
retrieval observations and complete retrieved job log. Logs are stored as
`job.log.gz.b64`: decode base64 and decompress gzip to obtain the retrieved
UTF-8 log. The uncompressed log hash is in `retrieval.json`. Compression uses
mtime zero and does not change or reconstruct any retrieved content.

## Diagnostic result

Read [native.json](attempt-2/native.json) and [report.json](attempt-2/report.json).
`comparison.mount_refusal` records:

- Stage: `fsconfig-set-source-fd`.
- Primary errno: `EINVAL` / 22.
- Kernel context message: `e Non-string source`.
- Diagnostic queue drained to `ENODATA`; its errno is separate from the
  mount refusal.

[tools-before.json](attempt-2/tools-before.json) identifies kernel
`7.0.0-1020-azure`, erofs-utils package `1.9.1-1` and the observed boot-config
digest/options, including `CONFIG_EROFS_FS_BACKED_BY_FILE=y`. It also records
the exact tool binary digests. The local continuation independently checked
all eleven source hashes against the recorded Git commit. Native stdout and
stderr match the controller's SHA-256 values exactly.

The private control's lazy open returned `EACCES` while a preopened file read
passed. The projection completed lazy reads, mappings, inert native exec,
ten-path/nine-group FID partition and reopen checks, sibling denials and
descriptor retirement. Both directory controls used actual UID/GID 1001,
zero active capabilities and `no_new_privileges=1`. The capability bounding
set remained nonzero. The projection's `read_only_backing` is false.

The wrong-digest check refused at the common gate before mounting. Both runs
removed the private fixture, reaped children and the namespace, and left
outer mount state unchanged. Only `private` and `projection` cases exist.
No mounted EROFS, EROFS root-write refusal or remount observation was reached.

All wider qualification fields are false. Source and tool inventories are
equal before and after; no alternate mount profile or identity fallback ran.

## Initial receipt limitation

The [initial retrieval record](attempt-1/retrieval.json) explains one log
transport redaction in an unrelated literal OCI authentication example from
`mkfs.erofs --help`. The fixture used no OCI endpoint or authentication. The
retrieved native JSON is valid and preserved without guessing the masked
text, but its whole-output hash does not match the original controller hash.
The initial attempt's structured observations can be read; they are not
presented as a byte-reconciled native receipt.

The diagnostic source limits formatter-help reporting to byte counts, hashes
and the worker-option lines that the fixture actually consumes. The later
receipt is independently reconciled. It does not erase the earlier failed
attempt or its retrieval caveat.

## Local preparation

The `local` directory contains:

- `preparation.json`: actual inert payload compilation, ordinary execution,
  inherited-descriptor refusal, and the initial controller refusal. Its source
  hashes identify the earlier preparation scope.
- `fixture-envelope.json`: the actual complete-image-envelope CLI over the
  expanded ordinary-owned fixture; no native publication or mount occurred.
- `final-controls.json`: Python AST checks and actual ordinary launch refusals
  for the initial hosted implementation.
- `diagnostic-controls.json`: AST and actual ordinary native refusal at the
  diagnostic implementation.

These are preparation controls, not substitute mounted execution. No local
privileged success was manufactured. Compiled binaries and temporary image
files are not part of this evidence checkpoint.
