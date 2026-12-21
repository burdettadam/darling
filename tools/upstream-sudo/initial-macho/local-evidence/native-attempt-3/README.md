# Third hosted initial Mach-O run: inventory publication limit

[Run 47493627306](https://github.com/burdettadam/darling/actions/runs/47493627306),
GitHub attempt 1, job `145591697507`, executed root
`a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c`, Server
`9c15691198741caf00cbc71effa090d8e668f9b2`, and XNU
`6e9166f393ecc50cb5a8957bc740ff90e9055b86`. This is the third source attempt
in this investigation; it is not a rerun of either earlier GitHub run.

Dependency preparation, exact recursive source materialization, installed-library
metadata controls, and the selected initial image/native contract controls passed.
The previous [`mDNSResponder` link failure](../native-attempt-2/README.md) was
cleared. The original [`commands.json`](initial-macho-core-build/commands.json)
records all six source-build command stages as completed with return code 0:

| Stage | Elapsed seconds | Return code |
|---|---:|---:|
| Configure | 11.385 | 0 |
| Build | 594.805 | 0 |
| Install | 1.967 | 0 |
| Compile the owned policy caller | 0.064 | 0 |
| Sign the owned policy caller | 0.003 | 0 |
| Package the native loader | 0.007 | 0 |

The failure occurred afterward, while serializing the final core inventory.
The first actual failure, preserved in
[`build-result.json`](initial-macho-core-build/build-result.json), is:

```text
ValueError: initial build receipt exceeds bound: core-build-inventory.json
```

The executed source's writer encodes the inventory and checks its 64 MiB limit
before opening the output file. No `core-build-inventory.json` or completed
core-build receipt was emitted. The exact oversized inventory byte count was
not recorded and cannot be recovered from these logs. Compilation, linking,
installation, signing, and loader packaging succeeded as command stages;
the final source-bound core publication remained incomplete.

The native startup and initial Mach-O execution step was skipped because its
prerequisite failed. No guest ran. This attempt grants no Mach-O execution,
public guest file syscall, fork/exec, launchd, sudo, or production-selection
qualification.

## Original evidence and recovery

The unchanged recovery tool from executed root
`a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c` extracted all eight original
core-build evidence groups and verified their exact bytes, the workflow/source
identities, and the root/Server trees. [`verification.json`](verification.json)
records `preserved-pre-vm-failure`, `runtime_outcome: not-executed`, and false
qualification fields. [`publication.json`](publication.json) binds all copied
evidence entries by byte length and SHA-256.

[`workflow.json`](workflow.json) is the recovery metadata projection of the
original run and job API responses, with root/Server tree identities resolved
from the exact commits. Those original API bytes and the log retrieval record
are retained unchanged under
[`original-workflow-metadata/`](original-workflow-metadata/).
The complete job log was fetched once. Its 3,244,262 UTF-8 bytes, including the
leading BOM, have SHA-256
`1abae38104a2a382e90fc8e55152c939fdc64df535373421fec044d1b3bafbe7`.
Recovery reused those saved bytes without another download; the whole job log
is not republished.

The build output is preserved in 21 plain ASCII chunks totaling 1,362,461 bytes;
the installation output is preserved in 13 chunks totaling 849,260 bytes.
Each chunk is at most 65,536 bytes. Concatenating chunks in their index order
reconstructs the original output without escaping, compression, JSON wrapping,
or newline conversion. Each index binds the ordered offsets, lengths, and
SHA-256 hashes of its chunks and the complete original group. Both groups were
reassembled and compared byte for byte with their untouched extracted originals
and with the independent references in `commands.json`. The other six original
groups are retained directly, including three zero-byte command output logs.

## Reconstruct the original build or installation output

Run this from this evidence directory. Use `build` or `install` as the first
argument and a fresh output path outside this directory as the second:

```sh
python3 - build /tmp/initial-macho-attempt3-build.log <<'PY'
from pathlib import Path
import hashlib, json, sys

def reference(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

stage = sys.argv[1]
assert stage in ('build', 'install')
directory = Path('initial-macho-core-build') / (stage + '-log-chunks')
index = json.loads((directory / 'index.json').read_text())
commands = json.loads(Path('initial-macho-core-build/commands.json').read_text())
expected = next(row['log'] for row in commands if row['stage'] == stage)
assert index['format'] == 1 and index['encoding'] == 'ascii-log'
assert index['chunk_bytes'] == 65536 and index['file'] == expected
assert len(index['chunks']) == (expected['bytes'] + 65535) // 65536
parts = []
for number, row in enumerate(index['chunks']):
    assert row['file'] == 'part-{:04d}.txt'.format(number)
    assert row['offset'] == number * 65536
    part = (directory / row['file']).read_bytes()
    assert reference(part) == {key: row[key] for key in ('bytes', 'sha256')}
    assert len(part) == min(65536, expected['bytes'] - row['offset'])
    parts.append(part)
raw = b''.join(parts)
assert reference(raw) == expected
with Path(sys.argv[2]).open('xb') as output:
    output.write(raw)
print(json.dumps(reference(raw), sort_keys=True))
PY
```
