from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess


base = Path(__file__).resolve().parent
source = base / 'normal-cli-source'
evidence = base / 'normal-cli-build-evidence'
census = json.loads((evidence / 'source-pins-1d8f70d-architecture.json').read_text())
repositories = [{'path': '.', 'pin': census['root_head']}, *census['repositories']]
parser = argparse.ArgumentParser()
parser.add_argument('--label', required=True)
args = parser.parse_args()
if not re.fullmatch('[a-zA-Z0-9_.-]+', args.label):
    parser.error('Label must be a plain filename component')
destination = evidence / ('selected-materialized-lfs-audit-' + args.label + '.json')
if destination.exists():
    raise SystemExit('Refusing to overwrite a preserved LFS audit')


def audit(item):
    repository = source / item['path']

    def git(*args, **kwargs):
        return subprocess.check_output(['git', '-C', str(repository), *args], **kwargs)

    tracked = git('ls-files', '-z').decode().split('\0')
    materialized = [name for name in tracked if name and
                    ((repository / name).is_file() or (repository / name).is_symlink())]
    fields = git('check-attr', '--cached', '-z', '--stdin', 'filter',
                 input=('\0'.join(materialized) + '\0').encode()).decode().split('\0')
    paths = [fields[position] for position in range(0, len(fields) - 2, 3)
             if fields[position + 2] == 'lfs']
    rows = []
    for name in paths:
        row = dict(path=name)
        mode = git('ls-files', '--stage', '--', name).split(maxsplit=1)[0].decode()
        if mode == '120000':
            path = repository / name
            row.update(status='tracked_symlink_not_lfs_payload', git_mode=mode,
                       symlink_present=path.is_symlink(), resolves=path.exists())
            rows.append(row)
            continue
        pointer_size = int(git('cat-file', '-s', 'HEAD:' + name))
        if pointer_size > 1024:
            row.update(status='noncanonical_index_entry', git_blob_bytes=pointer_size)
            rows.append(row)
            continue
        pointer = git('show', 'HEAD:' + name)
        match = re.fullmatch(rb'version https://git-lfs.github.com/spec/v1\n'
                             rb'oid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n', pointer)
        if not match:
            row.update(status='noncanonical_pointer', git_blob_bytes=pointer_size)
            rows.append(row)
            continue
        path = repository / name
        expected = match.group(1).decode()
        size = int(match.group(2))
        row.update(expected_sha256=expected, expected_bytes=size, pointer_bytes=len(pointer))
        if path.is_symlink():
            row.update(status='unexpected_symlink')
        elif path.stat().st_size == len(pointer) and path.read_bytes() == pointer:
            row.update(status='unmaterialized_pointer', actual_bytes=len(pointer))
        elif path.stat().st_size != size:
            row.update(status='materialized_size_mismatch', actual_bytes=path.stat().st_size)
        else:
            value = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    value.update(block)
            actual = value.hexdigest()
            row.update(status='materialized_verified' if actual == expected else 'materialized_hash_mismatch',
                       actual_bytes=size, actual_sha256=actual)
        rows.append(row)
    return dict(repository=item['path'], expected_pin=item['pin'],
                head=git('rev-parse', 'HEAD').decode().strip(),
                tracked_paths=len([name for name in tracked if name]),
                materialized_tracked_paths=len(materialized), lfs_paths=rows)


with ThreadPoolExecutor(max_workers=4) as pool:
    rows = list(pool.map(audit, repositories))
result = dict(
    schema='darling.selected-materialized-lfs-audit/v1',
    time_utc=datetime.now(timezone.utc).isoformat(), root_head=census['root_head'],
    scope='Root and 142 selected repository checkouts. Attributes are checked from the index for materialized tracked files only; sparse unmaterialized optional paths are outside this scope. This is a superset of current compile and explicit install file paths, not a full transitive include or installed image claim.',
    method='Git tracked paths and cached attributes; at most 1024 bytes of canonical pointer metadata per LFS path; materialized payloads are streamed only for SHA-256 verification and never displayed.',
    repositories=rows, repository_count=len(rows),
    materialized_tracked_paths=sum(row['materialized_tracked_paths'] for row in rows),
    lfs_paths=sum(len(row['lfs_paths']) for row in rows),
    remaining_pointers=[dict(repository=row['repository'], **path) for row in rows
                        for path in row['lfs_paths'] if path['status'] == 'unmaterialized_pointer'],
    mismatches=[dict(repository=row['repository'], **path) for row in rows
                for path in row['lfs_paths'] if path['status'] not in ['unmaterialized_pointer', 'materialized_verified', 'tracked_symlink_not_lfs_payload']],
    classification_correction='Git mode 120000 is checked before LFS pointer parsing. An LFS attribute matching a real tracked symlink does not make that symlink a missing payload. The initial audit and its noncanonical-pointer classification remain separately preserved.',
    code_changes=False, system_installation=False, guest_execution=False,
    body_contents_displayed=False)
destination.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({key: value for key, value in result.items() if key != 'repositories'}, indent=2))
print('receipt_sha256', hashlib.sha256(destination.read_bytes()).hexdigest())
