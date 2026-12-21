#!/usr/bin/env python3
"""Prepare the Composefs VM through the frozen EROFS staging implementation."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


contract_api = load('composefs_prepare_contract', HERE / 'vm-run.py')
shared = load('composefs_shared_vm_prepare', HERE.parent / 'erofs-backing/vm-prepare.py')
require, regular, encoded, digest = shared.require, shared.regular, shared.encoded, shared.digest


def matching_initrd_seed(work, value, seed_sha, packages):
    """Return only the bounded boot archive for an identical package and kernel cohort."""
    raw = regular(work / 'initrd-seed.json', shared.MAX_SOURCE, contents=True)
    require(digest(raw) == seed_sha, 'boot archive seed manifest differs')
    seed = json.loads(raw)
    require(set(seed) == {'root_commit', 'source_digest', 'kernel', 'packages_sha256', 'initrd'} and
            all(seed[key] == value[key] for key in ('root_commit', 'source_digest', 'kernel')),
            'boot archive seed source or kernel differs')
    previous_packages = regular(work / 'initrd-seed-packages', shared.MAX_SOURCE, contents=True)
    require(digest(previous_packages) == seed['packages_sha256'], 'seed package inventory differs')
    if previous_packages != packages:
        return None
    image = regular(work / 'initrd-seed-image', 512 * 1024**2, contents=True)
    require(seed['initrd'] == {'bytes': len(image), 'sha256': digest(image)}, 'seed boot archive differs')
    return image


def package_catalog(raw):
    """Project exact SHA-256 identities from this guest's refreshed APT indexes."""
    result = {}
    for paragraph in raw.decode('utf-8').split('\n\n'):
        fields = {}
        for line in paragraph.splitlines():
            if ': ' in line and not line.startswith((' ', '\t')):
                name, value = line.split(': ', 1)
                fields[name] = value
        if not all(key in fields for key in ('Package', 'Version', 'Architecture', 'Size', 'SHA256')):
            continue
        if not fields['Size'].isdigit() or not re.fullmatch('[0-9a-f]{64}', fields['SHA256']):
            continue
        identity = tuple(fields[key] for key in ('Package', 'Version', 'Architecture'))
        result.setdefault(identity, set()).add((int(fields['Size']), fields['SHA256']))
    return result


class Preparation(shared.Preparation):
    """Adapt only the fixed payload, packages and ext4 feature of shared staging."""
    def __init__(self, args, report, value, probe, runtime, consumer, helper,
                 server_data=None, initial_manifest=None, retained_memory=None):
        super().__init__(args, report)
        self.value, self.probe, self.runtime = value, probe, runtime
        self.consumer = consumer
        self.helper = helper
        self.server_data = server_data
        self.initial_manifest = initial_manifest
        self.retained_memory = retained_memory
        self.extras_staged = False

    def inside(self, name):
        if name == 'opt/erofs-input.json':
            name = 'opt/composefs-input.json'
        return super().inside(name)

    def import_package_archives(self, seed_sha):
        seed = self.work / 'apt-seed'
        raw = regular(seed / 'manifest.json', shared.MAX_SOURCE, contents=True)
        require(digest(raw) == seed_sha, 'package seed manifest differs')
        rows = json.loads(raw)
        contract_api.validate_package_archive_manifest(rows)
        if not rows:
            return 0
        names = sorted({contract_api.package_archive_identity(name)[0] for name in rows})
        # APT has just completed its independently authenticated index update.
        # Do not trust the previous run's package catalog or even its hashes
        # unless the fresh package version, architecture, size and SHA-256 match.
        super().chroot('apt-seed-catalog', ['/usr/bin/apt-cache', 'show', *names], 60)
        log = self.work / self.report['commands'][-1]['log']
        catalog = package_catalog(regular(log, shared.MAX_LOG, contents=True))
        reused = 0
        for name, value in rows.items():
            identity = contract_api.package_archive_identity(name)
            expected = (value['bytes'], value['sha256'])
            if catalog.get(identity) != {expected}:
                continue
            data = regular(seed / name, contract_api.MAX_PACKAGE_ARCHIVE, contents=True)
            require(value == {'bytes': len(data), 'sha256': digest(data)}, 'seed package archive differs')
            destination = self.inside('var/cache/apt/archives/' + name)
            if not destination.exists() and not destination.is_symlink():
                shared.write_new(destination, data, 0o644)
                reused += 1
        return reused

    def export_package_archives(self):
        destination = self.work / 'apt-export'
        destination.mkdir(mode=0o700)
        archives = self.inside('var/cache/apt/archives')
        require(archives.resolve(strict=True) == archives and archives.is_dir(), 'noncanonical APT archive directory')
        rows, total = {}, 0
        for path in sorted(archives.glob('*.deb')):
            contract_api.package_archive_identity(path.name)
            require(len(rows) < contract_api.MAX_PACKAGE_COUNT, 'too many guest package archives')
            data = regular(path, contract_api.MAX_PACKAGE_ARCHIVE, contents=True)
            total += len(data)
            require(total <= contract_api.MAX_PACKAGE_ARCHIVES, 'guest package archive bytes exceed bound')
            shared.write_new(destination / path.name, data, 0o444)
            os.chown(destination / path.name, self.args.owner_uid, self.args.owner_gid)
            rows[path.name] = {'bytes': len(data), 'sha256': digest(data)}
        os.chown(destination, self.args.owner_uid, self.args.owner_gid)
        contract_api.validate_package_archive_manifest(rows)
        return rows

    def chroot(self, name, arguments, seconds=60):
        if name == 'apt-update':
            # Skip translations, AppStream catalogs and command suggestions.
            # Require a complete refresh of the package indexes even
            # when the base image already contains older package lists.
            arguments = arguments[:-1] + [
                '-o', 'Acquire::Languages=none',
                '-o', 'Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=false',
                '-o', 'Acquire::IndexTargets::deb::CNF::DefaultEnabled=false',
                '-o', 'APT::Update::Error-Mode=any',
            ] + arguments[-1:]
            seconds = max(seconds, 240)
        elif name == 'apt-install':
            arguments = arguments + ['fsverity', 'strace']
            # The compiler and runtime archives can take longer than the
            # indexes on slow mirrors. Keep the outer preparation deadline.
            seconds = max(seconds, 420)
            if getattr(self.args, 'package_archive_experiment', False):
                seed_sha = getattr(self.args, 'package_archive_seed_sha256', None)
                if seed_sha:
                    self.report['package_archives_seeded'] = self.import_package_archives(seed_sha)
                else:
                    # Export only the downloaded .deb bytes, never the fresh
                    # guest root, indexes, keyrings, dpkg state or receipts.
                    super().chroot('apt-download-only', arguments + ['--download-only'], seconds)
                    self.report['package_archive_export'] = self.export_package_archives()
        elif name == 'dracut' and getattr(self.args, 'initrd_seed_sha256', None):
            inventories = [row for row in self.report['commands'] if row.get('name') == 'package-inventory']
            require(len(inventories) == 1 and inventories[0].get('exit_code') == 0,
                    'current guest package inventory missing')
            packages = regular(self.work / inventories[0]['log'], shared.MAX_SOURCE, contents=True)
            require(inventories[0]['sha256'] == digest(packages) and inventories[0]['bytes'] == len(packages),
                    'current package inventory bytes differ')
            image = matching_initrd_seed(self.work, self.value, self.args.initrd_seed_sha256, packages)
            destination = self.inside('boot/initrd.img-' + shared.RELEASE)
            if image is not None and not destination.exists() and not destination.is_symlink():
                shared.write_new(destination, image, 0o444)
                self.report['same_run_initrd_reused'] = True
                return
            self.report['same_run_initrd_reused'] = False
        if name == 'dracut' and getattr(self.args, 'initrd_fast_benchmark', False):
            config = regular(self.inside('boot/config-' + shared.RELEASE), shared.MAX_SOURCE, contents=True)
            require(b'CONFIG_RD_ZSTD=y' in config.splitlines(), 'kernel lacks zstd initramfs support')
            require(arguments[0] == '/usr/bin/dracut' and '--compress' not in arguments,
                    'unexpected initramfs baseline arguments')
            # Keep the same guest root, module set, command and output. Only the
            # compressor changes; the last candidate is the image actually booted.
            fast = [*arguments[:-1], '--compress', 'zstd -1 -q -T2', arguments[-1]]
            for label, command in (('dracut-baseline-first', arguments),
                                   ('dracut-fast-first', fast),
                                   ('dracut-baseline-second', arguments),
                                   ('dracut', fast)):
                super().chroot(label, command, seconds)
            self.report['initrd_fast_benchmark'] = True
            return
        return super().chroot(name, arguments, seconds)

    def command(self, name, arguments, seconds):
        if name == 'ext4-image':
            require(not self.extras_staged, 'Composefs extras staged twice')
            config = self.inside('boot/config-' + shared.RELEASE)
            self.report['composefs_kernel_features'] = contract_api.kernel_features(
                regular(config, shared.MAX_SOURCE, contents=True))
            shared.write_new(self.inside('opt/composefs-probe'), self.probe, 0o555)
            shared.write_new(self.inside('opt/composefs-probe-runtime.json'),
                             encoded(contract_api.RUNTIME_MANIFEST), 0o444)
            destination = self.inside('opt/composefs-runtime')
            destination.mkdir(mode=0o755)
            for leaf, raw in self.runtime.items():
                # The copied interpreter must itself be executable. Shared
                # libraries are readable; executable mappings do not need +x.
                shared.write_new(destination / leaf, raw,
                                 0o555 if leaf == 'ld-linux-x86-64.so.2' else 0o444)
            init = self.inside('opt/darling-checkout/' + contract_api.MODULE + '/vm-init.sh')
            os.chmod(init, 0o755)
            require(regular(self.inside('opt/composefs-probe'), contract_api.MAX_PROBE)['sha256'] ==
                    self.value['probe_sha256'] and all(regular(destination / leaf, contract_api.MAX_PROBE)['sha256'] ==
                    self.value['runtime_files'][leaf]['sha256'] for leaf in self.runtime),
                    'staged probe or runtime differs')
            if self.consumer is not None:
                shared.write_new(self.inside('opt/' + contract_api.MOUNT_HELPER), self.helper, 0o555)
                require(regular(self.inside('opt/' + contract_api.MOUNT_HELPER), contract_api.MAX_PROBE)['sha256'] ==
                        self.value['mount_helper_sha256'], 'staged mount helper differs')
                require(regular(self.inside('opt/authority-consumer'),
                                contract_api.authority_controller().MAX_CONSUMER)['sha256'] ==
                        self.value['authority']['consumer_sha256'], 'staged authority consumer differs')
            if self.server_data is not None:
                destination = self.inside('opt/' + contract_api.SERVER_PAYLOAD)
                destination.mkdir(mode=0o755)
                for leaf, raw in self.server_data.items():
                    shared.write_new(destination / leaf, raw,
                        0o555 if leaf in contract_api.SERVER_BINARIES else 0o444)
                contract_api.server_runtime_matches(self.value['server_startup'], destination,
                    self.value['runtime_files'], lambda path, bound: regular(path, bound, contents=True))
            if self.initial_manifest is not None:
                destination = self.inside('opt/' + contract_api.INITIAL_MACHO_PAYLOAD)
                contract_api.initial_macho_api().copy_payload(self.value['initial_macho'],
                    self.work / contract_api.INITIAL_MACHO_PAYLOAD, destination)
                require(contract_api.initial_macho_runtime_matches(self.value['initial_macho'],
                    destination, self.value['runtime_files'],
                    lambda path, bound: regular(path, bound, contents=True)) == self.initial_manifest,
                    'staged initial Mach-O payload differs')
                self.report['initial_macho_staged'] = True
            if self.retained_memory is not None:
                destination = self.inside('opt/' + contract_api.RETAINED_MEMORY_BINARY)
                shared.write_new(destination, self.retained_memory, 0o555)
                contract_api.retained_memory_payload(self.value['retained_memory'], destination,
                    lambda path, bound: regular(path, bound, contents=True))
                self.report['retained_memory_staged'] = True
            arguments = list(arguments)
            require(arguments[-3] == '-d' and arguments[3:5] == ['-L', 'erofs-vm-root'],
                    'shared ext4 preparation command changed')
            arguments[4] = 'composefs-vm-root'
            arguments[1:1] = ['-O', 'verity']
            if getattr(self.args, 'packed_ext4_metadata', False):
                arguments[1:1] = ['-E', 'packed_meta_blocks=1']
                self.report['packed_ext4_metadata'] = True
            self.extras_staged = True
        return super().command(name, arguments, seconds)

    def build_composefs(self, value, raw, sources, payload):
        # This method owns no second rootfs extraction, package setup, device
        # creation, initramfs build or cleanup framework.
        super().build(value, raw, sources, payload, self.consumer)
        require(self.extras_staged, 'Composefs payload was not staged')
        self.command('verify-ext4-feature', [self.tool('dumpe2fs'), '-h', str(self.work / 'base.raw')], 20)
        log = self.work / self.report['commands'][-1]['log']
        text = regular(log, shared.MAX_LOG, contents=True).decode('utf-8')
        features = re.findall(r'^Filesystem features:\s*(.+)$', text, re.MULTILINE)
        require(len(features) == 1 and 'verity' in features[0].split(),
                'created ext4 image does not have its verity feature enabled')
        if getattr(self.args, 'packed_ext4_metadata', False):
            require('flex_bg' in features[0].split(), 'packed metadata requires ext4 flex_bg')
        self.report.update(ext4_verity_feature=True, ext4_features=features[0].split())


def invocation(args):
    require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
            'preparation requires isolated Python on x86_64')
    require(os.getresuid() == os.getresgid() == (0, 0, 0), 'preparation requires real root identities')
    for kind in ('uid', 'gid'):
        require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                'preparation requires complete native identity maps')
    require(os.getpid() == 1, 'preparation requires a fresh PID namespace')
    require(args.owner_uid > 0 and args.owner_gid > 0 and
            os.environ.get('SUDO_UID') == str(args.owner_uid) and os.environ.get('SUDO_GID') == str(args.owner_gid),
            'ordinary invocation owner differs')
    require(args.checkout.is_absolute() and args.checkout.resolve(strict=True) == args.checkout and
            HERE == args.checkout / contract_api.MODULE, 'preparation must use the canonical checkout')
    require(args.work.is_absolute() and args.work.resolve(strict=True) == args.work and
            re.fullmatch(r'composefs-vm-[0-9]+-[0-9]+', args.work.name), 'invalid preparation work path')
    state = args.work.lstat()
    require(stat.S_ISDIR(state.st_mode) and (state.st_uid, state.st_gid) == (args.owner_uid, args.owner_gid) and
            stat.S_IMODE(state.st_mode) == 0o700, 'work must be private to its ordinary owner')
    require(re.fullmatch('[0-9a-f]{64}', args.input_sha256), 'invalid invocation digest')
    require(not getattr(args, 'package_archive_seed_sha256', None) or
            (getattr(args, 'package_archive_experiment', False) and
             re.fullmatch('[0-9a-f]{64}', args.package_archive_seed_sha256)), 'invalid package archive experiment seed')
    shared.mount_paths()
    require(all(not (args.work / name).exists() and not (args.work / name).is_symlink()
                for name in ('rootfs', 'base.raw', 'kernel', 'initrd', 'kernel.config', 'prepare-report.json')) and
            not any(args.work.glob('prepare-*.log')), 'preparation work is not fresh')
    raw = regular(args.work / 'guest-input.json', contract_api.MAX_INPUT, contents=True)
    require(digest(raw) == args.input_sha256, 'fixed invocation bytes differ')
    value = json.loads(raw)
    contract_api.validate_contract(value)
    authority_mode = value.get('mode') == 'authority'
    sources = {name: regular(args.checkout / name, shared.MAX_SOURCE, contents=True)
               for name in contract_api.source_names(authority_mode,
                   server_startup='server_startup' in value, initial_macho='initial_macho' in value,
                   retained_memory='retained_memory' in value)}
    require({name: digest(data) for name, data in sources.items()} == value['source_files'], 'source bytes differ')
    consumer = helper = server_data = initial_manifest = retained_memory = None
    if authority_mode:
        authority = contract_api.authority_controller()
        bound = value['authority']
        inputs = {name: regular(args.checkout / name, shared.MAX_SOURCE, contents=True)
                  for name in bound['source_files']}
        require({name: digest(data) for name, data in inputs.items()} == bound['source_files'] ==
                authority.source_files(args.checkout), 'authority source bytes or membership differ')
        consumer = regular(args.work / 'authority-consumer', authority.MAX_CONSUMER, contents=True)
        require(digest(consumer) == bound['consumer_sha256'], 'authority consumer differs')
        helper = regular(args.work / contract_api.MOUNT_HELPER, contract_api.MAX_PROBE, contents=True)
        require(digest(helper) == value['mount_helper_sha256'] and
                contract_api.static_helper_elf(helper) == value['build']['mount_helper']['elf'],
                'dedicated static mount helper differs')
        sources.update(inputs)
    if 'server_startup' in value:
        server_data = contract_api.server_runtime_matches(value['server_startup'],
            args.work / contract_api.SERVER_PAYLOAD, value['runtime_files'],
            lambda path, bound: regular(path, bound, contents=True))
        require(regular(args.work / contract_api.SERVER_PAYLOAD / 'build-inventory.json',
                        contract_api.MAX_SERVER_INVENTORY) == value['server_startup']['build_inventory'],
                'full Server build inventory differs from its compact binding')
    if 'initial_macho' in value:
        initial_manifest = contract_api.initial_macho_runtime_matches(value['initial_macho'],
            args.work / contract_api.INITIAL_MACHO_PAYLOAD, value['runtime_files'],
            lambda path, bound: regular(path, bound, contents=True))
    if 'retained_memory' in value:
        retained_memory = contract_api.retained_memory_payload(value['retained_memory'],
            args.work / contract_api.RETAINED_MEMORY_BINARY,
            lambda path, bound: regular(path, bound, contents=True))
    require(sum(map(len, sources.values())) <= 32 * 1024**2, 'combined source bytes exceed bound')
    probe = regular(args.work / 'composefs-probe', contract_api.MAX_PROBE, contents=True)
    payload = regular(args.work / 'native-payload', 1024**2, contents=True)
    manifest = regular(args.work / 'probe-runtime.json', contract_api.MAX_INPUT, contents=True)
    require(digest(probe) == value['probe_sha256'] and digest(payload) == value['payload_sha256'] and
            digest(manifest) == value['probe_runtime_sha256'] and
            manifest == encoded(contract_api.RUNTIME_MANIFEST), 'probe, runtime manifest or payload differs')
    runtime = {name: regular(args.work / 'probe-runtime' / name, contract_api.MAX_PROBE, contents=True)
               for name in value['runtime_files']}
    require(all(len(data) == value['runtime_files'][name]['bytes'] and
                digest(data) == value['runtime_files'][name]['sha256'] for name, data in runtime.items()),
            'copied runtime bytes differ')
    return value, raw, sources, payload, probe, runtime, consumer, helper, server_data, initial_manifest, retained_memory


def run(args):
    report = {'format': 1, 'kind': 'darling-composefs-vm-prepare', 'status': 'blocked',
              'native_executed': False, 'rootfs_removed': False, 'mounts_removed': False,
              'ext4_verity_feature': False, 'input_sha256': args.input_sha256,
              'commands': [], 'tools': {}, 'artifacts': {}, **contract_api.UNQUALIFIED}
    preparation, locked, completed = None, False, False
    try:
        value, raw, sources, payload, probe, runtime, consumer, helper, server_data, initial_manifest, retained_memory = invocation(args)
        report.update({key: value[key] for key in ('root_commit', 'source_digest', 'source_files',
                      'probe_sha256', 'probe_runtime_sha256', 'runtime_files', 'build')})
        report['kernel_release'] = shared.RELEASE
        if consumer is not None:
            report.update(mode='authority', authority=value['authority'],
                          mount_helper_sha256=value['mount_helper_sha256'])
        if server_data is not None:
            report['server_startup'] = value['server_startup']
        if initial_manifest is not None:
            report.update(initial_macho=value['initial_macho'], initial_macho_staged=False)
        if retained_memory is not None:
            report.update(retained_memory=value['retained_memory'], retained_memory_staged=False)
        os.chown(args.work, 0, 0)
        locked = True
        os.umask(0o022)
        preparation = Preparation(args, report, value, probe, runtime, consumer, helper,
                                  server_data, initial_manifest, retained_memory)
        preparation.build_composefs(value, raw, sources, payload)
        require(all(regular(args.checkout / name, shared.MAX_SOURCE)['sha256'] == digest(data)
                    for name, data in sources.items()) and
                regular(args.work / 'guest-input.json', contract_api.MAX_INPUT)['sha256'] == args.input_sha256 and
                regular(args.work / 'composefs-probe', contract_api.MAX_PROBE)['sha256'] == value['probe_sha256'] and
                all(regular(args.work / 'probe-runtime' / name, contract_api.MAX_PROBE)['sha256'] ==
                    value['runtime_files'][name]['sha256'] for name in runtime),
                'bound preparation inputs changed')
        if consumer is not None:
            authority = contract_api.authority_controller()
            require(authority.source_files(args.checkout) == value['authority']['source_files'] and
                    regular(args.work / contract_api.MOUNT_HELPER, contract_api.MAX_PROBE)['sha256'] ==
                    value['mount_helper_sha256'] and
                    regular(args.work / 'authority-consumer', authority.MAX_CONSUMER)['sha256'] ==
                    value['authority']['consumer_sha256'], 'authority preparation inputs changed')
        if server_data is not None:
            require(contract_api.server_runtime_matches(value['server_startup'],
                        args.work / contract_api.SERVER_PAYLOAD, value['runtime_files'],
                        lambda path, bound: regular(path, bound, contents=True)) == server_data and
                    regular(args.work / contract_api.SERVER_PAYLOAD / 'build-inventory.json',
                        contract_api.MAX_SERVER_INVENTORY) == value['server_startup']['build_inventory'],
                    'Server startup preparation inputs changed')
        if initial_manifest is not None:
            require(contract_api.initial_macho_runtime_matches(value['initial_macho'],
                        args.work / contract_api.INITIAL_MACHO_PAYLOAD, value['runtime_files'],
                        lambda path, bound: regular(path, bound, contents=True)) == initial_manifest,
                    'initial Mach-O preparation inputs changed')
        if retained_memory is not None:
            require(contract_api.retained_memory_payload(value['retained_memory'],
                        args.work / contract_api.RETAINED_MEMORY_BINARY,
                        lambda path, bound: regular(path, bound, contents=True)) == retained_memory,
                    'retained-memory preparation input changed')
        completed = True
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if preparation is not None:
            for name, action in (('restore', preparation.restore), ('remove-rootfs', preparation.remove_root)):
                try:
                    action()
                except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
                    report.setdefault('cleanup_errors', []).append(name + ': ' + type(error).__name__ + ': ' + str(error))
        if completed and report['rootfs_removed'] and report['mounts_removed'] and not report.get('cleanup_errors'):
            report['status'] = 'passed'
        if locked:
            try:
                shared.write_new(args.work / 'prepare-report.json', encoded(report), 0o444)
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
    parser.add_argument('--initrd-fast-benchmark', action='store_true')
    parser.add_argument('--packed-ext4-metadata', action='store_true')
    parser.add_argument('--package-archive-experiment', action='store_true')
    parser.add_argument('--package-archive-seed-sha256')
    parser.add_argument('--pristine-packages-first', action='store_true',
                        help='prepare fresh guest packages before staging any invocation payload')
    parser.add_argument('--initrd-seed-sha256', help='same-run boot archive manifest digest; fresh package inventory must match')
    raise SystemExit(run(parser.parse_args()))
