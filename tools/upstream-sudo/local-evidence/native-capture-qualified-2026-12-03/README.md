# Actual native capture/drop qualification — 3 December 2026

**The fixed native capture/drop component passed. Unchanged upstream sudo
remains NOT_QUALIFIED.**

## Exact execution

| Input | Observed value |
| --- | --- |
| Root source | `7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6` |
| Root tree | `cc6e86837dc10ac804743176dba0a0021e7ce1ac` |
| Server source | `6cf95cf0b66e6ffee2af93402a830cd52e6af8b0` |
| Run | [47283509707, attempt 1](https://github.com/burdettadam/darling/actions/runs/47283509707) |
| Job | `capture_transition`, `144874532007`, success |
| Workflow scope | Public `burdettadam/darling`, `test/sudo-native-capture`, `ci-approval`, `ubuntu-26.04` |
| Compiler | `/usr/bin/clang++`, resolved binary `/usr/lib/llvm-21/bin/clang`, Ubuntu Clang 21.1.8 |
| Consumer SHA-256 | `2537d050ffad1796db65cf34d8512d8b4d09d927bdf5c448f8d237b5dd8f5242` |

All capture job steps passed. The older `publisher` and `fid_identity` jobs
skipped. The workflow used no caches or artifact uploads, and it did not build
or launch a complete Darling guest. The first attempt's linker failure is
preserved separately in [driver evidence](../native-capture-driver-2026-12-03/README.md).

## What the actual execution established

The production publisher created a protected, unselected six-entry generation.
The production `captureAndDrop` factory captured it and permanently dropped the
child to ordinary native identity. The root parent independently observed real,
effective, saved and filesystem UIDs/GIDs all equal to 1001, supplementary group
exactly 1001, and zero effective, permitted, inheritable and ambient capabilities.

The production-linked consumer passed its actual checks for non-dumpability,
restored nonempty signal mask, bound generation ID/digest, retained regular/
hardlink/private-config reads, unchanged output on an oversized read refusal,
ordinary pathname denial, and refusal to reacquire native root. It retained
23 additional descriptors, verified close-on-exec and retired them all. A
second actual child with the wrong independent digest exited 71 and emitted
`Cannot complete protected generation startup: Stale file handle`.

The publication remained unchanged, both children were reaped and the owned
root fixture was removed. `fs.suid_dumpable` was 2 before and after, while the
child's actual dumpability was 0. `no_new_privileges` was 0; the result does not
claim a new process-wide exec admission policy.

## Evidence integrity and limits

`report.json`, `native.json`, `sources-before.json` and `sources-after.json` are
extracted from their named original log groups, with timestamp prefixes removed.
`build.log` and `native.stderr` were empty. `ordinary-refusal.log` comes from the
earlier ordinary control in the same run; its then-current text correctly says
native success had not yet been tested.

`run.json` and `jobs.json` retain the GitHub API readback. `validation.json`
records a separate consistency check: all 60 observed source hashes match exact
committed Git blobs, before/after maps agree with controller/native receipts,
the invocation and consumer digest agree, and every broader qualification field
remains false. An independent reviewer repeated the receipt/source comparison
without rerunning any test.

`job.log.gz.b64` preserves the complete original GitHub job log as deterministic
gzip wrapped in base64. Decoding and decompression restore 89,413 bytes, SHA-256
`21d4e409e6a7ca3ec70400d1627d0387e3337d6f5d0c130f4d7b709cbe4aadd6`.

This qualifies the protected publication/capture/drop/retained-read/retirement
component on the observed host and fixed input. It does not establish trusted
startup selection, real runtime mount binding, filesystem authority activation,
full-image descriptor capacity, arbitrary signal-handler discipline, native
fork/exec delivery, authenticated guest routing, independent guest saved IDs,
sudo/PAM/policy/PTY acceptance, package lifecycle, migration or power-loss recovery.
