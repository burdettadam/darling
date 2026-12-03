#!/usr/bin/env python3
"""Supply an actual ordinary published generation to Process integration controls."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location('process_generation_fixture', root / 'tests/image-generation.py')
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
fixture = publication.ImageGeneration('runTest')
fixture.setUp()
try:
    receipt, generation, _ = fixture.publish()
    before = publication.snapshot(generation)
    with tempfile.TemporaryDirectory(prefix='process-filesystem-') as work:
        result = subprocess.run([sys.argv[1], work, str(generation), receipt['generation_id']], timeout=65)
    if publication.snapshot(generation) != before:
        raise RuntimeError('Published input changed during Process controls')
    raise SystemExit(result.returncode)
finally:
    fixture.doCleanups()
