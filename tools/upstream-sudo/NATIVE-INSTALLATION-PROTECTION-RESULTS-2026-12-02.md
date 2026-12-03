# Native installation-input control — 2 December 2026

**PASS for the bounded native control.** Ordinary native readers loaded the
production protected declaration snapshot from a real Root-style kernel
overlay setup, identified held members using the exact snapshot token, rejected
the required unsafe inputs, and completed verified cleanup. This result does
not activate guest owners, set-ID execution or sudo replacement.

## Exact execution

| Item | Value |
| --- | --- |
| Executed root commit | `11c9d069a30a6fcc364b5cbef4974bfd1331ff64` |
| Executed tree | `ac8171ef38b326f4bb491154dfb73c65357df0a9` |
| Compiled server component | `50b8925be31f7dd2c296d901dec188fa9a2a3028` |
| Root-pinned XNU component | `25f43c3bf5ae3bbc837f00470883e3bafe9e48b1`; not populated or built by this native workflow |
| Public-fork run / attempt | [47049643523, attempt 1](https://github.com/burdettadam/darling/actions/runs/47049643523) |
| Job | [144058025486](https://github.com/burdettadam/darling/actions/runs/47049643523/job/144058025486) |
| Runner / environment | `ubuntu-26.04` / existing `ci-approval` |
| Workflow record timestamps | 2 December, 23:23:19–23:23:53 MST; 34 seconds including dispatch/finalization |
| Kernel | `7.0.0-1020-azure`, x86_64 |
| Ordinary native reader | UID/GID `1001:1001` |
| Compiler | Ubuntu GCC `15.2.0-16ubuntu1` |
| CMake | Distribution `/usr/bin/cmake`, version `4.2.3` |
| Python | Distribution Python `3.14.4` |
| Executable SHA-256 | `902414d7c9a938d5dcf2dbf5b6bb7190ef8f044ab3e5a2e0f5f9fe27d8db66eb` |

The exact controller/probe and production source hashes, selected tools,
runtime library hashes, generated declaration inputs and executed command are
retained in the [report](native-installation-evidence/attempt-5-report.json),
[source inventory](native-installation-evidence/attempt-5-source-inventory.json)
and [tool inventory](native-installation-evidence/attempt-5-tool-inventory.json).
All 21 recorded source inputs match their published commits. Pre/post source,
tool, binary and runtime-library checks passed. This records execution inputs;
it does not claim a complete reproducible toolchain or hash every system header.

The workflow installed the existing Ubuntu CMake prerequisite with bounded apt
commands. It fetched only the pinned public server component and built the
small native fixture. It did not configure/build Darling, execute a guest, use
a cache or artifact-upload action, or start a full qualification workflow.

## Observed production boundaries

The fixed `/usr/lib` parent was native root-owned, mode `0755`, on the ext-family
filesystem identified by magic `0xef53`. A fresh fixed-name subtree held
root-owned lower/catalog inputs and an ordinary-owned upper/work pair. Actual
production overlay setup helpers supplied the held lower and merged references.
The ordinary children closed privileged setup descriptors, dropped native IDs
and capabilities, and called the production declaration loader.

| Control | Observed result |
| --- | --- |
| Actual kernel overlay and startup lower/merged capture | PASS |
| Protected manifest/catalog snapshot and five held declared objects | PASS |
| Explicit declared UID/GID/mode independent of native backing owner/mode | PASS within the positive snapshot control |
| Exact snapshot-token descriptor lookup; merged-overlay membership refused | PASS within the positive snapshot control |
| Root-owned final `1777` directory node, while strict traversal/root rules remain in force | PASS |
| Caller-owned catalog | Rejected with native `EPERM` |
| Caller-owned payload node | Rejected with native `EPERM` |
| Writable intermediate parent | Rejected with native `EPERM` |
| Writable lower root | Rejected with native `EPERM` |
| Writable catalog directory | Rejected with native `EPERM` |
| Declared child reached through a writable directory | Rejected with native `EPERM` |
| Conflicting declarations for the same held hard-linked object | Rejected with native `EINVAL` |
| Actual ID-mapped native mount | Detected and rejected with native `ENOTSUP` |
| FUSE-specific mounted fixture | NOT_RUN; no FUSE daemon was created |
| Every native child reaped | PASS |
| Normal unmounts, fixed-entry removal and subtree absence | PASS |
| Overall native control | PASS, exit status 0 |

There are 13 passing result receipts and one explicit not-run receipt. Some
receipts contain several assertions; this is not a claim of 13 independent
production features. The raw [native receipts](native-installation-evidence/attempt-5-native.jsonl)
and [decoded job log](native-installation-evidence/attempt-5.log) retain the
actual observations. Native stderr and the strict build log are empty.

## Earlier attempts remain separate

| Source | Run | Outcome |
| --- | --- | --- |
| `22e354ef` | [47044381461](https://github.com/burdettadam/darling/actions/runs/47044381461) | Hard-coded `/usr/bin/cmake` absent; build/native execution not run |
| `b4b633a1` | [47045438751](https://github.com/burdettadam/darling/actions/runs/47045438751) | Discovered `/usr/local/bin/cmake` failed native-file protection; build/native execution not run |
| `e1ec4393` | [47045883061](https://github.com/burdettadam/darling/actions/runs/47045883061) | Strict compilation rejected an unchecked pipe-read return; native execution not run |
| `e0f76d8b` | [47046407297](https://github.com/burdettadam/darling/actions/runs/47046407297) | Executable entered its private mount namespace, then refused the `/opt` parent prerequisite before fixture creation |
| `11c9d069` | [47049643523](https://github.com/burdettadam/darling/actions/runs/47049643523) | PASS for the native control above |

The changes selected the protected distribution tool, checked the namespace
release handshake, enabled fortified compilation and used a checked
system-library fixture parent. No production admission criterion or required
receipt was relaxed. The first four attempts are not positive observations.

## Integrity and limits

Report SHA-256:
`5b857a83fe514a7c0314c8685e02db4335e71c54e1dce6e0523fb11c1b88ec8d`.

Decoded job-log SHA-256 (52,058 UTF-8 bytes):
`d20324c92dcba7120263c637f76546603e0c8cc723273ae93b48be74f1ef6cba`.

Native receipt SHA-256:
`272c650af3a075beaeedb336dfd9c9652ffe6ce54c0c251f2960e68989519b70`.

The retained native stdout, stderr, producer log and build log hashes exactly
match the controller's report. The [evidence index](native-installation-evidence/index.json)
also covers earlier attempts and local compile/refusal controls.

All eight guest/runtime qualification flags remain false: guest execution,
guest ownership activation, set-ID execution, prefix migration, fork boundary,
credential transition, payload immutability and installation freshness.
The successful snapshot establishes capture-time protection on the measured
native backing. It does not establish an immutable installed payload generation,
merged-object provenance, upper creation receipts, copy-up/alias persistence,
host-export policy or coherent guest operation authorization.

The latest complete guest composition remains
[candidate 18](EIGHTEENTH-CANDIDATE-RESULTS.md), with 9 passed, 10 failed and
5 not-run gates: **NOT_QUALIFIED**. This successful native control supplies one
previously missing production observation; it does not rewrite that ledger.
