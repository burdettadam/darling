#!/usr/bin/env python3
"""Extract original evidence bytes from a completed workflow's decoded job log."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-log', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    raw = args.raw_log.read_bytes()
    lines = raw.decode('utf-8').splitlines(keepends=True)
    groups, current, parts = {}, None, []
    for raw_line in lines:
        line = re.sub(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ', '', raw_line)
        found = re.fullmatch(r'(?:##\[group\]|::group::)composefs-authority-linux73/([^\r\n]+)\r?\n?', line)
        if found:
            require(current is None, 'nested evidence group')
            current, parts = found.group(1), []
            require(current not in groups, 'duplicate evidence group: ' + current)
            continue
        if current is None:
            continue
        if re.fullmatch(r'(?:##\[endgroup\]|::endgroup::)\r?\n?', line):
            value = ''.join(parts)
            require(value.endswith('\n'), 'missing printed group separator')
            # The exact workflow writes one newline after cat, including an empty file.
            value = value[:-1].encode('utf-8')
            require(re.fullmatch('[A-Za-z0-9_./-]+', current) and not current.startswith('/') and
                    all(part not in ('', '.', '..') for part in current.split('/')),
                    'unsafe group path')
            groups[current] = value
            current, parts = None, []
        else:
            parts.append(line)
    require(current is None, 'truncated evidence group')
    require('guest/native.json' in groups and 'report.json' in groups, 'missing primary evidence groups')
    for name, value in groups.items():
        target = args.work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(value)
    report = json.loads(groups['report.json'])
    transport = report['transport']['files']
    require(len(transport) == 7, 'unexpected guest transport membership')
    reconciliation = []
    for name, row in sorted(transport.items()):
        value = groups['guest/' + name]
        require(row['status'] == 'extracted' and row['bytes'] == len(value) and row['sha256'] == sha(value),
                'guest transport bytes differ: ' + name)
        preserved = 'sources-before.json' if name.startswith('sources-') else \
            'guest/tools-before.json' if name.startswith('tools-') else 'guest/' + name
        reconciliation.append({'guest_file': name, 'preserved_as': preserved,
                               'bytes': len(value), 'sha256': sha(value), 'transport_match': True})
    duplicate_groups = {
        'sources-before.json': ['sources-after.json', 'guest/sources-before.json', 'guest/sources-after.json'],
        'tools-before.json': ['tools-after.json'],
        'guest/tools-before.json': ['guest/tools-after.json'],
    }
    deduplicated = []
    absent = []
    for name, others in duplicate_groups.items():
        original = groups[name]
        found = []
        for other in others:
            if other not in groups:
                absent.append(other)
                continue
            require(groups[other] == original, 'inventory bytes differ: ' + other)
            found.append(other)
        deduplicated.append({'preserved': name, 'identical_originals': found, 'bytes': len(original)})
    chosen = ('report.json', 'build-report.json', 'guest-input.json', 'probe-runtime.json',
              'sources-before.json', 'tools-before.json', 'guest/guest-report.json',
              'guest/native.json', 'guest/native.stderr', 'guest/tools-before.json')
    for name in chosen:
        target = args.evidence / name
        target.parent.mkdir(parents=True, exist_ok=True)
        require(not target.exists(), 'evidence already exists: ' + name)
        shutil.copyfile(args.work / name, target)
    extraction = {
        'format': 1, 'full_job_log_bytes': len(raw), 'full_job_log_sha256': sha(raw),
        'group_count': len(groups), 'group_names': sorted(groups),
        'guest_transport_reconciliation': reconciliation, 'inventory_deduplication': deduplicated,
        'unobserved_inventories': absent,
        'inventory_comparison': 'Exact original UTF-8 JSON bytes and final newline compared in the decoded GitHub job log.',
    }
    (args.work / 'extraction.json').write_text(json.dumps(extraction, indent=2, sort_keys=True) + '\n')
    native = json.loads(groups['guest/native.json'])
    guest = json.loads(groups['guest/guest-report.json'])
    print(json.dumps({'groups': len(groups), 'log_bytes': len(raw), 'log_sha256': sha(raw),
        'statuses': {'host': report['status'], 'guest': guest['status'], 'native': native['status']},
        'joins': {k: native[k] for k in ('authority_joined', 'capture_drop_joined', 'startup_owner_joined')},
        'cleanup': {k: native.get(k) for k in ('root_fixture_removed', 'all_children_reaped', 'outer_mounts_unchanged', 'private_proc_verified', 'private_proc_removed')},
        'startup_cases': {k: {'status': v.get('status'), 'root_fixture_removed': v.get('root_fixture_removed'),
                              'error': v.get('error')} for k,v in native.get('authority', {}).get('startup', {}).get('cases', {}).items()},
        'transport_files_reconciled': len(reconciliation), 'unobserved_inventories': absent}))


if __name__ == '__main__':
    main()
