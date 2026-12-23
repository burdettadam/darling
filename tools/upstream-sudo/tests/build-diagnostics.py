#!/usr/bin/env python3
"""Synthetic long-log regressions for the actual CI diagnostic helper/framing."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / 'tools/upstream-sudo/build-diagnostics.py'
render = runpy.run_path(str(HELPER))['render_build_diagnostics']


class BuildDiagnostics(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / 'build.log'

    def long_log(self, changed):
        lines = [('progress %d ' % i + '.' * 120 + '\n').encode() for i in range(10000)]
        for number, value in changed.items():
            lines[number - 1] = value
        self.path.write_bytes(b''.join(lines))
        return self.path.read_bytes()

    def test_middle_compiler_linker_errors_and_merged_context(self):
        raw = self.long_log({
            4500: b'file.cpp:20:4: \x1b[31merror:\x1b[0m missing member\n',
            4502: b'other.cpp:9:2: fatal error: missing header\n',
            5500: b'/usr/bin/ld: file.o: undefined reference to `missing_symbol`\n',
            6000: b'ld: library not found for -lmissing\n',
            6500: b'input.s:11: Error: invalid instruction\n',
            9000: b'gmake[2]: *** [build.make:99: object.o] Error 1\n',
            9002: b'gmake[1]: *** [Makefile2:50: target/all] Error 2\n'})
        self.assertNotIn(b'missing member', raw[:32768] + raw[-32768:])
        result = render(self.path)
        for token in ['missing member', 'missing header', 'missing_symbol', '-lmissing', 'invalid instruction']:
            self.assertIn(token, result)
        self.assertEqual(result.count('[lines 4497-4506]'), 1)
        self.assertIn('[lines 8997-9006]', result)
        self.assertIn('Build wrapper context (secondary failure summaries):', result)
        self.assertLessEqual(len(result.encode()), 32768)

    def test_error_flood_and_multibyte_line_respect_byte_limit(self):
        changes = {i: ('file.cpp:%d:1: error: failure %d\n' % (i, i)).encode() for i in range(1000, 3000, 2)}
        changes[1001] = ('detail ' + '\u03bb' * 40000 + '\n').encode()
        self.long_log(changes)
        result = render(self.path)
        self.assertIn('failure 1000', result)
        self.assertIn('Compiler/linker matches: 1000; first 24 selected.', result)
        self.assertIn('[excerpt truncated at byte limit]', result)
        self.assertIn('Additional matches beyond these selections are omitted.', result)
        self.assertLessEqual(len(result.encode('utf-8')), 32768)

    def test_no_error_fallback_preserves_head_tail_and_wrapper(self):
        self.long_log({1: b'FIRST INPUT\n', 9000: b'gmake[1]: *** [Makefile2:50: target/all] Error 2\n',
                       10000: b'LAST INPUT\n'})
        result = render(self.path)
        self.assertIn('No compiler/linker error marker found; bounded fallback context:', result)
        self.assertIn('FIRST INPUT', result)
        self.assertIn('LAST INPUT', result)
        self.assertIn('middle input omitted', result)
        self.assertIn('Build wrapper context (secondary failure summaries):', result)
        self.assertIn('target/all] Error 2', result)
        self.assertLessEqual(len(result.encode()), 32768)

    def test_source_selectors_do_not_displace_real_build_errors(self):
        changes = {index: b'  195 | - (BOOL)decode:(id)value error:(NSError **)error;\n'
                   for index in range(200, 250)}
        changes.update({
            4500: b'CMake Error at CMakeLists.txt:20 (find_package):\n',
            4501: b'Could not find the requested package.\n',
            6000: b'FAILED: output.o\n',
            6001: b'compiler.cpp:20:4: error: missing declaration\n',
            8000: b'Killed\n',
            9500: b'ninja: build stopped: subcommand failed.\n',
        })
        self.long_log(changes)
        result = render(self.path)
        self.assertIn('Compiler/linker matches: 3; first 3 selected.', result)
        self.assertIn('Build wrapper matches: 2; first 2 selected.', result)
        self.assertIn('CMake Error', result)
        self.assertIn('missing declaration', result)
        self.assertIn('Killed', result)
        self.assertNotIn('NSError', result)
        self.assertLessEqual(len(result.encode()), 32768)

    def test_sudo_build_failure_uses_shared_renderer_and_preserves_status(self):
        raw = self.long_log({
            4500: b'compiler.cpp:20:4: error: real middle failure\n',
            4501: b'::error::literal diagnostic data\n',
            9000: b'gmake[1]: *** [Makefile2:50: target/all] Error 2\n',
        })
        recipe = ROOT / 'tools/upstream-sudo'
        script = (recipe / 'build-integration.sh').read_text()
        function = script.split('run_logged() {', 1)[1].split(
            '\n# Only the source worker', 1)[0]
        logs = self.path.parent / 'logs'
        logs.mkdir()
        env = dict(os.environ, recipe=str(recipe), work=str(self.path.parent),
                   INPUT_LOG=str(self.path))
        env.pop('mode', None)  # The independently exercised logger must be safe without CI setup.
        body = 'set -euo pipefail\nrun_logged() {' + function + (
            "\nrun_logged darling-build bash -c 'cat \"$INPUT_LOG\"; exit 17'\n")
        outcome = subprocess.run(['bash', '-c', body], env=env,
                                 capture_output=True, timeout=15)
        self.assertEqual(outcome.returncode, 17, outcome.stderr)
        stdout = outcome.stdout.decode()
        self.assertIn('real middle failure', stdout)
        self.assertRegex(stdout, r'CI_FULL_PHASE mode=baseline phase=darling-build seconds=\d+ status=17')
        self.assertEqual((logs / 'darling-build.log').read_bytes(), raw)
        lines = stdout.splitlines()
        start = next(i for i, line in enumerate(lines) if line.startswith('::stop-commands::'))
        token = lines[start].split('::')[-1]
        self.assertRegex(token, r'^[0-9a-f]{32}$')
        end = lines.index('::' + token + '::', start + 1)
        self.assertIn('::error::literal diagnostic data', '\n'.join(lines[start:end]))
        self.assertLessEqual(len('\n'.join(lines[start+1:end]).encode()), 32768)

        # Even an unavailable renderer must not turn the failing command into
        # a pass or overwrite its retained source log.
        env['recipe'] = str(self.path.parent / 'missing')
        failed = subprocess.run(['bash', '-c', body], env=env,
                                capture_output=True, timeout=15)
        self.assertEqual(failed.returncode, 17)
        self.assertIn(b'Diagnostic rendering failed', failed.stderr)
        self.assertEqual((logs / 'darling-build.log').read_bytes(), raw)

    def test_full_build_phase_reports_each_mode_without_masking_status(self):
        recipe = ROOT / 'tools/upstream-sudo'
        script = (recipe / 'build-integration.sh').read_text()
        function = script.split('run_logged() {', 1)[1].split(
            '\n# Only the source worker', 1)[0]
        (self.path.parent / 'logs').mkdir()
        body = 'set -euo pipefail\nrun_logged() {' + function + (
            '\nrun_logged setup-probe bash -c "printf fixture; exit 0"\n')
        for mode in ('baseline', 'prepared', 'lean-debug', 'cache-cold', 'cache-warm'):
            with self.subTest(mode=mode):
                env = dict(os.environ, recipe=str(recipe), work=str(self.path.parent), mode=mode)
                result = subprocess.run(['bash', '-c', body], env=env, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertRegex(result.stdout.decode(),
                    rf'CI_FULL_PHASE mode={mode} phase=setup-probe seconds=\d+ status=0')

    def test_full_setup_uses_an_explicit_apt_operation(self):
        work = self.path.parent
        workflow = (ROOT / '.github/workflows/actions.yaml').read_text()
        step = workflow.split('      - name: Prepare the disposable source-build runner', 1)[1]
        body = textwrap.dedent(step.split('        run: |\n', 1)[1].split('\n      - name:', 1)[0])
        bindir = work / 'bin'
        bindir.mkdir()
        recipe = work / 'tools/upstream-sudo'
        recipe.mkdir(parents=True)
        for name, content in {
            'df': 'printf "Filesystem 1024-blocks Used Available Capacity Mounted on\\nrunner 200000000 1 150000000 1%% /\\n"',
            'sudo': 'printf "%s\\n" "$*" >>"$TRACE"',
            'git': 'test "$*" = "lfs install --local"',
        }.items():
            path = bindir / name
            path.write_text('#!/bin/bash\nset -euo pipefail\n' + content + '\n')
            path.chmod(0o700)
        (recipe / 'ci-host-apt.sh').write_text(
            'ci_host_apt_fetch() { test "$*" = update; printf "fetch %s\\n" "$*" >>"$TRACE"; }\n'
            'ci_host_apt_install() { test "$3" = install; printf "install %s\\n" "$*" >>"$TRACE"; }\n')
        for mode in ('baseline', 'prepared', 'lean-debug', 'cache-cold', 'cache-warm'):
            with self.subTest(mode=mode):
                trace = work / 'trace'
                trace.write_text('')
                env = dict(os.environ, PATH=str(bindir) + ':' + os.environ['PATH'],
                    CI_FULL_SPEED_MODE=mode, RUNNER_TEMP=str(work), GITHUB_WORKSPACE=str(work),
                    GITHUB_ENV=str(work / 'env'), TRACE=str(trace))
                result = subprocess.run(['bash', '-c', body], env=env, cwd=work,
                                        capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = '-n apt-get install -y --no-install-recommends clang' if mode == 'baseline' else (
                    'install -y --no-install-recommends install clang')
                self.assertIn(expected, trace.read_text())
                self.assertIn(f'CI_FULL_SETUP mode={mode}', result.stdout.decode())
                if mode.startswith('cache-'):
                    self.assertIn('ccache', trace.read_text())
                    cache_work = work / 'sudo-replacement-cache'
                    (cache_work / 'logs').rmdir()
                    (cache_work / 'results').rmdir()
                    cache_work.rmdir()

    def test_prepared_full_build_uses_exact_control_and_host_packages(self):
        work = self.path.parent
        (work / 'dependencies').mkdir()
        recipe = work / 'recipe'
        recipe.mkdir()
        source = work / 'source'
        (source / 'debian').mkdir(parents=True)
        (source / 'debian/control').write_text('fixture')
        (recipe / 'ci-host-apt.sh').write_text(
            'ci_host_apt_install() { printf "%s\\n" "$*" >>"$TRACE"; }\n')
        script = (ROOT / 'tools/upstream-sudo/build-integration.sh').read_text()
        function = script.split('install_build_dependencies() (', 1)[1].split(
            '\ninstall_build_dependencies &', 1)[0]
        body = ('set -euo pipefail\n'
                'run_logged() { shift; "$@"; }\n'
                'sudo() { printf "%s\\n" "$*" >>"$TRACE"; }\n'
                'dpkg-checkbuilddeps() { test "$1" = "$DARLING_SRC/debian/control"; printf "verified %s\\n" "$1" >>"$TRACE"; }\n'
                'install_build_dependencies() (' + function + '\ninstall_build_dependencies\n')
        for mode in ('baseline', 'prepared', 'lean-debug', 'cache-cold', 'cache-warm'):
            with self.subTest(mode=mode):
                trace = work / 'trace'
                trace.write_text('')
                env = dict(os.environ, work=str(work), recipe=str(recipe),
                    DARLING_SRC=str(source), mode=mode, TRACE=str(trace))
                result = subprocess.run(['bash', '-c', body], env=env, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                content = trace.read_text()
                self.assertIn('install -y --no-install-recommends --no-remove', content if mode == 'baseline' else
                              content.replace('-y --no-install-recommends --no-remove install', 'install -y --no-install-recommends --no-remove'))
                if mode != 'baseline':
                    self.assertIn(f'build-dep {source}/', content)
                    self.assertIn(f'verified {source}/debian/control', content)
                    self.assertIn('-y --no-install-recommends --no-remove install binutils-m68k-linux-gnu', content)
                else:
                    self.assertIn('mk-build-deps -i -r', content)
                self.assertIn('libopenblas0-pthread liblapacke libyuv0', content)

    def test_actual_workflow_prints_error_windows_with_stop_commands(self):
        temporary = Path(self.temporary.name)
        core = temporary / 'initial-macho-core-build'
        core.mkdir()
        self.long_log({4500: b'file.cpp:20:4: error: middle compile failure\n',
                       4501: b'::error::this must remain diagnostic data\n'})
        self.path.rename(core / 'build.log')
        workflow = (ROOT / '.github/workflows/managed-exec-validation.yaml').read_text()
        block = workflow.split('      - name: Preserve bounded diagnostics and qualification limits', 1)[1]
        block = block.split("python3 -I -B - <<'PY'\n", 1)[1].split('\n          PY', 1)[0]
        code = textwrap.dedent(block)
        env = dict(os.environ, RUNNER_TEMP=str(temporary), GITHUB_WORKSPACE=str(ROOT),
                   GITHUB_RUN_ID='1', GITHUB_RUN_ATTEMPT='1', GITHUB_SHA='0' * 40,
                   GITHUB_STEP_SUMMARY=str(temporary / 'summary.md'), CORE_OUTCOME='failure')
        completed = subprocess.run([sys.executable, '-I', '-B', '-c', code], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        output = completed.stdout.decode()
        self.assertIn('middle compile failure', output)
        group = output.split('::group::initial-macho-core-build/build.log error windows\n', 1)[1].split('::endgroup::', 1)[0]
        lines = group.splitlines()
        self.assertTrue(lines[0].startswith('::stop-commands::'))
        token = lines[0][len('::stop-commands::'):]
        self.assertRegex(token, r'^[0-9a-f]{32}$')
        self.assertEqual(lines[-1], '::' + token + '::')
        body = '\n'.join(lines[1:-1])
        self.assertIn('middle compile failure', body)
        self.assertIn('::error::this must remain diagnostic data', body)
        self.assertLessEqual(len(body.encode()), 32768)


if __name__ == '__main__':
    unittest.main()
