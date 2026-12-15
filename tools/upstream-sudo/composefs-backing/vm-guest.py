#!/usr/bin/env python3
"""Validate fixed Composefs inputs and run its native experiment inside the VM."""
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys


HERE = Path(__file__).resolve().parent
CHECKOUT = Path('/opt/darling-checkout')
INPUT = Path('/opt/composefs-input.json')
PROBE = Path('/opt/composefs-probe')
CONSUMER = Path('/opt/authority-consumer')
MOUNT_HELPER = Path('/opt/darling-composefs-mount')
SERVER_PAYLOAD = Path('/opt/server-startup')
INITIAL_MACHO_PAYLOAD = Path('/opt/initial-macho')
PAYLOAD = Path('/opt/native-payload')
RUNTIME_MANIFEST = Path('/opt/composefs-probe-runtime.json')
OUTPUT = Path('/var/lib/composefs-results')


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


api = load('composefs_guest_contract', HERE / 'vm-run.py')
shared = load('composefs_shared_vm_guest', HERE.parent / 'erofs-backing/vm-guest.py')
require, encoded, sha256 = api.require, api.encoded, api.sha256
read_owned_file = shared.read_owned_file


def write_result(name, value):
    raw = encoded(value)
    require(len(raw) <= api.MAX_SOURCE, 'VM receipt exceeds the fixed output bound')
    descriptor = os.open(OUTPUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(descriptor, 'wb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())


def sources(value):
    result = {name: sha256(read_owned_file(CHECKOUT / name, api.MAX_SOURCE))
              for name in api.source_names(value.get('mode') == 'authority',
                  server_startup='server_startup' in value, initial_macho='initial_macho' in value,
                  retained_memory='retained_memory' in value)}
    if value.get('mode') == 'authority':
        authority = api.authority_controller()
        bound = value['authority']
        files = {name: sha256(read_owned_file(CHECKOUT / name, api.MAX_SOURCE))
                 for name in bound['source_files']}
        require(files == authority.source_files(CHECKOUT), 'authority source membership differs')
        result = api.source_receipt(result, {'server_commit': bound['server_commit'],
            'source_files': files, 'source_digest': sha256(encoded(files))})
    return result


def runtime(value):
    require(sha256(read_owned_file(PROBE, api.MAX_PROBE)) == value['probe_sha256'], 'protected probe differs')
    if value.get('mode') == 'authority':
        require(sha256(read_owned_file(CONSUMER, api.authority_controller().MAX_CONSUMER)) ==
                value['authority']['consumer_sha256'], 'protected authority consumer differs')
        helper = read_owned_file(MOUNT_HELPER, api.MAX_PROBE)
        require(sha256(helper) == value['mount_helper_sha256'] and
                api.static_helper_elf(helper) == value['build']['mount_helper']['elf'],
                'protected static mount helper differs')
    if 'server_startup' in value:
        api.server_runtime_matches(value['server_startup'], SERVER_PAYLOAD,
                                   value['runtime_files'], read_owned_file)
    if 'initial_macho' in value:
        api.initial_macho_runtime_matches(value['initial_macho'], INITIAL_MACHO_PAYLOAD,
                                          value['runtime_files'], read_owned_file)
    if 'retained_memory' in value:
        api.retained_memory_payload(value['retained_memory'], Path('/opt') / api.RETAINED_MEMORY_BINARY,
                                    read_owned_file)
    raw = read_owned_file(RUNTIME_MANIFEST, api.MAX_INPUT)
    require(sha256(raw) == value['probe_runtime_sha256'] and json.loads(raw) == api.RUNTIME_MANIFEST,
            'protected loader manifest differs')
    observed = {}
    for name, entry in value['runtime_files'].items():
        raw = read_owned_file(Path(api.RUNTIME_DIRECTORY) / name, api.MAX_PROBE)
        require(len(raw) == entry['bytes'] and sha256(raw) == entry['sha256'], 'protected runtime differs: ' + name)
        observed[name] = {'bytes': len(raw), 'sha256': sha256(raw)}
    return observed


def kernel(contract):
    value = shared.kernel_inventory(contract)
    value['composefs_features'] = api.kernel_features(read_owned_file(Path(value['config_path']), api.MAX_SOURCE))
    return value


def retained_memory_probe(value, input_sha):
    """Native owned-child probe inside this disposable VM, as the ordinary actor."""
    binding = value['retained_memory']
    program = Path('/opt') / api.RETAINED_MEMORY_BINARY
    before = sha256(api.retained_memory_payload(binding, program, read_owned_file))
    cmdline = Path('/proc/cmdline').read_text(encoding='ascii')
    require(len(cmdline) <= 4096 and cmdline.split() == api.vm_commandline(value, input_sha).split(),
            'retained-memory VM boot command differs')
    process = subprocess.Popen(['/usr/bin/timeout', '-s', 'KILL', '20', str(program)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=shared.controller.ENVIRONMENT, close_fds=True, start_new_session=True,
        user=value['actor_uid'], group=value['actor_gid'], extra_groups=[])
    try:
        stdout, stderr = process.communicate(timeout=25)
        returncode = process.returncode
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = process.communicate(timeout=5)
        returncode = 124
    require(len(stdout) <= 16384 and len(stderr) <= 16384, 'retained-memory output exceeds bounds')
    out, err = stdout.decode('utf-8'), stderr.decode('utf-8')
    try:
        observation = json.loads(out)
    except json.JSONDecodeError:
        observation = {'parse_error': 'native probe did not emit one JSON observation'}
    return {'binding_sha256': sha256(encoded(binding)), 'kernel_parameter': api.RETAINED_MEMORY_PARAMETER,
            'cmdline': cmdline, 'cmdline_sha256': sha256(cmdline.encode('ascii')),
            'binary_before_sha256': before,
            'binary_after_sha256': sha256(api.retained_memory_payload(binding, program, read_owned_file)),
            'returncode': returncode, 'process_reaped': True,
            'stdout': out, 'stderr': err, 'observation': observation,
            'runtime_qualified': False, 'special_vma_qualified': False}


def tools(*, startup=False):
    result = shared.controller.tool_inventory()
    for name in ('strace', 'fsverity'):
        path = shutil.which(name, path=shared.controller.ENVIRONMENT['PATH'])
        require(path is not None, 'guest tool is unavailable: ' + name)
        resolved = Path(path).resolve(strict=True)
        result[name] = {'path': path, 'resolved_path': str(resolved),
                        'sha256': sha256(read_owned_file(resolved, 128 * 1024**2))}
    result['composefs_runtime_packages'] = subprocess.check_output(
        ['/usr/bin/dpkg-query', '-W', '-f=${binary:Package}\t${Version}\n', 'fsverity', 'strace'],
        env=shared.controller.ENVIRONMENT, timeout=10).decode('utf-8')
    if startup:
        help_text = subprocess.check_output(['/usr/bin/strace', '--help'],
            env=shared.controller.ENVIRONMENT, timeout=10)
        require(b'--kill-on-exit' in help_text, 'startup helper tracing requires strace --kill-on-exit')
        result['strace']['kill_on_exit_supported'] = True
        result['strace']['help_sha256'] = sha256(help_text)
    return result


def native_command(value, timeouts):
    authority_mode = value.get('mode') == 'authority'
    command = ['/usr/bin/timeout', '-s', 'KILL', str(timeouts['native']), '/usr/bin/python3', '-I', '-B',
        str(HERE / ('authority.py' if authority_mode else 'run.py')), '--checkout', str(CHECKOUT), '--probe', str(PROBE),
        '--probe-sha256', value['probe_sha256'], '--probe-runtime', str(RUNTIME_MANIFEST),
        '--probe-runtime-sha256', value['probe_runtime_sha256'], '--source-digest', value['source_digest'],
        '--nonce', value['nonce'], '--actor-uid', str(value['actor_uid']), '--actor-gid', str(value['actor_gid']),
        '--payload', str(PAYLOAD), '--payload-sha256', value['payload_sha256']]
    if authority_mode:
        bound = value['authority']
        command += ['--consumer', str(CONSUMER), '--consumer-sha256', bound['consumer_sha256'],
                    '--mount-helper', str(MOUNT_HELPER), '--mount-helper-sha256', value['mount_helper_sha256'],
                    '--authority-source-digest', bound['source_digest'], '--server-commit', bound['server_commit']]
    if 'server_startup' in value:
        bound = value['server_startup']
        command += ['--server-startup-test', str(SERVER_PAYLOAD / 'server-startup-test'),
                    '--server-startup-sha256', bound['binaries']['server-startup-test']['sha256'],
                    '--server-startup-receipt', str(SERVER_PAYLOAD / 'build-receipt.json'),
                    '--server-startup-receipt-sha256', bound['build_receipt']['sha256']]
    if 'initial_macho' in value:
        command += ['--initial-macho-binding', str(INITIAL_MACHO_PAYLOAD / 'binding.json'),
                    '--initial-macho-binding-sha256', sha256(encoded(value['initial_macho']))]
    if 'retained_memory' in value:
        command.append('--retained-memory-probe')
    return command


def run():
    report = {'format': 1, 'kind': 'darling-composefs-linux-vm-result', 'status': 'blocked',
              'native_launched': False, 'native_process_reaped': False, 'source_stable': False,
              'tools_stable': False, 'kernel_artifacts_stable': False, 'runtime_stable': False,
              **api.UNQUALIFIED}
    output_ready = False
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'VM entry requires isolated Python on x86_64')
        require(os.getresuid() == os.getresgid() == (0, 0, 0), 'VM entry requires actual root identities')
        for kind in ('uid', 'gid'):
            require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                    'VM identity map is incomplete')
        require(os.stat('/proc/self/ns/user').st_ino == os.stat('/proc/1/ns/user').st_ino,
                'VM entry is outside the initial user namespace')
        require(HERE == CHECKOUT / api.MODULE and CHECKOUT.resolve(strict=True) == CHECKOUT,
                'VM entry is outside the fixed checkout')
        raw = read_owned_file(INPUT, api.MAX_INPUT)
        value = json.loads(raw)
        api.validate_contract(value)
        authority_mode = value.get('mode') == 'authority'
        timeouts = api.execution_timeouts(initial_macho='initial_macho' in value,
            retained_memory='retained_memory' in value,
            ordinary_replacement=value.get('initial_macho', {}).get('ordinary_replacement', False),
            ordinary_replacement_closed_stderr=value.get('initial_macho', {}).get('ordinary_replacement_closed_stderr', False),
            ordinary_inverse_lifetime=value.get('initial_macho', {}).get('ordinary_inverse_lifetime', False),
            ordinary_replacement_refusal=value.get('initial_macho', {}).get('ordinary_replacement_refusal', False),
            ordinary_returning_exec=value.get('initial_macho', {}).get('ordinary_returning_exec', False))
        words = Path('/proc/cmdline').read_text().split()
        require(shared.boot_marker(words, 'darling.composefs_vm') == value['nonce'] and
                shared.boot_marker(words, 'darling.composefs_input_sha256') == sha256(raw),
                'VM boot markers differ from the fixed invocation')
        report.update({key: value[key] for key in ('nonce', 'root_commit', 'source_digest', 'actor_uid',
            'actor_gid', 'probe_sha256', 'probe_runtime_sha256', 'payload_sha256', 'runtime_files', 'build')})
        report['input_sha256'] = sha256(raw)
        if authority_mode:
            report.update(mode='authority', authority=value['authority'],
                          mount_helper_sha256=value['mount_helper_sha256'], mount_helper_stable=False,
                          authority_source_stable=False, consumer_stable=False,
                          **{key: False for key in api.AUTHORITY_OUTCOMES})
        if 'server_startup' in value:
            report.update(server_startup=value['server_startup'], server_startup_stable=False,
                          server_startup_joined=False)
        if 'initial_macho' in value:
            report.update(initial_macho=value['initial_macho'], initial_macho_stable=False,
                          initial_macho_joined=False, macho_initial_execution_qualified=False)
        if 'retained_memory' in value:
            report.update(retained_memory=value['retained_memory'], retained_memory_anonymous_qualified=False)
        OUTPUT.mkdir(mode=0o700)
        output_ready = True
        report['root_filesystem'] = shared.root_filesystem()
        before, kernel_before, runtime_before = sources(value), kernel(value['kernel']), runtime(value)
        require(before == api.source_receipt(value['source_files'], value.get('authority')),
                'protected source binding differs')
        require(sha256(read_owned_file(PAYLOAD, 1024**2)) == value['payload_sha256'], 'native payload differs')
        tools_before = tools(startup=authority_mode)
        write_result('sources-before.json', before)
        write_result('tools-before.json', tools_before)
        report['kernel'] = kernel_before
        command = native_command(value, timeouts)
        report.update(command=command, native_launched=True)
        inherited_umask = os.umask(0o077)
        try:
            status = shared.controller.launch(command, OUTPUT / 'native.json', OUTPUT / 'native.stderr',
                                              timeouts['controller'])
        finally:
            os.umask(inherited_umask)
        report.update(native_exit_code=status, native_process_reaped=True,
            native_stdout_sha256=sha256(read_owned_file(OUTPUT / 'native.json', api.MAX_SOURCE)),
            native_stderr_sha256=sha256(read_owned_file(OUTPUT / 'native.stderr', api.MAX_SOURCE)))
        if 'retained_memory' in value:
            report['retained_memory_probe'] = retained_memory_probe(value, report['input_sha256'])
        after, tools_after, kernel_after, runtime_after = sources(value), tools(startup=authority_mode), kernel(value['kernel']), runtime(value)
        write_result('sources-after.json', after)
        write_result('tools-after.json', tools_after)
        report.update(source_stable=before == after, tools_stable=tools_before == tools_after,
                      kernel_artifacts_stable=kernel_before == kernel_after, runtime_stable=runtime_before == runtime_after)
        if authority_mode:
            report.update(authority_source_stable=before['authority'] == after['authority'],
                          mount_helper_stable=True,  # runtime(value) checked the bound helper twice.
                          consumer_stable=True)  # runtime(value) verified the bound consumer both times.
        if 'server_startup' in value:
            report['server_startup_stable'] = True  # Both runtime observations checked the complete payload.
        if 'initial_macho' in value:
            report['initial_macho_stable'] = True  # Both observations verified the exact fixed payload.
        require(all(report[key] for key in ('source_stable', 'tools_stable', 'kernel_artifacts_stable', 'runtime_stable')) and
                sha256(read_owned_file(INPUT, api.MAX_INPUT)) == report['input_sha256'] and
                sha256(read_owned_file(PAYLOAD, 1024**2)) == value['payload_sha256'], 'protected VM inputs changed')
        native = json.loads(read_owned_file(OUTPUT / 'native.json', api.MAX_SOURCE))
        report['native_status'] = native.get('status')
        api.verify_native(native, value)
        require(status == (0 if native['status'] == 'completed' else 2), 'native process status differs')
        report.update(status=native['status'], private_proc_verified=native['private_proc_verified'],
                      private_proc_removed=native['private_proc_removed'])
        if authority_mode:
            report.update({key: native[key] for key in api.AUTHORITY_OUTCOMES})
        else:
            report.update(identity_gate=native.get('identity_gate'), adoption_eligible=native.get('adoption_eligible'),
                          candidate_status=native.get('candidate_status'))
        if 'server_startup' in value:
            report['server_startup_joined'] = native['server_startup_joined']
        if 'initial_macho' in value:
            report.update({key: native[key] for key in
                           ('initial_macho_joined', 'macho_initial_execution_qualified')})
        if 'retained_memory' in value:
            api.validate_retained_memory_result(report['retained_memory_probe'], value, report['input_sha256'])
            report['retained_memory_anonymous_qualified'] = True
            if native['status'] == 'completed':
                report['counted_read_delivery'] = native['authority']['server_startup']['observations']['counted_read_delivery']
                report['counted_read_fixture_joined'] = True
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report.update(status='failed' if report['native_launched'] else 'blocked',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if output_ready:
            write_result('guest-report.json', report)
            descriptor = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report['status'] == 'completed' else 2


if __name__ == '__main__':
    raise SystemExit(run())
