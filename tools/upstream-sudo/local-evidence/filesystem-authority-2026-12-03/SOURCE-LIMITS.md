# Evidence scope and source history

This bundle preserves ordinary development-component evidence only. It contains
text logs, receipts, source snapshots and hashes. It contains no native binaries,
build trees, mounted fixtures, guest/package qualification or production
activation result.

- `unpublished-account-draft/` preserves the exact early accounting source and
  its 0/2 versus corrected 2/2 production-body control. These are explicitly
  synthetic-key accounting controls and an unpublished draft, not a Git baseline.
- `pre-path-bound-candidate/` preserves the exact eleven-file reviewed candidate,
  its manifest and its original 174-control evidence before the path correction.
- `path-bound-correction/` preserves the same new native control against that
  candidate (9/30) and the correction (30/30), then complete ordinary and
  ASan/UBSan 204-control runs with before/after source hashes.
- `sanitized-controls.log` and its archived copy preserve the unavailable
  LeakSanitizer observation. Successful ASan/UBSan runs use `detect_leaks=0`;
  no leak-scan success is claimed.
- `registration/` contains actual CMake configure/build/inventory/CTest output
  for exactly four registered tests run once. `collector-note.json` explains
  the corrected parsing of CTest's changed success-summary wording; the tests
  themselves passed and were not rerun for that receipt correction.
- `registration/frozen-files.json` is the final fourteen-file server manifest.
  The reviewed production/control source is unchanged; only permitted
  documentation/receipt additions and two test registrations followed review.

The original source-bound receipts retain their original scratch paths and
command arguments as historical evidence. Current server files are identified
by complete relative paths and SHA-256 values in the final manifest. Parent
repository publication and any later composition validation are separate.

The corrected hosted managed-volume discriminator remains 25/27 with both
symlink-nlink metadata failures required. This component's logical namespace
accounting does not waive or replace either native requirement.
