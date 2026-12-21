#!/usr/bin/env python3
"""Recover this pre-VM failure without requiring or synthesizing native output.

Reuses the established job-group reconstruction: strip only GitHub timestamps
and remove exactly the one newline appended after cat by the bound workflow.
No network, build, mount, repository mutation or CI lookup is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


SERVER = 'src/external/darlingserver'
MODULE = 'tools/upstream-sudo/composefs-backing'
OUTCOMES = ('authority_joined', 'capture_drop_joined', 'startup_owner_joined',
            'source_fd_contract_joined', 'startup_coordinator_joined')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def git(checkout, *arguments):
    return subprocess.check_output(['/usr/bin/git', '-C', str(checkout), *arguments], timeout=30)


def bound_blobs(checkout, commit, rows, prefix=''):
    names = sorted(rows)
    require(0 < len(names) <= 512, 'source inventory size differs')
    for name in names:
        require(re.fullmatch('[A-Za-z0-9_./-]+', name) and not name.startswith('/') and
                all(part not in ('', '.', '..') for part in name.split('/')) and name.startswith(prefix),
                'unsafe source inventory name')
        require(re.fullmatch('[0-9a-f]{64}', rows[name]), 'invalid source digest')
    requests = ''.join(commit + ':' + name[len(prefix):] + '\n' for name in names).encode()
    result = subprocess.run(['/usr/bin/git', '-C', str(checkout), 'cat-file', '--batch'],
        input=requests, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    require(result.returncode == 0, 'Git source read failed')
    raw, offset, total = result.stdout, 0, 0
    for name in names:
        end = raw.find(b'\n', offset)
        require(end >= offset, 'truncated Git object header')
        fields = raw[offset:end].split()
        require(len(fields) == 3 and fields[1] == b'blob', 'source is not a Git blob')
        count = int(fields[2])
        require(0 <= count <= 32 * 1024**2, 'source blob exceeds bound')
        body = raw[end + 1:end + 1 + count]
        require(len(body) == count and raw[end + 1 + count:end + 2 + count] == b'\n' and
                sha(body) == rows[name], 'source differs from executed Git object: ' + name)
        offset, total = end + 2 + count, total + count
    require(offset == len(raw), 'extra Git object response')
    return {'files': len(names), 'bytes': total, 'all_hashes_match_commit': True}


def ordinary_ci_checks(log):
    """Parse only this failed attempt's complete ordinary CI summaries.

    This intentionally does not import the later native-recovery driver, run a
    current test suite, infer a native result, or accept future suite counts.
    """
    found = re.findall(r'^Ran (\d+) tests in ([0-9.]+)s\n\s*\n(OK[^\n]*)\n', log, re.MULTILINE)
    require(len(found) == 4, 'expected exactly four CI Python contract suites')
    checks = {}
    for name, row, count in zip(('vm', 'startup', 'dependency', 'source-fd'), found, (20, 33, 11, 19)):
        require(int(row[0]) == count and row[2] == 'OK',
                'this pre-VM attempt has a changed test count, failure or skip: ' + name)
        checks[name] = {'tests': count, 'elapsed_seconds': float(row[1]), 'result': row[2],
            'skipped': 0, 'command': 'python3 -I -B ' + MODULE + '/test-' + name + '-contract.py'}
    require(not any(line.startswith('test_') and ' ... skipped ' in line for line in log.splitlines()),
            'this pre-VM attempt contains an unexpected prerequisite skip')
    summaries = re.findall(r'^([1-9][0-9]*) coordinator checks passed\s*$', log, re.MULTILINE)
    passes = re.findall(r'^PASS: [^\n]+$', log, re.MULTILINE)
    require(summaries == ['71'] and len(passes) == 71,
            'coordinator summary differs from the observed 71 ordinary pass lines')
    checks['coordinator'] = {'assertions': 71, 'passed': 71, 'failed': 0,
        'command': 'timeout -s KILL 60 sh ' + SERVER + '/tests/run-startup-composefs-coordinator.sh',
        'scope': 'Ordinary fixed-exec/child mechanics with a test-only static executable and model capture refusal.'}
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-log', type=Path, required=True)
    parser.add_argument('--workflow', type=Path, required=True)
    parser.add_argument('--checkout', type=Path, required=True)
    args = parser.parse_args()
    destination = Path(__file__).resolve().parent
    raw = args.raw_log.read_bytes()
    require(len(raw) <= 2 * 1024**2, 'decoded log exceeds attempt bound')
    plain = re.sub(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ', '',
                   raw.decode('utf-8'), flags=re.MULTILINE)
    groups, active, parts = {}, None, []
    for line in plain.splitlines(keepends=True):
        match = re.fullmatch(r'(?:##\[group\]|::group::)composefs-authority-linux73/([^\r\n]+)\r?\n?', line)
        if match:
            name = match[1]
            require(active is None and name not in groups and re.fullmatch('[A-Za-z0-9_./-]+', name) and
                    not name.startswith('/') and all(part not in ('', '.', '..') for part in name.split('/')),
                    'unsafe or repeated evidence group')
            active, parts = name, []
        elif active is not None and re.fullmatch(r'(?:##\[endgroup\]|::endgroup::)\r?\n?', line):
            value = ''.join(parts)
            require(value.endswith('\n'), 'missing workflow group separator')
            groups[active] = value[:-1].encode('utf-8')
            active, parts = None, []
        elif active is not None:
            parts.append(line)
    require(active is None, 'truncated evidence group')
    expected = {'report.json', 'commands.json', 'sources-before.json', 'tools-before.json', 'Cargo.lock'}
    expected.update('commands/%02d.%s' % (index, stream) for index in range(10) for stream in ('stdout', 'stderr'))
    require(set(groups) == expected, 'pre-VM evidence group membership differs')
    host, commands, sources = (json.loads(groups[name]) for name in ('report.json', 'commands.json', 'sources-before.json'))
    workflow_raw = args.workflow.read_bytes()
    workflow = json.loads(workflow_raw)
    require(workflow['run_id'] == 47443062762 and workflow['run_attempt'] == 1 and
            workflow['repository'] == 'burdettadam/darling' and workflow['conclusion'] == 'failure' and
            len(workflow['jobs']) == 1 and workflow['jobs'][0]['id'] == 145425514544 and
            workflow['jobs'][0]['conclusion'] == 'failure', 'workflow invocation differs')
    root_commit, server_commit = workflow['head_sha'], workflow['server_commit']
    require(re.fullmatch('[0-9a-f]{40}', root_commit) and re.fullmatch('[0-9a-f]{40}', server_commit),
            'invalid executed source tuple')
    require(host['root_commit'] == root_commit and host['github_run_id'] == str(workflow['run_id']) and
            host['github_run_attempt'] == '1' and host['status'] == 'blocked' and
            host['vm_launched'] is False and host['native_launched'] is False and
            all(host.get(key) is False for key in OUTCOMES), 'host failed-stage result differs')
    require(all(value is False for key, value in host.items() if key.endswith('_qualified') or key == 'runtime_admitted'),
            'failed build expanded qualification')
    require(git(args.checkout, 'rev-parse', root_commit + '^{tree}').decode().strip() == workflow['head_tree'] and
            git(args.checkout / SERVER, 'rev-parse', server_commit + '^{tree}').decode().strip() == workflow['server_tree'],
            'executed tree identities differ')
    gitlink = git(args.checkout, 'ls-tree', root_commit, SERVER).decode().strip()
    require(gitlink == '160000 commit ' + server_commit + '\t' + SERVER, 'server gitlink differs')
    authority = sources['authority']
    require(authority['server_commit'] == server_commit and
            sha(encoded(authority['source_files'])) == authority['source_digest'], 'authority source binding differs')
    root_sources = {name: value for name, value in sources.items() if name != 'authority'}
    source_checks = {'root': bound_blobs(args.checkout, root_commit, root_sources),
        'server': bound_blobs(args.checkout / SERVER, server_commit, authority['source_files'], SERVER + '/')}
    require(len(commands) == 10 and all(row['exit_code'] == 0 and row['process_reaped'] is True for row in commands[:-1]),
            'pre-failure command sequence differs')
    failed = commands[-1]
    require(failed['label'] == 'build dedicated static Composefs mount helper' and
            failed['exit_code'] == 101 and failed['process_reaped'] is True,
            'failure is not the recorded static helper build')
    streams = []
    for index, command in enumerate(commands):
        for stream in ('stdout', 'stderr'):
            name = 'commands/%02d.%s' % (index, stream)
            value = groups[name]
            require(command[stream] == name and command[stream + '_bytes'] == len(value) and
                    command[stream + '_sha256'] == sha(value), 'command stream does not match its recorded bytes')
            streams.append({'name': name, 'bytes': len(value), 'sha256': sha(value),
                'record_match': True, 'preserved': name != 'commands/07.stdout'})
    linker_error = groups['commands/09.stderr'].decode()
    undefined = re.findall(r'undefined symbol: (jent_[a-z0-9_]+)', linker_error)
    require(undefined == ['jent_version', 'jent_entropy_collector_alloc', 'jent_read_entropy',
                         'jent_entropy_collector_free', 'jent_entropy_init_ex'] and
            'libcrypto.a' in linker_error and 'collect2: error: ld returned 1 exit status' in linker_error,
            'static linker failure differs')
    require('RUSTFLAGS=-C target-feature=+crt-static' in failed['argv'] and
            'OPENSSL_STATIC=1' in failed['argv'], 'failed static build flags differ')
    lock_path = MODULE + '/probe/Cargo.lock'
    require(sha(groups['Cargo.lock']) == root_sources[lock_path] and
            groups['Cargo.lock'] == git(args.checkout, 'show', root_commit + ':' + lock_path), 'printed Cargo.lock differs')
    metadata = json.loads(groups['commands/07.stdout'])
    nodes = {row['id']: row for row in metadata['resolve']['nodes']}
    selected_packages = []
    for package in metadata['packages']:
        if package['name'] in ('composefs', 'composefs-ioctls', 'openssl', 'openssl-sys', 'composefs-probe'):
            selected_packages.append({key: package[key] for key in ('name', 'version', 'source', 'manifest_path', 'id')} |
                                     {'features': nodes[package['id']]['features']})
    require(len(selected_packages) == 5 and all(row['features'] == [] and row['source'] is None and
            '/composefs-source/crates/' in row['manifest_path'] for row in selected_packages
            if row['name'] in ('composefs', 'composefs-ioctls')), 'resolved Composefs profile differs')
    patch_path = MODULE + '/patches/composefs-source-fd.json'
    patch = json.loads(git(args.checkout, 'show', root_commit + ':' + patch_path))
    require(commands[3]['argv'][-1] == patch['upstream_revision'], 'fetched upstream revision differs')
    ci_checks = ordinary_ci_checks(plain)
    require(all(row.get('skipped', 0) == 0 for row in ci_checks.values()), 'unexpected CI prerequisite skip')
    start = plain.index('....................\n')
    end = plain.index('71 coordinator checks passed\n', start) + len('71 coordinator checks passed\n')
    ordinary_log = plain[start:end].encode()
    for name, value in groups.items():
        if name == 'commands/07.stdout':
            continue
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(value)
    (destination / 'workflow.json').write_bytes(workflow_raw)
    (destination / 'ordinary-checks.log').write_bytes(ordinary_log)
    runner_groups = {}
    for name in ('Operating System', 'Runner Image'):
        match = re.search(r'^##\[group\]' + re.escape(name) + r'\n(.*?)^##\[endgroup\]', plain, re.M | re.S)
        require(match is not None, 'runner environment group absent')
        runner_groups[name] = match[1]
    package_lines = [line for line in plain.splitlines() if re.match(r'^Setting up (libssl-dev:amd64|libssl3t64:amd64|openssl|openssl-provider-legacy) \(', line)]
    require(len(package_lines) == 4, 'observed OpenSSL package setup differs')
    write_json(destination / 'runner-environment.json', {'groups': runner_groups, 'openssl_package_setup_lines': package_lines,
        'scope': 'Observed CI host setup from the same decoded raw log; the Linux 7.3 guest was not launched.',
        'raw_log_sha256': sha(raw), 'archive_sha256_observed': False})
    write_json(destination / 'cargo-metadata-summary.json', {
        'command_index': 7, 'omitted_stdout_bytes': len(groups['commands/07.stdout']),
        'omitted_stdout_sha256': sha(groups['commands/07.stdout']), 'package_count': len(metadata['packages']),
        'selected_packages': selected_packages, 'lock_sha256': sha(groups['Cargo.lock']),
        'reconstruction': 'Use the exact recorded cargo metadata --locked command, bound lock/manifest, pinned patched dependency and recorded toolchain. Absolute runner work paths appear in the original output.',
        'patch_contract_from_executed_root': patch,
        'limitation': 'The static build failed before build-report.json was written; no completed helper executable or post-build source/tool stability receipt is claimed.'})
    absent = ['build-report.json', 'guest-input.json', 'prepare-report.json', 'probe-runtime.json',
        'sources-after.json', 'tools-after.json', 'guest/guest-report.json', 'guest/native.json',
        'guest/native.stderr', 'guest/sources-before.json', 'guest/sources-after.json',
        'guest/tools-before.json', 'guest/tools-after.json', 'serial-tail.log']
    extraction = {'format': 1, 'kind': 'composefs-coordinator-pre-vm-failure-extraction',
        'raw_log_bytes': len(raw), 'raw_log_sha256': sha(raw), 'raw_log_lines': len(raw.splitlines()),
        'workflow_bytes': len(workflow_raw), 'workflow_sha256': sha(workflow_raw),
        'group_count': len(groups), 'groups': {name: {'bytes': len(value), 'sha256': sha(value),
            'preserved': name != 'commands/07.stdout'} for name, value in sorted(groups.items())},
        'command_streams': streams, 'all_command_streams_reconciled': True,
        'omissions': {'commands/07.stdout': 'Large Cargo metadata stdout omitted after exact command-record reconciliation; graph, original hash/size and reproduction inputs preserved separately.'},
        'absent_outputs': absent, 'guest_transport_reconciliation': 'not applicable: VM was not launched',
        'method': 'Strip timestamp prefixes only; remove the single extra workflow newline after each cat. Preserve exact original command stderr including the full static linker error.',
        'ci_summary_parser': 'Embedded fixed-count parser for this pre-VM attempt: Python20/33/11/19 and coordinator71, with no skips.',
        'recovery_script_sha256': sha(Path(__file__).read_bytes())}
    write_json(destination / 'extraction.json', extraction)
    verification = {'format': 1, 'kind': 'composefs-coordinator-pre-vm-failure-verification',
        'status': 'verified-failed-attempt', 'host_status': host['status'], 'workflow_conclusion': workflow['conclusion'],
        'run_id': workflow['run_id'], 'run_attempt': 1, 'job_id': workflow['jobs'][0]['id'],
        'root_commit': root_commit, 'root_tree': workflow['head_tree'], 'server_commit': server_commit,
        'server_tree': workflow['server_tree'], 'root_server_gitlink_matches': True,
        'source_checks': source_checks, 'authority_source_digest': authority['source_digest'],
        'root_source_digest': sha(encoded(root_sources)), 'original_before_inventory_sha256': sha(groups['sources-before.json']),
        'source_hashes_match_committed_objects': True, 'current_worktree_sources_used_for_verification': False,
        'failure': {'stage': failed['label'], 'command_index': 9, 'cargo_exit_code': failed['exit_code'],
            'linker_exit_code': 1, 'process_reaped': True, 'undefined_symbols': undefined,
            'referencing_archive': '/usr/lib/x86_64-linux-gnu/libcrypto.a',
            'complete_stderr': 'commands/09.stderr', 'stderr_bytes': len(groups['commands/09.stderr']),
            'stderr_sha256': sha(groups['commands/09.stderr'])},
        'ordinary_ci_checks': ci_checks,
        'pre_failure_commands_passed': 9, 'compiled_cpp_fixture_and_ordinary_refusal_passed': True,
        'dynamic_probe_build_passed': True, 'static_helper_build_passed': False,
        'vm_launched': False, 'native_launched': False, 'native_cases_executed': 0,
        'native_source_fd_injections_executed': 0, 'guest_outputs_present': False,
        'component_outcomes': {name: host[name] for name in OUTCOMES},
        'qualification_fields': {name: value for name, value in host.items() if name.endswith('_qualified') or name == 'runtime_admitted'},
        'runner_environment': 'runner-environment.json',
        'post_build_source_stability_observed': False, 'post_build_tool_stability_observed': False,
        'recovery_did_not_run_native_operations': True, 'recovery_did_not_fetch_ci_or_network': True,
        'ordinary_check_log': {'path': 'ordinary-checks.log', 'bytes': len(ordinary_log), 'sha256': sha(ordinary_log)}}
    write_json(destination / 'verification.json', verification)
    print(json.dumps({'status': verification['status'], 'raw_log_bytes': len(raw), 'raw_log_sha256': sha(raw),
        'groups': len(groups), 'command_streams_reconciled': len(streams), 'source_checks': source_checks,
        'failure': verification['failure'], 'ordinary_counts': {key: value.get('tests', value.get('assertions')) for key, value in ci_checks.items()},
        'omitted_metadata_bytes': len(groups['commands/07.stdout'])}, indent=2))


if __name__ == '__main__':
    main()
