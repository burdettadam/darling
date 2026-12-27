#!/usr/bin/env python3
"""Install, verify, or restore a PAM fixture in an owned, stopped CI prefix.

The root runner owns startup, shutdown and the guest ownership checks. Native
storage ownership follows the initialized prefix except for the optional
root-owned private inputs in the disposable direct profile. This does not certify guest identity or authentication.
Private journals contain credential-file hashes and must not be printed or
uploaded.
"""
import argparse
from contextlib import contextmanager, ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import pam_fixture_metadata
spec = importlib.util.spec_from_file_location('delivery_transaction', RECIPE / 'delivery-transaction.py')
transaction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transaction)
spec = importlib.util.spec_from_file_location('prepare_account', Path(__file__).with_name('prepare-account.py'))
preparation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preparation)


def publisher_contract():
    path = RECIPE.parents[1] / 'tools/install/publish-image-generation.py'
    specification = importlib.util.spec_from_file_location('pam_installation_contract', path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def relative_path(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or '..' in path.parts or str(path) != value or not path.parts:
        raise ValueError('Expected a normalized relative fixture path')
    return path


def plain_path(root, relative, *, absent=False):
    """Fixture paths never follow host or guest symbolic links."""
    parts = relative_path(relative).parts
    path = root
    for index, part in enumerate(parts):
        path = path / part
        if path.is_symlink() or (index < len(parts) - 1 and path.exists() and not path.is_dir()):
            raise ValueError('Fixture path has a symbolic link or non-directory parent: ' + relative)
    if absent and os.path.lexists(path):
        raise ValueError('Reserved fixture destination is no longer absent: ' + relative)
    return path


def json_file(path, *, private=False, owner=None):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(descriptor, 'rb') as stream:
        metadata = os.fstat(stream.fileno())
        if (not stat.S_ISREG(metadata.st_mode) or
                (private and stat.S_IMODE(metadata.st_mode) != 0o600) or
                (owner is not None and metadata.st_uid != owner)):
            raise ValueError('Expected a private regular transaction input')
        content = stream.read(1024 * 1024 + 1)
    if len(content) > 1024 * 1024:
        raise ValueError('Transaction input is too large')
    return json.loads(content)


def validate_stage(output, prefix):
    """Validate producer output and all current destination inputs before writes."""
    manifest = json_file(output / 'manifest.json', private=True)
    if (manifest.get('format') != 1 or manifest.get('installed') is not False or
            manifest.get('authentication_qualified') is not False or
            manifest.get('prefix') != str(prefix) or manifest.get('service') != preparation.SERVICE_NAME or
            type(manifest.get('include_sudo_service')) is not bool):
        raise ValueError('Unsupported account-stage manifest or prefix')
    accounts = manifest['accounts']
    name = accounts['valid']
    if (not re.fullmatch(r'darling-sudo-test-[a-z0-9-]+', name) or len(name) > 24 or
            accounts != {'valid': name, 'locked': name + '-locked', 'denied_shell': name + '-shell',
                         'unknown': name + '-unknown'}):
        raise ValueError('Unexpected disposable account names')
    source_names = {'private/etc/' + filename for filename in preparation.ACCOUNT_FILES}
    profile = 'private/etc/pam.d/' + preparation.SERVICE_NAME
    expected = pam_fixture_metadata.expectations(manifest, source_names, profile)
    files = manifest['files']
    if not isinstance(files, list) or len(files) != len(expected):
        raise ValueError('Account manifest has an unexpected payload count')
    seen, entry_owners = set(), {}
    stage = plain_path(output, 'stage')
    if not stage.is_dir():
        raise ValueError('Account stage directory is absent')
    allowed_directories = set()
    for name, (kind, unused_mode, unused_uid, unused_gid) in expected.items():
        parents = PurePosixPath(name).parents
        allowed_directories.update(str(parent) for parent in parents if str(parent) != '.')
        if kind == 'directory':
            allowed_directories.add(name)
    for item in files:
        name = str(relative_path(item['path']))
        if name not in expected or name in seen:
            raise ValueError('Unrecognized or duplicated staged fixture path')
        seen.add(name)
        kind, mode = pam_fixture_metadata.check_entry(item, name, expected)
        actual = transaction.delivery.entry(plain_path(stage, name))
        if actual['kind'] != kind or actual['mode'] != mode:
            raise ValueError('Staged fixture kind or mode changed: ' + name)
        if kind == 'file' and actual['sha256'] != item.get('sha256'):
            raise ValueError('Staged fixture contents changed: ' + name)
    actual = transaction.delivery.inventory(stage)
    if (set(actual) != set(expected) | allowed_directories or
            any(item['kind'] != 'directory' for name, item in actual.items() if name not in expected)):
        raise ValueError('Account stage contains undeclared payloads or directories')
    for name in actual:
        plain_path(stage, name)
        plain_path(prefix, name)
    if (stage / profile).read_bytes() != preparation.SERVICE.encode():
        raise ValueError('Account stage contains an unexpected PAM service')
    if manifest['include_sudo_service'] and (stage / 'private/etc/pam.d/sudo').read_bytes() != (stage / profile).read_bytes():
        raise ValueError('Explicit sudo service must match the real fixture profile')
    absent = manifest['must_be_absent']
    if (not isinstance(absent, list) or len(absent) != len(set(absent)) or
            set(absent) != set(expected) - source_names):
        raise ValueError('Account manifest must declare every new path absent')
    for name in absent:
        plain_path(prefix, name, absent=True)
    for filename in preparation.ACCOUNT_FILES:
        name = 'private/etc/' + filename
        contents, native_metadata = preparation.regular_contents(plain_path(prefix, name))
        original = plain_path(output, 'originals/' + filename)
        original_contents, unused_metadata = preparation.regular_contents(original)
        if (preparation.digest(contents) != manifest['source_sha256'][filename] or
                native_metadata != manifest['source_native_metadata'][filename] or
                original_contents != contents or not (stage / name).read_bytes().startswith(contents)):
            raise ValueError('Original account input changed after preparation: ' + filename)
        # startup/darling.c creates and maintains these files under the invoking
        # native user. Keep each validated original owner; guest root ownership
        # is a separate requirement checked inside the guest by the runner.
        entry_owners[name] = (native_metadata['uid'], native_metadata['gid'])
    return manifest, entry_owners


def directory_identity(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError('Expected an owned experiment directory')
    return {'device': info.st_dev, 'inode': info.st_ino}


def native_prefix_owner(prefix):
    info = prefix.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError('Expected an initialized native prefix directory')
    return info.st_uid, info.st_gid


def owned_paths(work, prefix, journal, output=None):
    """The explicit experiment is the overall --work, not direct-contracts/."""
    experiment = os.environ.get('SUDO_DARLING_EXPERIMENT')
    if not experiment or Path(experiment) != work or work.resolve() != work:
        raise ValueError('SUDO_DARLING_EXPERIMENT must equal the absolute --work directory')
    uid = int(os.environ.get('SUDO_UID', '-1'))
    gid = int(os.environ.get('SUDO_GID', '-1'))
    if uid <= 0 or gid <= 0:
        raise ValueError('Host sudo must identify the ordinary native UID/GID of this experiment')
    paths = [prefix, journal] + ([output] if output is not None else [])
    for path in paths:
        if not path.is_absolute() or work not in path.parents or path.resolve() != path:
            raise ValueError('Prefix, stage and transaction must be distinct children of --work')
        for other in paths:
            if path != other and (path in other.parents or other in path.parents):
                raise ValueError('Prefix, stage and transaction cannot contain one another')
        current = work
        for part in ('.', *path.relative_to(work).parts):
            current /= part
            if not os.path.lexists(current):
                continue
            info = current.lstat()
            if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, uid) or
                    stat.S_IMODE(info.st_mode) & 0o022):
                raise ValueError('Experiment path is not a private owned directory')
    if len(set(paths)) != len(paths):
        raise ValueError('Prefix, stage and transaction must be different directories')
    directory_identity(prefix)
    if output is not None and native_prefix_owner(prefix) != (uid, gid):
        raise ValueError('Fixture application requires a prefix owned by the invoking native UID/GID')
    if not journal.parent.is_dir():
        raise ValueError('Transaction parent must already belong to the experiment')


def catalog_receipt(directory):
    info = directory.lstat()
    names = {'accounts.json', 'generation.manifest', 'payloads.manifest'}
    if (not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700 or
            info.st_uid != os.geteuid() or set(os.listdir(directory)) != names):
        raise ValueError('Invalid private account catalog directory')
    result = {}
    for name in sorted(names):
        path = directory / name
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or
                stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            raise ValueError('Invalid private account catalog file')
        result[name] = transaction.delivery.digest(path)
    return result


def write_catalog(directory, stage, entries, expected):
    """Record validated guest declarations privately, without admitting them at runtime."""
    payloads = publisher_contract().producer()
    directory.mkdir(mode=0o700)
    catalog = directory / 'accounts.json'
    transaction.save(catalog, {'format': 1, 'kind': 'darling-guest-metadata-declarations',
                               'component': 'accounts', 'coverage': 'partial',
                               'runtime_admitted': False, 'entries': entries})
    generation = directory / 'generation.manifest'
    with generation.open('xb') as stream:
        stream.write(('darling-guest-metadata-generation 1\n' +
                      transaction.delivery.digest(catalog) + ' accounts.json\n').encode('ascii'))
    generation.chmod(0o600)
    count, digest = payloads.produce(stage, directory, transaction.delivery.digest(generation))
    record = directory / 'payloads.manifest'
    record.chmod(0o600)
    receipt = catalog_receipt(directory)
    actual = {item['path']: item['sha256'] for item in json_file(record, private=True)['files']}
    if count != len(expected) or actual != expected or receipt[record.name] != digest:
        raise ValueError('Account catalog does not match validated stage')
    return receipt


def stage_catalog(directory, stage, manifest):
    entries = [{'path': item['path'], 'type': item.get('kind', 'file'), 'mode': item['mode'],
                'uid': item['guest_uid'], 'gid': item['guest_gid']}
               for item in sorted(manifest['files'], key=lambda item: item['path'])]
    expected = {item['path']: item['sha256'] for item in manifest['files']
                if item.get('kind', 'file') == 'file'}
    return write_catalog(directory, stage, entries, expected)


PRIVATE_INPUTS = frozenset(('private/etc/master.passwd', 'opt/darling-pam-contracts/correct-password',
                            'opt/darling-pam-contracts/wrong-password'))


def prepare_transaction(output, prefix, journal, source_sha, run_id, runtime_digest, *, native_private=False):
    native_owner = native_prefix_owner(prefix)
    manifest, owners = validate_stage(output, prefix)
    if native_private:
        # Only the installer selects the native identity. Never interpret an
        # arbitrary UID, GID or pathname in a guest manifest as host authority.
        private = {item['path'] for item in manifest['files'] if item['mode'] == '0600'}
        if not manifest['include_sudo_service'] or private != PRIVATE_INPUTS:
            raise ValueError('Expected the exact direct profile private inputs')
        owners.update(dict.fromkeys(PRIVATE_INPUTS, (0, 0)))
    required = tuple(item['path'] for item in manifest['files'] if item.get('kind', 'file') == 'file')
    plan = transaction.make_plan(output / 'stage', prefix, owner=native_owner, required_files=required,
                                 preserve_configuration=False, entry_owners=owners)
    if native_prefix_owner(prefix) != native_owner:
        raise ValueError('Native prefix ownership changed during preparation')
    plan.update(kind='disposable-pam-account', source=source_sha, run_id=run_id,
                runtime_input_sha256=runtime_digest, prefix_identity=directory_identity(prefix),
                account_manifest_sha256=transaction.delivery.digest(output / 'manifest.json'),
                service=manifest['service'], include_sudo_service=manifest['include_sudo_service'],
                metadata_scope='native staging only; guest ownership requires separate validation',
                guest_ownership_qualified=False, authentication_qualified=False)
    journal.mkdir(mode=0o700)
    plan['guest_metadata_sha256'] = stage_catalog(journal / 'guest-metadata', output / 'stage', manifest)
    transaction.save(journal / 'plan.json', plan)
    transaction.save(journal / 'plan.sha256.json', {'sha256': transaction.delivery.digest(journal / 'plan.json')})
    transaction.save(journal / 'state.json', {'format': 1, 'status': 'prepared'})
    return plan


@contextmanager
def installed_objects(prefix, plan, contract):
    """Hold candidate stopped installer objects for the caller to validate."""
    physical_parent = contract.producer().physical_parent
    with ExitStack() as stack:
        root = stack.enter_context(contract.opened(prefix, contract.DIRECTORY))
        initial_root = os.fstat(root)
        if (plan['prefix_identity'] != {'device': initial_root.st_dev, 'inode': initial_root.st_ino} or
                tuple(plan['native_owner']) != (initial_root.st_uid, initial_root.st_gid)):
            raise ValueError('Opened account prefix does not match the installation')
        mount = contract.mount_id(root)

        def check_mount(descriptor):
            if contract.mount_id(descriptor) != mount:
                raise ValueError('Installed account path crosses the stopped prefix mount')

        objects = {}
        for item in plan['directories'] + plan['files']:
            name = item['guest']
            if str(relative_path(name)) != item['native'] or name in objects:
                raise ValueError('Account destination moved or was duplicated')
            with physical_parent(root, name, check_directory=check_mount) as (parent, leaf):
                with contract.opened(leaf, contract.PIN, parent) as pin:
                    check_mount(pin)
                    before = os.fstat(pin)
                    is_file = 'installed' in item
                    if not (stat.S_ISREG(before.st_mode) if is_file else stat.S_ISDIR(before.st_mode)):
                        kind = 'file' if is_file else 'directory'
                        raise ValueError('Installed account ' + kind + ' changed: ' + name)
                    # Reopen the held object only after validating its type.
                    # The proc descriptor name cannot select a substituted leaf.
                    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NONBLOCK
                    descriptor = stack.enter_context(contract.opened('/proc/self/fd/' + str(pin), flags))
                    check_mount(descriptor)
                    contract.same_named(parent, leaf, descriptor, before)
                    objects[name] = (descriptor, before)

        yield objects

        with contract.opened(prefix, contract.PIN) as named_root:
            check_mount(named_root)
            contract.same_named(None, prefix, named_root, initial_root)
        for name, (descriptor, before) in objects.items():
            with physical_parent(root, name, check_directory=check_mount) as (parent, leaf):
                with contract.opened(leaf, contract.PIN, parent) as named:
                    check_mount(named)
                    if contract.observation(os.fstat(named)) != contract.observation(before):
                        raise ValueError('Installed account object changed: ' + name)
                contract.same_named(parent, leaf, descriptor, before)


def public_account_payloads(plan, state, prefix, journal):
    """Read only the two public databases from the stopped, receipted fixture."""
    verify_installed(plan, state, prefix, journal)
    payloads = {}
    with installed_objects(prefix, plan, publisher_contract()) as objects:
        for leaf in ('passwd', 'group'):
            name = 'private/etc/' + leaf
            descriptor, info = objects[name]
            receipt = state['installed'][name]
            if (stat.S_IMODE(info.st_mode) != 0o644 or info.st_nlink != 1 or
                    not 0 < info.st_size <= 65536 or
                    (info.st_dev, info.st_ino) != (receipt['device'], receipt['inode'])):
                raise ValueError('Invalid public account object: ' + leaf)
            data = os.pread(descriptor, info.st_size + 1, 0)
            if len(data) != info.st_size or hashlib.sha256(data).hexdigest() != receipt['sha256']:
                raise ValueError('Public account receipt mismatch: ' + leaf)
            payloads[leaf] = data
    return payloads


def register_public_accounts(plan, state, prefix, journal):
    payloads = public_account_payloads(plan, state, prefix, journal)
    key = '{}-{}-{}.accounts'.format(plan['native_owner'][0],
                                    plan['prefix_identity']['device'], plan['prefix_identity']['inode'])
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_RDONLY
    with ExitStack() as stack:
        parent = os.open('/run/darling-volumes', flags)
        stack.callback(os.close, parent)
        directory = os.open(key, flags, dir_fd=parent)
        stack.callback(os.close, directory)
        for fd in (parent, directory):
            info = os.fstat(fd)
            if info.st_uid or info.st_gid or stat.S_IMODE(info.st_mode) != 0o700:
                raise ValueError('Unsafe native account registration')
        required = os.ST_NODEV | os.ST_NOEXEC | os.ST_NOSUID
        if (os.fstat(parent).st_dev == os.fstat(directory).st_dev or os.listdir(directory) or
                os.fstatvfs(directory).f_flag & required != required):
            raise ValueError('Expected a separate empty account mount')
        for name, data in payloads.items():
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600, dir_fd=directory)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fchmod(fd, 0o644)
        verify_installed(plan, state, prefix, journal)


def verify_installed(plan, state, prefix, journal, *, home_scope=False):
    """Check the stopped native prefix only. Overlay identities are a separate domain."""
    if (state.get('status') != 'installed' or directory_identity(prefix) != plan['prefix_identity'] or
            native_prefix_owner(prefix) != tuple(plan['native_owner'])):
        raise ValueError('Account installation or prefix identity changed')
    if catalog_receipt(journal / 'guest-metadata') != plan['guest_metadata_sha256']:
        raise ValueError('Private account catalog changed after installation')
    transaction.existing_directory_receipts(plan, prefix)
    if plan['preserved']:
        raise ValueError('Unexpected preserved account payload')
    contract = publisher_contract()
    entries = plan['directories'] + plan['files']
    scope = None
    with installed_objects(prefix, plan, contract) as objects:
        for item in entries:
            name = item['guest']
            descriptor, before = objects[name]
            is_file = 'installed' in item
            kind = 'file' if is_file else 'directory'
            result = {'kind': kind, 'mode': stat.S_IMODE(before.st_mode)}
            if is_file:
                size, result['sha256'] = contract.hash_descriptor(descriptor, min(before.st_size, contract.MAX_FILE))
                if size != before.st_size:
                    raise ValueError('Installed account file size changed: ' + name)
            actual = transaction.receipt_metadata(result, before, descriptor)
            if is_file:
                if (actual != state['installed'].get(name) or
                        transaction.payload_metadata(actual) != item['installed']):
                    raise ValueError('Installed account file changed: ' + name)
            else:
                recorded = state['directory_receipts'].get(name)
                if (not recorded or actual['mode'] != item['mode'] or
                        [actual['uid'], actual['gid']] != item['native_owner'] or
                        transaction.stable_directory(actual) != transaction.stable_directory(recorded)):
                    raise ValueError('Installed account directory changed: ' + name)

        if home_scope:
            fixture = pam_fixture_metadata.fixture_selection(include_sudo_service=True)
            name = 'Users/' + fixture['accounts']['valid']
            authored = {'path': name, 'type': 'directory', 'mode': '0700',
                        'uid': fixture['first_uid'], 'gid': fixture['gid']}
            catalog = json_file(journal / 'guest-metadata' / 'accounts.json', private=True)
            declared = [row for row in catalog['entries'] if row['path'] == name]
            if (not plan['include_sudo_service'] or declared != [authored] or
                    name not in state['directory_receipts'] or name not in objects):
                raise ValueError('Expected the exact newly installed direct PAM home')
            descriptor, before = objects[name]
            if contract.bounded_names(descriptor, 1):
                raise ValueError('Installed direct PAM home is not empty')
            scope = {
                'format': 1, 'kind': 'darling-stopped-pam-home-scope', 'runtime_admitted': False,
                'source': plan['source'], 'run_id': plan['run_id'], 'prefix': plan['prefix_identity'],
                'declarations_sha256': plan['guest_metadata_sha256']['generation.manifest'],
                'root': authored, 'device': before.st_dev, 'inode': before.st_ino,
                'children': [],
            }
            # A new entry can leave directory size and timestamps unchanged
            # within one filesystem clock tick. Recheck the held directory
            # before the final descriptor and pathname identity checks.
            os.lseek(descriptor, 0, os.SEEK_SET)
            if contract.bounded_names(descriptor, 1):
                raise ValueError('Installed account object changed: ' + name)
    # installed_objects rechecks the same descriptors and their names after
    # enumeration. This inventory describes only the stopped fixture.
    return scope

def apply_transaction(plan, journal):
    output, prefix = Path(plan['stage']).parent, Path(plan['runtime_root'])
    # Recheck all source/absence requirements immediately before mutation.
    validate_stage(output, prefix)
    if transaction.delivery.digest(output / 'manifest.json') != plan['account_manifest_sha256']:
        raise ValueError('PAM manifest changed while the transaction was prepared')
    if native_prefix_owner(prefix) != tuple(plan['native_owner']):
        raise ValueError('Native prefix ownership changed after preparation')
    if catalog_receipt(journal / 'guest-metadata') != plan['guest_metadata_sha256']:
        raise ValueError('Private account catalog changed after preparation')
    state = transaction.apply_plan(plan, journal)
    verify_installed(plan, state, prefix, journal)
    return state


def load_transaction(journal, prefix, source_sha, run_id):
    info = journal.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('Transaction journal must remain a private native-root directory')
    plan = json_file(journal / 'plan.json', private=True, owner=0)
    expected = json_file(journal / 'plan.sha256.json', private=True, owner=0)['sha256']
    if transaction.delivery.digest(journal / 'plan.json') != expected:
        raise ValueError('PAM transaction plan changed')
    if (plan.get('kind') != 'disposable-pam-account' or plan.get('source') != source_sha or
            plan.get('run_id') != run_id or plan.get('runtime_root') != str(prefix) or
            plan.get('prefix_identity') != directory_identity(prefix)):
        raise ValueError('PAM transaction belongs to another candidate, run or prefix')
    json_file(journal / 'state.json', private=True, owner=0)
    return plan


def restore_transaction(plan, journal):
    state = json_file(journal / 'state.json', private=True)
    if state['status'] == 'prepared':
        # apply_plan marks itself applying before touching any destination.
        state.update(status='restored', no_effects=True, retained_state_directories=[])
        transaction.save(journal / 'state.json', state)
        return state
    return transaction.restore_plan(plan, journal)


def public_summary(plan, state):
    summary = {'format': 1, 'status': state['status'], 'service': plan['service'],
               'include_sudo_service': plan['include_sudo_service'], 'prepared_accounts': 3,
               'metadata_scope': plan['metadata_scope'], 'guest_ownership_qualified': False,
               'authentication_qualified': False, 'no_effects': state.get('no_effects', False),
               'retained_state_directories': len(state.get('retained_state_directories', []))}
    if state['status'] == 'installed':
        # The installed state has already been verified against the stopped prefix.
        # Export only metadata suitable for comparison with the guest stat report.
        fields = ('kind', 'uid', 'gid', 'mode')
        summary['original_native_metadata'] = {
            item['guest']: {key: item['before'][key] for key in fields}
            for item in plan['files'] if item['before'] is not None
        }
        summary['installed_native_metadata'] = {
            name: {key: receipt[key] for key in fields}
            for receipts in (state['installed'], state['directory_receipts'])
            for name, receipt in receipts.items()
        }
    return summary


def write_private_receipt(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)


def home_scope_seal(scope):
    root, prefix = scope['root'], scope['prefix']
    fields = ('darling-pam-stopped-home 1', scope['source'], scope['run_id'],
              str(prefix['device']), str(prefix['inode']), scope['declarations_sha256'],
              root['path'], str(root['uid']), str(root['gid']), root['mode'],
              str(scope['device']), str(scope['inode']))
    return ('\n'.join(fields) + '\n').encode('ascii')


def seal_home_scope(journal, scope):
    write_private_receipt(journal / 'stopped-home-scope', home_scope_seal(scope))


def prepare_home_catalog(plan, state, prefix, journal, check_stopped):
    """Create a private single-home input for a detached authority rehearsal."""
    contract = publisher_contract()
    scope = verify_installed(plan, state, prefix, journal, home_scope=True)
    seal = home_scope_seal(scope)
    with contract.BoundDirectory(journal, private=True) as held:
        mount = contract.mount_id(held.fd)

        def read_seal():
            owner = os.geteuid(), os.getegid()
            name = 'stopped-home-scope'
            with contract.opened(name, contract.READ, held.fd) as descriptor:
                before = os.fstat(descriptor)
                if before.st_mode != (stat.S_IFREG | 0o600):
                    raise ValueError('Stopped home scope seal must be a private regular file')
                data = contract.read_regular(held.fd, name, len(seal), mount, owner)
                contract.same_named(held.fd, name, descriptor, before)
                return data

        if read_seal() != seal:
            raise ValueError('Stopped home scope differs from its checked receipt')
        # Operate relative to the held private journal even if its pathname is
        # renamed. Complete inputs become visible together, without replacing
        # an input from another attempt.
        directory = Path('/proc/self/fd') / str(held.fd)
        with tempfile.TemporaryDirectory(prefix='.home-catalog-', dir=directory) as pending:
            bundle = Path(pending) / 'input'
            bundle.mkdir(mode=0o700)
            digests = write_catalog(bundle / 'metadata', prefix, [scope['root']], {})
            write_private_receipt(bundle / 'receipt.json', contract.encoded({
                'format': 1, 'kind': 'darling-detached-home-catalog-input',
                'runtime_admitted': False, 'stopped_scope_sha256': contract.digest(seal),
                'metadata_sha256': digests,
            }))
            if verify_installed(plan, state, prefix, journal, home_scope=True) != scope or read_seal() != seal:
                raise ValueError('Stopped home scope changed while preparing the catalog')
            check_stopped()
            held.revalidate()
            contract.rename_no_replace(held.fd, Path(pending).name + '/input', 'home-catalog-input')


def seal_mount_observation(plan, state, journal):
    """Bind checked native object identities to the private mount observation."""
    digests = plan['guest_metadata_sha256']
    identity = plan['prefix_identity']
    files, directories = state['installed'], state['directory_receipts']
    planned = {item['guest']: item['native'] for item in plan['files'] + plan['directories']}
    fixture = pam_fixture_metadata.stat_probe_manifest()
    expected = sorted(pam_fixture_metadata.guest_rows(fixture, include_sudo_service=True))
    if len(expected) != 10 or files.keys() & directories.keys():
        raise ValueError('Incomplete stopped account object identities')

    # The transaction also records parent directories outside the account catalog.
    # Encode just its declared rows in the mounted observer's exact order.
    rows = []
    for path, _, _, mode in expected:
        name = path[1:]
        receipts = directories if stat.S_ISDIR(mode) else files
        if planned.get(name) != name or name not in receipts:
            raise ValueError('Incomplete stopped account object identities')
        receipt = receipts[name]
        rows.append(f'{name}\t{receipt["device"]}\t{receipt["inode"]}\n')
    object_identity = hashlib.sha256(''.join(rows).encode('ascii')).hexdigest()
    fields = ('darling-pam-mount-observation 2', plan['source'], plan['run_id'],
              str(identity['device']), str(identity['inode']), digests['generation.manifest'],
              digests['payloads.manifest'], object_identity)
    write_private_receipt(journal / 'mount-observation', ('\n'.join(fields) + '\n').encode('ascii'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('apply', 'verify', 'prepare-observation', 'prepare-home-scope',
                                            'prepare-home-catalog', 'register-public-accounts', 'restore'))
    for name in ('work', 'prefix', 'transaction'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--stage', type=Path)
    parser.add_argument('--native-private', action='store_true')
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{40}', args.source_sha) or not re.fullmatch(r'[0-9]+:[0-9]+', args.run_id):
        parser.error('Use the complete candidate SHA and GitHub run:attempt identity')
    if args.command == 'apply' and args.stage is None:
        parser.error('apply requires --stage from prepare-account.py')
    if args.native_private and (args.command != 'apply' or args.prefix != args.work / 'direct-contracts/prefix'
                                or args.transaction != args.prefix.parent / 'account-transaction'
                                or args.stage != args.prefix.parent / 'account-stage'):
        parser.error('Native private ownership requires the direct fixture transaction')
    owned_paths(args.work, args.prefix, args.transaction, args.stage)
    transaction.check_runner(args.work, Path('/usr/libexec/darling'), Path('/usr/bin/darling'))
    if args.command == 'apply':
        if os.path.lexists(args.transaction):
            raise ValueError('PAM transaction application cannot be repeated')
        runtime_digest = transaction.verify_live_sources(args.work, args.source_sha)
        plan = prepare_transaction(args.stage, args.prefix, args.transaction,
                                   args.source_sha, args.run_id, runtime_digest, native_private=args.native_private)
        state = apply_transaction(plan, args.transaction)
    else:
        plan = load_transaction(args.transaction, args.prefix, args.source_sha, args.run_id)
        if args.command in ('verify', 'prepare-observation', 'prepare-home-scope', 'prepare-home-catalog', 'register-public-accounts'):
            state = json_file(args.transaction / 'state.json', private=True, owner=0)
            if args.command != 'verify':
                if (args.prefix != args.work / 'direct-contracts/prefix' or
                        args.transaction != args.prefix.parent / 'account-transaction' or
                        transaction.verify_live_sources(args.work, args.source_sha) != plan['runtime_input_sha256']):
                    raise ValueError('Direct fixture preparation requires the exact prefix and runtime receipt')
            if args.command == 'register-public-accounts':
                register_public_accounts(plan, state, args.prefix, args.transaction)
            elif args.command == 'prepare-home-catalog':
                def verify_stopped():
                    transaction.check_runner(args.work, Path('/usr/libexec/darling'), Path('/usr/bin/darling'))
                prepare_home_catalog(plan, state, args.prefix, args.transaction, verify_stopped)
            else:
                scope = verify_installed(plan, state, args.prefix, args.transaction,
                                         home_scope=args.command == 'prepare-home-scope')
            if args.command == 'prepare-observation':
                seal_mount_observation(plan, state, args.transaction)
            elif args.command == 'prepare-home-scope':
                transaction.check_runner(args.work, Path('/usr/libexec/darling'), Path('/usr/bin/darling'))
                seal_home_scope(args.transaction, scope)
        else:
            # Source/PAM test failures never prevent restoration of matching objects.
            state = restore_transaction(plan, args.transaction)
    print(json.dumps(public_summary(plan, state), sort_keys=True))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
