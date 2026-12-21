#!/usr/bin/env python3
"""Small, deterministic, generation-distinct images for the selected VM.

Uses the same independently authored format constructors as the guest
qualification. The declared expected rows do not come from a parser.
No runtime or authority admission is performed here.
"""
import hashlib
from pathlib import Path
import runpy

FORMAT = runpy.run_path(str(Path(__file__).with_name('qualify-partitions.py')))
SECTOR = 512
SECTORS = 256
ROOT = 'data/selected-disk'
PARSE_REJECTION = b'Guest partition snapshot was rejected\n'


def cases(generation):
    if generation not in ('a', 'b'):
        raise ValueError('unknown disk fixture generation')
    label = 'Selected ' + generation.upper()
    gpt_entries = [(0, 64, 16, FORMAT['HFS'], label),
                   (4, 128, 16, FORMAT['APFS'], 'Data')]
    apm_entries = [(1, 63, b'Apple', b'Apple_partition_map'),
                   (64, 64, label.encode('ascii'), b'Apple_HFS'),
                   (128, 128, b'Free', b'Apple_Free')]
    return {
        ROOT + '-gpt.img': (
            FORMAT['gpt_bytes'](gpt_entries, sectors=SECTORS),
            [(64*SECTOR, 16*SECTOR, 'Apple_HFS', label),
             (128*SECTOR, 16*SECTOR, 'Apple_APFS', 'Data')]),
        ROOT + '-apm.img': (
            FORMAT['apm_bytes'](sectors=SECTORS, partitions=apm_entries),
            [(SECTOR, 63*SECTOR, 'Apple_partition_map', 'Apple'),
             (64*SECTOR, 64*SECTOR, 'Apple_HFS', label),
             (128*SECTOR, 128*SECTOR, 'Apple_Free', 'Free')]),
        ROOT + '-invalid.img': (
            FORMAT['gpt_bytes'](gpt_entries, sectors=SECTORS, corrupt=True),
            None),
    }


def expected_stdout(rows):
    if rows is None:
        return b''
    return ''.join(f'{offset}\t{size}\t{kind.encode().hex()}\t{name.encode().hex()}\n'
                   for offset, size, kind, name in rows).encode('ascii')


def declarations(generation):
    return {path: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                   'returncode': 1 if rows is None else 0,
                   'stdout': expected_stdout(rows),
                   'stderr': PARSE_REJECTION if rows is None else b''}
            for path, (raw, rows) in cases(generation).items()}


def validate_result(generation, path, returncode, stdout, stderr):
    wanted = declarations(generation).get(path)
    if wanted is None or (returncode, stdout, stderr) != (
            wanted['returncode'], wanted['stdout'], wanted['stderr']):
        raise ValueError('selected disk parser output differs from authored fixture')
