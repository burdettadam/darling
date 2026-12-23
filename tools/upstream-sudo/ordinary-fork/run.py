#!/usr/bin/env python3
"""Run only the ordinary CLI fork diagnostic. No selected filesystem admission."""
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('fork_vm', HERE.parent / 'composefs-backing/vm-run.py')
vm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vm)
require = vm.require
verify_signed_images = runpy.run_path(str(HERE.parent / 'signed_package.py'))['verify_signed_images']


IPC_CASES = ('payload-trailers-timeouts', 'cross-process', 'port-sets', 'out-of-line')
ACCOUNT_CASES = ('lookup', 'groups', 'opendirectory', 'pam-same-user', 'pam-denied-shell', 'pam-unknown',
                 'reentrant-concurrent', 'reentrant-buffers')
INDEXED_CASES = ('persistence', 'copy-up', 'copy-up-links', 'fresh-links', 'resumed-links')
PARENT_MODES = {'links': '40777', 'control/links': '40777', 'control/retry/nested': '40750', 'fresh/links': '40777',
                'resume/links': '40777'}
ORDINARY_BOOT = 'boot ordinary CLI fork guest'
INDEXED_BOOT = 'boot indexed ordinary CLI guest'


def record_entry_history(report, serial):
    # Save only a strictly ordered prefix of observations. A later failure
    # may leave the first records outside the bounded serial log tail.
    records = ((b'ENTRY_SETUP', ('before_ids', 'after_ids', 'before_fork', 'child_before_exec')),
               (b'ENTRY_DIRECT', ('direct_entry',)), (b'ENTRY_SHELL', ('shell_entry',)))
    rows = [line for line in serial.splitlines() if line.startswith(b'ENTRY_')]
    history = {}
    for index, line in enumerate(rows):
        if index >= len(records):
            return False
        label, points = records[index]
        name, _, bits = line.partition(b' ')
        if name != label or len(bits) != len(points) or not re.fullmatch(rb'[01]+', bits):
            return False
        history.update(zip(points, map(int, bits.decode('ascii'))))
    if history:
        report['ordinary_issetugid'] = history
    return len(rows) == len(records)


def retain_interrupted_boot(report, receipts, serial, indexed_serial=None):
    # Commands.run raises on deadline before returning a boot result.
    # Match only the last stopped VM. Preserve the earlier boot independently.
    if not receipts or report['profile'] != 'fork':
        return
    boot = receipts[-1]
    if not boot.get('killed') or not boot['process_reaped']:
        return
    if boot['label'] == INDEXED_BOOT and indexed_serial is not None:
        prefix, path = 'indexed_', indexed_serial
    elif boot['label'] == ORDINARY_BOOT:
        prefix, path = '', serial
    else:
        return
    if prefix + 'serial_sha256' in report:
        return
    report[prefix + 'qemu_killed'] = report[prefix + 'qemu_process_reaped'] = True
    try:
        raw = vm.read_file(path, vm.shared.MAX_SERIAL)
    except (OSError, ValueError):
        report[prefix + 'serial_unavailable'] = True
        return
    report[prefix + 'serial_sha256'] = vm.sha256(raw)
    if boot['label'] == ORDINARY_BOOT:
        record_entry_history(report, raw)


def validate(boot, serial, images, *, prefix=False):
    require(boot['exit_code'] == 0 and boot['process_reaped'] is True, 'QEMU failed or was not reaped')
    lines = serial.decode('utf-8').splitlines()
    rows = [line for line in lines if line.startswith(('FORK_', 'OWNERSHIP_PERSISTENCE_RESULT', 'PAM_PTY_'))]
    if prefix:
        if 'FORK_OVERLAP_COMPLETE' not in rows:
            reported = sum(line.startswith('FORK_WAIT ') for line in rows)
            raise ValueError(f'fork overlap incomplete before prefix checks ({reported}/32 waits reported)')
        service = [line for line in rows if line.startswith('FORK_PAM_SERVICE_')]
        require(service in (['FORK_PAM_SERVICE_installed'], ['FORK_PAM_SERVICE_preserved']),
                'missing or ambiguous packaged PAM service result')
        expected_prefix = [
            'FORK_OVERLAP_COMPLETE',
            'OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=prepare checks=36 failures=0',
            'FORK_PACKAGE_prepare', 'FORK_SUDO_PACKAGE_prepare', service[0], 'FORK_PREPARE_STOPPED',
            'OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=verify checks=25 failures=0',
            'FORK_UNATTACHED_STAT_REFUSED', 'FORK_NATIVE_OWNER',
            'FORK_PACKAGE_verify', 'FORK_LINKED_automatic', 'FORK_LINKED_explicit',
            'FORK_SUDO_PACKAGE_verify', 'FORK_INSTALLED_COMMAND_STAT',
            'FORK_INSTALLED_SERVICE_STAT', 'FORK_XAR_CONFIG_ROUNDTRIP',
            'FORK_DESCRIPTOR_proc-info-listfds', 'FORK_DESCRIPTOR_closefrom_test',
            'FORK_TIME_proc-start-cpu-time', 'FORK_TIME_check_starttime',
            'FORK_DARWIN_posix-spawn-exec-complete', 'FORK_DARWIN_mincore-unaligned',
            'FORK_DIRECT_argv', 'FORK_DIRECT_pipe', 'FORK_DIRECT_exit', 'FORK_DIRECT_signal',
            'FORK_DIRECT_signal-pty', 'FORK_DIRECT_pty', 'FORK_DIRECT_pty_exit', 'FORK_TTY_check_ttyname',
            'FORK_VISUDO_EDIT', 'FORK_VISUDO_LOCK_REEDIT',
            'FORK_VISUDO_WRONG_OWNER', 'FORK_VISUDO_WRONG_MODE',
            'FORK_TESTSUDOERS_allowed', 'FORK_TESTSUDOERS_denied', 'FORK_TESTSUDOERS_unmatched',
            'FORK_DIRECTORY checks=21 failures=0', 'FORK_PAM_ACCOUNT checks=18 failures=0',
            'FORK_POLICY_DEPENDENCIES', 'FORK_PLUGIN_EXPORTS audit_json group_file system_group',
            'FORK_POLICY_VALID', 'FORK_POLICY_INVALID', 'FORK_SUDO_REFUSED',
            'FORK_TOOL_cvtsudoers', 'FORK_TOOL_sudoreplay', 'FORK_TOOL_sudo_logsrvd', 'FORK_TOOL_sudo_sendlog',
            'PAM_PTY_ACCOUNTING active=1 close_code=0 retired=1', 'PAM_PTY_SESSION_OK',
            'FORK_ATTRIBUTES_OK', 'FORK_FILE_IDENTITY_OK', 'FORK_OFD_LOCKS_OK', 'FORK_GROUPS_NORMAL_OK',
            *('FORK_IPC_' + case for case in IPC_CASES),
            'FORK_PACKAGE_upgrade', 'FORK_SUDO_PACKAGE_upgrade',
            'FORK_PACKAGE_restore', 'FORK_SUDO_PACKAGE_restore',
            'FORK_FORGET_RETAINED_PAYLOAD', 'FORK_PACKAGE_remove', 'FORK_SUDO_PACKAGE_removed', 'FORK_RESTART_STOPPED',
            *('FORK_ACCOUNT_' + case for case in ACCOUNT_CASES), 'FORK_ACCOUNTS_STOPPED']
        # Early failures can omit the shutdown marker. Do not truncate the
        # last successful probe when locating the first missing result.
        observed_prefix = rows[35:35 + len(expected_prefix)]
        mismatch = next((expected.split(' ', 1)[0] for index, expected in enumerate(expected_prefix)
                         if index >= len(observed_prefix) or observed_prefix[index] != expected), 'record count')
        require(len(rows) == 37 + len(expected_prefix) and observed_prefix == expected_prefix,
                'missing or incorrect prefix restart, policy or refusal result: ' + mismatch)
        rows = rows[:36] + rows[-2:]
    require(len(rows) == 38 and rows[:3] == [
            'FORK_BOOT ' + vm.RELEASE, 'FORK_IMAGES ' + images, 'FORK_IDENTITY_COMPLETE']
            and rows[-3:] == ['FORK_OVERLAP_COMPLETE', 'FORK_SHUTDOWN_COMPLETE', 'FORK_DONE 0'],
            'missing, extra or out-of-order guest records')
    children = []
    for index, line in enumerate(rows[3:-3], 1):
        match = re.fullmatch(r'FORK_WAIT ' + str(index) + r' ([1-9][0-9]{0,6})', line)
        require(match is not None, 'invalid successful wait record')
        children.append(int(match[1]))
    require(len(set(children)) == 32, 'repeated child identity')
    require(lines and lines[-1].endswith('reboot: Power down') and b'FAIL:' not in serial,
            'guest failure or missing power down')
    return children


def verify_signed_package(package, receipt):
    """Require the exact signed build in the isolated package before boot."""
    images = json.loads(vm.read_file(receipt))['images']
    return verify_signed_images(package, images, vm.file_digest)


def parent_views(serial):
    rows = [line for line in serial.splitlines() if line.startswith(b'PARENT_VIEW')]
    expected = [(phase, name) for phase in ('prepare', 'verify') for name in PARENT_MODES]
    require(len(rows) == len(expected), 'incomplete or repeated parent observations')
    result = {}
    for row, (phase, name) in zip(rows, expected):
        match = re.fullmatch(rb'PARENT_VIEW ' + phase.encode() +
                             rb' ([0-9]{1,10}):([0-9]{1,10}):0?' + PARENT_MODES[name].encode() +
                             rb' /opt/darling-ownership-contracts/' +
                             name.encode(), row)
        require(match is not None, 'unexpected guest directory observation')
        result.setdefault(phase, {})[name] = [int(value) for value in match.groups()]
    return result


def validate_indexed(boot, serial, *, public_stat=False):
    require(boot['exit_code'] == 0 and boot['process_reaped'] is True,
            'indexed guest QEMU failed or was not reaped')
    lines = serial.decode('utf-8').splitlines()
    markers = [line for line in lines if line.startswith(('INDEXED_', 'OWNERSHIP_PERSISTENCE_RESULT', 'PARENT_VIEW'))]
    expected = [re.escape('INDEXED_BOOT ' + vm.RELEASE), 'INDEXED_RUNTIME_INITIAL', 'INDEXED_REFRESH_RETAINED', 'INDEXED_WARM_STOPPED',
                'INDEXED_LOWER_READONLY initial', 'INDEXED_MIRROR_RETRIED', 'INDEXED_OVERLAY_RESUMED', 'INDEXED_MIRROR_READY', 'INDEXED_REFRESH_RETRIED', 'INDEXED_ATTACHED_STAT']
    for phase in ('prepare', 'verify'):
        if phase == 'verify':
            expected.append('INDEXED_PREPARE_STOPPED')
            if public_stat:
                expected.append('INDEXED_PUBLIC_STAT_BACKING prepare')
                expected.append('INDEXED_HELD_DIRECTORY_BACKING prepare native_links=[1-9][0-9]{0,9}')
            expected.extend(['INDEXED_UNMOUNTED prepare', 'INDEXED_LOWER_READONLY prepare',
                             'INDEXED_RESUME_AFTER_COPY_UP', 'INDEXED_LAYER_CHECK prepare', 'INDEXED_RESUMED_STAT'])
        if public_stat:
            expected.append('INDEXED_PUBLIC_STAT ' + phase)
            expected.append('INDEXED_PUBLIC_FSTAT ' + phase)
            expected.append('INDEXED_PUBLIC_DIRECTORY_FSTAT ' + phase)
        expected.append('INDEXED_SYSTEM_TOOLS ' + phase)
        expected.append('INDEXED_SYSTEM_BUNDLES ' + phase)
        expected.append('INDEXED_SYSTEM_XAR_REFUSAL ' + phase)
        actions = (phase,) if phase == 'prepare' else (phase, 'upgrade', 'restore', 'remove', 'reinstall', 'reject')
        for action in actions:
            if action == 'upgrade':
                expected.append('INDEXED_SYSTEM_PBZX_UPGRADE')
            if action == 'reject':
                expected.append('INDEXED_JOURNAL_REMOVAL_REFUSED')
            expected.extend(['INDEXED_RETAINED_CONFIG ' + action, 'INDEXED_SYSTEM_PACKAGE ' + action])
        expected.extend([f'PARENT_VIEW {phase} .*'] * len(PARENT_MODES))
        expected.extend(f'OWNERSHIP_PERSISTENCE_RESULT case={case} phase={phase} checks=[1-9][0-9]* failures=0'
                        for case in INDEXED_CASES)
    expected.extend(['INDEXED_RUNTIME_FINAL', 'INDEXED_PROBES_DONE'])
    if public_stat:
        expected.append('INDEXED_PUBLIC_STAT_BACKING verify')
        expected.append('INDEXED_HELD_DIRECTORY_BACKING verify native_links=[1-9][0-9]{0,9}')
    expected.extend(['INDEXED_UNMOUNTED verify', 'INDEXED_LOWER_READONLY verify',
                     'INDEXED_LAYER_CHECK verify', 'INDEXED_FRESH_PARENT', 'INDEXED_RESUMED_PARENT', 'INDEXED_POLICY_BACKING',
                     'INDEXED_SYSTEM_STATE_BACKING', 'INDEXED_ORDINARY_EDIT', 'INDEXED_PRIVATE_BACKING', 'INDEXED_DONE 0'])
    # Check progress before requiring both sets of parent observations. A guest
    # failure during the package checks prevents the second stat from running.
    # Only report fixed contract text and a bounded exit code from the console.
    terminal = [row for row in markers if row.startswith('INDEXED_DONE')]
    require(len(terminal) == 1 and terminal[0] == markers[-1] and
            re.fullmatch(r'INDEXED_DONE (0|[1-9][0-9]{0,2})', terminal[0]) and
            int(terminal[0].split()[1]) <= 255,
            'missing, misplaced or malformed indexed guest exit record')
    for line, pattern in zip(markers, expected):
        if not re.fullmatch(pattern, line):
            if line == terminal[0] and line != 'INDEXED_DONE 0':
                raise ValueError(f'indexed guest exited {line.split()[1]} before {pattern}')
            raise ValueError('expected indexed guest marker ' + pattern)
    require(len(markers) == len(expected), 'missing or repeated indexed guest markers')
    views = parent_views(serial)
    # The lower is a distinct, persistent read-only bind of the disposable
    # ext4 image. Do not infer its mount flags from the merged layer.
    lower_mounts = [i for i, line in enumerate(lines) if line.split()[4:5] == ['/mnt/lo']]
    require(len(lower_mounts) == 3, 'expected three native lower mount observations')
    lower_identity = None
    for position, phase in zip(lower_mounts, ('initial', 'prepare', 'verify')):
        left, separator, right = lines[position].partition(' - ')
        before, after = left.split(), right.split()
        require(separator and len(before) >= 6 and len(after) == 3 and
                re.fullmatch(r'[1-9][0-9]*', before[0]) is not None and
                re.fullmatch(r'[0-9]+:[0-9]+', before[2]) is not None and
                before[3:5] == ['/lo', '/mnt/lo'] and after[0] == 'ext4' and
                before[5].split(',').count('ro') == 1 and 'rw' not in before[5].split(',') and
                not any(field.startswith(('shared:', 'master:', 'propagate_from:')) for field in before[6:]),
                'native lower is not the private read-only ext4 mount')
        require(position + 1 < len(lines) and lines[position + 1] == 'INDEXED_LOWER_READONLY ' + phase,
                'lower mount observation is outside its phase')
        identity = (before[0], before[1], before[2], before[3], after[0], after[1])
        if lower_identity is None:
            lower_identity = identity
        require(identity == lower_identity, 'native lower mount identity changed')
    point = '/trial/home/prefix/opt/darling-ownership-contracts'
    # Linux may reuse mount IDs. Bind each observation to its own phase.
    mounts = [i for i, line in enumerate(lines) if line.split()[4:5] == [point]]
    require(len(mounts) == 2, 'expected one indexed mount observation per phase')
    require(lines.index('INDEXED_MIRROR_READY') < mounts[0] < lines.index('INDEXED_REFRESH_RETRIED') < lines.index('INDEXED_ATTACHED_STAT') and
            lines.index('INDEXED_LAYER_CHECK prepare') < mounts[1] < lines.index('INDEXED_RESUMED_STAT'),
            'expected separate mounts around stopped layer checks')
    backend = vm.load('indexed_backend', HERE.parent / 'managed-volume-backend/run.py')
    first_options = None
    for position in mounts:
        left, _, right = lines[position].partition(' - ')
        fields = right.split()
        require(left.split()[3] == '/' and len(fields) == 3 and fields[:2] == ['overlay', 'overlay'],
                'unexpected indexed mount type or root')
        options = backend.observed_overlay_options(fields[2])
        require(options['index'] == 'on', 'overlay indexing was not observed')
        if first_options is None:
            first_options = options
        require(options == first_options, 'observed overlay options changed across restart')
        for key, path in (('lowerdir', '/mnt/lo'), ('upperdir', '/mnt/upper'), ('workdir', '/mnt/work')):
            values = [opt.partition('=')[2] for opt in fields[2].split(',') if opt.startswith(key + '=')]
            require(values == [path], 'unexpected indexed mount ' + key)
    require(lines and lines[-1].endswith('reboot: Power down') and b'FAIL:' not in serial,
            'indexed guest failed or did not power down')
    require(views['prepare']['control/retry/nested'] == [1000, 1000],
            'guest did not observe the ordinary directory created by retry')
    require(views['prepare'] == views['verify'] and views['prepare']['links'] == [0, 0],
            'unexpected copy-up parent ownership or restart drift')
    require(views['prepare']['fresh/links'] == [0, 0] and views['prepare']['control/links'] == [1000, 1000],
            'fresh overlay did not preserve the lower owner alongside the eager mirror')
    require(views['prepare']['resume/links'] == [0, 0], 'overlay retry lost the lower owner')
    return views


def stage(work, commands, profile):
    root = work / 'stage/usr'
    binaries = [root / 'bin/darlingserver', root / 'libexec/darling/bin/mldr',
                Path('/usr/bin/setpriv'), Path('/usr/bin/timeout')]
    if profile == 'fork':
        binaries.append(root / 'libexec/darling/Library/Developer/DarlingCLT/usr/bin/ld')
    runtime, _ = vm.pack_runtime(root / 'bin/darling', work, commands, binaries)
    commands.run('stage ordinary CLI', ['/bin/bash', HERE / 'stage.sh', work, profile], 180)
    if profile == 'fork':
        verify_signed_package(work / 'stage/trial/sudo-upstream', work / 'sudo-build/signing-manifest.json')
    vm.runtime_sources_stable(runtime)
    return vm.file_digest(work / 'stage/trial/expected.sha256')


def kernel_image(work, commands, *, indexed=False):
    pins = json.loads(vm.read_file(vm.EROFS / 'vm-kernel.json'))
    require(pins['kernel']['release'] == vm.RELEASE, 'unexpected kernel release')
    names = {'kernel-image.deb', 'kernel-modules.deb'} if indexed else {'kernel-image.deb'}
    images = [item for item in pins['kernel']['artifacts'] if item['name'] in names]
    require(len(images) == len(names), 'expected signed kernel image and module pins')
    pins['kernel']['artifacts'] = images
    vm.shared.download_families(work, commands, pins, ('kernel',))
    commands.run('extract authenticated kernel', ['/usr/bin/dpkg-deb', '-x',
                 work / 'downloads/kernel-image.deb', work / 'linux'], 90)
    if indexed:
        commands.run('extract authenticated overlay module', ['/usr/bin/dpkg-deb', '-x',
                     work / 'downloads/kernel-modules.deb', work / 'modules'], 90)
        module = (work / 'modules/usr/lib/modules' / vm.RELEASE /
                  'kernel/fs/overlayfs/overlay.ko.zst')
        require(module.is_file(), 'signed kernel package lacks overlay module')
        commands.run('decompress overlay module', ['/usr/bin/zstd', '-d', '-f',
                     str(module), '-o', str(work / 'overlay.ko')], 30)
    return work / 'linux/boot' / ('vmlinuz-' + vm.RELEASE)


def system_phase(work):
    # This seal covers the host system recipe only, never the guest run.
    ledger = runpy.run_path(str(HERE.parent / 'acceptance.py'))
    source = os.environ['GITHUB_SHA']
    run_id = os.environ['GITHUB_RUN_ID'] + ':' + os.environ['GITHUB_RUN_ATTEMPT']
    receipt = ledger['source_receipt'](work, source)
    require(receipt['status'] == 'passed', receipt.get('reason', 'invalid runtime receipt'))
    phase = ledger['inspect_phase'](work, 'system', source, run_id, receipt['sha256'])
    require(phase['status'] == 'passed' and phase['command_status'] == 0,
            phase.get('reason', 'system recipe command failed'))
    return dict(phase, run_id=run_id, runtime_sha256=receipt['sha256'])


def system_recipe_results(work):
    ledger = runpy.run_path(str(HERE.parent / 'acceptance.py'))
    gates = {}
    for requirement in ledger['REQUIREMENTS']:
        if requirement[3] != 'system-layout/results/ctest.xml':
            continue
        result = ledger['inspect_gate'](work, requirement)
        require(result['status'] == 'passed', result['gate'] + ': ' + ', '.join(result['problems']))
        gates[result['gate']] = result
    require(set(gates) == {'System layout build', 'Package inventory and file rehearsal'},
            'missing system recipe requirements')
    return gates


def stage_system_command(work, files):
    # Transport only the signed bytes. No set-ID mode, active pathname or policy.
    command = files['usr/bin/sudo']
    require(command['kind'] == 'file' and command['mode'] == 0o4755 and
            files['usr/bin/sudoedit'] == dict(kind='symlink', mode=0o777, target='sudo'),
            'unexpected system command metadata')
    source = work / 'sudo-system-stage/usr/bin/sudo'
    target = work / 'stage/trial/system-command'
    target.mkdir()
    with source.open('rb') as src, (target / 'sudo').open('xb') as dst:
        shutil.copyfileobj(src, dst)
    (target / 'sudo').chmod(0o755)
    require(vm.file_digest(target / 'sudo') == command['sha256'], 'system command changed')
    (target / 'sudoedit').symlink_to('sudo')
    return command['sha256']


def delivery_api():
    sys.path.insert(0, str(HERE.parent))
    try:
        import delivery
    finally:
        sys.path.pop(0)
    return delivery


def stage_copied_runtime(work):
    receipt = json.loads((work / 'logs/delivery-inventory.json').read_bytes())
    require(receipt['dependencies'] and receipt['startup_dependencies'], 'missing runtime groups')
    manifest = delivery_api().copied_runtime_manifest(receipt, work / 'stage/usr/libexec/darling')
    target = work / 'stage/trial/copied-runtime.tsv'
    with target.open('x', encoding='utf-8') as out:
        out.write(manifest)
    kinds = [line.partition('\t')[0] for line in manifest.splitlines()]
    return dict(sha256=vm.file_digest(target), files=kinds.count('file'), links=kinds.count('link'))


def install_system_tools(work):
    # Only the ordinary tools from the inspected system build may enter
    # the disposable lower tree. Leave the shim and all active policy alone.
    delivery = delivery_api()
    source = work / 'sudo-system-stage'
    root = work / 'stage/usr/libexec/darling'
    receipt = json.loads((work / 'logs/delivery-inventory.json').read_bytes())
    require(receipt['kind'] == 'sudo-system-delivery' and receipt['blockers'] == [] and
            receipt['guest_execution'] is False and receipt['replacement_qualified'] is False,
            'system inspection incomplete')
    inputs = json.loads((work / 'runtime-inputs.json').read_bytes())
    require(receipt['build_configuration']['inputs_sha256'] == vm.file_digest(work / 'runtime-inputs.json') and
            receipt['source_cohort'] == {name: inputs[name] for name in ('darling', 'sudo')} and
            inputs['darling']['commit'] == os.environ['GITHUB_SHA'] and
            inputs['sudo']['commit'] == 'd1b48c651cec19fe37d1f0d3299d2283fb0f88e4',
            'system tools from a different build')
    files = receipt['files']
    require(delivery.inventory(source) == files, 'system stage changed after inspection')
    # Preserve the stage's non-executable modes on MH_BUNDLE modules.
    # Exclude sudo itself and the intercept/noexec injection libraries.
    modes = dict.fromkeys(delivery.ORDINARY_IMAGES, 0o755)
    modes.update({path[1:]: 0o644 for path in (delivery.POLICY_PLUGIN, *delivery.PLUGIN_BUNDLES)})
    targets = {name: delivery.target_path(root, name) for name in modes}
    alias, relative = delivery.UTILITY_LINK
    link = delivery.target_path(root, alias)
    require(files.get(alias) == dict(kind='symlink', mode=0o777, target=relative) and
            not os.path.lexists(link), 'invalid or occupied utility library link')
    modes['etc/sudoers.dist'] = 0o440
    targets['etc/sudoers.dist'] = work / 'stage/trial/system-policy.dist'
    for name, target in targets.items():
        require(not os.path.lexists(target) and files[name]['kind'] == 'file' and
                files[name]['mode'] == modes[name],
                'unexpected system tool or occupied destination: ' + name)
    for name, target in targets.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        with (source / name).open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        target.chmod(0o444 if name == 'etc/sudoers.dist' else modes[name])
        require(vm.file_digest(target) == files[name]['sha256'], 'system payload changed: ' + name)
    link.symlink_to(relative)
    return {name: files[name]['sha256'] for name in targets}, stage_system_command(work, files)


def stage_indexed(work, commands, *, public_stat=False):
    disk = work / 'disk'
    with disk.open('wb') as stream:
        stream.truncate(48 * 1024 * 1024)
    commands.run('format disposable indexed ext4 image', ['/usr/sbin/mkfs.ext4', '-F', '-q', disk], 30)
    commands.run('stage indexed ordinary CLI', ['/bin/bash', HERE / 'stage-indexed.sh', work,
                                               'public-stat' if public_stat else 'private-stat'], 90)
    return vm.file_digest(work / 'indexed-initrd')


def compiled_profile(build, profile, *, default_fork=False, indexed=False, public_stat=False):
    require(not default_fork or profile == 'fork', 'birth requires explicit fork operations')
    require(not indexed or default_fork, 'indexed attachment requires default fork')
    require(not public_stat or indexed, 'writable public stat requires the indexed fixture')
    # Inspect the CLI objects, excluding host-test and dyld variants of
    # the same sources. A cache option alone cannot establish compilation.
    expected = {'mldr': {'native_fork.c'}, 'darlingserver': {'call.cpp'},
                'emulation': {'fork.c', 'elfcalls_wrapper.c'}}
    if profile == 'fork':
        expected['shellspawn'] = {'shellspawn.c'}
    if profile == 'birth':
        expected['darlingserver'].add('native-fork-birth.cpp')
    fixture = 'attached-stat-call.cpp'
    if indexed:
        expected['darlingserver'].add(fixture)
    if public_stat:
        expected['darlingserver'].update(('process-readonly-filesystem.cpp', 'filesystem-authority.cpp'))
        expected['emulation'].update(('stat.c', 'lstat.c', 'fstat.c', 'macho-probe.c'))
    objects = {}
    for row in json.loads((build / 'compile_commands.json').read_bytes()):
        name = Path(row['file']).name
        if name == fixture:
            require(indexed and 'CMakeFiles/darlingserver.dir/' in row['output'],
                    'unexpected private stat fixture')
        for target, names in expected.items():
            if name not in names or f'CMakeFiles/{target}.dir/' not in row['output']:
                continue
            flags = row['command'].split()
            for option, enabled in (
                    ('DARLING_TEST_SHELLSPAWN_ENTRY', target == 'shellspawn'),
                    ('DARLING_TEST_FORK_BIRTH', profile == 'birth' and target != 'mldr'),
                    ('DARLING_TEST_ORDINARY_FORK_OPERATIONS', target == 'emulation' and not default_fork),
                    ('DARLING_TEST_PATH_STAT_DISPATCH', public_stat and target == 'emulation'),
                    ('DSERVER_TEST_WRITABLE_PUBLIC_STAT', public_stat and target == 'darlingserver')):
                definitions = [flag for flag in flags if flag.split('=')[0] == '-D' + option]
                require(definitions == (['-D' + option + '=1'] if enabled else []),
                        'unexpected ' + option + ' for ' + name)
            require(name not in objects, 'duplicate fork object for ' + name)
            objects[name] = vm.file_digest(build / row['output'])
    require(set(objects) == set.union(*expected.values()), 'missing ordinary fork object')
    return objects


def admitted(ref, event, profile):
    return ((ref == vm.MANAGED_EXEC_REF and event in ('workflow_dispatch', 'push')
             and profile in ('fork', 'birth')) or
            (ref == vm.XAR_INTEGRATION_REF and event == 'push' and profile == 'fork') or
            (ref == 'refs/heads/work/ordinary-birth-integration-20261217'
             and event == 'workflow_dispatch' and profile == 'birth') or
            (ref == 'refs/heads/work/selected-fork-wiring-candidate-20261217'
             and event == 'workflow_dispatch' and profile == 'birth') or
            (ref == 'refs/heads/test/sudo-writable-directory-fstat-1223'
             and event == 'workflow_dispatch' and profile == 'fork'))


def main():
    profile = os.environ.get('MANAGED_EXEC_PROFILE')
    require(os.getuid() != 0 and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'
            and os.environ.get('GITHUB_REPOSITORY') == vm.REPOSITORY
            and admitted(os.environ.get('GITHUB_REF'), os.environ.get('GITHUB_EVENT_NAME'), profile)
            and os.environ.get('GITHUB_WORKFLOW') == vm.MANAGED_EXEC_WORKFLOW, 'unexpected fork profile context')
    work = Path(os.environ['RUNNER_TEMP']) / 'ordinary-fork'
    commands = vm.shared.Commands(work)
    serial = work / 'serial.log'
    indexed_serial = work / 'indexed-serial.log'
    report = {'format': 1, 'profile': profile, 'status': 'failed',
              'selected_fork_qualified': False, 'sudo_qualified': False}
    try:
        for name in ('HEAD', 'HEAD:src/external/xnu', 'HEAD:src/external/darlingserver'):
            report[name] = subprocess.check_output(['git', 'rev-parse', name], text=True).strip()
        require(report['HEAD'] == os.environ['GITHUB_SHA'], 'checkout changed')
        selection = os.environ.get('DEFAULT_FORK', 'false')
        require(selection == 'false' or (selection == 'true' and profile == 'fork' and
                os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'), 'unexpected fork selection')
        indexed = os.environ.get('INDEXED_COPY_UP', 'false')
        require(indexed in ('true', 'false') and (indexed == 'false' or
                (profile == 'fork' and selection == 'true' and
                 os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch')),
                'unexpected indexed copy-up selection')
        public_stat = os.environ.get('WRITABLE_PUBLIC_STAT', 'false')
        public_ref = os.environ.get('GITHUB_REF') == 'refs/heads/test/sudo-writable-directory-fstat-1223'
        require(public_stat == ('true' if public_ref else 'false') and
                (not public_ref or indexed == 'true'), 'unexpected writable public stat selection')
        report['objects'] = compiled_profile(work / 'build', profile, default_fork=selection == 'true',
                                             indexed=indexed == 'true', public_stat=public_stat == 'true')
        report['fork_implementation'] = 'cli-default' if selection == 'true' else 'operation'
        kernel = kernel_image(work, commands, indexed=indexed == 'true')
        images = stage(work, commands, profile)
        report.update(kernel_sha256=vm.file_digest(kernel), images_sha256=images,
                      initrd_sha256=vm.file_digest(work / 'initrd'),
                      mldr_sha256=vm.file_digest(work / 'stage/usr/libexec/darling/bin/mldr'))
        boot, _, _ = commands.run(ORDINARY_BOOT,
            ['/usr/bin/qemu-system-x86_64', '-machine', 'q35,accel=kvm', '-cpu', 'host',
             '-smp', '2', '-m', '2560', '-kernel', kernel, '-initrd', work / 'initrd',
             '-append', 'console=ttyS0,115200 rdinit=/init panic=1 quiet',
             '-nic', 'none', '-nodefaults', '-display', 'none', '-monitor', 'none',
             '-serial', 'file:' + str(serial), '-no-reboot'],
            360, allowed=None, watched=((serial, vm.shared.MAX_SERIAL),))
        report.update(qemu_exit_code=boot['exit_code'], qemu_process_reaped=boot['process_reaped'])
        raw = vm.read_file(serial, vm.shared.MAX_SERIAL)
        report['serial_sha256'] = vm.sha256(raw)
        if profile == 'fork':
            complete = record_entry_history(report, raw)
        report['children'] = validate(boot, raw, images, prefix=profile == 'fork')
        if profile == 'fork':
            require(complete, 'missing, duplicate or malformed ordinary entry history')
            report.update(persistence_across_restart=True, visudo_valid_invalid=True,
                          unattached_stat_refused=True, writable_attachment_qualified=False,
                          xar_config_roundtrip=True, forget_retained_payload=True,
                          visudo_ordinary_edit=True, visudo_lock_and_reedit=True, ordinary_sudo_refusal=True, copy_up_qualified=False,
                          visudo_explicit_metadata_rejections=['wrong-owner', 'wrong-mode'],
                          active_policy_qualified=False,
                          testsudoers_sha256=vm.file_digest(work / 'stage/trial/testsudoers'),
                          sparse_descriptor_list_and_alias_flags=True, upstream_closefrom_test=True,
                          proc_start_and_task_cpu_mach_time=True, upstream_check_starttime=True,
                          spawn_exec_checkin=True, mincore_unaligned=True, upstream_check_ttyname=True,
                          testsudoers_argument_matches=['allowed', 'denied', 'unmatched'],
                          ordinary_pty_accounting=True, authentication_qualified=False,
                          package_receipt_after_restart=True,
                          isolated_sudo_package_after_restart=True, normal_path_qualified=False,
                          isolated_tool_versions='1.9.17p2', isolated_package_links_verified=True,
                          isolated_package_revisions=[1, 2, 1], isolated_package_removed=True,
                          linked_sysroots=['automatic', 'explicit'],
                          object_sha256=vm.file_digest(work / 'stage/trial/program.o'),
                          pam_service_sha256=vm.file_digest(work / 'stage/trial/sudo-upstream/etc/pam.d/sudo'),
                          packaged_pam_service=('installed' if b'FORK_PAM_SERVICE_installed' in raw.splitlines()
                                                else 'preserved'),
                          caller_directory_nodes=['/Local/Default', '/Search'],
                          ordinary_ipc_cases=list(IPC_CASES),
                          basic_metadata=True, file_object_lifecycle=True, ofd_and_timed_locks=True,
                          supplementary_group_cases=['normal'],
                          native_child_ids_and_groups_unchanged=True,
                          probe_hashes={name: vm.file_digest(work / 'stage/trial' / name)
                                        for name in ('attributes', 'file-identity', 'guest-groups', 'native-credentials',
                                                     'proc-info-listfds', 'closefrom_test',
                                                     'proc-start-cpu-time', 'check_starttime',
                                                     'posix-spawn-exec-complete', 'mincore-unaligned', 'check_ttyname',
                                                     'mach-ipc-contract', 'mach-portsets', 'mach-ool-descriptors')},
                          pam_account_cases=['same-user', 'unknown'],
                          ordinary_account_contracts=list(ACCOUNT_CASES),
                          ordinary_account_image_sha256=vm.file_digest(work / 'stage/trial/account-contract'),
                          account_probe_sha256=vm.file_digest(work / 'stage/trial/account'),
                          pam_probe_sha256=vm.file_digest(work / 'stage/trial/pam-tty'),
                          policy_bundle_sha256=vm.file_digest(work / 'stage/trial/sudo-upstream/libexec/sudo/sudoers.so'),
                          persistence_stat_abis=['legacy', 'modern'],
                          direct_command_cases=['argv', 'pipe', 'exit', 'signal', 'signal-pty', 'pty', 'pty_exit'],
                          command_probe_sha256=vm.file_digest(work / 'stage/trial/command-probe'),
                          sudo_command_execution_qualified=False,
                          policy_exports_and_pam_modules=True,
                          additional_bundle_exports=['audit_json', 'group_file', 'system_group'],
                          sudo_sha256=vm.file_digest(work / 'stage/trial/sudo-upstream/bin/sudo'),
                          visudo_sha256=vm.file_digest(work / 'stage/trial/sudo-upstream/sbin/visudo'))
        if indexed == 'true':
            report['system_recipe_host_phase'] = system_phase(work)
            report['system_recipe_host_checks'] = system_recipe_results(work)
            report['system_tool_inputs'], report['system_command_sha256'] = install_system_tools(work)
            runtime_inputs = stage_copied_runtime(work)
            report['system_inventory_sha256'] = vm.file_digest(work / 'logs/delivery-inventory.json')
            report['system_rehearsal_sha256'] = vm.file_digest(work / 'logs/delivery-files.json')
            files = json.loads((work / 'logs/delivery-inventory.json').read_bytes())['files']
            policy = files['etc/sudoers']
            require(not list(delivery_api().staged_directory_errors(files)) and
                    policy['kind'] == 'file' and policy['mode'] == 0o440,
                    'invalid initial system state')
            report['indexed_initrd_sha256'] = stage_indexed(work, commands, public_stat=public_stat == 'true')
            require(vm.file_digest(work / 'stage/trial/stat-input/data/private/etc/sudoers') == policy['sha256'],
                    'private policy differs from system installation')
            report['private_system_policy_sha256'] = policy['sha256']
            report['mirror_sha256'] = vm.file_digest(work / 'stage/trial/mirror')
            report['indexed_mount_helper_sha256'] = vm.file_digest(work / 'stage/trial/indexed-mount')
            report['mirrored_parent_qualified'] = False
            commands.run('refresh hosted KVM access before indexed guest',
                         ['/usr/bin/env', 'RUNNER_ENVIRONMENT=github-hosted',
                          '/bin/bash', HERE.parent / 'ci-kvm-ready.sh'], 30)
            indexed_boot, _, _ = commands.run(INDEXED_BOOT,
                ['/usr/bin/qemu-system-x86_64', '-machine', 'q35,accel=kvm', '-cpu', 'host',
                 '-smp', '2', '-m', '2560', '-kernel', kernel, '-initrd', work / 'indexed-initrd',
                 '-append', 'console=ttyS0,115200 rdinit=/init panic=1 quiet',
                 '-nic', 'none', '-nodefaults', '-display', 'none', '-monitor', 'none',
                 '-serial', 'file:' + str(indexed_serial), '-no-reboot'],
                360, allowed=None, watched=((indexed_serial, vm.shared.MAX_SERIAL),))
            report.update(indexed_qemu_exit_code=indexed_boot['exit_code'],
                          indexed_qemu_process_reaped=indexed_boot['process_reaped'])
            require(indexed_serial.is_file(), 'indexed QEMU failed before creating serial output')
            indexed_raw = vm.read_file(indexed_serial, vm.shared.MAX_SERIAL)
            report['indexed_serial_sha256'] = vm.sha256(indexed_raw)
            report['indexed_parent_views'] = validate_indexed(indexed_boot, indexed_raw,
                                                               public_stat=public_stat == 'true')
            if public_stat == 'true':
                report['indexed_public_writable_stat'] = True
                report['indexed_public_writable_fstat'] = True
                report['indexed_public_writable_directory_fstat'] = True
                report['indexed_held_directory_status'] = {
                    phase.decode(): int(links) for phase, links in re.findall(
                        rb'^INDEXED_HELD_DIRECTORY_BACKING (prepare|verify) native_links=([1-9][0-9]*)\r?$', indexed_raw, re.M)
                }
            report['indexed_immutable_lower_observed'] = True
            report['indexed_resume_after_copy_up'] = True
            report['stopped_prefix_runtime_before_and_after'] = runtime_inputs
            report['ordinary_cvtsudoers_refresh_after_interruption'] = True
            report['system_tools_after_restart'] = True
            report['system_utility_link_after_restart'] = True
            report['system_bundle_abi_after_restart'] = True
            report['system_xar_command_refusal_after_restart'] = True
            report['system_package_disposable_target'] = '/opt/system-package'
            report['system_package_rejected_upgrade_preserved'] = True
            report['system_package_revisions'] = [1, 2, 1]
            report['system_package_upgrade_payload'] = 'pbzx-stored'
            report['system_package_removed'] = True
            report['system_package_after_reinstall'] = dict(revision=1, retry_refused=True,
                                                            forget_refused=True, uninstall_refused=True,
                                                            journal='needs-review')
            report['disposable_package_retained_local_configuration'] = True
            report['system_package_receipt_file_info'] = True
            report['indexed_mirror_retry'] = True
            report['fresh_overlay_leaf_preserved'] = True
            report['resumed_overlay_leaf_preserved'] = True
            report['private_attached_stat'] = True
            report['private_stat_after_server_restart'] = True
            report['private_sudoers_stat_and_read_refusal'] = True
            report['private_system_state_after_restart'] = True
            report['private_server_edit_after_restart'] = True
            report['indexed_ownership_prepare_verify'] = True
            report['indexed_guest_after_overlay_remount'] = True
            report['stopped_layer_checks'] = ['prepare', 'verify']
        report.update(status='passed', shutdown=True)
    finally:
        retain_interrupted_boot(report, commands.receipts, serial, indexed_serial)
        vm.write_json(work / 'commands.json', commands.receipts)
        vm.write_json(work / 'fork-report.json', report)
        print(json.dumps(report, sort_keys=True))
        if report['status'] == 'failed':
            # Escape command syntax and retain full bounded files in the work
            # directory. No CI artifact or privileged qualification is produced.
            paths = [serial, indexed_serial]
            if commands.receipts:
                paths.append(work / commands.receipts[-1]['stderr'])
            for path in paths:
                if path.is_file():
                    with path.open('rb') as stream:
                        stream.seek(max(0, path.stat().st_size - 16384))
                        print(path.name, repr(stream.read()))


if __name__ == '__main__':
    main()
