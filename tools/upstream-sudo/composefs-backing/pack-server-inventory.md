# Publish an exact native Server inventory in bounded text files

`pack-server-inventory.py` is a separate, offline publication helper for a
recovered `server-startup/build-inventory.json` that exceeds an individual Git
API text payload limit. It preserves the original file byte for byte. The
recovery driver, compact build binding, original receipt and original recovered
file remain unchanged.

Use it after recovery has verified the completed run. Keep the original file
alongside the recovery records; publish the chunk directory as the lossless
representation when publishing the original directly is impractical.

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py pack \
  /absolute/recovery/server-startup/build-inventory.json \
  /absolute/publication/build-inventory-chunks

python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py verify \
  /absolute/publication/build-inventory-chunks \
  --expected-bytes ORIGINAL_BYTE_COUNT \
  --expected-sha256 ORIGINAL_SHA256

python3 -I -B tools/upstream-sudo/composefs-backing/pack-server-inventory.py reassemble \
  /absolute/publication/build-inventory-chunks \
  /absolute/fresh-recovery/build-inventory.json \
  --expected-bytes ORIGINAL_BYTE_COUNT \
  --expected-sha256 ORIGINAL_SHA256
```

Supply the expected whole-file byte count and SHA-256 from the independently
preserved compact build binding or build receipt. Both options must be supplied
together. Without them, verification checks internal consistency and reports
`independent_reference_matched: false`. An index and all its chunks can be
coherently substituted; their own hashes do not establish which run produced
them. Reconstructed bytes still require the existing recovery validation.

## File format and refusal behavior

The input is a regular file containing one JSON object, bounded at **16 MiB**.
Only tab, LF, CR and printable ASCII bytes are accepted. Unicode represented
with JSON escape sequences is allowed because the original bytes remain ASCII.
Raw non-ASCII text, binary data, invalid JSON, duplicate object keys and
non-JSON numeric constants are refused. General job logs and binaries are
outside this helper's scope; there is no base64 transformation.

Each `part-0000.txt`, `part-0001.txt` and subsequent file contains an exact,
contiguous source slice of at most **65,536 bytes**. The final slice can be
shorter. A slice can end inside a JSON token; each slice is nevertheless valid
UTF-8 because all its bytes are ASCII. Consumers must preserve text exactly,
including the absence of a final newline where applicable. Adding newlines,
normalizing line endings or reformatting JSON changes the digest and fails
verification.

`index.json` is also bounded at 65,536 bytes. It records:

- Format version, fixed kind, ASCII JSON encoding and fixed chunk size.
- Original whole-file byte count and SHA-256.
- An ordered list of fixed safe chunk filenames, contiguous byte offsets,
  exact lengths and individual SHA-256 values.

The directory must contain exactly the index and its listed chunks. Verification
refuses missing or extra entries, reordered or duplicate names, path traversal,
absolute paths, unexpected fields, symlinks, special files, truncation and
content or digest mismatches. Index values cannot redirect a read or write
outside that directory. Directory and file inputs are opened without following
their final symlink component, and chunk reads use the already opened directory.

`pack` requires an absent destination directory and existing parent directory.
It creates every file exclusively and writes the index last. An interrupted
pack can leave a partial directory; verification refuses it. The helper does
not overwrite or remove that directory. Verify an existing complete directory
instead, or select a fresh destination for another attempt.

`verify` performs no writes. `reassemble` validates the entire bundle in memory
before opening the explicitly supplied output path. That path must be absent,
its parent must already exist outside the chunk directory, and an existing file
or symlink is never overwritten. A storage failure during writing can leave an incomplete fresh
output; it cannot alter an existing output. The original input filename and
local directory paths are not encoded into the index or used to select an
output path.

## Focused controls and provenance

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-server-inventory-packing.py
```

Seven offline controls cover the CLI byte-for-byte round trip, unchanged
verification inputs, chunk and 16 MiB boundaries, invalid encodings and JSON,
special files, exact directory membership, unsafe names and index fields,
offset/order/length/hash tampering, no-overwrite behavior and a coherently
substituted bundle rejected by the independent original digest. These controls
use generated temporary bytes. They execute no native build, Server, guest,
mount, network operation or historical recovery test.

The implementation is original Python standard-library code derived from this
project's evidence transport requirements. No Apple implementation material,
third-party implementation or new dependency was used. This helper changes
publication representation only; it adds no runtime or guest qualification.
