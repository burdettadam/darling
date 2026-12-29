#!/usr/bin/env python3
"""Run the complete direct-uninstall shell script only in guarded private fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'tools/uninstall').read_text()
PYTHON = str(Path(sys.executable).resolve())

STUB = r'''
import json, os
from pathlib import Path
import subprocess, sys
name = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['UNINSTALL_EVENTS'], 'a') as output:
    output.write(json.dumps([name, args]) + '\n')
if name == 'whoami':
    print(os.environ.get('UNINSTALL_USER', 'alice'))
    sys.exit(int(os.environ.get('UNINSTALL_WHOAMI_STATUS', '0')))
if name == 'shutdown-user.sh':
    sys.exit(int(os.environ.get('UNINSTALL_SHUTDOWN_STATUS', '0')))
if name == 'which':
    print(os.environ.get('UNINSTALL_WHICH', os.environ['UNINSTALL_OTHER'] + '/bin/darling'))
    sys.exit(0)
if name == 'find':
    if args != ['/lib/modules', '-name', 'darling-mach.ko', '-delete']:
        sys.exit(97)
    sys.exit(int(os.environ.get('UNINSTALL_MODULE_STATUS', '0')))
if name == 'sudo':
    if len(args) != 3 or args[0] != 'sh' or args[1] != os.environ['UNINSTALL_SCRIPT']:
        sys.exit(97)
    environment = dict(os.environ, UNINSTALL_USER='root',
        PATH=os.environ['UNINSTALL_STUBS'] + ':' + os.environ['UNINSTALL_OTHER'] + '/bin')
    sys.exit(subprocess.run(['/bin/sh', *args[1:]], env=environment, timeout=10).returncode)
if name in ('rm', 'rmdir'):
    paths = [Path(arg) for arg in args if not arg.startswith('-')]
    fixture = Path(os.environ['UNINSTALL_FIXTURE']).resolve()
    # A final symlink may be unlinked; none of its parent components may lead
    # outside this fixture. No production deletion command can escape it.
    for path in paths:
        target = path.parent.resolve() / path.name
        if not target.is_relative_to(fixture) or target == fixture:
            print('guard refused non-fixture deletion: ' + str(path), file=sys.stderr)
            sys.exit(97)
    if os.environ.get('UNINSTALL_FAIL_COMMAND') == name and os.environ.get('UNINSTALL_FAIL_PATH') in args:
        sys.exit(int(os.environ['UNINSTALL_FAIL_STATUS']))
    sys.exit(subprocess.run(['/usr/bin/' + name, *args], timeout=10).returncode)
print('forbidden system operation: ' + name, file=sys.stderr)
sys.exit(97)
'''


class Fixture:
    def __init__(self, tools_name='tools'):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-direct-uninstall-')
        self.root = Path(self.temporary.name)
        self.prefix = self.root / 'selected'
        self.other = self.root / 'other'
        self.tools = self.root / tools_name
        self.stubs = self.root / 'stubs'
        self.events_file = self.root / 'events.jsonl'
        self.script = self.tools / 'uninstall'
        self.tools.mkdir()
        self.stubs.mkdir()
        self.events_file.write_text('')
        self.script.write_text(SOURCE)
        self.script.chmod(0o755)
        self.write_stub(self.tools / 'shutdown-user.sh')
        for name in ('whoami', 'rm', 'rmdir', 'find', 'sudo', 'su', 'which', 'ps',
                     'timeout', 'modprobe', 'rmmod', 'systemctl', 'service'):
            self.write_stub(self.stubs / name)
        for name in ('readlink', 'awk', 'dirname', 'wc'):
            binary = shutil.which(name)
            if not binary:
                raise RuntimeError('Required host utility unavailable: ' + name)
            (self.stubs / name).symlink_to(binary)
        (self.stubs / 'sh').symlink_to('/bin/sh')
        (self.stubs / 'python3').symlink_to(PYTHON)
        self.install(self.prefix)
        self.install(self.other)
        clean_environment = {key: value for key, value in os.environ.items() if not key.startswith('UNINSTALL_')}
        self.environment = dict(clean_environment, PATH=str(self.stubs) + ':' + str(self.prefix / 'bin'),
            DARLING_ROOTLESS='1', UNINSTALL_FIXTURE=str(self.root), UNINSTALL_EVENTS=str(self.events_file),
            UNINSTALL_OTHER=str(self.other), UNINSTALL_SCRIPT=str(self.script), UNINSTALL_STUBS=str(self.stubs))
        self.environment.pop('DARLING_NONROOT', None)

    def write_stub(self, path):
        path.write_text('#!' + PYTHON + ' -I\n' + STUB)
        path.chmod(0o755)

    def install(self, prefix):
        (prefix / 'bin').mkdir(parents=True)
        for name in ('darling', 'darlingserver', 'darling-coredump'):
            self.write_stub(prefix / 'bin' / name)
        payload = prefix / 'libexec/darling/usr/bin/program'
        payload.parent.mkdir(parents=True)
        payload.write_text('installed payload\n')
        metadata = prefix / 'share/darling/guest-metadata'
        metadata.mkdir(parents=True)
        lines = ['darling-guest-metadata-generation 1']
        for name in ('cli.json', 'core.json'):
            contents = ('{"component":"' + name[:-5] + '"}\n').encode()
            (metadata / name).write_bytes(contents)
            lines.append(hashlib.sha256(contents).hexdigest() + ' ' + name)
        generation = ('\n'.join(lines) + '\n').encode()
        (metadata / 'generation.manifest').write_bytes(generation)
        (metadata / 'payloads.manifest').write_text(json.dumps({
            'format': 1, 'kind': 'darling-guest-payloads',
            'declarations': hashlib.sha256(generation).hexdigest(), 'files': []}) + '\n')

    @property
    def metadata(self):
        return self.prefix / 'share/darling/guest-metadata'

    def run(self, *arguments, **environment):
        return subprocess.run(['/bin/sh', str(self.script), *map(str, arguments)], cwd=self.root,
            env=dict(self.environment, **environment), text=True, capture_output=True, timeout=15)

    def events(self):
        return [json.loads(line) for line in self.events_file.read_text().splitlines()]

    def actions(self):
        return [event for event in self.events() if event[0] not in ('whoami', 'which')]

    def close(self):
        self.temporary.cleanup()


class DirectUninstall(unittest.TestCase):
    def setUp(self):
        self.fixture = Fixture()

    def tearDown(self):
        self.fixture.close()

    def assert_failed_before_actions(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.fixture.actions(), [])
        self.assertTrue((self.fixture.prefix / 'bin/darling').exists())
        self.assertTrue((self.fixture.other / 'bin/darling').exists())

    def assert_removed(self, prefix):
        for path in ('bin/darling', 'bin/darlingserver', 'bin/darling-coredump',
                     'libexec/darling', 'share/darling/guest-metadata'):
            self.assertFalse((prefix / path).exists(), path)

    def test_path_selection_is_used_for_shutdown_and_every_removal(self):
        f = self.fixture
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_removed(f.prefix)
        self.assertTrue((f.other / 'libexec/darling/usr/bin/program').exists())
        self.assertEqual([event for event in f.events() if event[0] == 'shutdown-user.sh'],
                         [['shutdown-user.sh', [str(f.prefix)]]])
        self.assertFalse(any(name in ('which', 'sudo', 'su', 'find') for name, _ in f.events()))
        self.assertIn('Uninstall complete', result.stdout)

    def test_explicit_prefix_ignores_path_installation(self):
        f = self.fixture
        result = f.run(f.other)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_removed(f.other)
        self.assertTrue((f.prefix / 'bin/darling').exists())

    def test_path_launcher_alias_selects_actual_installation(self):
        f = self.fixture
        (f.stubs / 'darling').symlink_to(f.prefix / 'bin/darling')
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_removed(f.prefix)
        self.assertTrue((f.stubs / 'darling').is_symlink())

    def test_explicit_prefix_alias_is_canonicalized(self):
        f = self.fixture
        alias = f.root / 'installation-alias'
        alias.symlink_to(f.prefix, target_is_directory=True)
        result = f.run(alias)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(['shutdown-user.sh', [str(f.prefix)]], f.events())

    def test_no_launcher_does_not_guess_current_directory(self):
        f = self.fixture
        sentinel = f.root / 'libexec/darling/user-data'
        sentinel.parent.mkdir(parents=True)
        sentinel.write_text('keep')
        result = f.run(PATH=str(f.stubs), UNINSTALL_WHICH='')
        self.assert_failed_before_actions(result)
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_empty_prefix_is_rejected(self):
        self.assert_failed_before_actions(self.fixture.run(''))

    def test_relative_prefix_is_rejected(self):
        self.assert_failed_before_actions(self.fixture.run('.'))

    def test_filesystem_root_prefix_is_rejected(self):
        self.assert_failed_before_actions(self.fixture.run('/'))

    def test_extra_arguments_are_rejected(self):
        self.assert_failed_before_actions(self.fixture.run(self.fixture.prefix, 'extra'))

    def test_nonstandard_launcher_layout_is_not_guessed(self):
        f = self.fixture
        odd = f.root / 'unrelated'
        odd.mkdir()
        f.write_stub(odd / 'darling')
        self.assert_failed_before_actions(f.run(PATH=str(f.stubs) + ':' + str(odd)))

    def test_explicit_launcher_cannot_redirect_to_other_installation(self):
        f = self.fixture
        launcher = f.prefix / 'bin/darling'
        launcher.unlink()
        launcher.symlink_to(f.other / 'bin/darling')
        self.assert_failed_before_actions(f.run(f.prefix))

    def test_identity_lookup_error_prevents_any_action(self):
        self.assert_failed_before_actions(self.fixture.run(UNINSTALL_WHOAMI_STATUS='31'))

    def test_shutdown_failure_is_preserved_before_any_deletion(self):
        f = self.fixture
        result = f.run(UNINSTALL_SHUTDOWN_STATUS='23')
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertEqual(f.actions(), [['shutdown-user.sh', [str(f.prefix)]]])
        self.assertTrue((f.prefix / 'libexec/darling/usr/bin/program').exists())

    def test_each_attempted_removal_failure_stops_without_success(self):
        for command, relative, status in (('rm', 'libexec/darling', 41),
                ('rm', 'share/darling/guest-metadata/core.json', 42),
                ('rmdir', 'share/darling/guest-metadata', 43),
                ('rm', 'bin/darlingserver', 45), ('rm', 'bin/darling', 46)):
            with self.subTest(path=relative):
                f = Fixture()
                try:
                    result = f.run(UNINSTALL_FAIL_COMMAND=command,
                        UNINSTALL_FAIL_PATH=str(f.prefix / relative), UNINSTALL_FAIL_STATUS=str(status),
                        UNINSTALL_WHICH=str(f.prefix / 'bin/darling'))
                    self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                    self.assertNotIn('Uninstall complete', result.stdout)
                    self.assertNotIn('Installation removed', result.stdout)
                    self.assertTrue((f.prefix / 'bin/darling').exists())
                finally:
                    f.close()

    def test_root_module_failure_is_propagated_and_launcher_retained(self):
        f = self.fixture
        result = f.run(UNINSTALL_USER='root', UNINSTALL_MODULE_STATUS='44')
        self.assertEqual(result.returncode, 44, result.stdout + result.stderr)
        self.assertTrue((f.prefix / 'bin/darling').exists())
        self.assertNotIn('Uninstall complete', result.stdout)

    def test_custom_program_directory_is_bound_to_installation(self):
        f = self.fixture
        custom = f.prefix / 'programs'
        custom.mkdir()
        for name in ('darling', 'darling-coredump'):
            (f.prefix / 'bin' / name).rename(custom / name)
        redirect = f.prefix / 'redirect'
        redirect.symlink_to(f.other / 'bin')
        for path in (f.other / 'bin', redirect, f.prefix / '..' / 'other' / 'bin'):
            self.assertNotEqual(f.run(f.prefix, path).returncode, 0)
            self.assertFalse(f.actions())
        result = f.run(f.prefix, custom)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(['shutdown-user.sh', [str(f.prefix), str(custom / 'darling')]], f.events())
        for path in (custom / 'darling', custom / 'darling-coredump', f.prefix / 'bin/darlingserver'):
            self.assertIn(['rm', ['-f', '--', str(path)]], f.events())

    def test_sudo_reexecution_keeps_selected_installation_under_changed_path(self):
        f = self.fixture
        result = f.run(DARLING_ROOTLESS='0')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(['sudo', ['sh', str(f.script), str(f.prefix)]], f.events())
        self.assertIn(['shutdown-user.sh', [str(f.prefix)]], f.events())
        self.assert_removed(f.prefix)
        self.assertTrue((f.other / 'bin/darling').exists())

    def test_nonroot_setting_retains_existing_launcher_matching_rule(self):
        f = self.fixture
        result = f.run(DARLING_NONROOT='True', DARLING_ROOTLESS='0')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(name in ('sudo', 'find') for name, _ in f.events()))

    def test_unlisted_files_and_shared_parent_contents_are_preserved(self):
        f = self.fixture
        retained = [f.metadata / 'personal.json', f.metadata / 'notes.txt',
                    f.prefix / 'share/other-application', f.prefix / 'libexec/unrelated-tool']
        for path in retained:
            path.write_text('keep')
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in retained:
            self.assertEqual(path.read_text(), 'keep')
        self.assertFalse((f.metadata / 'core.json').exists())
        self.assertFalse((f.prefix / 'bin/darling').exists())
        self.assertIn('guest metadata retained', result.stdout)
        self.assertNotIn('Uninstall complete', result.stdout)

    def test_component_only_metadata_is_retained_without_generation(self):
        f = self.fixture
        (f.metadata / 'generation.manifest').unlink()
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((f.metadata / 'core.json').exists())
        self.assertTrue((f.metadata / 'payloads.manifest').exists())
        self.assertIn('no validated declaration generation', result.stderr)
        self.assertIn('guest metadata retained', result.stdout)

    def test_invalid_generation_inventory_prevents_deletion(self):
        header = 'darling-guest-metadata-generation 1\n'
        digest = 'a' * 64
        invalid = ['', header, 'wrong\n' + digest + ' core.json\n',
                   header + digest + ' ../other.json\n', header + digest + ' /absolute.json\n',
                   header + digest + ' .hidden.json\n', header + digest + ' a b.json\n',
                   header + digest.upper() + ' core.json\n', header + digest + '\tcore.json\n',
                   header + digest + ' core.json',
                   header + digest + ' core.json\n' + digest + ' core.json\n',
                   header + digest + ' core.json\n' + digest + ' cli.json\n',
                   header + digest + ' ' + 'x' * 65 + '.json\n',
                   header + ''.join(digest + f' a{i:03}.json\n' for i in range(129)),
                   'x' * 32769]
        invalid += [header + digest + ' ' + component + '.json\n' for component in
                    ('0', 'OFF', 'no', 'FaLsE', 'N', 'ignore', 'NotFound', 'missing-NOTFOUND')]
        for content in invalid:
            with self.subTest(content=content[:90]):
                (self.fixture.metadata / 'generation.manifest').write_text(content)
                self.assert_failed_before_actions(self.fixture.run())

    def test_valid_cmake_component_spellings_are_not_over_rejected(self):
        f = self.fixture
        names = sorted(['00.json', 'missing-notfound.json', 'missing-NotFound.json'])
        generation = 'darling-guest-metadata-generation 1\n'
        for name in names:
            (f.metadata / name).write_text('catalog')
            generation += hashlib.sha256(b'catalog').hexdigest() + ' ' + name + '\n'
        (f.metadata / 'generation.manifest').write_text(generation)
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in names:
            self.assertFalse((f.metadata / name).exists())
        self.assertTrue((f.metadata / 'core.json').exists())

    def test_listed_catalog_directory_is_refused_before_payload_removal(self):
        f = self.fixture
        catalog = f.metadata / 'core.json'
        catalog.unlink()
        catalog.mkdir()
        (catalog / 'unrelated-data').write_text('keep')
        self.assert_failed_before_actions(f.run())
        self.assertEqual((catalog / 'unrelated-data').read_text(), 'keep')
        self.assertTrue((f.prefix / 'libexec/darling/usr/bin/program').exists())

    def test_symlinked_or_non_file_generation_is_not_consumed(self):
        f = self.fixture
        generation = f.metadata / 'generation.manifest'
        content = generation.read_text()
        generation.unlink()
        outside = f.root / 'outside-generation'
        outside.write_text(content)
        generation.symlink_to(outside)
        self.assert_failed_before_actions(f.run())
        self.assertEqual(outside.read_text(), content)
        generation.unlink()
        generation.mkdir()
        self.assert_failed_before_actions(f.run())

    def test_shared_directory_symlinks_are_refused_before_shutdown(self):
        for relative in ('libexec', 'share', 'share/darling', 'share/darling/guest-metadata'):
            with self.subTest(path=relative):
                f = Fixture()
                try:
                    directory = f.prefix / relative
                    redirected = f.root / 'redirected'
                    directory.rename(redirected)
                    directory.symlink_to(redirected, target_is_directory=True)
                    result = f.run()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(f.actions(), [])
                    self.assertTrue((f.prefix / 'bin/darling').exists())
                finally:
                    f.close()

    def test_listed_catalog_symlink_is_unlinked_without_following_it(self):
        f = self.fixture
        outside = f.root / 'unrelated-catalog-data'
        outside.write_text('keep')
        catalog = f.metadata / 'core.json'
        catalog.unlink()
        catalog.symlink_to(outside)
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(outside.read_text(), 'keep')
        self.assertFalse(catalog.is_symlink())

    def test_payload_file_paths_never_drive_removal(self):
        f = self.fixture
        outside = f.root / 'not-installed-payload'
        outside.write_text('keep')
        payload = f.metadata / 'payloads.manifest'
        value = json.loads(payload.read_text())
        value['files'] = [{'path': str(outside)}, {'path': '../../unrelated'}]
        payload.write_text(json.dumps(value))
        result = f.run(UNINSTALL_WHICH=str(f.prefix / 'bin/darling'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(payload.exists())
        self.assertEqual(outside.read_text(), 'keep')

    def test_invalid_or_unbound_payload_manifest_is_retained(self):
        for kind in ('wrong-kind', 'bool-format', 'wrong-digest', 'duplicate', 'bad-json',
                     'not-list', 'nested', 'nested-field', 'non-record', 'constant', 'uppercase-digest'):
            with self.subTest(kind=kind):
                f = Fixture()
                try:
                    path = f.metadata / 'payloads.manifest'
                    value = json.loads(path.read_text())
                    if kind == 'wrong-kind': value['kind'] = 'other-data'
                    if kind == 'bool-format': value['format'] = True
                    if kind == 'wrong-digest': value['declarations'] = '0' * 64
                    if kind == 'uppercase-digest': value['declarations'] = value['declarations'].upper()
                    if kind == 'not-list': value['files'] = {}
                    if kind == 'nested-field': value['files'] = [{'path': 'file', 'size': []}]
                    if kind == 'non-record': value['files'] = ['file']
                    content = json.dumps(value)
                    if kind == 'duplicate': content = content[:-1] + ',"format":1}'
                    if kind == 'bad-json': content = '{'
                    if kind == 'nested': content = content.replace('[]', '[' * 10000 + '0' + ']' * 10000)
                    if kind == 'constant': content = content.replace('[]', '[NaN]')
                    path.write_text(content)
                    result = f.run()
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(path.read_text(), content)
                    self.assertIn('validation did not match', result.stderr)
                    self.assertIn('guest metadata retained', result.stdout)
                finally:
                    f.close()

    def test_oversized_payload_manifest_is_retained(self):
        f = self.fixture
        path = f.metadata / 'payloads.manifest'
        size = 64 * 1024 * 1024 + 1
        with path.open('wb') as output:
            output.truncate(size)
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.stat().st_size, size)
        self.assertIn('guest metadata retained', result.stdout)

    def test_optional_python_ignores_ambient_import_paths(self):
        f = self.fixture
        marker = f.root / 'ambient-import-was-used'
        (f.root / 'json.py').write_text('open(' + repr(str(marker)) + ', "w").write("unexpected")\n')
        result = f.run(PYTHONPATH=str(f.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(marker.exists())
        self.assert_removed(f.prefix)

    def test_optional_python_absence_preserves_payload_manifest(self):
        f = self.fixture
        (f.stubs / 'python3').unlink()
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((f.metadata / 'payloads.manifest').exists())
        self.assertIn('Python3 is unavailable', result.stderr)
        self.assertIn('guest metadata retained', result.stdout)

    def test_payload_manifest_symlink_is_retained_without_following_it(self):
        f = self.fixture
        payload = f.metadata / 'payloads.manifest'
        outside = f.root / 'unrelated-payload-data'
        payload.rename(outside)
        payload.symlink_to(outside)
        result = f.run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(payload.is_symlink())
        self.assertTrue(outside.is_file())
        self.assertIn('not an ordinary file', result.stderr)

    def test_tools_directory_spaces_are_preserved_as_one_command_path(self):
        f = Fixture('tools with spaces')
        try:
            result = f.run()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assert_removed(f.prefix)
        finally:
            f.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', help='read complete uninstall source from this git revision')
    options, remaining = parser.parse_known_args()
    if options.baseline:
        SOURCE = subprocess.run(['git', 'show', options.baseline + ':tools/uninstall'], cwd=ROOT,
                                check=True, capture_output=True, text=True, timeout=20).stdout
    unittest.main(argv=[sys.argv[0], *remaining])
