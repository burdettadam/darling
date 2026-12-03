#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise actual capability install callbacks without requesting capabilities.

The project stages packaging files under DESTDIR, as documented by CMake's
DESTDIR environment variable contract. Capability activation belongs to the
final installation, so every nonempty stage skips it while later install
actions continue. A recording executable replaces setcap throughout; no test
requests native capabilities or executes the installed native daemon stand-in.
Native staged file modes and ownership are observed only as staging behavior,
not used to infer guest metadata or establish guest runtime qualification.
"""
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'cmake/setcap.cmake'
CMAKE = os.environ.get('CMAKE', 'cmake')
CALLER = ROOT / 'src/frameworks/CoreServices/src/FSEvents/CMakeLists.txt'


def literal(value):
    value = str(value)
    equals = '='
    while ']' + equals + ']' in value:
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


class SetcapInstallation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ids = os.getresuid(), os.getresgid()
        if any(not group[0] or len(set(group)) != 1 for group in ids):
            raise RuntimeError('BLOCKED: equal nonzero ordinary native IDs are required')

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='darling-setcap-install-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.sequence = 0

    def command(self, *args, environment=None):
        env = dict(os.environ)
        for name in ('DESTDIR', 'CMAKE_INSTALL_MODE', 'CMAKE_INSTALL_ALWAYS',
                     'SETCAP_TEST_LOG', 'SETCAP_TEST_RETURN'):
            env.pop(name, None)
        env.update(environment or {})
        return subprocess.run([str(arg) for arg in args], cwd=self.root,
                              env=env, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=25)

    def configure(self, *, actual=False, prefix=None, target=None, caps=None,
                  tool_name='record-setcap', configure_destdir=None, missing_tool=False,
                  callback_prefix=None):
        self.sequence += 1
        base = self.root / ('project-' + str(self.sequence))
        source, build = base / 'source', base / 'build'
        source.mkdir(parents=True)
        prefix = prefix or base / 'private final prefix'
        tool = base / tool_name
        log = base / 'recorded-arguments.jsonl'
        marker = build / 'callback-continued.txt'
        if not missing_tool:
            tool.write_text('#!' + sys.executable + '\n'
                            'import json, os, sys\n'
                            'with open(os.environ["SETCAP_TEST_LOG"], "a") as output:\n'
                            '    output.write(json.dumps(sys.argv[1:]) + "\\n")\n'
                            'sys.exit(int(os.environ.get("SETCAP_TEST_RETURN", "0")))\n')
            tool.chmod(0o755)
        prelude = ('cmake_minimum_required(VERSION 3.13)\n'
                   'project(setcap_install_fixture NONE)\n'
                   'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli_gui_common)\n'
                   'set(CMAKE_MODULE_PATH ' + literal(MODULE.parent) + ')\n'
                   'set(SETCAP_EXECUTABLE ' + literal(tool) + ')\n')
        target = target or 'libexec/darling/usr/sbin/fseventsd'
        caps = caps or 'cap_sys_admin+ep'
        if actual:
            # Use the exact producer's final install, include and capability
            # calls. Only Mach-O compilation/dependencies are replaced by one
            # tiny native target; no installed daemon is ever executed.
            caller = CALLER.read_text()
            found = re.search(r'(?m)^install\(TARGETS fseventsd DESTINATION ', caller)
            self.assertIsNotNone(found)
            body = ('enable_language(C)\n'
                    'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/fixture.c" "int main(void) { return 0; }\\n")\n'
                    'add_executable(fseventsd "${CMAKE_CURRENT_BINARY_DIR}/fixture.c")\n'
                    + caller[found.start():])
            (source / 'tail.txt').write_text('installation continued after the capability callback\n')
            body += ('\ninstall(FILES ' + literal(source / 'tail.txt')
                     + ' DESTINATION libexec/darling/usr/share RENAME setcap-tail.txt)\n')
        else:
            body = 'include(setcap)\nsetcap(' + literal(target) + ' ' + literal(caps) + ')\n'
            if callback_prefix is not None:
                # Scope a literal callback prefix separately from CMake's
                # generated install-prefix header, which does not escape
                # embedded quotes and also normalizes semicolon-separated
                # prefix input before this helper receives it.
                body = ('function(configure_literal_callback)\n'
                        'set(CMAKE_INSTALL_PREFIX ' + literal(callback_prefix) + ')\n'
                        + body + 'endfunction()\nconfigure_literal_callback()\n')
        # An install callback must continue the enclosing script after a
        # staged skip; return() would incorrectly skip all later install work.
        body += 'install(CODE ' + literal('file(WRITE ' + literal(marker) + ' continued)') + ')\n'
        (source / 'CMakeLists.txt').write_text(prelude + body)
        env = {} if configure_destdir is None else {'DESTDIR': str(configure_destdir)}
        result = self.command(CMAKE, '-S', source, '-B', build,
                              '-DCMAKE_INSTALL_PREFIX=' + str(prefix), environment=env)
        self.assertEqual(result.returncode, 0, result.stdout)
        project = SimpleNamespace(source=source, build=build, prefix=Path(prefix), tool=tool,
                                  log=log, marker=marker, target=target, caps=caps, result=result,
                                  callback_prefix=callback_prefix or prefix)
        if actual:
            result = self.command(CMAKE, '--build', build, '--parallel', '2')
            self.assertEqual(result.returncode, 0, result.stdout)
        return project

    def install(self, project, *, destdir=None, component=None, result_code=0):
        env = {'SETCAP_TEST_LOG': str(project.log), 'SETCAP_TEST_RETURN': str(result_code)}
        if destdir is not None:
            env['DESTDIR'] = str(destdir)
        args = [CMAKE]
        if component is not None:
            args.append('-DCOMPONENT=' + component)
        args += ['-P', project.build / 'cmake_install.cmake']
        result = self.command(*args, environment=env)
        self.assertEqual(result.returncode, 0, result.stdout)
        return result

    def calls(self, project):
        return [json.loads(line) for line in project.log.read_text().splitlines()] if project.log.exists() else []

    def expected_call(self, project):
        # Preserve the existing final-path spelling as well as its identity.
        return [project.caps, '/' + str(project.callback_prefix) + '/' + project.target]

    def test_actual_fsevents_callback_skips_staged_capabilities_and_continues_install(self):
        project = self.configure(actual=True)
        stage = self.root / 'private stage with spaces'
        result = self.install(project, destdir=stage)
        self.assertNotIn('setcap failed', result.stdout)
        destination = stage / project.prefix.relative_to('/')
        executable = destination / project.target
        self.assertTrue(executable.is_file())
        native = executable.stat()
        self.assertEqual((native.st_uid, native.st_gid), (os.getuid(), os.getgid()))
        self.assertEqual(stat.S_IMODE(native.st_mode), 0o755)
        self.assertEqual((destination / 'libexec/darling/usr/share/setcap-tail.txt').read_bytes(),
                         (project.source / 'tail.txt').read_bytes())
        self.assertEqual(self.calls(project), [])
        self.assertTrue(project.marker.is_file())
        self.assertFalse(project.prefix.exists(), 'staged installation wrote to the final prefix')

    def test_actual_callback_preserves_unstaged_private_prefix_arguments(self):
        project = self.configure(actual=True)
        self.install(project)
        self.assertEqual(self.calls(project), [self.expected_call(project)])
        self.assertTrue((project.prefix / project.target).is_file())
        self.assertTrue((project.prefix / 'libexec/darling/usr/share/setcap-tail.txt').is_file())
        self.assertTrue(project.marker.is_file())

    def test_every_nonempty_destdir_skips_even_false_like_or_adversarial_text(self):
        project = self.configure()
        values = ('0', 'OFF', 'FALSE', 'NO', 'IGNORE', 'NOTFOUND',
                  str(self.root / 'spaced stage'),
                  str(self.root / 'quote"; $cash ${UNSET} $(touch NEVER) `touch NEVER` \\ stage'),
                  str(self.root / 'stage\nwith newline'))
        for value in values:
            with self.subTest(destdir=value):
                project.marker.unlink(missing_ok=True)
                self.install(project, destdir=value)
                self.assertEqual(self.calls(project), [])
                self.assertTrue(project.marker.is_file())
        self.assertFalse((self.root / 'NEVER').exists())

    def test_live_command_prefix_path_and_capabilities_are_literal_arguments(self):
        prefix = self.root / 'prefix " ; $cash ${UNSET} $(touch NEVER) `touch NEVER`'
        target = 'path with "quotes"; $cash ${UNSET} \\ backslash\nand newline'
        caps = 'cap_sys_admin+ep; literal "cap" $cash ${UNSET} $(touch NEVER)'
        project = self.configure(callback_prefix=prefix, target=target, caps=caps,
                                 tool_name='record "setcap"; $cash ${UNSET}')
        self.install(project)
        self.assertEqual(self.calls(project), [self.expected_call(project)])
        self.assertTrue(project.marker.is_file())
        self.assertFalse((self.root / 'NEVER').exists())

    def test_explicit_empty_destdir_keeps_live_callback(self):
        project = self.configure()
        self.install(project, destdir='')
        self.assertEqual(self.calls(project), [self.expected_call(project)])

    def test_callback_failure_keeps_warning_and_continues(self):
        project = self.configure()
        result = self.install(project, result_code=23)
        self.assertEqual(self.calls(project), [self.expected_call(project)])
        self.assertIn('setcap failed (23)', result.stdout)
        self.assertTrue(project.marker.is_file())

    def test_missing_live_tool_warns_but_staging_never_invokes_it(self):
        project = self.configure(missing_tool=True)
        staged = self.install(project, destdir=self.root / 'stage')
        self.assertNotIn('setcap failed', staged.stdout)
        self.assertTrue(project.marker.is_file())
        result = self.install(project)
        self.assertIn('setcap failed', result.stdout)
        self.assertTrue(project.marker.is_file())
        self.assertEqual(self.calls(project), [])

    def test_component_selection_preserves_callback_assignment(self):
        project = self.configure()
        self.install(project, component='core')
        self.assertEqual(self.calls(project), [])
        self.assertFalse(project.marker.exists())
        self.install(project, component='cli_gui_common')
        self.assertEqual(self.calls(project), [self.expected_call(project)])
        self.assertTrue(project.marker.is_file())

    def test_destdir_decision_is_made_at_install_time(self):
        project = self.configure(configure_destdir=self.root / 'configuration stage')
        self.install(project)
        self.assertEqual(self.calls(project), [self.expected_call(project)])
        project.log.unlink()
        self.install(project, destdir=self.root / 'actual stage')
        self.assertEqual(self.calls(project), [])
        self.assertTrue(project.marker.is_file())


if __name__ == '__main__':
    unittest.main()
