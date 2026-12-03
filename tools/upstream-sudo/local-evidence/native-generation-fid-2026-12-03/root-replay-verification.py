#!/usr/bin/env python3
"""Recheck this exact hosted observation without performing native operations."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
COMMIT = '2ca800ab181e1a83ee18d3f817f53e11f1acf917'


def load(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bound(files):
    for name, expected in files.items():
        committed = subprocess.check_output(['git', '-C', str(ROOT), 'show', COMMIT + ':' + name])
        assert hashlib.sha256(committed).hexdigest() == expected, name
        assert digest(ROOT / name) == expected, name


publisher = BASE / 'publisher'
publication = json.loads((publisher / 'report.json').read_text())
native = json.loads((publisher / 'native.json').read_text())
bound(publication['source']['files'])
spec = load('publication_spec_replay', ROOT / 'tools/upstream-sudo/image-generation-native/spec.py')
assert publication['status'] == 'passed' and publication['source']['commit'] == COMMIT
assert publication['native_exit_code'] == 0
assert digest(publisher / 'native.json') == publication['native_stdout_sha256']
assert digest(publisher / 'native.stderr') == publication['native_stderr_sha256']
assert json.loads((publisher / 'source-inventory.json').read_text()) == json.loads(
    (publisher / 'source-inventory-after.json').read_text()) == publication['source']
assert json.loads((publisher / 'tool-inventory.json').read_text()) == json.loads(
    (publisher / 'tool-inventory-after.json').read_text())
assert spec.validate_native(native, publication['nonce'], publication['source']['files'],
                            publication['actor_uid'], publication['actor_gid'])
assert all(publication[key] is False and native[key] is False for key in spec.UNQUALIFIED)

fid = BASE / 'fid_identity'
report = json.loads((fid / 'report.json').read_text())
source = json.loads((fid / 'source-inventory.json').read_text())
tools = json.loads((fid / 'tool-inventory.json').read_text())
assert source['unchanged'] and source['before'] == source['after'] == report['context']['source_identity']
assert tools['unchanged'] and tools['before'] == tools['after']
bound(source['before']['files'])
module = load('fixed_fid_replay', ROOT / 'tools/upstream-sudo/managed-volume-backend/run.py')
records = module.native_records(fid / 'native.jsonl')
event = report['commands'][-1]
assert digest(fid / 'native.jsonl') == event['log_sha256']
assert digest(fid / 'native.stderr') == event['stderr_sha256']
assert records == report['native_observations'] and report['context']['source_sha'] == COMMIT
replay = module.verify_native(records, event, report['context'], report['fixture_root']['identity'],
                              report['outer_before'], Path(report['fixture_root']['path']))
assert all(replay[key] == report[key] for key in replay)
assert replay['status'] == 'completed' and len(replay['features']) == 27
assert all(value is True for value in replay['features'].values())
assert module.cleanup_evidence(records, event, report['context'], report['fixture_root']['identity'],
                                report['outer_before'], Path(report['fixture_root']['path']))
assert report['native_cleanup_verified'] and report['private_root_removed'] and report['outer_inputs_unchanged']
assert report['outer_before'] == report['outer_after']
assert all(report[key] is False for key in module.UNQUALIFIED)
for command in report['commands']:
    assert digest(fid / command['log']) == command['log_sha256'] and command['status'] == 0

# Expected absent-name observations contain an errno without object metadata.
# The fixed validator above verifies these required namespace outcomes; this
# presentation-only summary must not assume kind exists on an absent name.
symlinks = [{key: row[key] for key in ('phase', 'object')} | {
    key: row['entry'][key] for key in ('nlink', 'mode', 'uid', 'gid', 'data_hex')}
    for row in records if row['event'] == 'object-observation' and row['entry'].get('kind') == 'symlink']
handles = [row['entry']['handle'] for row in records
           if row['event'] == 'object-observation' and 'handle' in row['entry']]
verification = {
    'kind': 'root-independent-replay-of-hosted-native-receipts', 'source_commit': COMMIT,
    'run_id': 47134019353, 'run_attempt': 1,
    'publisher': {'job_id': 144351093111, 'required_features': 18,
        'passed_features': sum(value is True for value in native['features'].values()),
        'source_and_tools_stable': True, 'source_files': len(publication['source']['files']),
        'native_payload_hash_verified': True, 'native_fixture_removed': native['root_fixture_removed'],
        'all_children_reaped': native['all_children_reaped'],
        'generations_published': len(native['publications']),
        'ordinary_actor': native['ordinary_actor']['parent_observed_credentials']},
    'fid': {'job_id': 144351094392, 'records': len(records), 'required_features': 27,
        'passed_features': sum(value is True for value in replay['features'].values()),
        'source_and_tools_stable': True, 'source_files': len(source['before']['files']),
        'profile': report['profile'], 'handle_flags': report['handle_flags'], 'handle_count': len(handles),
        'handle_errors': sum(value['errno'] != 0 for value in handles),
        'handle_shapes': sorted({(value['type'], value['bytes']) for value in handles if value['errno'] == 0}),
        'native_cleanup_verified': True, 'private_root_removed': True, 'outer_inputs_unchanged': True,
        'lower_unchanged': report['lower_unchanged'], 'symlink_observations': symlinks},
    'all_broader_qualifications_false': True, 'guest_or_full_build_executed': False,
    'new_native_execution_by_replay': False,
}
(BASE / 'root-replay-verification.json').write_text(json.dumps(verification, indent=2, sort_keys=True) + '\n')
print(json.dumps(verification, indent=2, sort_keys=True))
