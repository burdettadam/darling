#!/usr/bin/env python3
"""Verify selected declared repositories against the preceding exact census."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

SOURCE = Path('/workspace/scratch/77906fa79d60/normal-cli-source')
PREVIOUS = Path('/workspace/scratch/b727ada4b839/normal-cli-build-520b102/source-pins-520b102.json')
OUT = Path(__file__).resolve().parent / 'source-pins-c91f648.json'
ROOT_PIN = 'c91f648f8e7427407c8f36ced06da10fe126c350'
SERVER_PIN = 'e71d4d8961414a502c8034f5d9ea3185465753c5'

def git(path, *args):
    return subprocess.check_output(['git', '-C', str(path), *args], text=True).strip()

assert not OUT.exists()
assert git(SOURCE, 'rev-parse', 'HEAD') == ROOT_PIN
assert not git(SOURCE, 'status', '--porcelain=v1')
previous = json.loads(PREVIOUS.read_text())
assert git(SOURCE, 'diff', '--name-only', previous['root_head'], ROOT_PIN) == 'src/external/darlingserver'
assert git(SOURCE, 'ls-tree', ROOT_PIN, 'src/external/darlingserver').split()[2] == SERVER_PIN
rows = []
for old in previous['repositories']:
    path = SOURCE / old['path']
    pin = SERVER_PIN if old['path'] == 'src/external/darlingserver' else old['pin']
    head = git(path, 'rev-parse', 'HEAD')
    status = git(path, 'status', '--porcelain=v1')
    row = dict(path=old['path'], pin=pin, head=head, tree=git(path, 'rev-parse', 'HEAD^{tree}'),
               status=status, exact=head == pin and not status)
    rows.append(row)
    assert row['exact'], row
record = dict(time_utc=datetime.now(timezone.utc).isoformat(), root_head=ROOT_PIN,
              count=len(rows), exact_clean_count=sum(row['exact'] for row in rows),
              scope=previous['scope'], previous_census_sha256=hashlib.sha256(PREVIOUS.read_bytes()).hexdigest(),
              only_changed_selected_pin='src/external/darlingserver', other146pins_unchanged=True,
              repositories=rows)
OUT.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({key: record[key] for key in ('time_utc', 'root_head', 'count', 'exact_clean_count')}))
