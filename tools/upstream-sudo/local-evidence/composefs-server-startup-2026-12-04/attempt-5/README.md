# CI attempt 5: verified actual native Server continuation

[Run 47467560941](https://github.com/burdettadam/darling/actions/runs/47467560941),
workflow attempt 1, job `145508034391`, completed successfully. The preserved
[workflow receipt](workflow.json) identifies the executed source tuple:

| Repository | Commit | Tree |
|---|---|---|
| Root | `af0820ee6b8c23e14b4151053bc3fafdf51e6c95` | `bb218deb2f6b5b77421f0e8dd302f6ce94160690` |
| Server | `6cea720693d667e5ec55ab7be7a8c2b06beb0db1` | `a8b77f1362f13c749ff49525288369cd84f871d1` |

The [offline verification](verification.json) validates all seven outcome flags
across host, guest, native and namespace reports. All sixteen startup lifecycle
cases remain present. The actual native Server fixture reports **249 checks**;
the selector, original-child lifetime, authenticated Process/Thread attachment,
internal filesystem operations, same-UID denial, live/retired GC observations
and teardown satisfy their recorded validators.

The native build inventory binds **9,208 source files and symlink targets** to
five exact Git trees. It records 828 compiled project inputs, 739 generated
inputs, 566 system inputs and 39 production sources. Both native executables'
built and packaged identities remain in the original build receipt. Offline
recovery checks recorded build observations; it does not reproduce binaries.

## Executed CI checks and qualification scope

All six Python suites completed with zero skips:

| Suite | Tests |
|---|---:|
| VM contract | 27 |
| Startup contract | 48 |
| Actual Server contract | 11 |
| Native build adapter | 27 |
| Dependency contract | 11 |
| Source-FD contract | 19 |

The coordinator and startup-filesystem phases also passed 71 and 18 assertions.
These preparation controls remain distinct from the actual Server runtime proof.
The preserved cleanup observations report child reaping, mount removal, private
proc removal, unchanged outer mounts and supervisor teardown.

The successful proof covers the Linux native fixture and its shared production
Server implementation. It does **not** claim launchd execution, Mach-O guest
execution, public Darwin filesystem syscalls, production `main` execution,
general runtime admission or sudo qualification. All broader qualification
flags remain false in the original receipts. Native executables and generated
build-file bytes are not included in this publication.

## Original evidence and recovery history

The root host files, compact native build receipt, runtime manifest and remaining
`guest/` files are exact copies of the successfully recovered originals. The
full build inventory and `guest/native.json` use the lossless representations
described below. The existing seven-output reconciliation and source/tool
inventory deduplication remain unchanged. [publication.json](publication.json)
lists every published file's byte count and SHA-256, except its own self-reference.

The first recovery correctly refused an inventory whose extracted length was
1,938,128 bytes. Its final 32 bytes were a GitHub log-chunk BOM and timestamp
on the printed separator line. The independently recorded original was
**1,938,096 bytes**, SHA-256
`737e146533ce42e6d06ccbc925864e45c8af916dc3493020e03f7586ae4ce918`.

The recovery-only correction removes one anchored transport prefix with an
optional single BOM, requires the actual empty separator line and verifies all
three original host-group hashes before promotion. It never trims payload
whitespace or reserializes JSON. The unchanged historical extractor still reads
the original raw log and reconciles all seven guest outputs. The differing
historical work copy remains preserved outside this publication.

- [first-refusal.log](recovery/first-refusal.log) preserves the first refusal.
- [controls.json](recovery/controls.json) and [controls.log](recovery/controls.log)
  preserve 21 passing offline recovery controls and their stable source hashes.
- [source-bound-run.json](recovery/source-bound-run.json) and
  [success.log](recovery/success.log) preserve the successful offline invocation.
- [original-artifacts.json](recovery/original-artifacts.json) is the exact common
  content of the identical before/after preservation inventories. All 316
  original failed-recovery artifacts retained their bytes and modification times.
- [raw-log-identity.json](recovery/raw-log-identity.json) records the original
  decoded log's identity, retained location and preservation checks.

The **3,245,092-byte decoded job log** remains unchanged at its recorded original
location; it is not published as a single large blob. Its SHA-256 is
`51149629dff06082727302996bfb15f35fc8cf1731c4683f513b7a3a1550f737`.
No CI, native build, fixture or guest execution was repeated to repair recovery
or prepare this publication.

## Lossless representations and original paths

The original `server-startup/build-inventory.json` is represented here by
[build-inventory-chunks/index.json](server-startup/build-inventory-chunks/index.json)
and thirty ordered text slices. Twenty-nine slices contain 65,536 bytes each;
the final slice contains 37,552 bytes. The index records exact names, offsets,
lengths, individual hashes and the independently bound whole-file identity.

The original full inventory remains unchanged in scratch evidence. The
publication contains no alternate or reformatted inventory JSON. The original
[packing receipt](recovery/packing.json) and [packing log](recovery/packing.log)
record packing, independent-reference verification and fresh reassembly. The
reassembled bytes matched the original byte for byte.

The original `guest/native.json` is represented by
[native-chunks/index.json](guest/native-chunks/index.json) and four ordered
text slices: three contain 65,536 bytes each, and the final slice contains
47,515 bytes. Its independently recorded identity is **244,123 bytes**, SHA-256
`01578fc05cd63db84450c7feb0cffdf32ba1fc2f9bd15010d8d5b654d141b043`.
Although its raw size met the earlier 240 KiB file bound, its JSON-escaped
single-file Git tree request occupied **268,001 bytes**, exceeding the
**262,144-byte request limit**. The same generic ASCII-JSON packing helper
preserves this report exactly. The second
[packing receipt](recovery/native-packing.json) and
[packing log](recovery/native-packing.log) bind its separate verification and
fresh reassembly. Only the unpublished full-size copy was removed, after the
roundtrip matched the original byte for byte. The scratch report and original
inventory packing receipts remain unchanged.

From the repository root, verify both published representations with:

```sh
ci5_inventory_bundle=tools/upstream-sudo/local-evidence/composefs-server-startup-2026-12-04/attempt-5/server-startup/build-inventory-chunks
python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py verify \
  "$ci5_inventory_bundle" \
  --expected-bytes 1938096 \
  --expected-sha256 737e146533ce42e6d06ccbc925864e45c8af916dc3493020e03f7586ae4ce918
ci5_native_bundle=tools/upstream-sudo/local-evidence/composefs-server-startup-2026-12-04/attempt-5/guest/native-chunks
python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py verify \
  "$ci5_native_bundle" \
  --expected-bytes 244123 \
  --expected-sha256 01578fc05cd63db84450c7feb0cffdf32ba1fc2f9bd15010d8d5b654d141b043
```

To reconstruct the originals in a separate recovery copy, use absent output
files whose parent directories already exist outside the chunk directories:

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py reassemble \
  "$ci5_inventory_bundle" /absolute/fresh-recovery/server-startup/build-inventory.json \
  --expected-bytes 1938096 \
  --expected-sha256 737e146533ce42e6d06ccbc925864e45c8af916dc3493020e03f7586ae4ce918
python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py reassemble \
  "$ci5_native_bundle" /absolute/fresh-recovery/guest/native.json \
  --expected-bytes 244123 \
  --expected-sha256 01578fc05cd63db84450c7feb0cffdf32ba1fc2f9bd15010d8d5b654d141b043
```

These restore both original receipt paths: `server-startup/build-inventory.json`
and `guest/native.json`. Do not edit the original verification or compact build
binding to describe the chunks instead. Preserve every slice exactly, including
the absence of a final newline on intermediate slices; concatenation alone must
recover the original bytes.

Every published file remains at most 240 KiB, and every serialized single-file
Git tree request is at most 262,144 bytes. The request check uses compact UTF-8
JSON with a 40-character `base_tree`, the complete repository-relative path,
`mode: "100644"`, `type: "blob"` and the file's JSON-escaped text content.
Both sets of chunks are each at most 65,536 bytes. The raw log and native
binaries are outside this publication payload.
