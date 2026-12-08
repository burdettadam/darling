#!/usr/bin/env python3
"""Offline recovery for the explicit format-5 initial Mach-O investigation.

Reuse the existing byte extractor, frozen VM validators and native build source
checker. Core compiler/output inventories are hash-bound observations; this
tool does not claim to reproduce binaries or independently rehash every core
dependency repository. Failed pre-VM builds retain their original log groups.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


helper = load('initial_recovery_native', HERE.parent / 'composefs-backing/recover-server.py')
c = load('initial_recovery_contract', HERE / 'contract.py')
require, write_once = c.require, helper.write_once
CORE = tuple('initial-macho-core/' + name for name in (
    'core-build-receipt.json', 'core-build-inventory.json', 'runtime-manifest.json', 'native-runtime.json'))
INITIAL_RECEIPT = 'server-startup/initial-macho-receipt.json'
PRESERVED = tuple(helper.ORIGINAL_FILES) + CORE + (INITIAL_RECEIPT,)


def groups(raw):
    helper.common.safe_log_groups(raw)
    current, parts, result = None, [], {}
    for line in helper.transport_log(raw).splitlines(keepends=True):
        match = re.fullmatch(r'(?:##\[group\]|::group::)composefs-authority-linux73/([^\r\n]+)\r?\n?', line)
        if match:
            require(current is None and match[1] not in result, 'nested or duplicate evidence group')
            current = match[1]; c.relative_name(current); parts = []
        elif current is not None and re.fullmatch(r'(?:##\[endgroup\]|::endgroup::)\r?\n?', line):
            content = ''.join(parts)
            require(content.endswith('\n'), 'original group separator is absent')
            result[current] = content[:-1].encode('utf-8'); current, parts = None, []
        elif current is not None:
            parts.append(line)
    require(current is None, 'truncated evidence group')
    return result


def extract(args):
    raw = args.raw_log.read_bytes(); observed = groups(raw)
    if 'guest-input.json' not in observed or 'guest/native.json' not in observed:
        require(not args.evidence.exists() or not any(args.evidence.iterdir()), 'failure evidence directory is not fresh')
        require(not args.work.exists() or not any(args.work.iterdir()), 'failure recovery work is not fresh')
        selected = {name: value for name, value in observed.items() if
                    name.startswith(('initial-macho-core/', 'initial-macho-core-build/', 'server-startup/', 'server-startup-build/')) or
                    name in ('report.json', 'commands.json', 'prepare-report.json')}
        for name, value in selected.items():
            write_once(args.evidence / name, value)
        write_once(args.evidence / 'workflow.json', args.workflow.read_bytes())
        write_once(args.work / 'extraction.json', c.encoded({'format': 1, 'pre_vm_failure': True,
            'full_job_log': c.reference(raw), 'groups': sorted(selected)}))
        return
    # The historical extractor's transport and deduplication rules are shared;
    # format5 is then checked explicitly, never disguised as historical format4.
    helper.selection.extract(args)
    invocation = helper.read_json(args.evidence / 'guest-input.json')
    require(invocation.get('format') == 5 and 'initial_macho' in invocation, 'initial recovery requires input format5')
    binding = c.validate_binding(invocation['initial_macho'])
    needed = dict(zip(CORE, (binding[key] for key in ('core_receipt', 'core_inventory', 'runtime_manifest', 'native_runtime'))))
    needed[INITIAL_RECEIPT] = binding['fixture_receipt']
    for leaf, key in (('build-inventory.json', 'build_inventory'), ('build-receipt.json', 'build_receipt'), ('runtime.json', 'runtime_manifest')):
        needed['server-startup/' + leaf] = invocation['server_startup'][key]
    for name, expected in needed.items():
        require(name in observed and c.reference(observed[name]) == expected, 'bound initial build group differs: ' + name)
        previous = args.work / name
        if previous.exists() and previous.read_bytes() != observed[name]:
            write_once(args.work / 'historical-group-diagnostics' / name, previous.read_bytes())
            previous.unlink()
        write_once(previous, observed[name]); write_once(args.evidence / name, observed[name])


def freeze(args, invocation):
    require(invocation.get('format') == 5 and invocation.get('mode') == 'authority' and
            invocation.get('root_commit') == args.root_commit and
            invocation.get('authority', {}).get('server_commit') == args.server_commit,
            'executed initial source tuple differs')
    c.validate_binding(invocation.get('initial_macho'))
    root, seen = args.work / 'frozen-source', set()
    for mapping, repository, commit, prefix in (
        (invocation['source_files'], args.checkout, args.root_commit, ''),
        (invocation['authority']['source_files'], args.checkout / helper.SERVER, args.server_commit, helper.SERVER + '/')):
        require(isinstance(mapping, dict) and len(mapping) <= 30000, 'frozen source map exceeds bound')
        for name, expected in mapping.items():
            c.relative_name(name); helper.hexadecimal(expected, 64, 'frozen source')
            require(name not in seen and (not prefix or name.startswith(prefix)), 'frozen source maps overlap')
            seen.add(name)
            raw = helper.git_bytes(repository, 'show', commit + ':' + name[len(prefix):])
            require(helper.sha(raw) == expected, 'frozen source content differs: ' + name)
            target = root / name
            require(all(not ancestor.is_symlink() for ancestor in target.parents if ancestor != root.parent),
                    'frozen source has symlink ancestry')
            write_once(target, raw)
    require({path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()} == seen,
            'frozen initial source membership differs')
    api = load('initial_frozen_vm', root / helper.MODULE / 'vm-run.py')
    api.validate_contract(invocation)
    require(api.source_inventory(root, committed=False, authority=True, server_startup=True, initial_macho=True) ==
            invocation['source_files'] and api.authority_controller().source_files(root) == invocation['authority']['source_files'],
            'frozen initial validator membership differs')
    return root, api


def core_evidence(args, invocation, frozen):
    binding = invocation['initial_macho']
    for name, key in zip(CORE, ('core_receipt', 'core_inventory', 'runtime_manifest', 'native_runtime')):
        require(c.reference((args.evidence / name).read_bytes()) == binding[key], 'core evidence bytes differ: ' + key)
    core = helper.read_json(args.evidence / CORE[0], c.MAX_RECEIPT)
    api = load('initial_frozen_core_contract', frozen / c.MODULE / 'contract.py')
    # Decode with the executed contract. Older pinned evidence is plain JSON;
    # new evidence binds the exact envelope while retaining the same inner map.
    inventory = (api.read_core_inventory(args.evidence / CORE[1]) if hasattr(api, 'read_core_inventory')
                 else helper.read_json(args.evidence / CORE[1], api.MAX_INVENTORY))
    manifest = helper.read_json(args.evidence / CORE[2], c.MAX_INVENTORY)
    runtime = helper.read_json(args.evidence / CORE[3], c.MAX_RECEIPT)
    builder = load('initial_frozen_core_builder', frozen / c.MODULE / 'build.py')
    require(core.get('format') == inventory.get('format') == 1 and
        core.get('kind') == 'darling-initial-macho-core-build' and core.get('status') == 'completed' and
        inventory.get('kind') == 'darling-initial-macho-core-inputs' and core.get('stubs') is False and
        core.get('macho_guest_executed') is False, 'source-built core receipt incomplete or misqualified')
    require(all(core.get(key) == binding[key] for key in ('root_commit', 'server_commit', 'xnu_commit',
        'core_inventory', 'runtime_manifest', 'native_runtime', 'mldr', 'images')),
        'core runtime does not join initial binding')
    sources = inventory['sources']; repositories, files = sources['repositories'], sources['files']
    require(isinstance(repositories, dict) and 5 <= len(repositories) <= 2000 and
        isinstance(files, dict) and 1000 <= len(files) <= 500000 and core['source_files'] == len(files),
        'core recorded source closure exceeds bounds or differs')
    for name, row in repositories.items():
        if name != '.': c.relative_name(name)
        require(isinstance(row, dict) and set(row) == {'commit', 'tree'}, 'core repository fields differ')
        for key in ('commit', 'tree'): helper.hexadecimal(row[key], 40, 'recorded core source')
    require(repositories['.']['commit'] == args.root_commit and
        repositories[helper.SERVER]['commit'] == args.server_commit and
        repositories['src/external/xnu']['commit'] == binding['xnu_commit'], 'core component commits differ')
    for name, row in files.items():
        c.relative_name(name); c.relative_name(row['path'])
        require(row['repository'] in repositories and row['mode'] in ('100644', '100755', '120000') and
            row['kind'] == ('symlink' if row['mode'] == '120000' else 'file') and
            name == (row['path'] if row['repository'] == '.' else row['repository'] + '/' + row['path']),
            'recorded core source membership differs')
        helper.hexadecimal(row['blob'], 40, 'core source blob')
        helper.metadata({key: row[key] for key in ('bytes', 'sha256')}, 'recorded materialized core input')
    compiled = inventory['compiled_project_inputs']
    require(isinstance(compiled, dict) and len(compiled) == core['compiled_project_inputs'] and
        all(name in files and files[name]['kind'] == 'file' and row == {key: files[name][key] for key in ('bytes', 'sha256')}
            for name, row in compiled.items()) and
        all(name in compiled for name in ('src/startup/mldr/mldr.c', 'src/startup/mldr/loader.c', 'src/startup/mldr/initial_image.c')) and
        any('/dyld/' in name for name in compiled) and any('/libsystem_kernel/' in name for name in compiled),
        'required actual core compiler inputs are absent or outside recorded source')
    require(inventory['configuration'] == list(builder.CONFIGURATION) and inventory['runtime_components'] == list(builder.RUNTIME_COMPONENTS),
        'core graph configuration or runtime profile differs')
    commands = inventory['commands']
    require([row.get('stage') for row in commands] == ['configure', 'build', 'install', 'policy-caller', 'sign-policy-caller', 'package-mldr'] and
        all(row.get('status') == 'completed' and row.get('returncode') == 0 for row in commands), 'actual core build stages incomplete')
    if hasattr(builder, 'POLICY_CALLER_MODE'):
        caller = inventory['policy_caller']
        source = 'tools/upstream-sudo/policy/command.c'
        arguments = commands[3]['arguments']
        defines = list(builder.POLICY_CALLER_DEFINES)
        require(caller.get('source') == source and caller.get('mode') == builder.POLICY_CALLER_MODE and
            caller.get('defines') == defines and caller.get('source_file') == c.reference((frozen / source).read_bytes()) and
            arguments[1:4] == ['-Wall', '-Wextra', '-Werror'] and arguments[4:4 + len(defines)] == defines and
            len(arguments) == 8 + len(defines) and arguments[4 + len(defines)].endswith('/' + source),
            'guest memory caller is not bound to the executed source and build mode')
    stages = core['mldr_stages']
    require(stages == inventory['mldr_stages'] and stages['built'] == stages['installed'] and
        stages['packaged'] == binding['mldr'] and stages['packaged'] != stages['built'], 'native loader stages differ')
    packaging = inventory['elf_packaging']
    require(packaging.get('interpreter') == builder.INTERPRETER and packaging.get('rpath') == builder.LIBRARY_PATH and
        packaging.get('runtime_inspection_stage') == 'built' and packaging.get('arguments') == commands[-1]['arguments'] and
        commands[-1]['arguments'][1:6] == ['--set-interpreter', builder.INTERPRETER, '--force-rpath', '--set-rpath', builder.LIBRARY_PATH],
        'packaged ELF interpreter/self-retry identity contract differs')
    api.validate_manifest(manifest)
    require(manifest['entries'][api.MLDR]['sha256'] == binding['mldr']['sha256'] and
        runtime.get('format') == 1 and set(runtime.get('ldd_output_sha256', {})) == {'mldr'} and
        all(invocation['runtime_files'].get(name) == row for name, row in runtime['libraries'].items()),
        'core runtime manifest or copied native closure differs')
    return {'recorded_source_files': len(files), 'recorded_repositories': len(repositories),
        'compiled_project_inputs': len(compiled), 'runtime_files': len(manifest['entries']), 'runtime_bytes': manifest['bytes'],
        'configuration': inventory['configuration'], 'mldr_stages': stages, 'images': binding['images'],
        'recorded_source_inventory_bound': True, 'all_core_blobs_independently_rehashed': False,
        'binary_reproduced': False, 'binary_bytes_preserved': False}


def verify(args):
    raw = args.raw_log.read_bytes(); extracted = helper.read_json(args.work / 'extraction.json')
    workflow = helper.read_json(args.evidence / 'workflow.json')
    require(args.workflow.read_bytes() == (args.evidence / 'workflow.json').read_bytes() and
        workflow.get('repository') == 'burdettadam/darling' and workflow.get('workflow') == 'Initial Mach-O BPF capture signal and fork preflight on Linux 7.3' and
        workflow.get('head_branch') == 'test/sudo-initial-macho-bpf-signal-preflight-linux73' and workflow.get('head_sha') == args.root_commit and
        workflow.get('server_commit') == args.server_commit and workflow.get('status') == 'completed', 'initial workflow metadata differs')
    for repository, commit, key in ((args.checkout, args.root_commit, 'head_tree'),
        (args.checkout / helper.SERVER, args.server_commit, 'server_tree')):
        require(helper.git_bytes(repository, 'rev-parse', commit + '^{tree}').decode().strip() == workflow.get(key),
                'initial workflow source tree differs: ' + key)
    if extracted.get('pre_vm_failure'):
        require(c.reference(raw) == extracted['full_job_log'] and workflow.get('conclusion') != 'success',
                'pre-VM failure changed or was reported successful')
        original = groups(raw)
        require(all((args.evidence / name).read_bytes() == original[name] for name in extracted['groups']),
                'preserved pre-VM failure bytes differ')
        receipt = {'format': 1, 'kind': 'darling-initial-macho-recovery', 'recovery_verification': 'preserved-pre-vm-failure',
            'runtime_outcome': 'not-executed', 'full_job_log': c.reference(raw), 'root_commit': args.root_commit,
            'preserved_groups': extracted['groups'], 'macho_initial_execution_qualified': False,
            **{key: False for key in c.FALSE_SCOPES}}
    else:
        invocation = helper.read_json(args.evidence / 'guest-input.json')
        host = helper.read_json(args.evidence / 'report.json')
        guest = helper.read_json(args.evidence / 'guest/guest-report.json')
        native = helper.read_json(args.evidence / 'guest/native.json')
        for report in (host, guest):
            require(all(report.get(key) == invocation.get(key) for key in ('nonce', 'root_commit', 'source_digest',
                'probe_sha256', 'probe_runtime_sha256', 'authority', 'runtime_files', 'actor_uid', 'actor_gid',
                'server_startup', 'initial_macho')) and report.get('input_sha256') ==
                helper.sha((args.evidence / 'guest-input.json').read_bytes()), 'initial outer report binding differs')
        require(len(raw) == extracted['full_job_log_bytes'] and helper.sha(raw) == extracted['full_job_log_sha256'], 'original job log changed')
        helper.selection.transport(args, host, extracted)
        original = groups(raw)
        for name in CORE + helper.BUILD_FILES + (INITIAL_RECEIPT,):
            require((args.evidence / name).read_bytes() == (args.work / name).read_bytes() == original[name], 'build evidence changed: ' + name)
        frozen, api = freeze(args, invocation)
        frozen_helper = load('initial_frozen_native_recovery', frozen / helper.MODULE / 'recover-server.py')
        native_builder = load('initial_frozen_native_build', frozen / helper.BUILD_MODULE / 'build.py')
        native_build = frozen_helper.build_evidence(args, invocation, native_builder, readonly_transport=True,
            readonly_adapter=True, readonly_memory=True, native_pipes=True)
        core = core_evidence(args, invocation, frozen)
        expected = invocation['initial_macho']
        initial_receipt = helper.read_json(args.evidence / INITIAL_RECEIPT)
        require(c.reference((args.evidence / INITIAL_RECEIPT).read_bytes()) == expected['fixture_receipt'] and
            initial_receipt.get('fixture') == native_build['initial_macho_native_build']['fixture'] and
            initial_receipt.get('server_build_receipt') == invocation['server_startup']['build_receipt'] and
            initial_receipt.get('build_inventory') == invocation['server_startup']['build_inventory'], 'optional native fixture receipt differs')
        error = None
        try:
            api.verify_native(native, invocation)
            checked_guest, checked_native = api.verify_guest(args.work, invocation, host['transport'], {})
            require(checked_guest == guest and checked_native == native, 'frozen VM validators returned different bytes')
        except ValueError as failure:
            require(native.get('status') == 'failed' and host.get('status') == 'failed', 'completed run failed frozen validation')
            error = str(failure)
        complete = error is None and native.get('status') == 'completed'
        jobs = workflow.get('jobs', [])
        require(len(jobs) == 1 and jobs[0].get('name') == 'linux73_initial_macho' and jobs[0].get('status') == 'completed' and
            int(host['github_run_id']) == workflow['run_id'] and int(host['github_run_attempt']) == workflow['run_attempt'],
            'initial workflow job or invocation differs')
        if complete:
            require(workflow.get('conclusion') == jobs[0].get('conclusion') == 'success' and
                all(row.get('macho_initial_execution_qualified') is True for row in (host, guest, native, native['authority'])) and
                not extracted['unobserved_inventories'], 'completed initial join lacks successful workflow or input observations')
            for label, row, names in (('host', host, helper.common.HOST_CLEANUP + helper.common.HOST_STABLE),
                ('guest', guest, helper.common.GUEST_STABLE), ('native', native, helper.common.NATIVE_CLEANUP),
                ('namespace', native['authority'], helper.common.NAMESPACE_CLEANUP)):
                require(all(row.get(name) is True for name in names), label + ' cleanup or stability incomplete')
        receipt = {'format': 1, 'kind': 'darling-initial-macho-recovery', 'recovery_verification': 'passed',
            'runtime_outcome': native.get('status'), 'root_commit': args.root_commit, 'server_commit': args.server_commit,
            'workflow_run': workflow['run_id'], 'workflow_attempt': workflow['run_attempt'], 'workflow_job': jobs[0]['id'],
            'frozen_runtime_validators_only': True, 'full_job_log': c.reference(raw), 'native_build': native_build,
            'core_build': core, 'initial_execution': native.get('authority', {}).get('initial_macho'),
            'native_validator_error': error, 'macho_initial_execution_qualified': complete,
            'observer_scope': 'Actual policy line and native signing/termination fields are inline; separately checked startup/selector/GC summaries retain hashes, not full duplicated observations.',
            **{key: False for key in c.FALSE_SCOPES}}
    write_once(args.evidence / 'verification.json', c.encoded(receipt))
    print(json.dumps({'recovery_verification': receipt['recovery_verification'], 'runtime_outcome': receipt['runtime_outcome'],
        'macho_initial_execution_qualified': receipt['macho_initial_execution_qualified'],
        'verification': c.reference(c.encoded(receipt))}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('all', 'extract', 'verify'), default='all')
    for name in ('raw-log', 'workflow', 'checkout', 'work', 'evidence'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('root-commit', 'server-commit'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'use python3 -I -B')
    for name in ('root_commit', 'server_commit'): helper.hexadecimal(getattr(args, name), 40, name)
    if args.stage in ('all', 'extract'): extract(args)
    if args.stage in ('all', 'verify'): verify(args)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(json.dumps({'recovery_verification': 'refused', 'error': type(error).__name__ + ': ' + str(error)}), file=sys.stderr)
        raise SystemExit(2)
