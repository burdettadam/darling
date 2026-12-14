#!/usr/bin/env python3
"""Read the managed-exec returning diagnostic. This never qualifies a guest run."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('returning_log_helpers', HERE.parent / 'initial-macho/recover.py')
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)
c = recovery.c
GROUP = 'Complete returning initial Mach-O result'
RESULT_LIMIT = 48 * 1024
NATIVE_LIMIT = 2 * 1024**2


class DiagnosticError(ValueError):
    """Only fixed diagnostic messages may be shown to the operator."""


def require(condition, message):
    if not condition:
        raise DiagnosticError(message)


def diagnostic_lines(raw):
    # The runner consumes stop-commands markers. Direct logger output still
    # contains the pair. Never splice lines across missing or repeated groups.
    lines = recovery.helper.transport_log(raw).splitlines()
    starts = [i for i, line in enumerate(lines) if line in ('::group::' + GROUP, '##[group]' + GROUP)]
    require(len(starts) == 1, 'expected exactly one complete returning diagnostic group')
    start = starts[0] + 1
    group = []
    for line in lines[start:start + 5]:
        if line in ('::endgroup::', '##[endgroup]'):
            break
        group.append(line)
    else:
        raise DiagnosticError('returning diagnostic group is incomplete or too long')
    if group and group[0].startswith('::stop-commands::'):
        match = re.fullmatch(r'::stop-commands::([0-9a-f]{32})', group[0])
        require(match and group[-1] == '::' + match[1] + '::', 'returning diagnostic markers differ')
        group = group[1:-1]
    require(len(group) in (1, 2) and len(group[0]) <= 8192, 'unexpected returning diagnostic header')
    header = json.loads(group[0], object_pairs_hook=c.unique_object)
    require(isinstance(header, dict), 'invalid returning diagnostic header')
    require('full_initial_result_unavailable' not in header, 'workflow could not export the returning result')
    require(len(group) == 2 and len(group[1]) < RESULT_LIMIT, 'missing or oversized returning result')
    return header, (group[1] + '\n').encode('ascii')


def returning_marker(row):
    # A rejected record can leave the actor one marker ahead of the saved
    # output. A late teardown failure can leave only the output itself.
    diagnostics = row.get('actor_diagnostics', {})
    if not isinstance(diagnostics, dict):
        return None, None
    if 'last_returning_marker' in diagnostics:
        marker = diagnostics['last_returning_marker']
        if marker in c.RETURNING_MARKERS.values():
            return marker, 'actor'
        return None, None
    output = row.get('replacement_output')
    if isinstance(output, list) and output and tuple(output) == c.RETURNING_EXEC_OUTPUT[:len(output)]:
        return c.RETURNING_MARKERS[output[-1]], 'replacement_output'
    return None, None


def read_result(raw, native=None):
    header, payload = diagnostic_lines(raw)
    result = c.canonical_object(payload)
    report = {'bytes': header.get('native_report_bytes'), 'sha256': header.get('native_report_sha256')}
    c.validate_reference(report, NATIVE_LIMIT)
    require(report['bytes'] > 0 and type(header.get('format')) is int and
            type(header.get('initial_result_bytes')) is int and header == {
                'format': 1, 'scope': 'diagnostic-only', 'json_path': ['authority', 'initial_macho'],
                'native_report_bytes': report['bytes'], 'native_report_sha256': report['sha256'],
                'initial_result_bytes': len(payload), 'initial_result_sha256': c.reference(payload)['sha256']},
            'returning result differs from its diagnostic header')
    if native is not None:
        require(c.reference(native) == report, 'native report differs from its diagnostic header')
        document = json.loads(native, object_pairs_hook=c.unique_object)
        require(isinstance(document, dict), 'expected a native report object')
        authority = document.get('authority')
        require(isinstance(authority, dict) and c.encoded(authority.get('initial_macho')) == payload,
                'native report contains a different initial result')

    cases = result.get('cases')
    names = (*c.CASES, c.REPLACEMENT_CASE, c.RETURNING_EXEC_CASE)
    require(type(result.get('format')) is int and result['format'] == 15 and
            type(result.get('case_count')) is int and result['case_count'] == len(names) and
            isinstance(cases, list) and len(cases) == len(names) and
            all(isinstance(row, dict) and row.get('name') == name for name, row in zip(names, cases)),
            'expected the five returning format-15 cases in order')
    require(result.get('status') in ('failed', 'completed') and
            all(row.get('status') in ('failed', 'completed') for row in cases),
            'unexpected returning diagnostic status')
    returning = cases[-1]
    marker, source = returning_marker(returning)
    retirement = ('all_children_reaped', 'namespace_retired', 'prefix_fixture_removed', 'root_fixture_removed')
    return payload, {'scope': 'diagnostic-only', 'native_report_matched': native is not None,
                     'initial_result': c.reference(payload), 'reported_status': result['status'],
                     'reported_last_marker': marker, 'marker_source': source,
                     'case_errors': [row['name'] for row in cases if 'error' in row],
                     'cleanup_errors': [row['name'] for row in cases if 'cleanup_error' in row],
                     'returning_retirement': {key: returning[key] if type(returning.get(key)) is bool else None
                                              for key in retirement},
                     'case_status': {row['name']: row['status'] for row in cases}}


def bounded_read(path, limit):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, 'diagnostic input exceeds its bound')
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-log', type=Path, required=True)
    parser.add_argument('--native-report', type=Path)
    parser.add_argument('--output', type=Path, help='preserve exact result bytes in a new private file')
    args = parser.parse_args()
    raw = bounded_read(args.raw_log, 128 * 1024**2)
    native = bounded_read(args.native_report, NATIVE_LIMIT) if args.native_report else None
    payload, summary = read_result(raw, native)
    if args.output:
        with open(args.output, 'xb', opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            stream.write(payload)
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except DiagnosticError as error:
        print('Returning diagnostic unavailable, ' + str(error), file=sys.stderr)
        raise SystemExit(1)
    except (ValueError, OSError, RecursionError, TypeError) as error:
        # Untrusted payloads, paths and parser excerpts stay out of the summary.
        print('Returning diagnostic unavailable (' + type(error).__name__ + ')', file=sys.stderr)
        raise SystemExit(1)
