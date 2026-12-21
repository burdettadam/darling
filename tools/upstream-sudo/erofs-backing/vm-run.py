#!/usr/bin/env python3
"""Boot the pinned Linux 7.3 VM for a fixed EROFS investigation mode."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import time
import threading


HERE = Path(__file__).resolve().parent
MODULE = 'tools/upstream-sudo/erofs-backing'
REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-erofs-linux73'
WORKFLOW = 'EROFS backing on Linux 7.3'
VM_SOURCE_NAMES = tuple(MODULE + '/' + name for name in (
    'vm-run.py', 'vm-prepare.py', 'vm-guest.py', 'vm-init.sh',
    'vm-kernel.json', 'VM-README.md', 'authority.py',
)) + ('.github/workflows/erofs-backing-vm.yaml',)
GUEST_FILES = ('guest-report.json', 'native.json', 'native.stderr', 'sources-before.json',
               'sources-after.json', 'tools-before.json', 'tools-after.json')
MAX_LOG = 2 * 1024 * 1024
MAX_SERIAL = 8 * 1024 * 1024
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
          'st_size', 'st_mtime_ns', 'st_ctime_ns')
spec = importlib.util.spec_from_file_location('erofs_vm_host_controller', HERE / 'run.py')
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)
require, encoded, file_digest = controller.require, controller.encoded, controller.file_digest
ENVIRONMENT = controller.ENVIRONMENT


def authority_controller():
    description = importlib.util.spec_from_file_location('erofs_vm_authority', HERE / 'authority.py')
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


def guest_files(mode):
    return tuple(name.replace('native.', 'authority.') for name in GUEST_FILES) if mode == 'authority' else GUEST_FILES


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def read_file(path, limit=MAX_LOG):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= limit,
                'input is not a bounded regular file: ' + str(path))
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, named = os.fstat(descriptor), path.lstat()
        require(len(raw) == before.st_size and all(
            getattr(before, field) == getattr(after, field) == getattr(named, field)
            for field in FIELDS), 'input changed while reading: ' + str(path))
        return raw
    finally:
        os.close(descriptor)


def write_json(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value))


def source_inventory(checkout, mode='comparison'):
    require(checkout.is_absolute() and checkout.resolve(strict=True) == checkout and
            HERE == checkout / MODULE, 'VM source checkout is not canonical')
    vm = {}
    for name in VM_SOURCE_NAMES:
        raw = read_file(checkout / name)
        committed = subprocess.check_output(['/usr/bin/git', '-C', str(checkout),
                                              'show', 'HEAD:' + name], timeout=15)
        require(raw == committed, 'VM source differs from the committed bytes: ' + name)
        vm[name] = sha256(raw)
    result = {'native': controller.source_files(checkout, committed=True), 'vm': vm}
    if mode == 'authority':
        identity = authority_controller().source_identity(checkout)
        result['authority'] = {key: identity[key] for key in ('server_commit', 'source_files', 'source_digest')}
    return result


def tool_inventory():
    result = controller.tool_inventory()
    for name in ('qemu-system-x86_64', 'qemu-img', 'dpkg-deb', 'gpg', 'gpgv', 'curl', 'debugfs',
                 'e2fsck', 'unshare', 'tar', 'mkfs.ext4', 'chroot', 'mount', 'umount'):
        path = shutil.which(name, path=ENVIRONMENT['PATH'])
        require(path is not None, 'required VM tool is unavailable: ' + name)
        resolved = Path(path).resolve(strict=True)
        result[name] = {'path': path, 'resolved_path': str(resolved), 'sha256': file_digest(resolved)}
    result['packages'] = subprocess.check_output(
        ['/usr/bin/dpkg-query', '-W', '-f=${Package}\t${Version}\n',
         'qemu-system-x86', 'qemu-utils', 'e2fsprogs', 'gnupg', 'gpgv', 'curl'],
        env=ENVIRONMENT, timeout=10).decode('utf-8')
    return result


def mount_snapshot():
    return Path('/proc/self/mountinfo').read_text()


class Commands:
    def __init__(self, work):
        self.work, self.receipts = work, []
        self.log_lock = threading.Lock()
        self.logs = work / 'commands'
        self.logs.mkdir(mode=0o700)

    def run(self, label, argv, seconds, *, allowed=(0,), watched=(), restores_work_owner=False):
        # Downloads and native compilation may overlap. Reserve each pair of
        # output names and its receipt together, then release before spawning.
        with self.log_lock:
            number = len(self.receipts)
            work_before = self.work.lstat() if restores_work_owner else None
            output, error = (self.logs / (str(number).zfill(2) + suffix)
                             for suffix in ('.stdout', '.stderr'))
            receipt = {'label': label, 'argv': [str(value) for value in argv],
                       'timeout_seconds': seconds, 'process_reaped': False,
                       'stdout': str(output.relative_to(self.work)),
                       'stderr': str(error.relative_to(self.work))}
            self.receipts.append(receipt)
        print('VM phase: ' + label, flush=True)
        process = None
        start = time.monotonic()
        try:
            with output.open('xb') as stdout, error.open('xb') as stderr:
                process = subprocess.Popen(receipt['argv'], stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr, env=ENVIRONMENT,
                                           close_fds=True, start_new_session=True)
                deadline = start + seconds
                while process.poll() is None:
                    remaining = deadline - time.monotonic()
                    require(remaining > 0, label + ' exceeded its time limit')
                    require(os.fstat(stdout.fileno()).st_size <= MAX_LOG and
                            os.fstat(stderr.fileno()).st_size <= MAX_LOG,
                            label + ' exceeded its output limit')
                    for path, bound in watched:
                        require(not path.exists() or path.stat().st_size <= bound,
                                label + ' exceeded its output limit')
                    # Return on exit, but keep polling live output at least
                    # every 200 ms for long-running commands.
                    try:
                        process.wait(timeout=min(0.2, remaining))
                    except subprocess.TimeoutExpired:
                        continue
                receipt.update(exit_code=process.wait(), process_reaped=True)
        finally:
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (PermissionError, ProcessLookupError):
                    pass  # The root helper also has its own shorter root-owned timeout.
                try:
                    process.wait(timeout=10)
                    receipt['process_reaped'] = True
                except subprocess.TimeoutExpired:
                    pass
                receipt['killed'] = True
            if restores_work_owner and receipt['process_reaped']:
                state = self.work.lstat()
                require(stat.S_ISDIR(state.st_mode) and stat.S_IMODE(state.st_mode) == 0o700 and
                        (state.st_dev, state.st_ino) == (work_before.st_dev, work_before.st_ino),
                        'preparation work inode changed before ownership recovery')
                if (state.st_uid, state.st_gid) != (work_before.st_uid, work_before.st_gid):
                    require(state.st_uid == state.st_gid == 0,
                            'preparation work acquired an unexpected owner')
                    # SIGKILL can bypass the root helper's finally. Recover only
                    # this original directory after its entire namespace exits;
                    # never recurse or follow a substituted path.
                    recovery = ['/usr/bin/sudo', '-n', '/usr/bin/chown', '--no-dereference',
                                str(work_before.st_uid) + ':' + str(work_before.st_gid), '--', str(self.work)]
                    result = subprocess.run(recovery, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, env=ENVIRONMENT, timeout=20)
                    receipt['work_owner_recovery'] = {'argv': recovery, 'exit_code': result.returncode,
                                                     'stderr': result.stderr.decode('utf-8', 'replace')}
                    require(result.returncode == 0, 'could not recover preparation receipt directory')
            receipt['elapsed_seconds'] = round(time.monotonic() - start, 3)
            for key, path in (('stdout', output), ('stderr', error)):
                if path.exists():
                    receipt[key + '_bytes'] = path.stat().st_size
                    receipt[key + '_sha256'] = file_digest(path)
        require(output.stat().st_size <= MAX_LOG and error.stat().st_size <= MAX_LOG and all(
            not path.exists() or path.stat().st_size <= bound for path, bound in watched),
            label + ' exceeded its final output limit')
        require(allowed is None or receipt['exit_code'] in allowed,
                label + ' returned ' + str(receipt['exit_code']))
        return receipt, read_file(output), read_file(error)


def download(commands, url, target, limit):
    require(url.startswith('https://') and not target.exists(), 'download destination or scheme differs')
    commands.run('download ' + target.name,
                 ['/usr/bin/curl', '--disable', '--fail', '--location', '--proto', '=https',
                  '--proto-redir', '=https', '--connect-timeout', '20', '--max-time', '180',
                  '--retry', '1', '--retry-max-time', '180', '--max-filesize', str(limit),
                  '--output', str(target), url], 370)
    require(0 < target.stat().st_size <= limit, 'download size differs: ' + target.name)


def copy_cached_archive(cache, artifact, target):
    """Copy only bounded regular archive bytes; never trust a cache receipt."""
    if cache is None:
        return False
    started = time.monotonic()
    try:
        descriptor = os.open(cache / artifact['name'], os.O_RDONLY | os.O_NOFOLLOW |
                             os.O_CLOEXEC | os.O_NONBLOCK)
    except OSError:
        return False
    try:
        before = os.fstat(descriptor)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or
                not 0 < before.st_size <= artifact['max_bytes']):
            return False
        digest = hashlib.sha256()
        remaining = before.st_size
        with target.open('xb') as output:
            while remaining:
                block = os.read(descriptor, min(remaining, 1024 * 1024))
                if not block:
                    break
                digest.update(block)
                output.write(block)
                remaining -= len(block)
        if remaining or os.read(descriptor, 1) or digest.hexdigest() != artifact['sha256']:
            target.unlink()
            return False
        print(f"Verified cached archive {artifact['name']} in {time.monotonic() - started:.2f}s", flush=True)
        return True
    finally:
        os.close(descriptor)


def download_artifacts(commands, downloads, artifacts, checksums, *, cache=None):
    # Verify the whole list against the signed manifest before starting any
    # transfers. Each worker must have an exclusive output path.
    names = [item['name'] for item in artifacts]
    require(len(names) == len(set(names)), 'duplicate VM download destination')
    for artifact in artifacts:
        require(artifact['name'] in ('kernel-image.deb', 'kernel-modules.deb', 'rootfs.tar.xz') and
                re.fullmatch('[0-9a-f]{64}', artifact['sha256']) is not None,
                'artifact pin schema differs')
        matches = []
        for line in checksums:
            match = re.fullmatch(r'([0-9a-fA-F]{64})\s+\*?(.+)', line)
            if match and match[2] == artifact['filename']:
                matches.append(match[1].lower())
        require(matches == [artifact['sha256']], 'signed checksum differs from the committed pin')

    def fetch(artifact):
        path = downloads / artifact['name']
        if not copy_cached_archive(cache, artifact, path):
            download(commands, artifact['url'], path, artifact['max_bytes'])
        digest = file_digest(path)
        require(digest == artifact['sha256'], 'download differs from its authenticated checksum')
        return {'filename': artifact['filename'], 'url': artifact['url'],
                'sha256': digest, 'bytes': path.stat().st_size}

    # map keeps the pinned order in the receipt. The context joins both
    # workers even if a transfer or its digest check fails.
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(fetch, artifacts))


def download_inputs(work, commands, pins, *, cache=None):
    return download_families(work, commands, pins, ('kernel', 'rootfs'), cache=cache)


def download_families(work, commands, pins, families, *, cache=None):
    require(pins.get('format') == 1, 'VM artifact pin format differs')
    downloads = work / 'downloads'
    downloads.mkdir(mode=0o700)
    families = tuple(families)
    require(len(families) == len(set(families)) and all(
        family in ('kernel', 'rootfs') for family in families), 'invalid VM download families')
    names = [item['name'] for family in families for item in pins[family]['artifacts']]
    require(len(names) == len(set(names)), 'duplicate VM download destination across families')

    def fetch_family(family):
        contract = pins[family]
        fingerprint = contract['signer_fingerprint']
        require(re.fullmatch('[0-9A-F]{40}', fingerprint) is not None, 'invalid upstream signer pin')
        home = work / ('gpg-' + family)
        home.mkdir(mode=0o700)
        key, manifest, signature = (downloads / (family + suffix)
                                    for suffix in ('.asc', '.checksums', '.checksums.gpg'))
        download(commands, 'https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x' + fingerprint,
                 key, MAX_LOG)
        download(commands, contract['manifest_url'], manifest, MAX_LOG)
        download(commands, contract['signature_url'], signature, MAX_LOG)
        gpg = ['/usr/bin/gpg', '--batch', '--no-autostart', '--no-auto-key-retrieve', '--homedir', str(home)]
        _, keys, _ = commands.run('identify ' + family + ' signer',
                                  gpg + ['--with-colons', '--fingerprint', '--show-keys', str(key)], 20)
        primary, want_fingerprint = [], False
        for line in keys.decode('ascii').splitlines():
            fields = line.split(':')
            if fields[0] == 'pub':
                want_fingerprint = True
            elif fields[0] == 'fpr' and want_fingerprint:
                primary.append(fields[9])
                want_fingerprint = False
        require(primary == [fingerprint], 'downloaded primary key does not match the full pin')
        keyring = home / 'upstream.gpg'
        commands.run('convert ' + family + ' public key',
                     gpg + ['--dearmor', '--output', str(keyring), str(key)], 20)
        _, verification, _ = commands.run('verify ' + family + ' checksum signature',
            ['/usr/bin/gpgv', '--homedir', str(home), '--keyring', str(keyring), '--status-fd', '1',
             str(signature), str(manifest)], 20)
        valid = [line.split() for line in verification.decode('ascii').splitlines()
                 if line.startswith('[GNUPG:] VALIDSIG ')]
        require(len(valid) == 1 and fingerprint in (valid[0][2], valid[0][-1]),
                'upstream manifest lacks the expected valid signature')
        checksums = read_file(manifest).decode('utf-8').splitlines()
        artifacts = download_artifacts(commands, downloads, contract['artifacts'], checksums, cache=cache)
        return family, {'signer_fingerprint': fingerprint,
                        'manifest_sha256': file_digest(manifest),
                        'signature_sha256': file_digest(signature), 'artifacts': artifacts}

    # Homes and artifact names are disjoint; join all workers even on failure.
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(fetch_family, families))


def verify_preparation(work, report, contract, *, parallel_artifacts=False):
    require(report.get('status') == 'passed' and report.get('native_executed') is False and
            report.get('rootfs_removed') is True and report.get('mounts_removed') is True,
            'root preparation or its cleanup did not pass')
    for key in ('root_commit', 'source_digest', 'vm_source_digest'):
        require(report.get(key) == contract[key], 'preparation source binding differs: ' + key)
    require(report.get('input_sha256') == file_digest(work / 'guest-input.json'),
            'preparation invocation binding differs')
    if contract.get('mode') == 'authority':
        require(report.get('authority') == contract['authority'], 'preparation authority binding differs')
    require(set(report['artifacts']) == {'base.raw', 'kernel', 'initrd', 'kernel.config'},
            'prepared artifact set differs')
    def verify_artifact(item):
        name, value = item
        path = work / name
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid() and
                stat.S_IMODE(info.st_mode) == 0o444 and info.st_size == value['bytes'] and
                file_digest(path) == value['sha256'], 'prepared artifact differs: ' + name)
    items = list(report['artifacts'].items())
    if parallel_artifacts:
        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(verify_artifact, items))
    else:
        for item in items:
            verify_artifact(item)
    require(report['artifacts']['kernel']['sha256'] == contract['kernel']['image_sha256'] and
            report['artifacts']['kernel.config']['sha256'] == contract['kernel']['config_sha256'],
            'prepared kernel artifacts differ from the boot request')


def extract_guest(work, commands, mode='comparison'):
    completed = work / 'completed.raw'
    commands.run('materialize completed VM disk', ['/usr/bin/qemu-img', 'convert', '-f', 'qcow2',
                  '-O', 'raw', str(work / 'run.qcow2'), str(completed)], 120)
    # poweroff -f can leave committed ext4 metadata in the journal. Replay only on
    # this disposable copy, as the ordinary host user; never mount guest content.
    replay, _, _ = commands.run('replay completed disk journal',
        ['/usr/sbin/e2fsck', '-p', '-E', 'journal_only', str(completed)], 60, allowed=(0, 1))
    output = work / 'guest'
    output.mkdir(mode=0o700)
    receipts = {}
    for name in guest_files(mode):
        remote = '/var/lib/erofs-results/' + name
        _, raw, _ = commands.run('inspect guest ' + name,
            ['/usr/sbin/debugfs', '-R', 'stat ' + remote, str(completed)], 15)
        description = raw.decode('utf-8')
        size = re.search(r'\bSize:\s*(\d+)', description)
        owner = re.search(r'\bUser:\s*(\d+)\s+Group:\s*(\d+)', description)
        links = re.search(r'\bLinks:\s*(\d+)', description)
        if not (re.search(r'\bType:\s+regular\b', description) and size and owner and links):
            receipts[name] = {'status': 'missing-or-not-regular'}
            continue
        require(int(size[1]) <= MAX_LOG and (owner[1], owner[2]) == ('0', '0') and links[1] == '1',
                'guest output exceeds its fixed file contract: ' + name)
        target = output / name
        require(re.fullmatch(r'/[A-Za-z0-9_./-]+', str(target)) is not None,
                'debugfs output path is not in the fixed safe character set')
        commands.run('extract guest ' + name,
            ['/usr/sbin/debugfs', '-R', 'dump ' + remote + ' ' + str(target), str(completed)], 15)
        content = read_file(target)
        require(len(content) == int(size[1]), 'extracted guest file length differs')
        receipts[name] = {'status': 'extracted', 'bytes': len(content), 'sha256': sha256(content)}
    return {'files': receipts, 'journal_replay_exit': replay['exit_code'],
            'completed_disk_sha256_after_replay': file_digest(completed)}


def verify_guest(work, contract, transport, observation):
    mode = contract.get('mode', 'comparison')
    probe = 'authority' if mode == 'authority' else 'native'
    require(all(transport['files'][name]['status'] == 'extracted' for name in guest_files(mode)),
            'VM did not supply its complete fixed receipt set')
    guest = work / 'guest'
    report = json.loads(read_file(guest / 'guest-report.json'))
    native = json.loads(read_file(guest / (probe + '.json')))
    require(isinstance(report, dict) and isinstance(native, dict), 'guest receipts are not JSON objects')
    require(report.get('kind') == 'darling-erofs-linux-vm-result' and
            report.get('mode', 'comparison') == mode and
            report.get('input_sha256') == file_digest(work / 'guest-input.json'), 'guest invocation differs')
    require(native.get('kind') == ('darling-erofs-authority-native' if mode == 'authority'
                                  else 'darling-erofs-backing-native'), 'native component kind differs')
    for key in ('nonce', 'root_commit', 'source_digest', 'vm_source_digest', 'actor_uid', 'actor_gid',
                'payload_sha256'):
        require(report.get(key) == contract[key], 'guest binding differs: ' + key)
    require(report.get('native_stdout_sha256') == transport['files'][probe + '.json']['sha256'] and
            report.get('native_stderr_sha256') == transport['files'][probe + '.stderr']['sha256'],
            'native output bytes differ from the guest receipt')
    for key in ('nonce', 'source_digest', 'actor_uid', 'actor_gid'):
        require(native.get(key) == contract[key], 'native invocation differs: ' + key)
    # Preserve bound native observations even when a later guest validation gate
    # fails. The overall host status still cannot pass until every gate passes.
    observation.update(native_launched=report.get('native_launched') is True,
                       native_status=native.get('status'), guest_status=report.get('status'),
                       native_stdout_sha256=report['native_stdout_sha256'],
                       native_stderr_sha256=report['native_stderr_sha256'])
    require(all(report.get(key) is True for key in (
        'native_launched', 'native_process_reaped', 'native_fixture_removed', 'native_children_reaped',
        'native_outer_mounts_unchanged', 'source_stable', 'tools_stable', 'kernel_artifacts_stable')),
        'guest execution, cleanup or input stability was not completely observed')
    sources = {'native': contract['native_source_files'], 'vm': contract['vm_source_files']}
    if mode == 'authority':
        require(report.get('authority') == contract['authority'] and all(
            native.get(key) == contract['authority'][field] for key, field in
            (('server_commit', 'server_commit'), ('authority_source_digest', 'source_digest'),
             ('consumer_sha256', 'consumer_sha256'))), 'authority component binding differs')
        require(all(native.get(name) is report.get(name) is True
                    for name in ('private_proc_verified', 'private_proc_removed')),
                'authority private procfs observation or normal unmount was not verified')
        sources['authority'] = {key: contract['authority'][key]
                                for key in ('server_commit', 'source_files', 'source_digest')}
    require(json.loads(read_file(guest / 'sources-before.json')) == sources ==
            json.loads(read_file(guest / 'sources-after.json')), 'guest source inventories differ')
    require(read_file(guest / 'tools-before.json') == read_file(guest / 'tools-after.json'),
            'guest tool inventories changed')
    require(all(native.get(key) is True for key in
                ('root_fixture_removed', 'all_children_reaped', 'outer_mounts_unchanged')) and
            all(native.get(key) is report.get(key) is False for key in controller.UNQUALIFIED),
            'native cleanup or qualification boundaries differ')
    require(report.get('kernel', {}).get('observed_uname', {}).get('release') == contract['kernel']['release'] and
            report['kernel'].get('image_sha256') == contract['kernel']['image_sha256'] and
            report['kernel'].get('config_sha256') == contract['kernel']['config_sha256'],
            'observed VM kernel differs from the selected kernel')
    require(native.get('status') in ('passed', 'blocked', 'failed') and
            report.get('status') == report.get('native_status') == native['status'] and
            report.get('native_exit_code') == (0 if native['status'] == 'passed' else 2),
            'VM and native status receipts disagree')
    return report, native


def run(args):
    report = {'format': 1, 'kind': 'darling-erofs-linux73-host-run', 'status': 'blocked',
              'vm_launched': False, 'native_launched': False, 'source_stable': False,
              'tools_stable': False, 'host_mounts_unchanged': False, 'mode': args.mode,
              **controller.UNQUALIFIED}
    work = commands = None
    try:
        require(os.environ.get('GITHUB_ACTIONS') == 'true' and
                os.environ.get('GITHUB_REPOSITORY') == REPOSITORY and
                os.environ.get('GITHUB_REF') == REF and os.environ.get('GITHUB_WORKFLOW') == WORKFLOW,
                'VM requires its approved public fork, branch and workflow')
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'VM controller requires isolated Python on x86_64')
        uids, gids = os.getresuid(), os.getresgid()
        require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
                'VM controller requires ordinary native identities')
        checkout = Path(os.environ['GITHUB_WORKSPACE'])
        commit = os.environ['GITHUB_SHA']
        require(re.fullmatch('[0-9a-f]{40}', commit) is not None and
                subprocess.check_output(['/usr/bin/git', '-C', str(checkout), 'rev-parse', 'HEAD'],
                                        text=True, timeout=10).strip() == commit,
                'VM checkout does not match the exact requested commit')
        parent = Path(os.environ['RUNNER_TEMP'])
        name = 'erofs-vm-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
        require(parent.is_absolute() and parent.resolve(strict=True) == parent and
                re.fullmatch('erofs-vm-[0-9]+-[0-9]+', name) is not None and args.work == parent / name,
                'VM work directory does not belong to this fixed invocation')
        args.work.mkdir(mode=0o700)
        work, commands = args.work, Commands(args.work)
        before, tools_before, mounts_before = source_inventory(checkout, args.mode), tool_inventory(), mount_snapshot()
        authority = None
        if args.mode == 'authority':
            authority = authority_controller()
            tools_before['authority_compilers'] = {
                name: authority.compiler_identity(Path('/usr/bin/' + name)) for name in ('cc', 'c++')}
        write_json(work / 'sources-before.json', before)
        write_json(work / 'tools-before.json', tools_before)
        report.update(root_commit=commit, github_run_id=os.environ['GITHUB_RUN_ID'],
                      github_run_attempt=os.environ['GITHUB_RUN_ATTEMPT'], actor_uid=1001, actor_gid=1001,
                      host_uid=uids[0], host_gid=gids[0], accelerator='kvm',
                      memory_mib=2048, virtual_cpus=2, guest_network=False, host_folder_shares=False)
        free = shutil.disk_usage(work).free
        report['initial_free_disk_bytes'] = free
        require(free >= 10 * 1024 ** 3, 'VM preparation requires at least 10 GiB free runner disk')
        kvm = Path('/dev/kvm').stat()
        require(stat.S_ISCHR(kvm.st_mode) and os.access('/dev/kvm', os.R_OK | os.W_OK),
                'fixed KVM profile is unavailable to the ordinary runner user')
        report['kvm_device'] = {'major': os.major(kvm.st_rdev), 'minor': os.minor(kvm.st_rdev),
                                'ordinary_user_read_write': True}
        pins = json.loads(read_file(HERE / 'vm-kernel.json'))
        report['upstream_inputs'] = download_inputs(work, commands, pins)
        extracted = work / 'kernel-extract'
        extracted.mkdir(mode=0o700)
        # Ubuntu splits /boot artifacts between the image and modules packages.
        # Inspect the same complete pinned pair that the root helper extracts.
        for package in ('kernel-image.deb', 'kernel-modules.deb'):
            commands.run('inspect selected ' + package, ['/usr/bin/dpkg-deb', '-x',
                          str(work / 'downloads' / package), str(extracted)], 120)
        release = pins['kernel']['release']
        require(re.fullmatch(r'7\.3\.[0-9]+-[A-Za-z0-9._+-]+', release) is not None,
                'selected release is outside the fixed Linux 7.3 family')
        kernel = {'release': release,
                  'image_sha256': file_digest(extracted / ('boot/vmlinuz-' + release)),
                  'config_sha256': sha256(read_file(extracted / ('boot/config-' + release)))}
        payload = work / 'native-payload'
        commands.run('compile inert native payload on host',
            [tools_before['gcc']['path'], '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
             str(HERE / 'payload.c'), '-o', str(payload)], 30)
        contract = {'format': 1, 'kind': 'darling-erofs-vm-input', 'nonce': secrets.token_hex(16),
                    'root_commit': commit, 'actor_uid': 1001, 'actor_gid': 1001,
                    'native_source_files': before['native'], 'source_digest': sha256(encoded(before['native'])),
                    'vm_source_files': before['vm'], 'vm_source_digest': sha256(encoded(before['vm'])),
                    'payload_sha256': file_digest(payload), 'kernel': kernel}
        if authority is not None:
            consumer = work / 'authority-consumer'
            commands.run('compile production-linked EROFS authority fixture on host',
                ['/bin/sh', str(checkout / authority.SERVER / 'tests/build-erofs-authority.sh'), str(consumer)], 180)
            commands.run('ordinary EROFS capture refusal control', [str(consumer), '--ordinary-refusal'], 15)
            require(source_inventory(checkout, args.mode) == before, 'authority source changed during compilation')
            contract.update(format=2, mode='authority', authority={**before['authority'],
                            'consumer_sha256': sha256(authority.read_regular(consumer, authority.MAX_CONSUMER))})
            report.update(authority=contract['authority'],
                          authority_compiler_scope='ordinary GitHub host C/C++ drivers; normal shared libraries')
        write_json(work / 'guest-input.json', contract)
        input_sha = file_digest(work / 'guest-input.json')
        report.update(nonce=contract['nonce'], input_sha256=input_sha, source_digest=contract['source_digest'],
                      vm_source_digest=contract['vm_source_digest'], expected_kernel=kernel,
                      payload_sha256=contract['payload_sha256'], payload_compiler_scope='GitHub host gcc')
        commands.run('prepare ext4 VM disk in private namespaces',
            ['/usr/bin/sudo', '-n', '/usr/bin/timeout', '-s', 'KILL', '900', '/usr/bin/unshare',
             '--mount', '--pid', '--fork', '--kill-child=KILL', '--propagation', 'private',
             '/usr/bin/python3', '-I', '-B', str(HERE / 'vm-prepare.py'), '--checkout', str(checkout),
             '--work', str(work), '--input-sha256', input_sha, '--owner-uid', str(uids[0]),
             '--owner-gid', str(gids[0])], 920, restores_work_owner=True)
        preparation = json.loads(read_file(work / 'prepare-report.json'))
        verify_preparation(work, preparation, contract)
        require(mount_snapshot() == mounts_before, 'VM preparation changed the host mount namespace')
        report['preparation_cleanup_observed'] = True
        commands.run('create disposable VM overlay', ['/usr/bin/qemu-img', 'create', '-f', 'qcow2',
            '-F', 'raw', '-b', str(work / 'base.raw'), str(work / 'run.qcow2')], 30)
        cmdline = ('root=/dev/vda rootfstype=ext4 rw console=ttyS0 panic=1 '
                   'rd.shell=0 rd.emergency=poweroff rd.retry=30 rd.timeout=60 '
                   'init=/opt/darling-checkout/' + MODULE + '/vm-init.sh '
                   'darling.erofs_vm=' + contract['nonce'] + ' darling.erofs_input_sha256=' + input_sha)
        serial = work / 'serial.log'
        report['vm_launched'] = True
        boot, _, _ = commands.run('boot isolated Linux 7.3 VM',
            ['/usr/bin/timeout', '-s', 'KILL', '360', '/usr/bin/qemu-system-x86_64',
             '-machine', 'q35,accel=kvm', '-cpu', 'host',
             '-smp', '2', '-m', '2048', '-kernel', str(work / 'kernel'), '-initrd', str(work / 'initrd'),
             '-append', cmdline, '-drive', 'file=' + str(work / 'run.qcow2') + ',format=qcow2,if=virtio,cache=none',
             '-nic', 'none', '-display', 'none', '-monitor', 'none', '-serial', 'file:' + str(serial),
             '-no-reboot'], 370, allowed=None, watched=((serial, MAX_SERIAL),))
        report.update(qemu_exit_code=boot['exit_code'], qemu_process_reaped=boot['process_reaped'],
                      serial_sha256=file_digest(serial), serial_bytes=serial.stat().st_size)
        report['transport'] = extract_guest(work, commands, args.mode)
        guest, native = verify_guest(work, contract, report['transport'], report)
        report.update(native_launched=True, native_status=native['status'], guest_status=guest['status'],
                      native_stdout_sha256=guest['native_stdout_sha256'],
                      native_stderr_sha256=guest['native_stderr_sha256'],
                      observed_guest_kernel=guest['kernel']['observed_uname'])
        verify_preparation(work, preparation, contract)
        require(file_digest(payload) == contract['payload_sha256'] and
                file_digest(work / 'guest-input.json') == input_sha, 'VM input changed during execution')
        if authority is not None:
            require(sha256(authority.read_regular(work / 'authority-consumer', authority.MAX_CONSUMER)) ==
                    contract['authority']['consumer_sha256'], 'authority consumer changed during execution')
        after, tools_after = source_inventory(checkout, args.mode), tool_inventory()
        if authority is not None:
            tools_after['authority_compilers'] = {
                name: authority.compiler_identity(Path('/usr/bin/' + name)) for name in ('cc', 'c++')}
        write_json(work / 'sources-after.json', after)
        write_json(work / 'tools-after.json', tools_after)
        report.update(source_stable=before == after, tools_stable=tools_before == tools_after,
                      host_mounts_unchanged=mount_snapshot() == mounts_before,
                      base_and_boot_artifacts_stable=True)
        require(boot['exit_code'] == 0 and boot['process_reaped'] and report['source_stable'] and
                report['tools_stable'] and report['host_mounts_unchanged'],
                'VM exit, host input stability or host cleanup did not pass')
        report['status'] = native['status']
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report.update(status='failed' if report['vm_launched'] else 'blocked',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if work is not None:
            if commands is not None:
                write_json(work / 'commands.json', commands.receipts)
            write_json(work / 'report.json', report)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report['status'] == 'passed' else 2 if report['status'] == 'blocked' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--mode', choices=('comparison', 'authority'), default='comparison')
    return run(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
