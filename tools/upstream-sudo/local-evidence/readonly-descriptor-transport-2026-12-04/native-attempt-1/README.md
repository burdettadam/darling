# Verified native read-only descriptor transport

[Run 47471975119](https://github.com/burdettadam/darling/actions/runs/47471975119),
attempt 1, job `145522447575`, completed successfully. Its full decoded log was
fetched once after completion and preserved in recovery scratch. The exact
workflow and original source/runtime receipts are retained here.

| Input | Exact revision |
| --- | --- |
| Executed root | `f697dbf42f4d578be3a970f35fb96356b5c6dabc` |
| Root tree | `c3eaee718e3b6470878280a0e6f66ecedd188b11` |
| Server | `09a4e608eaf30e23016674e04bf10a35e56ce273` |
| Server tree | `a309224bb326b194194100aa2b4a188978009ae6` |

## Result

The actual native Server fixture passed **302 assertions**. All seventeen
read-only transport observations pass: generated status/open/read-at, authored
metadata, inert writer export, bounded bytes, preserved failure outputs, native
duplication/close and descriptor reuse, wrong-object refusal, queued-writer
lifetime, final-close retirement, foreign-Process refusal, credential changes,
repeated check-in, saved-ID restoration, exec refusal and Process-death revocation.
Public Darwin ABI, sequential reads and fork/exec inheritance remain unqualified.

The production Server and fixture each built from 40 sources. All 39 shared
translation units used identical effective compiler settings. Recovery verifies
9,222 tracked source entries, 832 compiled project inputs, 747 generated inputs
and 566 system inputs. It requires the new native observations and the actual
transport implementation/header closure.

All sixteen earlier startup cases and seven component joins pass across all
four receipt layers. All 32 recorded sibling denials remain valid. Live GC
retains the selected image/content, retirement GC collects its unique content
while retaining the other generation, and required descriptor/process/namespace
cleanup passes.

CI controls pass without skips: 27 VM, 48 startup, 14 Server, 27 build,
11 dependency and 19 source-FD tests, followed by 71 coordinator and 18 startup
filesystem assertions.

## Original evidence and publication

[verification.json](verification.json) has SHA-256
`7aa040e65104516ff22ef6f9e90be51354929de25de3931369989fedcebac43d`.
It records `native_readonly_descriptor_transport_validated=true`, while public
guest syscall/routing, launchd/Mach-O and production-selection fields stay false.
Unchanged upstream sudo remains `NOT_QUALIFIED`.

The full decoded job log is 3,260,775 bytes, SHA-256
`68b52a7a4d470c3b7d608d17ddbe9ff1021260a194c2ccb2efbcb02dea2d75b2`.
The original log and full original extracted files remain in recovery scratch;
their identities are bound by the verification receipt. No binaries were
downloaded, rebuilt or substituted, and the native run was not repeated.

Two large originals use lossless bounded publication chunks:

| Original | Exact bytes | SHA-256 | Publication |
| --- | ---: | --- | --- |
| `server-startup/build-inventory.json` | 1,942,909 | `5cff02f4ca957a873ef28e98fa513391f6df33e444d1e0f6ac3284a14ff2824c` | [30 ordered chunks](server-startup/build-inventory-chunks/index.json) |
| `guest/native.json` | 244,911 | `c7db66e4eb38648663d03b03e16902ce48ec9d56a096023d10825544037aa5e6` | [4 ordered chunks](guest/native-chunks/index.json) |

The existing `pack-server-inventory.py` helper verified both independent
byte-count/digest references and reassembled fresh files byte-for-byte equal to
their originals before publication. [publication.json](publication.json) binds
those operations and the copied evidence files. Original receipt names/hashes
are not rewritten to refer to chunks. [recovery.log](recovery.log) records the
successful extraction and frozen verification, including the scoped normalization
of an Actions host-group transport prefix before its independent digest check.

To reconstruct either large original, use the documented
`pack-server-inventory.py reassemble CHUNK_DIRECTORY FRESH_OUTPUT` command with
the corresponding `--expected-bytes` and `--expected-sha256` from this table.
