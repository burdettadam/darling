# Composefs investigation evidence

This directory preserves evidence for the isolated Composefs comparison against
the existing Linux 7.3 plain-EROFS control. The source entry point is
[`composefs-backing/README.md`](../../composefs-backing/README.md).
Read the [results and architecture report](../../COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
for the decision, measurements and next join.

## Native attempt

The first attempt passed at root
`8a1dc9e1269e57ef82175270bcb02c698be31890`:
[run 47369252062](https://github.com/burdettadam/darling/actions/runs/47369252062),
job `145167379569`. Host, guest and native status are `completed`; all five
native gates are true, `candidate_status` is `supported`, and
`adoption_eligible` is true for this isolated profile. The actual kernel is
`7.3.7-070307-generic`. All ten wider qualification fields remain false in
preparation, host, guest, native and namespace receipts.

`attempt-1/` contains the actual host/preparation/build/input receipts, source
and tool inventories, and all seven exact guest output files. Each guest file
matches the host transport's byte count and SHA-256. The native receipt is
125,355 bytes, with SHA-256
`bdf319833941f2254e6c472a6ab8b93629695e424622eef94a12873a1b2471c0`.
The seven-file recovery includes empty native stderr. The only discarded display
byte was the workflow's added newline, selected by the recorded hash/length.

- [verification.json](attempt-1/verification.json) binds every preserved output
  and the decoded job log.
- [provenance-review.json](attempt-1/provenance-review.json) reconciles the exact
  tested commit, all 32 source inputs, build/runtime identities, statuses,
  source/tool stability, transport and arithmetic.
- [independent-review.json](attempt-1/independent-review.json) separately checks
  the underlying actor, FID, GC, integrity, confinement and cleanup observations.
- [native.json](attempt-1/guest/native.json) is the unmodified native result.

The executed helper's SHA-256 is
`d77ef13534c8f5b2629d46bff0b77bab963680f35430082edf86153aab93bd26`.
The source digest is
`a87ae03cbebb16243120dfc993c918f83db33ee30322ea4dfaf1b7cdefebba80`.
The production server and original EROFS controls were unchanged.

`job.log.gz.b64` preserves the GitHub connector's complete decoded job log as
UTF-8, compressed with gzip timestamp zero. It does not claim to preserve an
unavailable original binary HTTP payload. Recover it with:

```python
import base64, gzip
from pathlib import Path
encoded = Path("attempt-1/job.log.gz.b64").read_bytes()
Path("attempt-1-job.log").write_bytes(gzip.decompress(base64.b64decode(encoded)))
```

The decoded log is 876,557 bytes. Command stdout/stderr, Cargo metadata,
preparation logs and the serial tail are retained in its named
`composefs-linux73/...` groups. Compact command stdout inside `native.json` is
deduplicated only against an exact structured copy in that same receipt; each
replacement retains the original stdout byte count, hash and JSON location.

The actual results establish a per-image identity profile and an attached
mount's live-GC contract. Mount IDs and opaque FIDs repeated across distinct
images; the next Darling binding must include validated image/policy and
volume/generation identities. Guest mode-zero declarations were preserved
separately but were not enforced by a Darling authority in this experiment.

## Local preparation

`local/rust/` records the actual locked release build, seven focused CLI/profile
and refusal checks, the executable and dependency identities, and runtime
dependency inspection. The pinned upstream implementation is composefs-rs
v0.10.1, commit `9e20e108876790b34500e24607a76ff2e5377fc5`. The portable Rust
1.100.1 distribution selection and verified download hashes are under
`local/toolchain/`.

`local/python/` records nine focused fixture/trace/refusal/evidence tests, the
actual helper profile through the Python wrapper, the ordinary-user root-required
refusal, and a conservative synthetic receipt-size estimate. The estimate is a
transport check, not a native observation.

`local/vm/` records 21 VM-wrapper controls, including executing the actual helper
through eight separately copied runtime files: the loader and seven libraries.
The raw control label says "loader and eight linked libraries"; its count is a
wording error, clarified by the actual `local/rust/ldd.log` inventory. The local protected
library-owner refusal is preserved separately. This environment's libraries
are not owned by native root, so the privileged handoff correctly refuses them;
the guard was retained for the GitHub runner. Cargo's multiply linked ordinary
build output is read stably and copied to a fresh single-link handoff file.

`local/source-inventory.json` binds the 32 native input sources immediately
before publication. The focused Python tests and their source hashes are
recorded separately. Independent source review found no remaining concrete
blocker before the first native attempt.

These local checks do not establish the native results; those come from the
separate actual VM attempt above. No result here promotes production backing,
writable semantics, Darwin exec or unchanged upstream sudo.

## Publication

`publication/source-1/` preserves the completed bounded source publication's
plan and remote commit receipt. Its branch update and readback are complete;
do not replay that plan. The test branch remains at the exact tested source.
The subsequent results checkpoint adds documentation and evidence outside the
32 frozen native inputs.
