# Bounded core inventory envelope controls

Initial run `47493627306` at root `a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c`
completed configuration, production compilation, installation, policy-caller
compilation, signing and mldr packaging. It then refused to write the canonical
core inventory because that file exceeded 64 MiB. The original failure and
executed source identities are preserved separately in `../native-attempt-3`.
That run did not record the exact oversized byte count and did not execute the
guest.

The repair retains the entire original inner inventory and all source, blob,
materialized-content and compiler-input bindings. New evidence uses canonical
JSON containing deterministic gzip encoded as canonical base64. Encoded evidence
remains bounded at 64 MiB, compressed bytes at 48 MiB, and decoded canonical JSON
at 256 MiB. Binding, staging, copying and log recovery retain the exact envelope
bytes. Semantic recovery uses the executed contract, including explicit support
for historical plain format-1 inventory evidence.

`controls-31.log` records all 31 controls passing, including a synthetic inventory
with 180,000 distinct source rows whose decoded size exceeds 64 MiB, exact
lossless roundtrip, envelope copying, historical binding, canonical JSON and
base64 checks, complete single-stream gzip validation, all size limits, and
verification that zlib receives a hard output limit. Exact compressed and decoded
sizes of that synthetic case were not logged; its bound assertions passed.

`controls-sparse.log` preserves the earlier 29-control attempt: codec cases
passed, but the frozen-source presence check found `mldr.c` absent from the
sparse checkout. Adding the existing `src/startup/mldr` directory resolved it.
No source-presence check was bypassed.

Final review made duplicate-key errors constant and added an isolated base64
pad-bit mutation of otherwise valid gzip. Both focused checks passed in
`controls-final-focused.log`. `test-record.json` records exact commands and
source hashes for the 31-control run and final focused run;
`final-review-adjustments.patch` reproduces the intervening source changes.

These are synthetic representation, payload and receipt controls. The repair
still requires a new complete source build and the guest execution gate. The
whole-job log and publication limits were not increased.
