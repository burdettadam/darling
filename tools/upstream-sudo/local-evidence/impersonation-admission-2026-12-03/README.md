# Scoped impersonation evidence bundle

This bundle records server commit `5fe02e1f8ee25f76b2b8cd4d40672e728da06459`
(tree `80c37037b772410605085132cf8a663309d45817`). It packages existing evidence;
no tests were rerun during packaging.

- `component-receipt.json` preserves commands, source hashes, raw outputs,
  baseline classifications and the exact production correction patch.
- `logs/` contains all 35 original raw logs, including first failures and empty
  successful syntax logs; `commands/` contains the 29 original run records.
- `snapshots/final/` contains the 20 frozen files plus their declared source and
  control support, read from the published Git commit.
- `snapshots/pre-review/` contains all 20 exact unpublished candidate files.
- `snapshots/published-baseline/` contains the 18 sources declared by the baseline
  provenance receipt, each verified against published 24af Git objects.
- `support/` contains the two declared libsimple source dependencies and five
  generated text headers/sources used by the syntax environment. It contains no
  executable, native build directory, native StackPool follow-on or libkqueue work.
- `independent-review.json` records the completed read-only review result;
  `publication-receipt.json` records publication of the exact frozen 20 files.

Original command records retain their execution-time absolute paths. Snapshots
are evidence, not a complete checkout or a linked-server build. The server unit
can be reproduced from its published commit with the documented standalone
commands. The pre-review production correction patch is embedded in the receipt.

`SHA256-BYTES.json` indexes every other file in this bundle and the companion root
report, using repository-relative paths, byte counts and SHA256 digests. The
index excludes itself to avoid self-reference. Host component evidence does not
establish native server, guest, package or held-work qualification.
