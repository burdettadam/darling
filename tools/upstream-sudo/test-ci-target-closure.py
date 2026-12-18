"""Local tests for development-only CMake artifact and Ninja timing diagnostics."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('ci_target_closure', Path(__file__).with_name('ci-target-closure.py'))
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


class GraphTests(unittest.TestCase):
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

    def test_ninja_timing_deduplicates_multi_output_edges(self):
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / '.ninja_log'
            log.write_text('# ninja log v5\n0\t20\t0\tCMakeFiles/a.dir/a.o\th1\n'
                           '0\t20\t0\tCMakeFiles/a.dir/a.d\th1\n'
                           '5\t15\t0\tCMakeFiles/b.dir/b.o\th2\n')
            self.assertEqual(api.ninja_timings(log), {'a': [1, 20], 'b': [1, 10]})


if __name__ == '__main__':
    unittest.main()
