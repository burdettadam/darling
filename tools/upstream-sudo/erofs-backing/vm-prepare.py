#!/usr/bin/env python3
"""Prepare the fixed native EROFS test VM inside a private mount/PID namespace."""
import argparse
import ctypes
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
MODULE = 'tools/upstream-sudo/erofs-backing'
NATIVE_NAMES = tuple(MODULE + '/' + name for name in
                     ('run.py', 'native.py', 'fixture.py', 'payload.c', 'README.md')) + (
    '.github/workflows/erofs-backing.yaml',
    'tools/install/publish-image-generation.py',
    'tools/install/complete-image-envelope.py',
    'cmake/guest-metadata-payloads.py',
    'tools/upstream-sudo/image-generation-native/native.py',
    'tools/upstream-sudo/image-generation-native/spec.py',
)
VM_NAMES = tuple(MODULE + '/' + name for name in (
    'vm-run.py', 'vm-prepare.py', 'vm-guest.py', 'vm-init.sh',
    'vm-kernel.json', 'VM-README.md', 'authority.py',
)) + ('.github/workflows/erofs-backing-vm.yaml',)
RELEASE = '7.3.7-070307-generic'
# Independently verified official archive SHA-256 entries. The ordinary
# controller also authenticates both upstream detached checksum signatures.
DOWNLOADS = {
    'rootfs.tar.xz': ('daf9ae2d3f458072f7192839be1befb9b261def6ab69e75b47df0a44d468113d', 512 * 1024**2),
    'kernel-image.deb': ('a8eddcb91d9337e61db797dbecf0b8feadb51247c882eb8abc2bb956e43675f5', 64 * 1024**2),
    'kernel-modules.deb': ('9b8749547407d0f5fbdb194c9432770fa94c7c7755d2a8ba884b5a7bc3550097', 512 * 1024**2),
}
MAX_INPUT = 256 * 1024
MAX_LOG = MAX_SOURCE = 2 * 1024**2
MAX_KERNEL = 128 * 1024**2
IMAGE_BYTES = 4 * 1024**3
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid',
          'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
ENVIRONMENT = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C', 'LANG': 'C',
               'HOME': '/root', 'DEBIAN_FRONTEND': 'noninteractive', 'SYSTEMD_OFFLINE': '1'}
LIBC = ctypes.CDLL(None, use_errno=True)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def regular(path, limit, *, contents=False, single_link=True):
    require(path.is_absolute() and path.resolve(strict=True) == path,
            'noncanonical file: ' + str(path))
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and (not single_link or before.st_nlink == 1) and
                0 <= before.st_size <= limit, 'file is not bounded and regular: ' + str(path))
        checksum, blocks, total = hashlib.sha256(), [], 0
        while True:
            block = os.read(descriptor, min(1024**2, limit + 1 - total))
            if not block:
                break
            total += len(block)
            require(total <= limit, 'file grew beyond its bound: ' + str(path))
            checksum.update(block)
            if contents:
                blocks.append(block)
        after, named = os.fstat(descriptor), path.lstat()
        require(total == before.st_size and all(getattr(before, key) == getattr(after, key) ==
                getattr(named, key) for key in FIELDS), 'file changed while reading: ' + str(path))
        return b''.join(blocks) if contents else {'bytes': total, 'sha256': checksum.hexdigest()}
    finally:
        os.close(descriptor)


def write_new(path, raw, mode=0o644):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def mount_paths():
    raw = Path('/proc/self/mountinfo').read_bytes()
    require(len(raw) <= MAX_LOG, 'mount inventory exceeds its bound')
    result = []
    for line in raw.decode().splitlines():
        fields = line.split()
        split = fields.index('-')
        require(not any(value.startswith('shared:') for value in fields[6:split]),
                'preparation requires private mount propagation')
        result.append(re.sub(r'\\([0-7]{3})', lambda match: chr(int(match[1], 8)), fields[4]))
    return result


class Preparation:
    def __init__(self, args, report):
        self.args, self.report = args, report
        self.work, self.root = args.work, args.work / 'rootfs'
        self.root_identity = None
        self.tools = {}
        self.restore_files = []

    def tool(self, name):
        if name not in self.tools:
            path = shutil.which(name, path=ENVIRONMENT['PATH'])
            require(path is not None, 'missing preparation tool: ' + name)
            resolved = Path(path).resolve(strict=True)
            value = resolved.stat()
            require(value.st_uid == 0 and not value.st_mode & 0o022,
                    'preparation tool is not protected: ' + name)
            self.tools[name] = path
            self.report['tools'][name] = {'path': path, 'resolved': str(resolved),
                                          **regular(resolved, 128 * 1024**2, single_link=False)}
        return self.tools[name]

    def command(self, name, arguments, seconds):
        log = self.work / ('prepare-%02d-%s.log' % (len(self.report['commands']) + 1, name))
        entry = {'name': name, 'argv': arguments, 'timeout_seconds': seconds,
                 'log': log.name, 'process_reaped': False}
        self.report['commands'].append(entry)
        started, parent = time.monotonic(), os.getpid()

        def child_setup():
            # Each subprocess also dies if the namespace's preparation process dies.
            if LIBC.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
                os._exit(127)

        process, failure, total = None, None, 0
        try:
            descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                 os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            with os.fdopen(descriptor, 'wb') as output:
                process = subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT, env=ENVIRONMENT, close_fds=True,
                                           start_new_session=True, preexec_fn=child_setup)
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    while selector.get_map():
                        require(time.monotonic() - started <= seconds, 'command deadline: ' + name)
                        for key, _ in selector.select(0.25):
                            block = os.read(key.fileobj.fileno(), 65536)
                            if not block:
                                selector.unregister(key.fileobj)
                                continue
                            remaining = MAX_LOG - total
                            output.write(block[:remaining])
                            total += min(len(block), remaining)
                            require(len(block) <= remaining, 'command output limit: ' + name)
                status = process.wait(timeout=max(0.1, seconds - (time.monotonic() - started)))
                entry['exit_code'] = status
                require(status == 0, 'command failed: ' + name)
        except BaseException as error:
            failure = error
        finally:
            if process is not None:
                if process.poll() is None or failure is not None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                try:
                    entry['exit_code'] = process.wait(timeout=5)
                    entry['process_reaped'] = True
                except subprocess.TimeoutExpired:
                    entry['process_reaped'] = False
                process.stdout.close()
            entry['duration_seconds'] = round(time.monotonic() - started, 3)
            if log.exists():
                entry.update(regular(log, MAX_LOG))
                os.chown(log, self.args.owner_uid, self.args.owner_gid)
            if failure is not None:
                entry['error'] = type(failure).__name__ + ': ' + str(failure)
        if failure is not None:
            raise failure
        require(entry['process_reaped'], 'command process not reaped: ' + name)

    def chroot(self, name, arguments, seconds=60):
        self.command(name, [self.tool('chroot'), str(self.root)] + arguments, seconds)

    def inside(self, name):
        path = self.root / name
        parent = path.parent.resolve(strict=True)
        require(parent == self.root or self.root in parent.parents,
                'guest path escapes its staging tree: ' + name)
        return path

    def temporary_file(self, name, raw, mode):
        path = self.inside(name)
        previous = None
        if path.is_symlink():
            previous = ('symlink', os.readlink(path), path.lstat())
            path.unlink()
        elif path.exists():
            previous = ('file', regular(path, MAX_INPUT, contents=True), path.stat())
            path.unlink()
        self.restore_files.append((name, previous))
        write_new(path, raw, mode)

    def restore(self):
        while self.restore_files:
            name, previous = self.restore_files[-1]
            path = self.inside(name)
            path.unlink()
            if previous is not None:
                kind, raw, state = previous
                if kind == 'symlink':
                    os.symlink(raw, path)
                else:
                    write_new(path, raw, stat.S_IMODE(state.st_mode))
                os.chown(path, state.st_uid, state.st_gid, follow_symlinks=False)
            self.restore_files.pop()

    def unmount(self):
        prefix = str(self.root) + '/'
        paths = [path for path in mount_paths() if path == str(self.root) or path.startswith(prefix)]
        allowed = {str(self.root / name) for name in ('proc', 'sys')}
        require(set(paths) <= allowed, 'unexpected mount beneath the guest staging tree')
        for path in reversed(paths):
            self.command('unmount', [self.tool('umount'), '--', path], 20)
        self.report['mounts_removed'] = not any(
            path == str(self.root) or path.startswith(prefix) for path in mount_paths())
        require(self.report['mounts_removed'], 'guest staging mounts remain')

    def remove_root(self):
        self.unmount()
        if self.root_identity is not None:
            value = self.root.lstat()
            require(stat.S_ISDIR(value.st_mode) and not self.root.is_symlink() and
                    (value.st_dev, value.st_ino) == self.root_identity and
                    self.root.resolve(strict=True) == self.root and
                    self.root.parent == self.work, 'staging root identity changed before removal')
            self.command('remove-rootfs', [self.tool('rm'), '--one-file-system', '--preserve-root=all',
                                           '-rf', '--', str(self.root)], 90)
        self.report['rootfs_removed'] = not self.root.exists() and not self.root.is_symlink()
        require(self.report['rootfs_removed'], 'guest staging root remains')

    def extract_verified_base(self, value):
        """Extract only the independently verified upstream base and kernel."""
        downloads = self.work / 'downloads'
        require(downloads.resolve(strict=True) == downloads and downloads.is_dir(),
                'download directory is not canonical')
        self.report['downloads'] = {}
        for name, (checksum, limit) in DOWNLOADS.items():
            observed = regular(downloads / name, limit)
            require(observed['sha256'] == checksum, 'pinned download differs: ' + name)
            self.report['downloads'][name] = observed

        self.root.mkdir(mode=0o755)
        state = self.root.stat()
        self.root_identity = (state.st_dev, state.st_ino)
        self.command('rootfs-extract', [self.tool('tar'), '--extract', '--xz', '--numeric-owner',
                     '--same-owner', '--same-permissions', '--no-overwrite-dir',
                     '--file', str(downloads / 'rootfs.tar.xz'), '--directory', str(self.root)], 150)
        for name in ('kernel-image.deb', 'kernel-modules.deb'):
            self.command(name[:-4] + '-extract', [self.tool('dpkg-deb'), '--extract',
                         str(downloads / name), str(self.root)], 120)
        image = self.inside('boot/vmlinuz-' + RELEASE)
        config = self.inside('boot/config-' + RELEASE)
        require(regular(image, MAX_KERNEL)['sha256'] == value['kernel']['image_sha256'] and
                regular(config, MAX_SOURCE)['sha256'] == value['kernel']['config_sha256'],
                'extracted kernel or config differs from the invocation manifest')
        options = dict(line.split('=', 1) for line in regular(config, MAX_SOURCE, contents=True).decode('ascii').splitlines()
                       if line.startswith('CONFIG_') and '=' in line)
        modules = ('CONFIG_EROFS_FS', 'CONFIG_EXT4_FS', 'CONFIG_VIRTIO', 'CONFIG_VIRTIO_PCI', 'CONFIG_VIRTIO_BLK')
        builtin = ('CONFIG_EROFS_FS_BACKED_BY_FILE', 'CONFIG_FHANDLE', 'CONFIG_NAMESPACES',
                   'CONFIG_PID_NS', 'CONFIG_PROC_FS', 'CONFIG_DEVTMPFS', 'CONFIG_SERIAL_8250_CONSOLE')
        require(all(options.get(name) in ('y', 'm') for name in modules) and
                all(options.get(name) == 'y' for name in builtin), 'kernel lacks required VM facilities')
        self.report['kernel_config'] = {name: options[name] for name in modules + builtin}
        return image, config

    def stage_invocation(self, input_raw, sources, payload, consumer):
        """Copy invocation-specific sources and payload; never template these."""
        guest_checkout = self.inside('opt/darling-checkout')
        guest_checkout.mkdir(mode=0o755)
        for name, raw in sources.items():
            destination = guest_checkout / name
            destination.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
            write_new(destination, raw, 0o755 if name == MODULE + '/vm-init.sh' else 0o644)
        write_new(self.inside('opt/erofs-input.json'), input_raw)
        write_new(self.inside('opt/native-payload'), payload, 0o755)
        if consumer is not None:
            write_new(self.inside('opt/authority-consumer'), consumer, 0o755)
        private = self.inside('root')
        require(private.is_dir() and private.resolve(strict=True) == private, 'guest root home is not a directory')
        os.chown(private, 0, 0)
        os.chmod(private, 0o700)
        return guest_checkout

    def prepare_base_packages(self, consumer):
        """Install guest dependencies and restore the private namespace state."""
        self.temporary_file('usr/sbin/policy-rc.d', b'#!/bin/sh\nexit 101\n', 0o755)
        resolver = Path('/etc/resolv.conf').resolve(strict=True)
        servers = []
        for line in regular(resolver, MAX_INPUT, contents=True).decode('ascii').splitlines():
            words = line.split()
            if len(words) >= 2 and words[0] == 'nameserver':
                servers.append(str(ipaddress.ip_address(words[1])))
        require(servers, 'host resolver provides no usable nameservers')
        self.temporary_file('etc/resolv.conf', (''.join('nameserver ' + item + '\n' for item in servers) +
                            'options timeout:2 attempts:2\n').encode('ascii'), 0o644)
        devices = self.inside('dev')
        require(devices.is_dir() and devices.resolve(strict=True) == devices, 'guest device directory differs')
        for name, minor in (('null', 3), ('zero', 5), ('random', 8), ('urandom', 9)):
            path = devices / name
            if path.exists() or path.is_symlink():
                path.unlink()
            os.mknod(path, stat.S_IFCHR | 0o666, os.makedev(1, minor))
            os.chmod(path, 0o666)
        for name, kind in (('proc', 'proc'), ('sys', 'sysfs')):
            path = self.inside(name)
            require(path.is_dir() and path.resolve(strict=True) == path, 'guest mountpoint differs: ' + name)
            self.command('mount-' + name, [self.tool('mount'), '-t', kind, '-o',
                         'ro,nosuid,nodev,noexec', kind, str(path)], 20)
        apt = ['/usr/bin/apt-get', '-o', 'Acquire::AllowInsecureRepositories=false',
               '-o', 'Acquire::AllowDowngradeToInsecureRepositories=false',
               '-o', 'APT::Get::AllowUnauthenticated=false', '-o', 'Acquire::Retries=1',
               '-o', 'Acquire::http::Timeout=20', '-o', 'Acquire::https::Timeout=20']
        self.chroot('apt-update', apt + ['update'], 120)
        packages = ['erofs-utils=1.9.1-1', 'gcc', 'git', 'sudo', 'busybox-static']
        if consumer is not None:
            # The ordinary host compiles against the same Ubuntu release. These
            # normal dependencies provide its C++ and OpenSSL runtime libraries.
            packages += ['libstdc++6', 'libssl-dev']
        self.chroot('apt-install', apt + ['install', '-y', '--no-install-recommends'] + packages, 240)
        self.chroot('package-inventory', ['/usr/bin/dpkg-query', '-W', '-f=${binary:Package}\t${Version}\n'])
        self.chroot('depmod', ['/usr/sbin/depmod', '-a', RELEASE])
        self.chroot('dracut', ['/usr/bin/dracut', '--force', '--no-hostonly', '--no-hostonly-cmdline',
                    '--kver', RELEASE, '--add-drivers', 'virtio_pci virtio_blk ext4',
                    '/boot/initrd.img-' + RELEASE], 180)
        self.chroot('apt-clean', apt + ['clean'])
        self.restore()
        self.unmount()

    def finish_image(self, value, input_raw, sources, payload, consumer, guest_checkout, image, config):
        """Recheck invocation bytes and create an independently initialized disk."""
        require(all(regular(guest_checkout / name, MAX_SOURCE)['sha256'] == digest(raw)
                    for name, raw in sources.items()) and
                regular(self.inside('opt/erofs-input.json'), MAX_INPUT)['sha256'] == digest(input_raw) and
                regular(self.inside('opt/native-payload'), 1024**2)['sha256'] == digest(payload),
                'copied invocation inputs changed during preparation')
        if consumer is not None:
            require(regular(self.inside('opt/authority-consumer'), 16 * 1024**2)['sha256'] == digest(consumer),
                    'copied authority consumer changed during preparation')
        require(regular(image, MAX_KERNEL)['sha256'] == value['kernel']['image_sha256'] and
                regular(config, MAX_SOURCE)['sha256'] == value['kernel']['config_sha256'],
                'kernel or config changed during preparation')
        for output, source, limit in (
            ('kernel', image, MAX_KERNEL), ('kernel.config', config, MAX_SOURCE),
            ('initrd', self.inside('boot/initrd.img-' + RELEASE), 512 * 1024**2),
        ):
            write_new(self.work / output, regular(source, limit, contents=True), 0o444)
        base = self.work / 'base.raw'
        descriptor = os.open(base, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            os.ftruncate(descriptor, IMAGE_BYTES)
        finally:
            os.close(descriptor)
        self.command('ext4-image', [self.tool('mkfs.ext4'), '-q', '-F', '-L', 'erofs-vm-root',
                                  '-d', str(self.root), str(base)], 120)
        for name, limit in (('base.raw', IMAGE_BYTES), ('kernel', MAX_KERNEL),
                            ('initrd', 512 * 1024**2), ('kernel.config', MAX_SOURCE)):
            path = self.work / name
            self.report['artifacts'][name] = regular(path, limit)
            os.chown(path, self.args.owner_uid, self.args.owner_gid)
            os.chmod(path, 0o444)

    def build(self, value, input_raw, sources, payload, consumer):
        image, config = self.extract_verified_base(value)
        # Experimental pristine lane: package setup cannot observe the
        # invocation payload. It still extracts and installs fresh packages
        # for every guest; never share a previously booted disk or root tree.
        if getattr(self.args, 'pristine_packages_first', False):
            self.prepare_base_packages(consumer)
            self.report['pristine_packages_first'] = True
            guest_checkout = self.stage_invocation(input_raw, sources, payload, consumer)
        else:
            guest_checkout = self.stage_invocation(input_raw, sources, payload, consumer)
            self.prepare_base_packages(consumer)
        self.finish_image(value, input_raw, sources, payload, consumer, guest_checkout, image, config)


def invocation(args):
    require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
            'preparation requires isolated Python on x86_64')
    require(os.getresuid() == os.getresgid() == (0, 0, 0), 'preparation requires actual root identities')
    for kind in ('uid', 'gid'):
        require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                'preparation requires complete native identity maps')
    require(os.getpid() == 1, 'preparation requires a fresh PID namespace')
    require(args.owner_uid > 0 and args.owner_gid > 0 and
            os.environ.get('SUDO_UID') == str(args.owner_uid) and
            os.environ.get('SUDO_GID') == str(args.owner_gid), 'ordinary invocation owner differs')
    require(args.checkout.is_absolute() and args.checkout.resolve(strict=True) == args.checkout and
            HERE == args.checkout / MODULE, 'preparation must use its canonical checkout')
    require(args.work.is_absolute() and args.work.resolve(strict=True) == args.work and
            re.fullmatch(r'erofs-vm-[0-9]+-[0-9]+', args.work.name), 'invalid preparation work path')
    state = args.work.lstat()
    require(stat.S_ISDIR(state.st_mode) and state.st_uid == args.owner_uid and state.st_gid == args.owner_gid and
            stat.S_IMODE(state.st_mode) == 0o700, 'work directory must be privately owned by its ordinary caller')
    require(re.fullmatch('[0-9a-f]{64}', args.input_sha256), 'invalid input digest')
    mount_paths()
    require(all(not (args.work / name).exists() and not (args.work / name).is_symlink()
                for name in ('rootfs', 'base.raw', 'kernel', 'initrd', 'kernel.config', 'prepare-report.json')) and
            not any(args.work.glob('prepare-*.log')), 'preparation work is not fresh')
    raw = regular(args.work / 'guest-input.json', MAX_INPUT, contents=True)
    require(digest(raw) == args.input_sha256, 'input bytes differ from the fixed invocation')
    value = json.loads(raw)
    authority_mode = isinstance(value, dict) and value.get('mode') == 'authority'
    fields = {'format', 'kind', 'nonce', 'root_commit', 'actor_uid', 'actor_gid', 'native_source_files',
              'source_digest', 'vm_source_files', 'vm_source_digest', 'payload_sha256', 'kernel'}
    require(isinstance(value, dict) and set(value) == fields | ({'mode', 'authority'} if authority_mode else set()) and
            value['format'] == (2 if authority_mode else 1) and
            value['kind'] == 'darling-erofs-vm-input' and value['actor_uid'] == value['actor_gid'] == 1001,
            'guest invocation schema differs')
    for name, length in (('nonce', 32), ('root_commit', 40), ('source_digest', 64),
                         ('vm_source_digest', 64), ('payload_sha256', 64)):
        require(isinstance(value[name], str) and re.fullmatch('[0-9a-f]{' + str(length) + '}', value[name]),
                'invalid guest invocation field: ' + name)
    require(isinstance(value['kernel'], dict) and set(value['kernel']) ==
            {'release', 'image_sha256', 'config_sha256'} and value['kernel']['release'] == RELEASE and
            all(isinstance(value['kernel'][name], str) and re.fullmatch('[0-9a-f]{64}', value['kernel'][name])
                for name in ('image_sha256', 'config_sha256')), 'guest kernel contract differs')
    sources = {}
    for field, digest_field, names in (('native_source_files', 'source_digest', NATIVE_NAMES),
                                      ('vm_source_files', 'vm_source_digest', VM_NAMES)):
        require(isinstance(value[field], dict) and set(value[field]) == set(names), 'source map differs: ' + field)
        observed = {}
        for name in names:
            sources[name] = regular(args.checkout / name, MAX_SOURCE, contents=True)
            observed[name] = digest(sources[name])
        require(observed == value[field] and digest(encoded(observed)) == value[digest_field],
                'source binding differs: ' + field)
    consumer = None
    if authority_mode:
        authority = value['authority']
        require(isinstance(authority, dict) and set(authority) ==
                {'server_commit', 'source_files', 'source_digest', 'consumer_sha256'},
                'authority invocation fields differ')
        for name, length in (('server_commit', 40), ('source_digest', 64), ('consumer_sha256', 64)):
            require(isinstance(authority[name], str) and
                    re.fullmatch('[0-9a-f]{' + str(length) + '}', authority[name]),
                    'invalid authority invocation field: ' + name)
        mapping = authority['source_files']
        require(isinstance(mapping, dict) and 0 < len(mapping) <= 512 and all(
            isinstance(name, str) and name.startswith('src/external/darlingserver/') and
            re.fullmatch('[A-Za-z0-9_./-]+', name) and not any(part in ('', '.', '..') for part in name.split('/')) and
            isinstance(checksum, str) and re.fullmatch('[0-9a-f]{64}', checksum)
            for name, checksum in mapping.items()), 'invalid authority source membership')
        require(digest(encoded(mapping)) == authority['source_digest'], 'authority source digest differs')
        for name, checksum in mapping.items():
            source = regular(args.checkout / name, MAX_SOURCE, contents=True)
            require(digest(source) == checksum, 'authority source bytes differ: ' + name)
            sources[name] = source
        require(sum(len(raw) for raw in sources.values()) <= 32 * 1024**2,
                'authority source bytes exceed the fixed copy bound')
        consumer = regular(args.work / 'authority-consumer', 16 * 1024**2, contents=True)
        require(digest(consumer) == authority['consumer_sha256'], 'authority consumer differs')
    payload = regular(args.work / 'native-payload', 1024**2, contents=True)
    require(digest(payload) == value['payload_sha256'], 'native payload differs')
    return value, raw, sources, payload, consumer


def run(args):
    report = {'format': 1, 'kind': 'darling-erofs-vm-prepare', 'status': 'blocked',
              'native_executed': False, 'rootfs_removed': False, 'mounts_removed': False,
              'input_sha256': args.input_sha256, 'commands': [], 'tools': {}, 'artifacts': {}}
    preparation, locked, completed = None, False, False
    try:
        value, raw, sources, payload, consumer = invocation(args)
        report.update({key: value[key] for key in ('root_commit', 'source_digest', 'vm_source_digest')})
        report['source_files'] = {'native': value['native_source_files'], 'vm': value['vm_source_files']}
        if consumer is not None:
            report['authority'] = value['authority']
            report['source_files']['authority'] = {key: value['authority'][key]
                for key in ('server_commit', 'source_files', 'source_digest')}
        report['kernel_release'] = RELEASE
        os.chown(args.work, 0, 0)
        locked = True
        os.umask(0o022)
        preparation = Preparation(args, report)
        preparation.build(value, raw, sources, payload, consumer)
        require(all(regular(args.checkout / name, MAX_SOURCE)['sha256'] == digest(source)
                    for name, source in sources.items()) and
                regular(args.work / 'guest-input.json', MAX_INPUT)['sha256'] == args.input_sha256,
                'bound inputs changed during preparation')
        if consumer is not None:
            require(regular(args.work / 'authority-consumer', 16 * 1024**2)['sha256'] == digest(consumer),
                    'authority consumer changed during preparation')
        completed = True
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if preparation is not None:
            for name, action in (('restore', preparation.restore), ('remove-rootfs', preparation.remove_root)):
                try:
                    action()
                except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
                    report.setdefault('cleanup_errors', []).append(
                        name + ': ' + type(error).__name__ + ': ' + str(error))
        if completed and report['rootfs_removed'] and report['mounts_removed'] and not report.get('cleanup_errors'):
            report['status'] = 'passed'
        if locked:
            try:
                write_new(args.work / 'prepare-report.json', encoded(report), 0o444)
                os.chown(args.work / 'prepare-report.json', args.owner_uid, args.owner_gid)
            finally:
                os.chown(args.work, args.owner_uid, args.owner_gid)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--input-sha256', required=True)
    parser.add_argument('--owner-uid', type=int, required=True)
    parser.add_argument('--owner-gid', type=int, required=True)
    raise SystemExit(run(parser.parse_args()))
