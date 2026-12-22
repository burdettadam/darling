#!/usr/bin/env python3
"""Verify a selected disk parser lane's actual joined VM receipt.

This verifies only the existing selected parser qualification. It neither
creates guest results nor grants production backing or sudo admission.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

CORPUS = runpy.run_path(str(Path(__file__).with_name('selected-corpus.py')))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(report, native_bytes, source, generation):
    require(isinstance(source, str) and re.fullmatch('[0-9a-f]{40}', source),
            'expected exact candidate source SHA')
    require(generation in ('a', 'b'), 'unknown selected disk generation')
    require(isinstance(report, dict) and report.get('status') == 'completed' and
            report.get('root_commit') == source and
            report.get('macho_initial_execution_qualified') is True and
            report.get('initial_macho_joined') is True,
            'selected VM did not complete and join the candidate execution')
    require(isinstance(native_bytes, bytes), 'expected native receipt bytes')
    try:
        native = json.loads(native_bytes)
        result = native['authority']['initial_macho']
        cases = result['cases']
    except (ValueError, TypeError, KeyError) as error:
        raise ValueError('missing or unreadable native initial Mach-O receipt') from error
    require(isinstance(result, dict) and
            result.get('disk_image_generation') == generation and
            result.get('disk_image_parser_qualified') is True,
            'selected parser generation or qualification differs')
    require(isinstance(cases, list) and len(cases) == 3 and
            all(isinstance(row, dict) for row in cases) and
            [row.get('name') for row in cases] == ['signed', 'unsigned', 'tampered'] and
            all(row.get('status') == 'completed' for row in cases),
            'selected signed and refusal cases were incomplete or out of order')
    require(all('disk_output' in row and row['disk_output'] is None for row in cases[1:]),
            'a refusal case emitted parser output or omitted its observation')
    output = cases[0].get('disk_output')
    require(isinstance(output, list) and all(isinstance(line, str) for line in output),
            'selected parser transcript missing or malformed')
    try:
        CORPUS['validate_transcript'](generation, [line.encode('ascii') for line in output])
    except (ValueError, UnicodeError) as error:
        raise ValueError('selected parser transcript differs from the authored generation') from error
    return {'generation': generation, 'source': source,
            'selected_disk_parser_qualified': True,
            'native_receipt_sha256': hashlib.sha256(native_bytes).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--source', required=True)
    parser.add_argument('--generation', choices=('a', 'b'), required=True)
    args = parser.parse_args()
    try:
        report = json.loads((args.work / 'report.json').read_bytes())
        native = (args.work / 'guest/native.json').read_bytes()
        print(json.dumps(verify(report, native, args.source, args.generation)))
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
