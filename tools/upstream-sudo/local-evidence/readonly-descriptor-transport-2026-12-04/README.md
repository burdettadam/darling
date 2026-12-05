# Read-only descriptor transport evidence

This directory preserves focused implementation controls and the separately
qualified actual native Server/VM run. Local tests do not qualify
Darwin execution, public file wrappers, production selection or unchanged sudo.

`local-evidence.json` binds each copied log by original byte length and SHA-256
and identifies the server source tree. `local/` includes both failures and their
successful corrections; no failed result has been rewritten as a pass.

## Local sequence

| Evidence | Meaning |
| --- | --- |
| `recovered-attempt-1.*`, `recovered-attempt-2.*`, `recovered-before.json` | Earlier interrupted chat's original generated-protocol attempts and baseline identity |
| `descriptor-protocol-baseline.log` | Initial executable invocation lacked permission; subsequent invocations use `sh` |
| `descriptor-protocol-baseline-sh.log` | Generated client/handler controls passed; recursively expanded storage macro stopped queue compilation |
| `descriptor-protocol-union-storage.log` | Storage unions compiled; the queue fixture's `send` overload failed its descriptor-passing controls |
| `descriptor-protocol-final.log` | Corrected complete normal protocol suite passed |
| `descriptor-protocol-sanitized.log` | Preserved LeakSanitizer refusal in this executor's ptrace environment |
| `descriptor-protocol-address-undefined.log` | Complete protocol suite passed ASan/UBSan with `detect_leaks=0`; native FD inventory assertions remained enabled |
| `lifecycle-process-filesystem.log` | Worktree-relative image publisher was unavailable; test refused before execution |
| `lifecycle-process-filesystem-qualified.log` | Explicit existing publisher root supplied; all 314 controls passed |
| Other `lifecycle-*.log` | Inert pipe, monitor, exec, and existing fork reservation/completion checks passed |

The normal and instrumented protocol runs each report 9 generator tests, 160
client checks, 66 handler/reply ownership checks, 13 queue checks and 24
dispatcher ordering checks. Lifecycle totals are 20 inert-pipe, 38 monitor,
154 exec, 314 Process/filesystem, 28 fork-reservation and 37 fork-completion
checks. Fork regressions use UBSan. The root evidence/recovery controls report
14 and 23 tests with no skips.

Commands run in the descriptor-transport server checkout:

```sh
sh tests/run-readonly-filesystem-protocol.sh
ASAN_OPTIONS=detect_leaks=0 READONLY_PROTOCOL_SANITIZE=1 sh tests/run-readonly-filesystem-protocol.sh
DSERVER_IMAGE_PUBLISHER_ROOT=/absolute/darling sh tests/run-process-filesystem.sh
sh tests/run-inert-pipe.sh
sh tests/run-monitor-registration.sh
sh tests/run-exec-attempts.sh
SANITIZE=undefined bash tests/run-host.sh fork_reservation
SANITIZE=undefined bash tests/run-host.sh fork_completion
```

Root contract commands:

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-server-contract.py
python3 -I -B tools/upstream-sudo/composefs-backing/test-server-recovery.py
```

## Native gate

[Native attempt 1](native-attempt-1/README.md) passes for executed root
`f697dbf42f4d578be3a970f35fb96356b5c6dabc` and server
`09a4e608eaf30e23016674e04bf10a35e56ce273`, on
[run 47471975119](https://github.com/burdettadam/darling/actions/runs/47471975119).
The actual Server fixture passes 302 assertions and all seventeen transport
observations, alongside the sixteen earlier startup cases and seven joins.
Frozen-source recovery explicitly qualifies this native descriptor transport.

The prior successful Server startup run remains separate historical evidence.
This new run uses the production Server build, generated RPC client,
authenticated real Process/Thread objects and the selected-image Linux 7.3
profile. It does not qualify public Darwin descriptor wrappers or unchanged sudo.
