# Second hosted initial Mach-O run: mDNSResponder link failure

[Run 47491650747](https://github.com/burdettadam/darling/actions/runs/47491650747),
GitHub attempt 1, job `145585542728`, executed root
`c821a3eafb2951322096f9d6fedee3bcbda4f176`, Server
`79cd8ba14bc11d181373a4c2c13a68074908a17c`, and XNU
`2c7ac55e4b9cf98e49ddcf375f988784413fb727`. This is the second source attempt
in this investigation; it is not a rerun of the first GitHub run.

Dependency preparation, exact recursive source materialization, and initial
image/native contract controls passed. The previous
[`dserver_kernel_async_test` link failure](../native-attempt-1/README.md)
was cleared: this run built that target, `mldr`, and `system_kernel`.
The production core build then failed while linking `mDNSResponder` at 84%.
The first actual error in the original build output, preserved losslessly in
[`initial-macho-core-build/build-log-chunks/`](initial-macho-core-build/build-log-chunks/), is:

```text
[ 84%] Linking C executable mDNSResponder
ld: library not found for -ldbus
clang: error: linker command failed with exit code 1 (use -v to see invocation)
```

The configure stage returned 0 and the build stage returned 2, as recorded in
[`commands.json`](initial-macho-core-build/commands.json). The native startup
and initial Mach-O execution step was skipped because its prerequisite failed.
No guest ran, and this attempt grants no Mach-O execution, public guest file
syscall, fork/exec, launchd, sudo, or production-selection qualification.

The unchanged recovery tool from executed root `c821a3eafb2951322096f9d6fedee3bcbda4f176`
extracted all four original core-build evidence groups and verified their bytes,
the workflow/source identities, and the exact root/Server trees.
[`verification.json`](verification.json) records
`preserved-pre-vm-failure`, `runtime_outcome: not-executed`, and false
qualification fields. [`publication.json`](publication.json) binds each copied
evidence file by byte length and SHA-256. No core input inventory or successful
runtime receipt was emitted by this failed build.

[`workflow.json`](workflow.json) is the recovery metadata projection of the
original run and job API responses, with root/Server tree identities resolved
from the exact commits. Those original API bytes and the log retrieval record
are also retained unchanged under
[`original-workflow-metadata/`](original-workflow-metadata/). The full returned
job log was fetched once; its UTF-8 bytes, including the leading BOM, are bound
by length and SHA-256 in `verification.json` and the retrieval record. Recovery
reused that saved log without another download. The complete original configure
group is retained directly. The 1,280,527-byte build group is retained as 20
plain ASCII chunks, each at most 65,536 bytes. Concatenating them in index order
reconstructs the original bytes; no escaping, compression, JSON wrapping, or
newline conversion is applied. The index binds each chunk's offset, byte length,
and SHA-256 and the complete original group's length and SHA-256. Reassembly
was checked byte for byte against the untouched extracted original and against
the independent build-log reference in `commands.json`. The whole job log is
not republished.

## Reconstruct the original build output

Run this from this evidence directory with a fresh output path outside it:

```sh
python3 - /tmp/initial-macho-attempt2-build.log <<'PY'
from pathlib import Path
import hashlib, json, sys

def reference(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

directory = Path('initial-macho-core-build/build-log-chunks')
index = json.loads((directory / 'index.json').read_text())
commands = json.loads(Path('initial-macho-core-build/commands.json').read_text())
expected = next(row['log'] for row in commands if row['stage'] == 'build')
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
with Path(sys.argv[1]).open('xb') as output:
    output.write(raw)
print(json.dumps(reference(raw), sort_keys=True))
PY
```
