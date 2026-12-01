# Ordinary Mach IPC qualification

This small guest-only CTest project checks IPC before the independent filesystem
and privilege suites. It requires an ordinary guest user and signed Mach-O
fixtures from the matching source build. It never changes credentials, assumes a
shared queue is mapped, or sets `DARLING_MACH_SERVER`. The integration runner
rejects that variable if it is present.

## Cases and reused code

| CTest | Coverage | Source |
| --- | --- | --- |
| `guest-ipc.payload-trailers-timeouts` | COPY_SEND and MAKE_SEND messages of 32, 236 and 300 bytes; exact payload, message header, sequence number, sender IDs/PID and security token; empty receives and a full-queue send timeout | `tests/src/mach_ipc_contract.c`, using the existing `mach_sq_common.h` message helpers |
| `guest-ipc.cross-process` | One forked child sends a payload to its parent's inherited bootstrap send right; parent verifies the payload, sequence number and child identity in the trailer, and reaps the child | The same compact contract source, reusing the special-port setup pattern from `mach_sq_stopped_receiver.c` |
| `guest-ipc.port-sets` | Multiple port-set memberships, insert/extract return codes and delivery through remaining memberships | Existing `tests/src/mach_portset_extract_member.c`, unchanged |
| `guest-ipc.out-of-line` | Exact out-of-line payload and port descriptors, plus MIG replies containing port arrays | Existing `tests/src/mach-ool-descriptors.c`, unchanged |

The new source uses the public BSM accessors for the opaque audit token and
compares the security token with `task_info(TASK_SECURITY_TOKEN)`. It does not
decode private token layouts. The child keeps its parent's user and group IDs;
its PID must identify the actual sender, rather than the receiving parent.
Successful token queries must return the exact public count. An undersized
buffer must be rejected without writing past its supplied capacity. The test
records the error and resulting count, but does not assert preservation of the
count or bytes within capacity on error: the public manual makes no such promise.

Each CTest requires its success marker, rejects `FAIL` output and uses the
existing `contracts/run-contract.sh` wrapper to preserve guest and launcher exit
status. The wrapper bounds each run at 30 seconds; CTest has a 45-second outer
limit. The new executable also has a 20-second watchdog and kills its child on
failure. These are short functional cases, not the existing multi-minute stress
suites. Unknown case names fail.

## Build and run

`run-privilege-contracts.sh` cross-compiles the three sources using the existing
`darling-clang` helper: source-tree SDK, matching installed guest libraries and
source-built linker. The new audit-token case additionally links `libbsm`, which
is already part of the full CLI build. All three are signed with the source-built
signer, installed as root-owned mode-0755 Mach-O files, compared with the signed
build products and included in the probe hash receipt. No set-ID bits are used.

With an installed matched runtime and those guest fixtures, configure the
standalone project with CMake 3.13 or newer:

```sh
cmake -S tools/upstream-sudo/ordinary-ipc -B "$test_work/ipc-ctest" \
  -DGUEST_RUNNER="$DARLING_SRC/tools/upstream-sudo/contracts/run-contract.sh;darling" \
  -DGUEST_IPC_DIR=/opt/darling-privilege-contracts
(cd "$test_work/ipc-ctest" && ctest -N)
(cd "$test_work/ipc-ctest" && ctest --output-on-failure)
```

The caller owns startup and shutdown. The integration runner uses its existing
fresh prefix, runs these cases before the file and privilege suites, and records
`results/ordinary-ipc.status` separately. An IPC build, staging, configuration or
test failure still allows the later independent suites to run and fails the
aggregate gate.
The existing bounded shutdown, survivor scan and native host-boundary checks
remain required even on failure. These tests neither use nor validate the sudo
bootstrap shim.

## Qualification boundary

The server must implement the public `TASK_SECURITY_TOKEN` task-info flavor.
The baseline server lacks that case; its failure remains a real prerequisite
until the separate server fix using the coherent token snapshot is composed
into the recorded runtime. This test does not bypass the query.

A passing public Mach API test does **not**, by itself, prove which transport
handled a same-task inline message. This project can also run on the baseline
server, which may accept shared queues. A no-shared-queue qualification requires
the same run's source/runtime receipt to pin the server with unconditional
`mach_sq_attach` refusal and its handler/transport regressions. This project adds
the actual guest send/receive evidence for that matched server; it does not
substitute an environment override or infer refusal from `/proc` mappings.

Cross-process messages and complex out-of-line messages exercise ordinary IPC,
while the simple same-task cases check that messages eligible for the former
inline path still work. Passing these checks does not prove credential changes,
token publication races, fork/exec credential inheritance, set-ID execution,
authentication, or performance. Those remain separate qualification gates.

## Provenance

The existing repository fixtures and helpers are reused under their existing
licenses. The added assertions follow the public
[Darwin `mach_msg` manual](https://web.mit.edu/darwin/src/modules/xnu/osfmk/man/mach_msg.html)
for payloads, timeouts, sequence numbers and port operations, the public
[`task_info` manual](https://web.mit.edu/darwin/src/modules/xnu/osfmk/man/task_info.html)
for the security token and buffer/count contract, and the matching
SDK's public `mach/message.h`, `mach/task_info.h` and `bsm/libbsm.h` declarations
for trailer types and audit-token accessors. The historical manual is not used
to override the existing fixture's newer multiple-port-set behavior. No external
implementation or restricted Apple material was copied or used.
