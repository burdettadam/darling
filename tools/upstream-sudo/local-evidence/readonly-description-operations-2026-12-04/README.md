# Shared description operations: local evidence

This directory preserves the focused controls for the shared read-only
description operations and dormant XNU adapter. The separate actual native
Server/VM gate now passes in [native attempt 1](native-attempt-1/README.md).
Local logs retain their focused scope. No result qualifies public Darwin file
calls, production selection, guest execution or sudo.

`local-evidence.json` records original paths, byte counts and SHA-256 for all 23
copied logs and metadata files. The final Server and XNU source trees are pinned
there. Root control metadata independently records the exact working input
hashes before and after execution. Historical/intermediate logs retain their
own scope and are not relabeled as results for the final fixture.

## Results and preserved attempts

| Evidence | Scope and result |
| --- | --- |
| `descriptor-next-protocol-first.log` | One incorrect fixture expectation for a mismatched reply number; the existing communication-error behavior was retained |
| `descriptor-next-protocol-second.log` | Two missing-provider fixture failures because its implicit RPC socket was not configured; the client phase passed |
| `descriptor-next-protocol-third.log`, `descriptor-next-protocol-sanitized.log` | Intermediate complete passes with the earlier 13-check queue fixture |
| `descriptor-next-protocol-final.log`, `descriptor-next-protocol-final-sanitized.log` | Final normal and ASan/UBSan passes: 11 generator, 282 client, 4 missing-provider, 131 handler/reply, 24 queue and 24 ordering controls |
| `descriptor-next-legacy-rpc.log` | LeakSanitizer refused the executor's ptrace environment |
| `descriptor-next-legacy-rpc-no-lsan.log` | Existing RPC regression passed 148/148 with leak detection explicitly disabled |
| `readonly-descriptions-process-baseline.log` | Prior 314-control baseline passed |
| `readonly-descriptions-process-attempt1.log` | Intermediate 344-control Process suite passed |
| `readonly-descriptions-process-final.log` | Final Process/filesystem suite passed 346/346, including conservative FIFO classification |
| `readonly-descriptions-open-description-attempt1.log` | Existing open-description regression passed 218/218 |
| `adapter-host-sanitized.txt` | Preserved default LeakSanitizer environment refusal |
| `adapter-host-address-undefined.txt` | Actual production adapter passed 65 controls under ASan/UBSan; predates the final fixture-only FIFO expectation amendment |
| `adapter-host-final.txt` | Final adapter fixture passed 65/65 normally |
| `root-server-contract.log`, `root-server-recovery.log` | 14 receipt and 24 recovery tests passed with bound unchanged source bytes |
| `root-adapter-mapping-build.log` | Both new exact include-mapping tests passed; the full 29-test build suite is reserved for CI |

The adapter's initial strict compile used ordinary include paths for generated
headers and stopped on existing `always_inline`/unused-function diagnostics.
That first output was not saved to a standalone raw log; it remains a narrated
attempt in the adapter README and manifest, not a fabricated recovered artifact.
Generated/server headers now use system include paths while adapter diagnostics
remain strict. Production adapter/provider bytes did not change between the
instrumented pass and final normal fixture pass.

Independent review also corrected a native-fixture variable-name collision and
the build inventory's exact XNU include mapping before the combined build. These
were pre-execution corrections, not failed native CI runs.

## Reproduction

The adjacent protocol metadata contains exact commands and historical exits.
Run the Server controls from the matching Server checkout:

```sh
sh tests/run-readonly-filesystem-protocol.sh
ASAN_OPTIONS=detect_leaks=0 READONLY_PROTOCOL_SANITIZE=1 sh tests/run-readonly-filesystem-protocol.sh
DSERVER_IMAGE_PUBLISHER_ROOT=/absolute/darling sh tests/run-process-filesystem.sh
sh tests/run-open-file-description.sh
ASAN_OPTIONS=detect_leaks=0 sh tests/run-rpc-reply-fd.sh
```

Run the adapter controls from the matching XNU checkout:

```sh
sh darling/tests/readonly-descriptor/run-host.sh /absolute/darlingserver cc
```

Root logs and `.metadata.json` files contain exact test selections and captured
command/environment details. No test was skipped or rewritten to conceal a
failure, and no LeakSanitizer qualification is claimed.
