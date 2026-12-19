"""Local tests for development-only CMake artifact and Ninja timing diagnostics."""
import importlib.util
import hashlib
import shutil
from pathlib import Path
import tempfile
import time
import os
import subprocess
import textwrap
import unittest

spec = importlib.util.spec_from_file_location('ci_target_closure', Path(__file__).with_name('ci-target-closure.py'))
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


class GraphTests(unittest.TestCase):
    def test_targeted_icu_tuning_checks_last_optimization_flag(self):
        rows = [{'file': 'icu.cpp', 'command': 'clang++ -O3 -O1 -o CMakeFiles/icucore.dir/icu.cpp.o'},
                {'file': 'other.cpp', 'command': 'clang++ -O3 -o CMakeFiles/other.dir/other.cpp.o'}]
        self.assertEqual(api.verify_icu_tuning(rows, '1'), 1)
        with self.assertRaises(ValueError):
            api.verify_icu_tuning(rows, '2')
        with self.assertRaises(ValueError):
            api.verify_icu_tuning(rows[1:], '1')

    def test_icu_experiment_matrix_is_cold_and_feedback_only(self):
        import json
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        marker = "contains(github.event.head_commit.message, '[ci icu-tuning]') && '"
        arms = json.loads(workflow.split(marker, 1)[1].split("'", 1)[0])
        self.assertEqual([a['tuning'] for a in arms], ['baseline', 'icu-o1', 'icu-o2'])
        self.assertTrue(all(a['scope'] == 'benchmark' and a['variant'] == 'full' for a in arms))
        self.assertNotIn('ci-icu-tuning', (root / '.github/workflows/managed-exec-validation.yaml').read_text())
        self.assertIn('target_compile_options(icucore PRIVATE',
                      (root / 'tools/upstream-sudo/ci-icu-tuning.cmake').read_text())

    def test_install_candidates_use_exact_producer_ids_and_paths(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reply = root / 'reply'
            reply.mkdir()
            records = {'a': {'id': 'a', 'name': 'darling-coredump'},
                       'b': {'id': 'b', 'name': 'generated-tool'},
                       'c': {'id': 'c', 'name': 'optional-tool'}}
            model = {'configurations': [{'targets': list(records.values()),
                                        'directories': [{'jsonFile': 'dir.json'}]}]}
            details = {'a': {}, 'b': {'artifacts': [{'path': 'bin/generated-tool'}]}, 'c': {}}
            rules = [{'type': 'target', 'targetId': 'a', 'targetIndex': 0},
                     {'type': 'target', 'targetId': 'c', 'targetIndex': 2, 'isOptional': True},
                     {'type': 'target', 'targetId': 'c', 'targetIndex': 1},
                     {'type': 'file', 'paths': [{'from': str(root / 'bin/generated-tool'), 'to': 'tool'}]},
                     {'type': 'file', 'paths': ['bin/optional-tool']},
                     {'type': 'script'}]
            (reply / 'dir.json').write_text(json.dumps({'installers': rules}))
            self.assertEqual(api.install_target_candidates(model, reply, records, details, root),
                             {'darling-coredump', 'generated-tool'})

    def test_warm_matrix_keeps_focused_build_out_of_qualification(self):
        import json
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        marker = "contains(github.event.head_commit.message, '[ci warm-cli]') && '"
        arms = json.loads(workflow.split(marker, 1)[1].split("'", 1)[0])
        self.assertEqual([(a['scope'], a['generator'], a['variant']) for a in arms],
                         [('sudo-pair', 'make', 'full'), ('sudo-pair', 'ninja', 'full'),
                          ('sudo-pair', 'ninja', 'focused')])
        self.assertIn("assert scope == 'sudo-pair'", workflow)
        self.assertIn("matrix.scope == '' && steps.build.outputs.save", workflow)
        self.assertNotIn('DARLING_SKIP_UNITS', (root / '.github/workflows/managed-exec-validation.yaml').read_text())

    def test_cold_direct_bootstraps_portable_cache_only_for_normal_full_build(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        step = workflow.split('      - name: Record compiler cache restore result', 1)[1]
        script = textwrap.dedent(step.split('        run: |\n', 1)[1].split('\n      - name:', 1)[0])
        prefix = 'burdettie-cli-objects-v1-' + 'a' * 64 + '-'
        base = dict(CACHE_MODE='direct', MATCHED_KEY='', CACHE_PRIMARY_KEY='direct-key',
                    PREPROCESSED_PREFIX=prefix, BUILD_SCOPE='build', BUILD_VARIANT='full',
                    CACHE_REPLAY='false', PARALLEL_TUNE='false', REFRESH_PORTABLE='false', CLOSURE_STAGE='false', GITHUB_RUN_ID='42',
                    GITHUB_RUN_ATTEMPT='2')
        cases = [({}, True), ({'BUILD_SCOPE': 'sudo-pair'}, True),
                 ({'MATCHED_KEY': prefix + '1-1'}, False),
                 ({'MATCHED_KEY': 'direct-key'}, False),
                 ({'CACHE_REPLAY': 'true'}, False), ({'PARALLEL_TUNE': 'true'}, False),
                 ({'CACHE_MODE': 'preprocessed'}, False), ({'BUILD_SCOPE': 'loader'}, False),
                 ({'BUILD_VARIANT': 'focused'}, False), ({'CLOSURE_STAGE': 'true'}, False)]
        for overrides, bootstrap in cases:
            with self.subTest(overrides=overrides), tempfile.TemporaryDirectory() as directory:
                tmp = Path(directory)
                (tmp / 'compiler-cache-start').write_text('0')
                output, exported = tmp / 'output', tmp / 'env'
                output.touch()
                exported.touch()
                env = dict(os.environ, **base)
                env.update(overrides, RUNNER_TEMP=directory,
                           GITHUB_OUTPUT=str(output), GITHUB_ENV=str(exported))
                subprocess.run(['bash', '-c', script], env=env, check=True, capture_output=True)
                self.assertIn('save-key=' + (prefix + '42-2' if bootstrap else 'direct-key'),
                              output.read_text().splitlines())
                self.assertEqual(exported.read_text(), 'CACHE_MODE=preprocessed\n' if bootstrap else '')

    def test_portable_refresh_preserves_exact_revision_and_benchmark_modes(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        step = workflow.split('      - name: Record compiler cache restore result', 1)[1]
        script = textwrap.dedent(step.split('        run: |\n', 1)[1].split('\n      - name:', 1)[0])
        prefix = 'burdettie-cli-objects-v1-' + 'a' * 64 + '-'
        now = int(time.time())
        cases = [(None, {}, True), (str(now - 700000), {}, True),
                 (str(now), {}, False), ('invalid', {}, True),
                 (str(now + 1000), {}, True),
                 (None, {'MATCHED_KEY': 'direct-key'}, False),
                 (None, {'REFRESH_PORTABLE': 'false'}, False),
                 (None, {'CACHE_REPLAY': 'true'}, False),
                 (None, {'PARALLEL_TUNE': 'true'}, False),
                 (None, {'BUILD_SCOPE': 'loader'}, False),
                 (None, {'BUILD_VARIANT': 'focused'}, False),
                 (None, {'CLOSURE_STAGE': 'true'}, False)]
        for stamp, overrides, refresh in cases:
            with self.subTest(stamp=stamp, overrides=overrides), tempfile.TemporaryDirectory() as directory:
                tmp = Path(directory)
                objects = tmp / 'cached-cli-objects'
                objects.mkdir()
                if stamp is not None:
                    (objects / 'portable-seed-created').write_text(stamp)
                (tmp / 'compiler-cache-start').write_text('0')
                output, exported = tmp / 'output', tmp / 'env'
                output.touch()
                exported.touch()
                env = dict(os.environ, CACHE_MODE='direct', MATCHED_KEY=prefix + '1-1',
                           CACHE_PRIMARY_KEY='direct-key', PREPROCESSED_PREFIX=prefix,
                           BUILD_SCOPE='build', BUILD_VARIANT='full', CACHE_REPLAY='false',
                           PARALLEL_TUNE='false', REFRESH_PORTABLE='true', CLOSURE_STAGE='false', GITHUB_RUN_ID='42',
                           GITHUB_RUN_ATTEMPT='2', RUNNER_TEMP=directory,
                           GITHUB_OUTPUT=str(output), GITHUB_ENV=str(exported))
                env.update(overrides)
                subprocess.run(['bash', '-c', script], env=env, check=True, capture_output=True)
                self.assertIn('save-key=' + (prefix + '42-2' if refresh else 'direct-key'),
                              output.read_text().splitlines())
                self.assertEqual(exported.read_text(), 'CACHE_MODE=preprocessed\nPORTABLE_REFRESHED=true\n' if refresh else '')

    def test_closure_staging_and_profile_matrix_are_development_only(self):
        import json
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        marker = "contains(github.event.head_commit.message, '[ci optimization-batch]') && '"
        arms = json.loads(workflow.split(marker, 1)[1].split("'", 1)[0])
        self.assertEqual([(a['scope'], a['source_variant']) for a in arms],
                         [('sudo-pair', 'closure-stage'), ('dependencies', 'priority'),
                          ('profile', 'compile-profile')])
        script = (root / 'tools/upstream-sudo/ci-closure-stage.sh').read_text()
        self.assertIn('source /src/tools/upstream-sudo/ci-closure-stage.sh', workflow)
        self.assertIn('Candidate CLI installation or startup inspection: incomplete', script)
        self.assertIn('Residual full build seconds:', script)
        self.assertIn("env.CLOSURE_STAGE != 'true'", workflow)
        self.assertIn("receipt['replacement_qualified'] is False", workflow)
        self.assertNotIn('CLOSURE_STAGE', (root / '.github/workflows/managed-exec-validation.yaml').read_text())
        marker = "contains(github.event.head_commit.message, '[ci image-restore]') && '"
        arms = json.loads(workflow.split(marker, 1)[1].split("'", 1)[0])
        self.assertEqual([arm['source_variant'] for arm in arms], ['image-export', 'image-restore-only'])
        self.assertIn("cache-to: ${{ (matrix.source_variant == 'image-export'", workflow)

    def test_lfs_seed_verifies_real_object_bytes(self):
        root = Path(__file__).resolve().parent
        spec = importlib.util.spec_from_file_location('ci_lfs', root / 'ci-lfs-objects.py')
        lfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lfs)
        with tempfile.TemporaryDirectory() as directory:
            objects = Path(directory) / 'objects'
            objects.mkdir()
            self.assertEqual(lfs.verify(objects), (0, 0))
            data = b'actual LFS content'
            oid = hashlib.sha256(data).hexdigest()
            blob = objects / oid[:2] / oid[2:4] / oid
            blob.parent.mkdir(parents=True)
            blob.write_bytes(data)
            self.assertEqual(lfs.verify(objects), (1, len(data)))
            blob.write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                lfs.verify(objects)
            blob.unlink()
            blob.symlink_to('/dev/null')
            with self.assertRaisesRegex(ValueError, 'Symlink'):
                lfs.verify(objects)

    @unittest.skipUnless(shutil.which('cmake') and shutil.which('ninja'), 'CMake/Ninja not installed')
    def test_link_pool_survives_dependency_global_override(self):
        helper = Path(__file__).resolve().with_name('ci-link-pool.cmake')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'CMakeLists.txt').write_text(
                'cmake_minimum_required(VERSION 3.24)\nproject(test C)\n'
                'set_property(GLOBAL PROPERTY JOB_POOLS dependency_pool=1)\n'
                'add_executable(test main.c)\n')
            (root / 'main.c').write_text('int main(void) { return 0; }\n')
            build = root / 'build'
            subprocess.run(['cmake', '-S', str(root), '-B', str(build), '-G', 'Ninja',
                            '-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES=' + str(helper),
                            '-DBURDETTIE_CI_LINK_JOBS=2', '-DCMAKE_JOB_POOL_LINK=ci_link'],
                           check=True, capture_output=True)
            pools = (build / 'CMakeFiles/rules.ninja').read_text()
            self.assertIn('pool dependency_pool', pools)
            self.assertIn('pool ci_link', pools)
            self.assertIn('pool = ci_link', (build / 'build.ninja').read_text())
            subprocess.run(['cmake', '--build', str(build)], check=True, capture_output=True)

    def test_validated_overlap_is_default_only_for_ordinary_uncached_checkout(self):
        root = Path(__file__).resolve().parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        dispatch = workflow.split('      overlap_checkout:', 1)[1].split('      git_seed:', 1)[0]
        self.assertIn('default: true', dispatch)
        env = next(line for line in workflow.splitlines() if 'OVERLAP_CHECKOUT:' in line)
        self.assertIn('!inputs.git_seed && !inputs.lfs_cache', env)
        self.assertIn("matrix.source_variant == 'overlap'", env)
        for marker in ('source-cache', 'source-tune', 'parallel-cli', 'cache-replay', 'closure-cli'):
            self.assertIn("!contains(github.event.head_commit.message, '[ci " + marker + "]')", env)

    def test_checkout_overlap_reports_failure_without_hiding_status(self):
        helper = Path(__file__).resolve().with_name('ci-overlap-checkout.sh')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / 'tools/upstream-sudo'
            tools.mkdir(parents=True)
            (root / 'tools/configure-submodule-remotes.py').write_text('pass\n')
            script = tools / 'ci-checkout-submodules.sh'
            for rc in (0, 7):
                with self.subTest(rc=rc):
                    state = root / str(rc)
                    state.mkdir()
                    (state / 'start').touch()
                    script.write_text('test "$GIT_LFS_SKIP_SMUDGE" = 1 || exit 9\n'
                                      'test "$1" = 6 || exit 10\n' + f'exit {rc}\n')
                    result = subprocess.run(['bash', str(helper), str(state), '6'], cwd=root)
                    self.assertEqual(result.returncode, rc)
                    self.assertEqual((state / 'status').read_text().strip(), str(rc))
                    self.assertTrue((state / 'seconds').read_text().strip().isdigit())

    def test_exact_artifact_candidates_keep_ambiguity_and_missing(self):
        details = {'a': {'artifacts': [{'path': 'a/libpam.2.dylib'}]},
                   'b': {'artifacts': [{'path': 'b/libpam.2.dylib'}]},
                   'c': {'artifacts': [{'path': 'b/libpam.3.dylib'}]}}
        paths = ('usr/lib/libpam.2.dylib', 'usr/bin/unknown')
        self.assertEqual(api.artifact_candidates(details, paths),
                         {paths[0]: {'a', 'b'}, paths[1]: set()})
        self.assertEqual(api.reachable({'a': {'c'}, 'b': set(), 'c': {'a'}}, {'a', 'b'}),
                         {'a', 'b', 'c'})

    def test_leaf_membership_uses_path_boundaries(self):
        details = {'a': {'paths': {'source': 'src/external/curl/src'}},
                   'b': {'paths': {'source': 'src/external/curl-other'}},
                   'c': {'paths': {'source': 'src/external/curl'}}}
        self.assertEqual(api.leaf_candidates(details, {'curl': {'dir': 'src/external/curl', 'leaf': True}},
                                             {'a'}), {'curl': (2, 1)})

    def test_development_replay_and_runner_boundaries(self):
        root = Path(__file__).resolve().parents[2]
        cached = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        qualification = (root / '.github/workflows/managed-exec-validation.yaml').read_text()
        self.assertIn("runs-on: ubuntu-26.04", cached)
        self.assertIn("runs-on: ubuntu-26.04", qualification)
        self.assertIn('rm -rf -- /work/build /work/stage', cached)
        self.assertIn('ccache --zero-stats', cached)
        self.assertIn('cache-replay-stats', cached)
        self.assertIn('case "$BUILD_JOBS" in 4|6|8)', cached)
        self.assertIn('--feedback-target "$FEEDBACK_TARGET"', cached)
        self.assertNotIn('CACHE_REPLAY', qualification)
        self.assertNotIn('DARLING_SKIP_UNITS', qualification)
        self.assertIn('archive_options=(--download-cache "$previous_downloads")', qualification)
        readiness = 'bash tools/upstream-sudo/ci-kvm-ready.sh'
        self.assertEqual(qualification.count(readiness), 4)
        for section in ("Prepare dependencies and recursive sources in parallel",
                        "Run initial Mach-O and ordinary replacement cases in the fixed VM",
                        "Run independent visudo parser cases in a fresh fixed VM",
                        "Qualify related callers in independently initialized VMs"):
            block = qualification.split('- name: ' + section, 1)[1].split('\n      - name:', 1)[0]
            self.assertIn(readiness, block)
        self.assertNotIn('COMPILE_TUNING', qualification)
        self.assertNotIn('cli-lfs-cache', qualification)
        self.assertNotIn('cli-git-seed', qualification)
        self.assertNotIn('PARALLEL_TUNE', qualification)
        self.assertIn('for jobs in 4 6 8; do tune_arm "$jobs" 0; done', cached)
        self.assertIn('for pool in 1 2; do tune_arm "$winner" "$pool"; done', cached)
        arm = cached.split('            tune_arm() {', 1)[1].split('\n            }\n', 1)[0]
        self.assertIn('rm -rf -- /work/build /work/stage', arm)
        self.assertIn('ccache --zero-stats', arm)
        self.assertIn('configure_cli', arm)
        self.assertIn('cmake --build /work/build --parallel "$BUILD_JOBS"', arm)
        self.assertIn('cmake --install /work/build', arm)
        self.assertIn('delivery.py inspect-startup', arm)
        self.assertIn('ctest --test-dir /work/build', arm)
        self.assertIn('parallel-tune.tsv', arm)
        self.assertIn('tune_arm 4 0', cached)
        self.assertIn('ci-git-seed.py restore', cached)
        self.assertIn('ci-git-seed.py save', cached)
        self.assertIn('path: ${{ runner.temp }}/cli-git-seed', cached)

    def test_sudo_candidate_compile_targets_are_not_install_proof(self):
        names = ('mldr', 'system_loader', 'adhoc-sign', 'darlingserver', 'pam.2', 'libfoo', 'duplicate', 'duplicate')
        records = {str(i): {'name': name} for i, name in enumerate(names)}
        details = {str(i): {'artifacts': []} for i in range(len(names))}
        details['1']['artifacts'] = [{'path': 'src/dyld'}]
        details['5']['artifacts'] = [{'path': 'libfoo.dylib'}]
        details['6']['artifacts'] = [{'path': 'duplicate.dylib'}]
        self.assertEqual(api.sudo_candidate_targets(records, details,
            ['usr/lib/libfoo.dylib', 'usr/lib/duplicate.dylib', 'usr/lib/missing.dylib']),
            sorted(set(names[:6])))
        with self.assertRaisesRegex(ValueError, 'required sudo development target'):
            api.sudo_candidate_targets({k: v for k, v in records.items() if k != '0'}, details, [])
        details['1']['artifacts'] = []
        with self.assertRaisesRegex(ValueError, 'dyld artifact absent or ambiguous'):
            api.sudo_candidate_targets(records, details, [])

    def test_exact_feedback_targets(self):
        records = {'a': {'name': 'mldr'}, 'b': {'name': 'pam.2'},
                   'c': {'name': 'darlingserver'}, 'd': {'name': 'installer'}}
        for profile, name in api.FEEDBACK_TARGETS.items():
            self.assertEqual(api.feedback_target(records, profile), name)
        with self.assertRaisesRegex(ValueError, 'absent or ambiguous'):
            api.feedback_target({}, 'loader')
        with self.assertRaisesRegex(ValueError, 'absent or ambiguous'):
            api.feedback_target({**records, 'e': {'name': 'mldr'}}, 'loader')

    def test_ninja_v7_and_unknown_schema(self):
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / '.ninja_log'
            log.write_text('# ninja log v7\n0\t20\t0\tCMakeFiles/a.dir/a.o\t0123abcd\n')
            self.assertEqual(api.ninja_timings(log), {'a': [1, 20]})
            log.write_text('# ninja log v99\n')
            with self.assertRaisesRegex(ValueError, 'unsupported Ninja timing log'):
                api.ninja_timings(log)
            log.write_text('# ninja log v7\ntruncated\n')
            with self.assertRaisesRegex(ValueError, 'malformed Ninja timing row'):
                api.ninja_timings(log)

    def test_ninja_timing_deduplicates_multi_output_edges(self):
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / '.ninja_log'
            log.write_text('# ninja log v5\n0\t20\t0\tCMakeFiles/a.dir/a.o\th1\n'
                           '0\t20\t0\tCMakeFiles/a.dir/a.d\th1\n'
                           '5\t15\t0\tCMakeFiles/b.dir/b.o\th2\n')
            self.assertEqual(api.ninja_timings(log), {'a': [1, 20], 'b': [1, 10]})


if __name__ == '__main__':
    unittest.main()
