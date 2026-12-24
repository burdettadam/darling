#!/usr/bin/env python3
"""Registration, coverage, failure and skip checks for the shard runner."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

runner = Path(__file__).resolve().parent.parent / "ci-unittest-shards.py"
fixture = '''
import os
from pathlib import Path
import unittest

class Selected(unittest.TestCase):
    def record(self):
        with (Path(os.environ["CI_SHARD_MARKERS"]) / self._testMethodName).open("x") as result:
            result.write("ran")

    def test_a(self):
        self.record()

    def test_b(self):
        self.record()
        if os.environ["CI_SHARD_FAIL"] == "1":
            self.fail("deliberate failure")

    def test_c(self):
        self.record()

    def test_d(self):
        self.record()
        self.skipTest("deliberate skip")

    def test_e(self):
        self.record()

class Other(unittest.TestCase):
    def test_not_selected(self):
        self.fail("not selected")

if __name__ == "__main__":
    unittest.main(defaultTest="Selected")
'''
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    source = work / "fixture.py"
    source.write_text(fixture)
    for fail in ("0", "1"):
        markers = work / ("markers-" + fail)
        markers.mkdir()
        env = dict(os.environ, CI_SHARD_MARKERS=str(markers), CI_SHARD_FAIL=fail)
        result = subprocess.run([sys.executable, "-I", "-B", str(runner), str(source), "Selected"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                timeout=20, env=env, check=False)
        assert result.returncode == int(fail), result.stdout
        assert {path.name for path in markers.iterdir()} == {"test_a", "test_b", "test_c", "test_d", "test_e"}
        assert "methods=5 workers=2" in result.stdout
        assert "skipped=1" in result.stdout
        assert "not selected" not in result.stdout
        if fail == "1":
            assert "deliberate failure" in result.stdout
    # A broken original entrypoint that silently ignores supplied method
    # selectors cannot be reported as a successful shard.
    source.write_text(fixture.replace('unittest.main(defaultTest="Selected")',
                                      'unittest.main(argv=["fixture", "Selected.test_a"])'))
    markers = work / "wrong-membership"
    markers.mkdir()
    env = dict(os.environ, CI_SHARD_MARKERS=str(markers), CI_SHARD_FAIL="0")
    result = subprocess.run([sys.executable, "-I", "-B", str(runner), str(source), "Selected"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            timeout=20, env=env, check=False)
    assert result.returncode != 0, result.stdout
    assert "did not run its full membership" in result.stdout
print("Shard membership, skip, failure propagation and incomplete-run refusal passed")
