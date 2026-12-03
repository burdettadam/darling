#!/usr/bin/env python3
"""Close a text-only, hash-indexed normal build/install/namespace checkpoint."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil

BASE = Path(__file__).resolve().parent
OUT = BASE / 'curated-evidence'
LIMIT = 160000
OUT.mkdir(exist_ok=False)
large = []

def sha(data):
    return hashlib.sha256(data).hexdigest()

def retain(source, relative):
    data = source.read_bytes()
    data.decode('utf-8')
    if len(data) <= LIMIT:
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return
    offset = 0
    parts = []
    while offset < len(data):
        end = min(offset + LIMIT, len(data))
        if end < len(data):
            newline = data.rfind(b'\n', offset, end)
            if newline >= offset:
                end = newline + 1
            else:
                while True:
                    try:
                        data[offset:end].decode('utf-8')
                        break
                    except UnicodeDecodeError:
                        end -= 1
        piece = data[offset:end]
        piece.decode('utf-8')
        name = 'segments/' + relative.replace('/', '__') + f'.part-{len(parts) + 1:03d}.txt'
        target = OUT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(piece)
        parts.append(dict(path=name, offset=offset, bytes=len(piece), sha256=sha(piece)))
        offset = end
    assert b''.join((OUT / item['path']).read_bytes() for item in parts) == data
    large.append(dict(original_name=relative, original_path=str(source), bytes=len(data),
                      sha256=sha(data), reassembly='Concatenate part bytes in listed order, with no separators.', parts=parts))

names = [
    'configure-1.json', 'configure-1.log', 'configure-normal-cli.py',
    'full-normal-cli-c91f648-attempt-1.json', 'full-normal-cli-c91f648-attempt-1.log',
    'full-normal-cli-c91f648-attempt-1-progress.jsonl', 'full-normal-cli-c91f648-attempt-1-error-context.txt',
    'source-switch.json', 'source-pins-c91f648.json', 'verify-source-pins.py',
    'monitor-normal-cli-build-v2.py', 'stage-normal-cli.py',
    'stage-normal-cli-c91f648-attempt-1.json', 'stage-normal-cli-c91f648-attempt-1.log',
    'staging-native-operation-guards.json', 'inventory-normal-cli.py', 'inventory-staged-namespace.py',
    'configured-inventory-c91f648.json', 'staged-namespace-c91f648.json',
    'staged-namespace-delta-from-1d8f70d.json', 'independent-native-counts.json',
    'build-install-observations.json', 'native-installed-artifacts.json',
    'distribute-staged-namespace.py', 'distribution-runner-provenance.json',
    'staged-distribution-c91f648-summary.json', 'staged-producer-groups-c91f648.json',
    'curate-evidence.py',
]
for name in names:
    retain(BASE / name, name)
namespace = json.loads((BASE / 'staged-namespace-c91f648.json').read_text())
stage = Path(namespace['summary']['stage'])
for path in sorted((stage / 'usr/share/darling/guest-metadata').iterdir()):
    retain(path, 'installed-metadata/' + path.name)
(OUT / 'large-file-reassembly.json').write_text(json.dumps(large, indent=2) + '\n')
(OUT / 'namespace-summary.json').write_text(json.dumps(namespace['summary'], indent=2) + '\n')
configured_path = BASE / 'configured-inventory-c91f648.json'
configured = json.loads(configured_path.read_text())
(OUT / 'configured-summary.json').write_text(json.dumps(dict(
    source_sha256=sha(configured_path.read_bytes()),
    **{key: configured[key] for key in ['root_head', 'profile', 'summary', 'provenance']}), indent=2) + '\n')
checkpoint = dict(
    time_utc=datetime.now(timezone.utc).isoformat(),
    root='c91f648f8e7427407c8f36ced06da10fe126c350',
    server='e71d4d8961414a502c8034f5d9ea3185465753c5',
    xnu='59c72a5cbc6a9e666aa321ad0177ed15878c06eb',
    selected_exact_clean_repositories=147,
    configure_passed=True, full_normal_cli_build_passed=True, full_build_seconds=79.283,
    full_build_log_sha256='5d41cf6eb5282f0075b430358778577eef3a12aca787c7509798c76553ff76df',
    private_destdir_installation_passed=True, installation_seconds=7.9,
    guest_paths=11847, native_objects_including_root=11848,
    declared_paths=678, undeclared_paths=11169, declared_regular_payloads=296,
    metadata_shape_mismatches=0, absent_declarations=0, duplicate_declarations=0,
    old_catalog_records_unchanged=True, new_declared_paths=155,
    added_guest_paths=0, removed_guest_paths=0,
    changed_guest_payload_paths=['usr/lib/dyld', 'usr/lib/system/libsystem_kernel.dylib'],
    guest_native_owner='1000:1000', native_ownership_is_guest_policy=False,
    image_entry_limit=4096, authority_object_limit=1024, fits_existing_bounds=False,
    cmp0012_install_warnings=0, complete_guest_metadata=False,
    system_installation=False, installed_program_execution=False, guest_execution=False,
    runtime_qualified=False,
    prior_checkpoints=[
        dict(path='../normal-cli-build-continuation/curated-evidence',
             index_sha256='de76c4297e75b467d41be6445a950b6febd2c2154b65091d8d9be0348bc66b9e',
             scope='Immutable historical 1d8/723 build, header recoveries, failed attempts, stage and full census.'),
        dict(path='../normal-cli-build-57d514c/curated-failure', scope='Exact 57d/be08 full-build mismatched-tag failure.'),
        dict(path='../normal-cli-build-520b102/curated-failure-and-target-fix',
             index_sha256='642734f8ce2a66aa0edf8dcb66bb33e3c12eec7fc6fa7319a09672e60a153792',
             scope='Exact 520b/7bdf generated include failure and separately validated target patch.'),
    ])
(OUT / 'checkpoint.json').write_text(json.dumps(checkpoint, indent=2) + '\n')
(OUT / 'README.md').write_text('''# Exact c91f648 normal build and private installation

The clean committed c91f648/e71d4d8/59c72a5 tuple configured, completed the full normal CLI/system/core default build in 79.283 seconds, and installed into a fresh private DESTDIR in 7.9 seconds. All 147 selected repositories were exact and clean; the root/server source state stayed unchanged. The build used two jobs and a three-GiB disk reserve. The actual native darlingserver binary was installed privately and hashed, without execution.

The measured guest lower contains 11,847 paths and 11,848 unique native objects including its root: 993 directories, 9,578 regular files and 1,276 symlinks, with no hardlink alias groups. Its 678 explicit declaration paths all exist and match type/link shape. The normal install recorded 296 declared regular-file payloads. There remain 11,169 undeclared paths, and this namespace exceeds both unchanged 4,096-entry and 1,024-object bounds. This is build/install evidence, not a complete guest image or runtime qualification.

Compared with historical 1d8/723, no guest paths were added or removed. The 155 new declarations comprise 149 files, four directories and two symlinks; all prior declarations are unchanged. Two guest regular-file hashes differ (dyld and libsystem_kernel); the full before/after hashes are retained. Native owner/mode observations do not author guest ownership. The numeric full-install guard produces no CMP0012 warning in this actual install.

Producer attribution maps 10,958 undeclared paths to one configured source producer, leaves 208 unresolved, and preserves three ambiguous paths. Compact producer groups index the complete ordered census; the complete configured installer graph is retained in text segments. No guessed policy is assigned to unresolved paths.

All payloads are UTF-8 text, at most 160,000 bytes each. large-file-reassembly.json lists complete ordered byte segments, offsets and SHA256 hashes for large logs/inventories. The index binds every payload. No binaries are included. The full build's legacy-named error-context file is a retained log tail; its receipt has no first error and exit zero. Earlier failed exact tuples and their diagnostics remain in their separate immutable checkpoints.
''')
files = []
for path in sorted(OUT.rglob('*')):
    if path.is_file():
        data = path.read_bytes()
        data.decode('utf-8')
        assert len(data) <= LIMIT, (path, len(data))
        files.append(dict(path=str(path.relative_to(OUT)), bytes=len(data), sha256=sha(data)))
index = dict(files=files, file_count=len(files), total_payload_bytes=sum(row['bytes'] for row in files),
             all_payloads_utf8=True, maximum_file_bytes=LIMIT, binaries_included=False)
index_path = OUT / 'immutable-input-index.json'
index_path.write_text(json.dumps(index, indent=2) + '\n')
for path in OUT.rglob('*'):
    path.chmod(0o444 if path.is_file() else 0o555)
OUT.chmod(0o555)
print(json.dumps(dict(path=str(OUT), file_count=index['file_count'], bytes=index['total_payload_bytes'],
                      index_sha256=sha(index_path.read_bytes())), indent=2))
