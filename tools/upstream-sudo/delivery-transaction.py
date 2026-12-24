#!/usr/bin/env python3
"""Stopped-runner file transaction for a prerequisite-qualified system stage.

This helper never starts a guest. The root runner owns prefix startup, CTest,
shutdown and persistence checks. Preparation/application require sealed guest
prerequisites; restoration deliberately does not, so failed tests can roll back.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import acceptance
import delivery


def save(path, value):
    descriptor, name = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write('\n')
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def object_receipt(path):
    result = delivery.entry(path)
    info = path.lstat()
    return receipt_metadata(result, info, path, follow_symlinks=False)


def receipt_metadata(result, info, source, *, follow_symlinks=True):
    """Add the native fields shared by path and descriptor receipts."""
    result.update(uid=info.st_uid, gid=info.st_gid, device=info.st_dev,
                  inode=info.st_ino, links=info.st_nlink, mtime_ns=info.st_mtime_ns)
    attributes = hashlib.sha256()
    for name in sorted(os.listxattr(source, follow_symlinks=follow_symlinks)):
        value = os.getxattr(source, name, follow_symlinks=follow_symlinks)
        attributes.update(len(os.fsencode(name)).to_bytes(8, 'big'))
        attributes.update(os.fsencode(name))
        attributes.update(len(value).to_bytes(8, 'big'))
        attributes.update(value)
    result['xattrs_sha256'] = attributes.hexdigest()
    return result


def payload_metadata(value):
    return {key: item for key, item in value.items() if key not in ('device', 'inode', 'links')}


def installed_receipt(path):
    return payload_metadata(object_receipt(path))


def destination(root, name, follow_final=False):
    """Resolve guest parent links inside the runtime; retain final file links."""
    relative = PurePosixPath(name)
    if relative.is_absolute() or '..' in relative.parts or str(relative) != name:
        raise ValueError('Expected a normalized relative guest path: ' + name)
    pending = list(relative.parts)
    resolved = []
    links = 0
    while pending:
        part = pending.pop(0)
        if part in ('', '.'):
            continue
        if part == '..':
            if not resolved:
                raise ValueError('Guest link escapes the runtime: ' + name)
            resolved.pop()
            continue
        path = root.joinpath(*resolved, part)
        if path.is_symlink() and (pending or follow_final):
            links += 1
            if links > 40:
                raise ValueError('Guest directory link loop: ' + name)
            link = os.readlink(path)
            if link.startswith('/'):
                resolved = []
            pending = link.split('/') + pending
        else:
            if pending and os.path.lexists(path) and not path.is_dir():
                raise ValueError('Non-directory in destination: ' + name)
            resolved.append(part)
    if not resolved:
        raise ValueError('Destination is the runtime root')
    return root.joinpath(*resolved)


def stable_directory(receipt):
    # Adding or removing children changes these fields without replacing the
    # directory. Retain identity, owner, mode and extended attributes.
    return {key: value for key, value in receipt.items() if key not in ('mtime_ns', 'links')}


def existing_directory_receipts(plan, root):
    created = {item['guest'] for item in plan['directories']}
    expected = {name for name in delivery.SYSTEM_DIRECTORIES
                if name in plan['stage_inventory'] and name not in created}
    saved = plan.get('existing_directories', {})
    if saved.keys() != expected:
        raise ValueError('Incomplete existing directory receipts')
    checked = {}
    for name, item in saved.items():
        path = destination(root, name, follow_final=True)
        if (str(path.relative_to(root)) != item['native'] or not os.path.lexists(path) or
                stable_directory(object_receipt(path)) != item['before']):
            raise ValueError('Existing system directory changed: ' + name)
        checked[name] = item['before']
    return checked


def make_plan(stage, root, owner=(0, 0), *, required_files=delivery.REQUIRED_FILES,
              preserve_configuration=True, entry_owners=None):
    entries = delivery.inventory(stage)
    if any(entries.get(name, {}).get('kind') != 'file' for name in required_files):
        raise ValueError('The complete required stage is missing')
    entry_owners = entry_owners or {}
    if set(entry_owners) - set(entries):
        raise ValueError('Ownership was requested for an unstaged path')
    for identity in [owner, *entry_owners.values()]:
        if len(identity) != 2 or any(type(value) is not int or not 0 <= value < 2**32 - 1
                                     for value in identity):
            raise ValueError('Invalid requested native UID/GID')
    files, directories, preserved = [], [], []
    existing_directories = {}
    names = set()
    token = secrets.token_hex(16)
    for name, value in entries.items():
        native_owner = entry_owners.get(name, owner)
        path = destination(root, name, follow_final=value['kind'] == 'directory')
        native = str(path.relative_to(root))
        if native in names:
            raise ValueError('Two package paths address the same native object: ' + native)
        names.add(native)
        before = object_receipt(path) if os.path.lexists(path) else None
        if value['kind'] == 'directory':
            if before is not None and before['kind'] != 'directory':
                raise ValueError('Package directory conflicts with existing object: ' + name)
            if before is None:
                directories.append({'guest': name, 'native': native, 'mode': value['mode'],
                                    'native_owner': list(native_owner)})
            elif name in delivery.SYSTEM_DIRECTORIES:
                existing_directories[name] = {'native': native, 'before': stable_directory(before)}
            continue
        if before is not None and before['kind'] == 'directory':
            raise ValueError('Package file conflicts with existing directory: ' + name)
        if preserve_configuration and name.startswith('etc/') and before is not None:
            preserved.append({'guest': name, 'native': native, 'before': before})
            continue
        installed = installed_receipt(stage / name)
        installed.update(uid=native_owner[0], gid=native_owner[1])
        files.append({'guest': name, 'native': native, 'before': before,
                      'installed': installed,
                      'temporary': str(PurePosixPath(native).with_name('.sudo-delivery-' + token + '-' + path.name))})
    return {'format': 1, 'token': token, 'native_owner': list(owner),
            'stage': str(stage), 'runtime_root': str(root), 'stage_inventory': entries,
            'files': files, 'directories': directories, 'existing_directories': existing_directories,
            'preserved': preserved}


def verify_plan(plan, stage, root):
    if delivery.inventory(stage) != plan['stage_inventory']:
        raise ValueError('Stage changed after transaction preparation')
    existing_directory_receipts(plan, root)
    for item in plan['files'] + plan['preserved']:
        path = destination(root, item['guest'])
        if str(path.relative_to(root)) != item['native']:
            raise ValueError('Guest destination changed: ' + item['guest'])
        actual = object_receipt(path) if os.path.lexists(path) else None
        if actual != item['before']:
            raise ValueError('Existing installation changed after preparation: ' + item['guest'])
    for item in plan['files']:
        expected = installed_receipt(stage / item['guest'])
        expected.update(uid=item['installed']['uid'], gid=item['installed']['gid'])
        if expected != item['installed']:
            raise ValueError('Staged payload metadata changed after preparation: ' + item['guest'])
        if os.path.lexists(root / item['temporary']):
            raise ValueError('Transaction temporary path already exists')
    for item in plan['directories']:
        if (str(destination(root, item['guest'], follow_final=True).relative_to(root)) != item['native'] or
                os.path.lexists(root / item['native'])):
            raise ValueError('New package directory changed after preparation: ' + item['guest'])


def copy_payload(source, temporary, owner):
    if source.is_symlink():
        temporary.symlink_to(os.readlink(source))
        os.chown(temporary, *owner, follow_symlinks=False)
        shutil.copystat(source, temporary, follow_symlinks=False)
    else:
        # Keep partial payloads private regardless of the caller's umask.
        # Set ownership on the descriptor that received the bytes.
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        with os.fdopen(fd, 'wb') as output, source.open('rb') as stream:
            shutil.copyfileobj(stream, output)
            output.flush()
            os.fchown(fd, *owner)
        # chown can clear set-ID bits; restore the staged mode afterwards.
        shutil.copystat(source, temporary, follow_symlinks=False)


def apply_plan(plan, transaction):
    stage, root = Path(plan['stage']), Path(plan['runtime_root'])
    verify_plan(plan, stage, root)
    if transaction.stat().st_dev != root.stat().st_dev:
        raise ValueError('Transaction backup must share the runtime filesystem for exact object restoration')
    for item in plan['files']:
        if item['before'] is not None and item['before']['device'] != transaction.stat().st_dev:
            raise ValueError('A package destination is on a different filesystem: ' + item['guest'])
    state = {'format': 1, 'status': 'applying', 'created_directories': [],
             'directory_receipts': {}, 'installed': {}}
    save(transaction / 'state.json', state)
    backup = transaction / 'objects'
    backup.mkdir()
    for item in plan['directories']:
        path = root / item['native']
        if os.path.lexists(path):
            raise ValueError('New package directory appeared after preparation: ' + item['guest'])
        path.mkdir(mode=item['mode'])
        state['created_directories'].append(item['native'])
        state['directory_receipts'][item['native']] = object_receipt(path)
        save(transaction / 'state.json', state)
        os.chown(path, *item.get('native_owner', plan['native_owner']))
        path.chmod(item['mode'])
        state['directory_receipts'][item['native']] = object_receipt(path)
        save(transaction / 'state.json', state)
    for item in plan['files']:
        path = root / item['native']
        original = backup / item['native']
        if item['before'] is not None:
            original.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, original)
        temporary = root / item['temporary']
        copy_payload(stage / item['guest'], temporary,
                     (item['installed']['uid'], item['installed']['gid']))
        if installed_receipt(temporary) != item['installed']:
            raise ValueError('Temporary payload differs from the prepared metadata: ' + item['guest'])
        os.replace(temporary, path)
        if installed_receipt(path) != item['installed']:
            raise ValueError('Installed payload metadata differs: ' + item['guest'])
        state['installed'][item['native']] = object_receipt(path)
        save(transaction / 'state.json', state)
    state['status'] = 'installed'
    save(transaction / 'state.json', state)
    return state


def restore_plan(plan, transaction):
    root = Path(plan['runtime_root'])
    state = json.loads((transaction / 'state.json').read_text())
    if state['status'] == 'restored':
        raise ValueError('Transaction is already restored')
    if state['status'] == 'prepared':
        # apply_plan marks itself applying before touching any destination.
        # Failed prerequisite/inventory rechecks therefore leave a safe no-op.
        state.update(status='restored', no_effects=True, retained_state_directories=[])
        save(transaction / 'state.json', state)
        return state
    if state['status'] not in ('applying', 'installed'):
        raise ValueError('No applied transaction can be restored')
    for item in plan['preserved']:
        path = root / item['native']
        if object_receipt(path) != item['before']:
            raise ValueError('Preserved configuration changed during the run: ' + item['guest'])
    for item in plan['files']:
        temporary = root / item['temporary']
        if temporary.is_dir() and not temporary.is_symlink():
            raise ValueError('Unexpected directory at transaction temporary path')
    retained, removable_directories = [], []
    for item in plan['directories']:
        path = root / item['native']
        if str(destination(root, item['guest'], follow_final=True).relative_to(root)) != item['native']:
            raise ValueError('Created directory destination changed before restore: ' + item['guest'])
        if not os.path.lexists(path):
            continue
        current = object_receipt(path)
        if current['kind'] != 'directory':
            raise ValueError('Created directory was replaced by a different object: ' + item['guest'])
        recorded = state.get('directory_receipts', {}).get(item['native'])
        if recorded is None or stable_directory(current) != stable_directory(recorded):
            retained.append(item['native'])
        else:
            removable_directories.append(item['native'])
    restore = []
    for item in plan['files']:
        path = root / item['native']
        original = transaction / 'objects' / item['native']
        if str(destination(root, item['guest']).relative_to(root)) != item['native']:
            raise ValueError('Guest destination changed before restore: ' + item['guest'])
        current = object_receipt(path) if os.path.lexists(path) else None
        has_backup = os.path.lexists(original)
        if has_backup and object_receipt(original) != item['before']:
            raise ValueError('Original backup object changed: ' + item['guest'])
        if item['before'] is not None and not has_backup:
            if current != item['before']:
                raise ValueError('Original object is missing: ' + item['guest'])
            continue  # Application stopped before this object was moved.
        if current is not None:
            # A partial apply may stop between rename and the journal update.
            # Once recorded, even an identical copy is a different object.
            recorded = state['installed'].get(item['native'])
            if (payload_metadata(current) != item['installed'] or
                    (state['status'] == 'installed' or recorded is not None) and current != recorded):
                raise ValueError('Installed object changed; restore preserves it: ' + item['guest'])
        restore.append((item, has_backup))
    # The complete set is checked before any restoration begins.
    for item, has_backup in restore:
        path = root / item['native']
        if has_backup:
            os.replace(transaction / 'objects' / item['native'], path)
            if object_receipt(path) != item['before']:
                raise ValueError('Restored object differs from its original: ' + item['guest'])
        elif os.path.lexists(path):
            path.unlink()
    for item in plan['files']:
        temporary = root / item['temporary']
        if os.path.lexists(temporary):
            if temporary.is_dir() and not temporary.is_symlink():
                raise ValueError('Unexpected directory at transaction temporary path')
            temporary.unlink()
    for name in reversed(removable_directories):
        path = root / name
        if not path.exists():
            continue
        if any(path.iterdir()):
            retained.append(name)  # Runtime-created state is never deleted.
        else:
            path.rmdir()
    state.update(status='restored', retained_state_directories=retained)
    save(transaction / 'state.json', state)
    return state


def prerequisite_report(work, source_sha, run_id):
    report = acceptance.collect(work, source_sha, run_id)
    # Both target operations depend on this installation being exercised first.
    # Requiring their final results here would make qualification circular.
    later = {'Normal-path fresh/upgrade/persistence/rollback',
             'Package-manager install, upgrade and removal'}
    required = [gate for gate in report['gates']
                if gate['gate'] not in later]
    missing = [gate['gate'] for gate in required if gate['status'] != 'passed']
    if report['receipt']['status'] != 'passed' or missing:
        raise ValueError('Normal-path installation prerequisites have not passed: ' + ', '.join(missing))
    if verify_live_sources(work, source_sha) != report['receipt']['sha256']:
        raise ValueError('Live verification differs from the prerequisite runtime receipt')
    return report


def verified_system_inventory(work, stage, runtime, build, report):
    """Bind today's inputs to the actual inventory sealed by the system phase."""
    for path, name in ((stage, 'sudo-system-stage'), (build, 'sudo-system-build')):
        if path != work / name or path.resolve() != path or not path.is_dir():
            raise ValueError('Delivery requires this experiment\'s canonical ' + name + ' directory')
    phase = report['phases']['system']
    if phase.get('status') != 'passed':
        raise ValueError('A completed matching system phase is required for delivery')

    def check_phase():
        current = acceptance.inspect_phase(work, 'system', report['source'], report['run_id'],
                                           report['receipt']['sha256'])
        if current != phase:
            raise ValueError('System phase evidence changed after prerequisite verification')

    check_phase()
    seal = json.loads((work / acceptance.phase_record_path('system')).read_text())
    name = 'logs/delivery-inventory.json'
    expected_digest = seal['outputs'].get(name)
    content = (work / name).read_bytes()
    if not expected_digest or hashlib.sha256(content).hexdigest() != expected_digest:
        raise ValueError('Delivery inventory does not match the completed system phase')
    recorded = json.loads(content)
    if (not isinstance(recorded, dict) or recorded.get('format') != 1 or
            recorded.get('kind') != 'sudo-system-delivery' or recorded.get('blockers') != [] or
            recorded.get('build_configuration', {}).get('inputs_sha256') != report['receipt']['sha256']):
        raise ValueError('Sealed delivery inventory does not describe this qualified source/runtime cohort')
    inspection = delivery.inspect(stage, runtime, build, ['sudo'])
    if inspection['blockers']:
        raise ValueError('System stage inspection remains incomplete')
    if inspection != recorded:
        raise ValueError('Current system stage, build or dependencies differ from the sealed delivery inventory')
    check_phase()
    return inspection, expected_digest


def verify_live_sources(work, source_sha):
    """Recheck actual sources/images, as the original unprivileged runner user."""
    receipt = acceptance.source_receipt(work, source_sha)
    if receipt['status'] != 'passed':
        raise ValueError('Runtime receipt cannot be verified: ' + receipt['reason'])
    inputs = {}
    for name in ('DARLING_SRC', 'SUDO_SRC', 'DARLING_PREFIX', 'INPUT_MANIFEST'):
        value = os.environ.get(name)
        if not value or not Path(value).is_absolute():
            raise ValueError(name + ' is required for live delivery verification')
        inputs[name] = Path(value).resolve()
    if inputs['INPUT_MANIFEST'] != work / 'runtime-inputs.json' or inputs['DARLING_PREFIX'] != Path('/usr'):
        raise ValueError('Live delivery verification must use this experiment and installed /usr prefix')
    uid, gid = int(os.environ.get('SUDO_UID', '-1')), int(os.environ.get('SUDO_GID', '-1'))
    if uid <= 0 or gid <= 0:
        raise ValueError('Host sudo must record the original ordinary runner UID/GID')
    command = [sys.executable, str(Path(__file__).with_name('manifest.py')), 'verify',
               '--darling-source', str(inputs['DARLING_SRC']), '--sudo-source', str(inputs['SUDO_SRC']),
               '--prefix', str(inputs['DARLING_PREFIX']), '--manifest', str(inputs['INPUT_MANIFEST'])]
    # Preserve the invoking user's normal Git configuration, including LFS
    # filters. This restores HOME semantics for the dropped-UID child; it does
    # not use a task scratch directory as a substitute home or broaden Git trust.
    environment = dict(os.environ, HOME=pwd.getpwuid(uid).pw_dir)
    result = subprocess.run(command, user=uid, group=gid, extra_groups=[], env=environment,
                            text=True, capture_output=True, check=False)
    if result.returncode:
        raise ValueError('Live delivery source/runtime verification failed: ' + (result.stdout + result.stderr).strip())
    if acceptance.digest(inputs['INPUT_MANIFEST']) != receipt['sha256']:
        raise ValueError('Runtime receipt changed during live verification')
    return receipt['sha256']


def check_runner(work, runtime, launcher):
    if (os.environ.get('GITHUB_ACTIONS') != 'true' or
            os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            os.environ.get('GITHUB_REPOSITORY') != 'burdettadam/darling' or os.geteuid() != 0):
        raise ValueError('This transaction is restricted to the public fork disposable hosted runner, via host sudo')
    if runtime != Path('/usr/libexec/darling') or launcher != Path('/usr/bin/darling'):
        raise ValueError('Expected the recorded disposable Darling installation paths')
    temporary = Path(os.environ.get('RUNNER_TEMP', '/nonexistent')).resolve()
    if temporary not in work.parents:
        raise ValueError('The experiment must be inside RUNNER_TEMP')
    # Callers capture stdout as a single JSON receipt, including PAM installation.
    subprocess.run([sys.executable, str(Path(__file__).with_name('runtime-stopped.py')),
                    str(runtime), str(launcher)], check=True, stdout=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'apply', 'restore'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--transaction', type=Path, required=True)
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--stage', type=Path)
    parser.add_argument('--build', type=Path)
    parser.add_argument('--runtime-root', type=Path, default=Path('/usr/libexec/darling'))
    parser.add_argument('--launcher', type=Path, default=Path('/usr/bin/darling'))
    args = parser.parse_args()
    work, transaction = args.work.resolve(), args.transaction.resolve()
    runtime, launcher = args.runtime_root.resolve(), args.launcher.resolve()
    if work not in transaction.parents:
        parser.error('--transaction must be a fresh child of the experiment directory')
    check_runner(work, runtime, launcher)
    if args.command == 'prepare':
        if args.stage is None or args.build is None:
            parser.error('prepare requires --stage and --build')
        report = prerequisite_report(work, args.source_sha, args.run_id)
        stage, build = args.stage.resolve(), args.build.resolve()
        inspection, inventory_digest = verified_system_inventory(work, stage, runtime, build, report)
        plan = make_plan(stage, runtime)
        if plan['stage_inventory'] != inspection['files']:
            raise ValueError('System stage changed while the transaction was being prepared')
        plan.update(source=args.source_sha, run_id=args.run_id, build=str(build),
                    inventory_sha256=inventory_digest,
                    prerequisite_sha256=hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest())
        transaction.mkdir(mode=0o700)
        save(transaction / 'prerequisites.json', report)
        save(transaction / 'plan.json', plan)
        save(transaction / 'plan.sha256.json', {'sha256': delivery.digest(transaction / 'plan.json')})
        save(transaction / 'state.json', {'format': 1, 'status': 'prepared'})
        print('Prepared stopped-runtime transaction; no guest files changed')
        return 0
    plan_path = transaction / 'plan.json'
    expected = json.loads((transaction / 'plan.sha256.json').read_text())['sha256']
    if delivery.digest(plan_path) != expected:
        raise ValueError('Prepared transaction plan changed')
    plan = json.loads(plan_path.read_text())
    if (plan['source'] != args.source_sha or plan['run_id'] != args.run_id or
            plan['runtime_root'] != str(runtime)):
        raise ValueError('Transaction belongs to another candidate, run or runtime')
    if args.command == 'apply':
        report = prerequisite_report(work, args.source_sha, args.run_id)
        if hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest() != plan['prerequisite_sha256']:
            raise ValueError('Prerequisite evidence changed after preparation')
        if json.loads((transaction / 'state.json').read_text())['status'] != 'prepared':
            raise ValueError('Transaction application cannot be repeated')
        unused_inspection, inventory_digest = verified_system_inventory(
            work, Path(plan['stage']), runtime, Path(plan['build']), report)
        if inventory_digest != plan.get('inventory_sha256'):
            raise ValueError('Delivery inventory differs from the prepared transaction')
        result = apply_plan(plan, transaction)
    else:
        result = restore_plan(plan, transaction)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
