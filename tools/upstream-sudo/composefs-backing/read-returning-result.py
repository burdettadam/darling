#!/usr/bin/env python3
"""Read the managed-exec returning diagnostic. This never qualifies a guest run."""
import argparse
import functools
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
SUMMARY_GROUP = 'Initial Mach-O case summaries'
NAMESPACE_LIMIT = 250 * 1024
RESULT_LIMIT = 48 * 1024
NATIVE_LIMIT = 2 * 1024**2


class DiagnosticError(ValueError):
    """Only fixed diagnostic messages may be shown to the operator."""


def require(condition, message):
    if not condition:
        raise DiagnosticError(message)


def diagnostic_group(lines, title, maximum):
    # Actions logs may omit the markers or mask both tokens. Only accept
    # the literal masked pair inside a runner-rendered group.
    starts = [i for i, line in enumerate(lines) if line in ('::group::' + title, '##[group]' + title)]
    require(len(starts) == 1, 'expected exactly one complete returning diagnostic group')
    start = starts[0] + 1
    group = []
    for line in lines[start:start + maximum + 3]:
        if line in ('::endgroup::', '##[endgroup]'):
            break
        group.append(line)
    else:
        raise DiagnosticError('returning diagnostic group is incomplete or too long')
    if group and group[0].startswith('::stop-commands::'):
        match = re.fullmatch(r'::stop-commands::([0-9a-f]{32})', group[0])
        masked = (lines[start - 1] == '##[group]' + title and line == '##[endgroup]' and
                  group[0] == '::stop-commands::***' and group[-1] == '::***::')
        require(masked or (match and group[-1] == '::' + match[1] + '::'),
                'returning diagnostic markers differ')
        group = group[1:-1]
    require(0 < len(group) <= maximum, 'unexpected returning diagnostic group length')
    return group


def namespace_refusal(lines, native):
    """Read only a complete failed report. Never recover cases from an excerpt."""
    title = re.compile(r'(?:##\[group\]|::group::)(composefs-vm-[0-9]+-[0-9]+/guest/native\.json '
                       r'\(([1-9][0-9]{0,4}) bytes\))')
    matches = [m for line in lines if (m := title.fullmatch(line))]
    require(len(matches) == 1, 'expected one native report')
    name, length = matches[0].groups()
    require(int(length) <= 65536, 'native report excerpt is truncated')
    rows = diagnostic_group(lines, name, 2)
    raw = (rows[0] + '\n').encode('ascii')
    require(not any(rows[1:]) and len(raw) == int(length) and (native is None or native == raw),
            'native report differs from its diagnostic group')
    report = c.canonical_object(raw)
    require(report.get('kind') == 'darling-composefs-authority-native' and report.get('status') == 'failed'
            and 'authority' not in report and isinstance(report.get('error'), str),
            'expected a failed native report without a namespace receipt')
    failure = re.fullmatch(r'ValueError: namespace supervisor failed \(exit 1\): ValueError: '
                           r'authority namespace receipt exceeds transport bound: ([1-9][0-9]{0,9}) > '
                           r'([0-9]+) bytes; diagnostics=(\{.*\})', report['error'])
    require(failure and failure[2] == str(NAMESPACE_LIMIT), 'no measured namespace refusal')
    size = int(failure[1])
    context = c.canonical_object((failure[3] + '\n').encode('ascii'))
    smallest = context.get('smallest_attempt_bytes', size)
    require(type(smallest) is int and NAMESPACE_LIMIT < smallest <= size,
            'inconsistent namespace refusal sizes')
    attempt = f', smallest attempt {smallest} bytes' if 'smallest_attempt_bytes' in context else ''
    excess = smallest - NAMESPACE_LIMIT
    unit = 'byte' if excess == 1 else 'bytes'
    raise DiagnosticError(f'namespace reported {size} bytes{attempt}, '
                          f'{excess} {unit} over the limit')


def diagnostic_lines(lines, *, check_sizes=False, native=None):
    group = diagnostic_group(lines, GROUP, 2)
    require(len(group) in (1, 2) and len(group[0]) <= 8192, 'unexpected returning diagnostic header')
    header = json.loads(group[0], object_pairs_hook=c.unique_object)
    require(isinstance(header, dict), 'invalid returning diagnostic header')
    if check_sizes and len(group) == 1 and header == {'full_initial_result_unavailable': "'authority'"}:
        namespace_refusal(lines, native)
    require('full_initial_result_unavailable' not in header, 'workflow could not export the returning result')
    require(len(group) == 2 and len(group[1]) < RESULT_LIMIT, 'missing or oversized returning result')
    return header, (group[1] + '\n').encode('ascii')


def receipt_sizes(lines, report, payload, cases, authority):
    """Compare the workflow's bounded projections with the exact format-15 export."""
    group = diagnostic_group(lines, SUMMARY_GROUP, 1 + len(cases))
    require(len(group) == 1 + len(cases) and len(group[0]) <= 8192 and
            all(len(line.encode('ascii')) <= 16384 for line in group[1:]),
            'incomplete or oversized returning case summaries')
    header, *rows = [json.loads(line, object_pairs_hook=c.unique_object) for line in group]
    require(isinstance(header, dict) and header.get('profile') == 'returning' and
            type(header.get('initial_result_format')) is int and header['initial_result_format'] == 15 and
            type(header.get('case_count')) is int and header['case_count'] == len(cases) and
            type(header.get('native_report_bytes')) is int and header['native_report_bytes'] == report['bytes'] and
            header.get('native_report_sha256') == report['sha256'],
            'case summaries differ from the returning report header')
    sizes = header.get('receipt_boundaries')
    expected = {'format': 1, 'namespace_producer_limit_bytes': NAMESPACE_LIMIT,
                'namespace_pipe_limit_bytes': 256 * 1024, 'initial_result_bytes': len(payload),
                'initial_result_limit_bytes': RESULT_LIMIT, 'outer_file_limit_bytes': NATIVE_LIMIT}
    require(isinstance(sizes, dict) and all(type(sizes.get(k)) is int and sizes[k] == v
            for k, v in expected.items()), 'unexpected returning receipt measurements')
    before = sizes.get('namespace_before_parent_bytes')
    after = sizes.get('namespace_after_parent_bytes')
    # The parent only adds namespace_reaped to the nonempty receipt.
    added = len(b',"namespace_reaped":true')
    minimum = len(payload) + len(b'{"initial_macho":}')
    require('namespace_before_parent_bytes' in sizes and type(after) is int and
            minimum <= after <= report['bytes'] and
            (before is None or (type(before) is int and minimum <= before <= NAMESPACE_LIMIT and
                                before + added == after)), 'inconsistent namespace measurements')
    if authority is not None:
        namespace = {k: v for k, v in authority.items() if k != 'namespace_reaped'}
        measured = len(c.encoded(namespace)) if authority.get('namespace_reaped') is True else None
        require(after == len(c.encoded(authority)) and before == measured,
                'namespace measurements differ from the native report')
    case_bytes = {}
    for row, case in zip(rows, cases):
        size = len(c.encoded(case))
        require(isinstance(row, dict) and row.get('name') == case['name'] and
                row.get('status') == case['status'] and type(row.get('receipt_bytes')) is int and
                row['receipt_bytes'] == size, 'case summary differs from the returning result')
        case_bytes[case['name']] = size
    return {'case_bytes': case_bytes, 'initial_remaining_bytes': RESULT_LIMIT - len(payload),
            'namespace_before_parent_bytes': before, 'namespace_after_parent_bytes': after,
            'namespace_remaining_bytes': NAMESPACE_LIMIT - before if before is not None else None}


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


@functools.lru_cache(maxsize=1)
def returning_fixture():
    # The default reader does not need the Linux fixture or its wait macros.
    require(sys.platform == 'linux', 'returning stage checks require Linux')
    return recovery.load('returning_record_checks', HERE.parent / 'initial-macho/fixture.py')


def returning_checks(row):
    """Check one ordered prefix of saved records without running a guest."""
    fixture = returning_fixture()
    checks = dict.fromkeys(('bind', 'bind_sent', 'cancelled', 'native_return', 'retry'), 'not_checked')
    initial = row.get('initial_image_memory_handoff')
    controls = row.get('returning_exec_controls', {})
    markers = row.get('replacement_output')
    stage = 'bind'
    try:
        if not isinstance(controls, dict):
            raise ValueError('invalid control records')
        for stage, phase in (('bind', 'returning-exec-bind'), ('bind_sent', 'returning-exec-bind-sent'),
                             ('cancelled', 'returning-exec-cancelled')):
            if stage not in controls:
                checks[stage] = 'missing'
                return checks
            if stage == 'cancelled':
                if markers[:2] != list(c.RETURNING_EXEC_OUTPUT[:2]):
                    raise ValueError('missing return marker')
                fixture.validate_returning_exec_controls(controls, initial)
            else:
                if stage == 'bind' and (not isinstance(markers, list) or
                                        markers[:1] != list(c.RETURNING_EXEC_OUTPUT[:1])):
                    raise ValueError('missing initial marker')
                record = fixture.validate_returning_exec_stage(controls[stage], phase, initial)
                if stage == 'bind_sent' and record['thread_identity'] != controls['bind']['thread_identity']:
                    raise ValueError('different thread')
            checks[stage] = 'matched'

        stage = 'native_return'
        if 'native_exec_return_observation' not in row:
            checks[stage] = 'missing'
            return checks
        fixture.validate_native_exec_return(row['native_exec_return_observation'], controls, initial)
        checks[stage] = 'matched'

        stage = 'retry'
        if 'native' not in row or 'native_exec_observation' not in row:
            checks[stage] = 'missing'
            return checks
        native = row['native']
        fixture.validate_native_replacement(native, markers, name=c.RETURNING_EXEC_CASE, ordinary_returning_exec=True)
        fixture.validate_native_exec_observation(row['native_exec_observation'], native, initial,
            row['replacement_image_memory_transport'], row['replacement_standard_slots'])
        fixture.validate_returning_exec_row(row)
        checks[stage] = 'matched'
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError):
        # Keep malformed field values, identities and validator excerpts private.
        checks[stage] = 'inconsistent'
    return checks


def read_result(raw, native=None, *, check_stages=False, check_sizes=False):
    lines = recovery.helper.transport_log(raw).splitlines()
    header, payload = diagnostic_lines(lines, check_sizes=check_sizes, native=native)
    result = c.canonical_object(payload)
    report = {'bytes': header.get('native_report_bytes'), 'sha256': header.get('native_report_sha256')}
    c.validate_reference(report, NATIVE_LIMIT)
    require(report['bytes'] > 0 and type(header.get('format')) is int and
            type(header.get('initial_result_bytes')) is int and header == {
                'format': 1, 'scope': 'diagnostic-only', 'json_path': ['authority', 'initial_macho'],
                'native_report_bytes': report['bytes'], 'native_report_sha256': report['sha256'],
                'initial_result_bytes': len(payload), 'initial_result_sha256': c.reference(payload)['sha256']},
            'returning result differs from its diagnostic header')
    authority = None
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
    summary = {'scope': 'diagnostic-only', 'native_report_matched': native is not None,
               'initial_result': c.reference(payload), 'reported_status': result['status'],
               'reported_last_marker': marker, 'marker_source': source,
               'case_errors': [row['name'] for row in cases if 'error' in row],
               'cleanup_errors': [row['name'] for row in cases if 'cleanup_error' in row],
               'returning_retirement': {key: returning[key] if type(returning.get(key)) is bool else None
                                        for key in retirement},
               'case_status': {row['name']: row['status'] for row in cases}}
    if check_stages:
        summary['returning_checks'] = returning_checks(returning)
    if check_sizes:
        summary['receipt_sizes'] = receipt_sizes(lines, report, payload, cases, authority)
    return payload, summary


def bounded_read(path, limit):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, 'diagnostic input exceeds its bound')
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-log', type=Path, required=True)
    parser.add_argument('--native-report', type=Path)
    parser.add_argument('--check-sizes', action='store_true',
                        help='match the case summary group and report remaining namespace and result bytes')
    parser.add_argument('--check-stages', action='store_true',
                        help='check saved control, native return and retry records in order on Linux')
    parser.add_argument('--output', type=Path, help='preserve exact result bytes in a new private file')
    args = parser.parse_args()
    raw = bounded_read(args.raw_log, 128 * 1024**2)
    native = bounded_read(args.native_report, NATIVE_LIMIT) if args.native_report else None
    payload, summary = read_result(raw, native, check_stages=args.check_stages, check_sizes=args.check_sizes)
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
