# Verified initial Mach-O bootstrap

[Run 47496640057](https://github.com/burdettadam/darling/actions/runs/47496640057),
attempt 1, [job 145601140469](https://github.com/burdettadam/darling/actions/runs/47496640057/job/145601140469),
completed successfully. Frozen-source recovery also passed. This is the fourth
source attempt, following the three preserved build/publication failures. It
executes the original `caller` mode, before the later public Mach-memory probe.

| Input | Exact revision |
| --- | --- |
| Executed root | `f2b48a1d4b0671596078fe61cd7609ce27e4ca30` |
| Root tree | `f8e24072cebc4ad06337a9136d24305176290f96` |
| Server | `9c15691198741caf00cbc71effa090d8e668f9b2` |
| Server tree | `e62c3049853ccc553d0ba1487d8146678cb24b26` |
| XNU | `6e9166f393ecc50cb5a8957bc740ff90e9055b86` |
| XNU tree | `5f813db0552af33c68bf24025c6b7daae44d4bc9` |

## Observed execution

The source-built production mldr, dyld, libSystem and owned policy command join
the original selected startup child. The three actual guest cases pass:

| Image | Signing state | Guest exit | Policy output |
| --- | --- | ---: | --- |
| Signed | Valid, enforce | 0 | `POLICY_COMMAND tag=caller ruid=0 euid=0 rgid=0 egid=0` |
| Unsigned | Unsigned, enforce | 1 | None; expected missing-signature refusal |
| Tampered after signing | Invalid, enforce | 1 | None; expected invalid-signature refusal |

Each Process retains observed signing generation 2. The native Server and child
run with Linux UID/GID 1001, empty capability sets and no-new-privileges while the
Darwin credential state reports guest root. The original child holds no selected
backing descriptor. Independent startup, same-UID denial, source/selector
stability, live and retired GC, Process/Thread retirement, namespace retirement,
and required root/prefix cleanup remain verified for all three cases.

The [unchanged verification receipt](verification.json) has SHA-256
`3ecb6369de8d70caf271c49bbdedd93912cbdd42465945125a6f7b20d1a5c836`.
It records `macho_initial_execution_qualified=true` and
`recovery_verification=passed`. Its inline observations retain the exact policy
output and signing/termination fields; independently checked startup and GC
summaries retain hashes rather than duplicated complete observations.

## Build and source binding

All six core preparation stages succeeded. The compile command completed in
408.370 seconds; complete core preparation, inventory and packaging took
575.255 seconds. Original [command receipts](initial-macho-core-build/commands.json)
and [build result](initial-macho-core-build/build-result.json) remain unchanged.

The core inventory records **361,865 source files from 171 repositories** and
**8,647 compiled project inputs**. The separate native Server/fixture recovery
verifies **9,451 tracked source entries and 846 compiled project inputs**,
including the optional initial fixture and production initial-image validator.
The runtime manifest contains **124 files totaling 20,079,281 bytes**.

The built and installed mldr bytes match. The separately packaged loader has
the recorded interpreter/RPATH adjustment and its own digest. Source, compiler,
tool, binary and runtime observations remain distinct from a reproduced binary:
the receipt does not claim independent local rehashing of every core blob,
preserved binary bytes, or a local rebuild.

## Inventory repair observed at full scale

The previous attempt refused a plain inventory above its 64 MiB file bound.
This run retained the entire canonical inventory using the new envelope:

| Representation | Exact bytes |
| --- | ---: |
| Decoded canonical inventory | 130,023,331 |
| Compressed gzip stream | 30,197,604 |
| Transported canonical envelope | 40,263,681 |

The decoded digest is
`77a407d3dae11ec2250a45774ea9edb2d67f7cc21c124932625ab8639a9bad99`;
the transported envelope digest is
`ddb6023b29289ca395a8e9f1592a6b9b8e573b1c18033b08a2d73a26adcfd2c9`.
The original 64 MiB transport ceiling remains intact. No source records were
dropped and no failed run was rewritten.

## Original evidence and lossless publication

The complete raw job log is **46,819,007 bytes**, including its leading UTF-8
BOM, SHA-256
`e639411f3e983f5edc69017d2d653900357de3ed01d25f3bd2f12ce7bb90cc0a`.
Two connector reads failed with `Transport closed` without returning log bytes.
The browser exposed the raw-log link, which was downloaded directly once and
then reused for recovery. [Retrieval metadata](original-workflow-metadata/retrieval.json)
records those outcomes and the local original reference, without retaining the
temporary signed URL. Original run/job API responses are preserved unchanged.
The full raw log and extracted originals remain in recovery scratch; this
publication retains the required receipts rather than duplicating that log.

[recovery-command.json](recovery-command.json) records the executed invocation,
its starting source identity and recovery-source digest. [recovery.log](recovery.log)
preserves its successful output. All 20 recovered evidence files are retained
directly or as exact ordered ASCII chunks, with additional original core
command/build receipts and workflow metadata.

| Original | Bytes | Publication |
| --- | ---: | --- |
| `initial-macho-core/core-build-inventory.json` | 40,263,681 | [615 parts and five index pages](initial-macho-core/core-build-inventory-chunks/index.json) |
| `server-startup/build-inventory.json` | 2,013,287 | [31 parts](server-startup/build-inventory-chunks/index.json) |
| `guest/native.json` | 255,293 | [Four parts](guest/native-chunks/index.json) |

Every part and index page is at most 65,536 bytes. The core envelope is unchanged;
its larger outer publication uses bounded index pages because the existing
native-inventory packer accepts originals only up to 16 MiB. That helper's
limits and schemas remain unchanged. The other two groups reuse it directly.
All three publications were reassembled and compared byte-for-byte with the
recovered originals. [publication.json](publication.json) binds all published
files through bounded file-list pages and records the exact original references.

From this directory, verify and optionally reconstruct the exact core envelope:

```sh
python3 -I -B reassemble-core-inventory.py /tmp/initial-macho-core-inventory.json
```

Omit the output argument for verification only. The command uses bounded reads
from the existing packer and checks every page, ordered part, byte length and
digest against the independent original core receipt. It writes only a fresh
output outside the chunk directory. The other inventories use the existing
`tools/upstream-sudo/composefs-backing/pack-server-inventory.py reassemble`
command with their original byte-count/SHA-256 references.

## Qualification boundary and next work

This qualifies source-bound initial Mach-O launch, guest identity output and
the two signing refusals through the actual selected startup path. It does
not qualify the new `caller-memory` workload, guest S2C descriptor ownership,
public managed file syscalls, managed exec, fork/exec inheritance, launchd,
general app installation or production activation. Those fields remain false
or outside this receipt. Unchanged upstream sudo remains **NOT_QUALIFIED**.
The native descriptor branch remains independently pinned to `a7bcbc42`.

The next guest gate adds public named-entry shared mapping to the signed caller
and uses the reviewed receive-provider correction. Its source and host controls
are separate from this historical pass; it requires its own hosted receipt.
