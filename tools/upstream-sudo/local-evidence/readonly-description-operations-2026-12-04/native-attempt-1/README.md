# Verified native read-only description operations

[Run 47480654679](https://github.com/burdettadam/darling/actions/runs/47480654679),
attempt 1, [job 145550527380](https://github.com/burdettadam/darling/actions/runs/47480654679/job/145550527380),
completed successfully. Frozen-source recovery also passed. The full decoded
job log was fetched once after completion and retained in recovery scratch.
The exact workflow and original source/runtime receipts are preserved here.

| Input | Exact revision |
| --- | --- |
| Executed root | `91e138a75a09ab671db775e60518f7a95e25ee99` |
| Root tree | `843dfde6a0842a1f0abe4ff648ceb14c657e36fe` |
| Server | `aeda684071f268654ea6877ef01f32ea3acfc3e0` |
| Server tree | `f223058175ee6c1183e87ced2372ffdd5795675c` |
| XNU | `55a8753bc9a8580f121e6eab9ba9a444f536e9c6` |

## Result

The actual native Server fixture passed **323 assertions** and all **30
read-only transport observations**. Its transport receipt uses format **2**,
protocol version **1** and capabilities **255**. The expanded observations
cover shared sequential reads, positional reads that preserve the cursor,
begin/current/end seek and bounds, recorded description metadata, shared file
status flags, explicit descriptor classification, aliases and descriptor reuse,
and preservation of state and outputs on rejected operations.

The fixture also executes the actual dormant XNU descriptor adapter through
the generated RPC implementation and native Linux provider into the real
Server/Process/Thread implementation. It verifies managed open/acquisition,
read/read-at/seek, metadata and flags, ownership release, a retained native
descriptor used after the original number is replaced, and terminal refusal
without native fallback. Unknown FIFO objects, including reopened reader and
read-write endpoints of a lease, remain refused.

The earlier transport controls remain passing: authenticated startup and
recorded metadata, inert writer export, bounded positional bytes, native
duplication/close, queued-writer lifetime, final-close retirement, foreign
Process refusal, credential changes, repeated check-in, saved-ID restoration,
exec refusal and independent Process-death retirement.

The production Server and fixture each built from **40 Server sources**, with
identical effective compiler settings for all **39 shared translation units**.
The actual XNU adapter C source is additionally compiled and linked into the
native fixture. The recorded native build took **70.468 seconds**. Recovery
verifies **9,229 tracked source entries**, **840 compiled project inputs**,
**753 generated inputs** and **567 system inputs**, including the actual
adapter and transport source/header closure.

All **16** earlier startup cases and all **7** component joins pass across the
host, guest-controller, namespace and native receipt layers. All **32** recorded
same-UID sibling denials remain valid. Live GC retains the selected image and
content; retirement GC collects its unique content while preserving the other
generation. Required descriptor, process, namespace and prefix cleanup passes.

CI controls pass without skips: **27 VM, 48 startup, 14 Server, 29 build,
11 dependency and 19 source-FD tests**, followed by **71 coordinator** and
**18 startup filesystem assertions**.

## Qualification scope

[verification.json](verification.json) records
`native_dormant_readonly_adapter_validated=true`,
`native_readonly_descriptor_transport_validated=true` and
`native_server_continuation_validated=true`. Its SHA-256 is
`995c69e7d4648d08888274c767cc7b2b35ed98f0c2ee19806c373ab7e9f4f85e`.

This is the actual adapter running with the **native fixture provider**. It
does not execute the XNU guest RPC receive provider or qualify server-to-client
(S2C) runtime behavior. Production launcher main, launchd and Mach-O guest
execution are not exercised. Public Darwin descriptor ABI, public sequential
reads, guest-memory delivery and fork/exec inheritance remain false in the
transport receipt. Production selection remains disabled, and unchanged
upstream sudo remains **NOT_QUALIFIED**.

The metadata remains the recorded internal tuple, not a complete Darwin stat
result. Successful server commit followed by an uncertain reply does not
authorize automatic retry of a sequential read, seek or flag update. This run
does not establish public cancellation or guest-memory completion semantics.
Earlier native results and the wider guest qualification ledger retain their
separate source compositions and scope.

## Original evidence and publication

The full decoded job log is **3,263,874 bytes**, SHA-256
`f5a010eeeba727a3abbf526e37ef2c5bec71df60b05eb9403c834fb3af2b5092`.
Its original bytes and the full extracted originals remain in recovery scratch;
their identities are recorded in [publication.json](publication.json) and the
verification receipt. The native run was not repeated. Binary bytes were not
downloaded, reproduced or substituted; the original build and runtime hashes
remain in the receipts.

Two large originals are published as lossless bounded chunks:

| Original | Exact bytes | SHA-256 | Publication |
| --- | ---: | --- | --- |
| `server-startup/build-inventory.json` | 1,947,056 | `d87176ae4459a4d3aab83cc1f2985345183aab38ef514a1dbdfb0c026b76770b` | [30 ordered chunks](server-startup/build-inventory-chunks/index.json) |
| `guest/native.json` | 245,425 | `9d74855b1baf4a00180ce9100472fa9215d8c960cd40e88bcaa1c480b7b898e5` | [4 ordered chunks](guest/native-chunks/index.json) |

The existing `pack-server-inventory.py` helper verified both independent
byte-count/digest references and reassembled fresh files byte-for-byte equal
to their originals. [publication.json](publication.json) binds those operations
and every copied evidence file; original receipt names and hashes have not
been rewritten to refer to chunks. [recovery.log](recovery.log) records the
successful extraction and frozen verification.

To reconstruct either large original, use
`pack-server-inventory.py reassemble CHUNK_DIRECTORY FRESH_OUTPUT` with the
corresponding `--expected-bytes` and `--expected-sha256` from the table above.
