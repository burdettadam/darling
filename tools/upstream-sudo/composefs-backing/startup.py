#!/usr/bin/env python3
"""Observe one selected Composefs generation through an instance's lifetime.

This module is composed into authority.py's existing source-bound native run.
The C++ fixture exercises the production protected-installation coordinator,
its fixed static helper, child lifetime guard and real typed capture/drop handoff. This observer stays outside each instance's
mount namespace. The installed production helper and live selector remain
unqualified; neither a helper success nor these fixture observations admits one.

Linux namespace descriptors pin the namespace after its last process exits:
https://man7.org/linux/man-pages/man7/namespaces.7.html. All mount and repository
operations use the already pinned upstream helper; no collector is implemented
here and no namespace reference is silently held by the GC observer.
"""
import base64
import binascii
import ctypes
from collections import Counter
from contextlib import contextmanager
import copy
import errno
import fcntl
import json
import os
from pathlib import Path
import re
import select
import selectors
import signal
import socket
import stat
import subprocess
import tempfile
import time
import zlib


HERE = Path(__file__).resolve().parent


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


backing = load('composefs_startup_backing', HERE / 'run.py')
selector_author = load('composefs_startup_selector_author', HERE.parents[1] / 'install' / 'select-composefs-installation.py')
native_exec = load('composefs_startup_native_exec', HERE / 'native-exec-observer.py')
native, shared = backing.native, backing.shared
require, encoded = backing.require, backing.encoded
FACTORY_ERRORS = {'unprotected-helper': -errno.EPERM, 'unprotected-ancestry': -errno.EPERM,
                  'runtime-mismatch': -errno.ENOEXEC, 'selection-mismatch': -errno.EINVAL,
                  'missing-selection': -errno.ENOENT, 'malformed-selection': -errno.EINVAL,
                  'launcher-mismatch': -errno.EPERM, 'helper-hash-mismatch': -errno.ESTALE,
                  'stale-selection': -errno.ESTALE}
BLOCKED_HELPER_CASES = ('helper-timeout', 'helper-parent-kill')
CASES = ('normal', 'helper-failure', 'capture-failure', 'parent-kill', 'namespace-pin',
         *FACTORY_ERRORS, *BLOCKED_HELPER_CASES)
MAX_OUTPUT = 128 * 1024
MAX_RESULT = 160 * 1024
MAX_DETAIL_ENTRIES = 4096
MAX_EXPANDED_DETAILS = 1024 * 1024
MAX_DETAIL_DEPTH = 64
ENVIRONMENT = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}
VOLUME_ID = 'a7' + '00' * 14 + '31'


# Only provenance detail is interned; qualification and lifecycle outcomes stay
# inline. Each reference restores an identical JSON value, including measured
# paths, with an independent digest. No source observation is discarded.
DETAIL_FIELDS = ('build', 'external_objects', 'command', 'commands', 'instance', 'owner',
                 'remove_ref', 'live_gc', 'retired_gc', 'namespace_only_gc', 'selector')
PRIORITIZED_LAYOUTS = ('frequency', 'launches', 'builds')


def compact_details(value, *, grouping=None):
    require('detail_table' not in value, 'startup detail table already exists')
    prioritize = grouping in PRIORITIZED_LAYOUTS
    # Only the final passes consider shorter strings and paths that can
    # still save space under the 24-byte reference estimate below.
    minimum_size = 25 if prioritize else 32
    uses = Counter()
    counts, originals = Counter(), {}
    # All trials walk the same live, unmodified source tree. Keep its
    # canonical keys local to this call. Equal objects still share an entry
    # by encoded value, and every occurrence still contributes to counts.
    detail_keys = {}
    # In a flat-table trial a reference hides its entire subtree. Record
    # the next position after each subtree in the same order as pack().
    spans = []
    def visit(item):
        start = None
        if isinstance(item, (dict, list, str)):
            if isinstance(item, dict):
                require('detail_ref' not in item, 'reserved startup detail reference in source data')
            raw = encoded(item)
            if len(raw) >= minimum_size:
                counts[raw] += 1
                original = originals.setdefault(raw, item)
                detail_keys[id(item)] = detail_keys.get(id(original), raw)
                if not grouping:
                    start = len(spans)
                    spans.append(None)
        if isinstance(item, dict):
            for child in item.values():
                visit(child)
        elif isinstance(item, list):
            for child in item:
                visit(child)
        if start is not None:
            spans[start] = (detail_keys[id(item)], len(spans))
    for row in value.get('cases', {}).values():
        for field in DETAIL_FIELDS:
            if field in row:
                visit(row[field])
    chosen = {raw for raw, count in counts.items() if (len(raw) - 24) * count > len(raw) + 110}
    def entry(raw):
        return {'sha256': backing.sha256(raw), 'value': originals[raw]}

    def pack(selection, order=()):
        table = [entry(raw) for raw in order]
        references = {raw: index for index, raw in enumerate(order)}
        uses.clear()
        def replace(item):
            raw = detail_keys.get(id(item))
            if raw is not None and raw in selection:
                if prioritize:
                    uses[raw] += 1
                if raw not in references:
                    references[raw] = len(table)
                    table.append(entry(raw))
                return {'detail_ref': references[raw]}
            if isinstance(item, dict):
                return {key: replace(child) for key, child in item.items()}
            if isinstance(item, list):
                return [replace(child) for child in item]
            return item
        cases = {name: dict(row) for name, row in value.get('cases', {}).items()}
        for row in cases.values():
            for field in DETAIL_FIELDS:
                if field in row:
                    row[field] = replace(row[field])
        return {**value, 'cases': cases, 'detail_table': table}, references

    if grouping:
        # Unique command lists still share paths and argument structure when
        # compressed together. Store whole lists, never nested references.
        def field_values(field, rows):
            return originals.keys() & {encoded(row[field]) for row in rows
                                       if isinstance(row, dict) and field in row}

        rows = value['cases'].values()
        commands = field_values('commands', rows)
        grouped, _ = pack(chosen | commands)
        table = grouped['detail_table']
        # The metadata pass runs only after command grouping missed the
        # namespace budget. Even short lists can fit this table while the
        # inline instance and publication records still overflow the receipt.
        if (grouping in ('metadata', 'builds') or len(table) > MAX_DETAIL_ENTRIES or
                len(encoded(table)) > MAX_RESULT):
            # Grouping complete lists can retire flat entries that were
            # referenced only inside them. Measure the actual table again
            # before using the remaining space for single launch commands.
            grouped, _ = pack(chosen)
            launches = field_values('command', rows)
            groups = [commands, launches]
            if grouping == 'launches':
                groups = [launches, commands]
            elif grouping == 'builds':
                # A build repeats object paths and digests across generations.
                # Give it table space before the probes, which can still use
                # the command list envelope. Keep each build intact.
                groups = [launches, field_values('build', rows), commands]
            if grouping == 'metadata' or prioritize:
                # Long probe lists compete with smaller per-case records.
                # Group those records first so their common structure can
                # compress together without moving any lifecycle outcomes.
                selectors = (row.get('selector') for row in rows)
                groups[:0] = [field_values('instance', rows), field_values('publication', selectors)]
            for candidates in groups:
                if prioritize and candidates is launches:
                    # A path shared with a whole command list may now have
                    # just one inline use. Reclaim its digest and table slot.
                    singles = {raw for raw, count in uses.items()
                               if count == 1 and isinstance(originals[raw], str)}
                    if singles:
                        chosen.difference_update(singles)
                        grouped, _ = pack(chosen)
                table = grouped['detail_table']
                remaining = MAX_RESULT - len(encoded(table))
                slots = MAX_DETAIL_ENTRIES - len(table)
                before = len(chosen)
                for raw in sorted(candidates - chosen, key=lambda item: (-len(item), item)):
                    # The canonical trailing newline budgets the separating comma.
                    cost = len(encoded(entry(raw)))
                    if slots > 0 and cost <= remaining:
                        chosen.add(raw)
                        remaining -= cost
                        slots -= 1
                if len(chosen) != before:
                    grouped, _ = pack(chosen)
            if prioritize:
                # Give frequent references the shortest decimal indices.
                # Within each width, keep similar sizes close for zlib.
                ranked = sorted(uses, key=uses.get, reverse=True)
                ordered = sorted(enumerate(ranked), key=lambda pair: (len(str(pair[0])), len(pair[1])))
                grouped, _ = pack(chosen, [raw for _, raw in ordered])
        value.update(grouped)
        return value

    # Measure changes from an empty table. Replacing a subtree saves its
    # canonical length minus the reference length (including index digits).
    # A table entry's trailing LF pays for a comma except on the first entry.
    baseline = len(encoded({**value, 'cases': value.get('cases', {}), 'detail_table': []}))
    entry_sizes = {raw: len(encoded(entry(raw))) for raw in chosen}
    ref_sizes = [len(encoded({'detail_ref': index})) for index in range(len(chosen))]

    def measure(selection):
        size = baseline
        references = {}
        pos = 0
        while pos < len(spans):
            raw, end = spans[pos]
            if raw not in selection:
                pos += 1
                continue
            if raw not in references:
                size += entry_sizes[raw] - (0 if references else 1)
                references[raw] = len(references)
            size += ref_sizes[references[raw]] - len(raw)
            pos = end
        return size, references

    best_size, references = measure(chosen)
    considered = set(references)
    best_references = references
    # Flat table entries retain their children verbatim. A repeated parent can
    # therefore duplicate children already shared elsewhere. Try each initially
    # used choice once, largest first, and keep only a strictly smaller complete
    # encoding. Table values and the decoder's allocation bounds stay unchanged.
    for raw in sorted(references, key=lambda item: (-len(item), item)):
        candidate_size, candidate_references = measure(chosen - {raw})
        if candidate_size < best_size:
            chosen.remove(raw)
            best_size, best_references = candidate_size, candidate_references
    # Finish the original pass before considering children it exposed. Starting
    # from that result and accepting only smaller complete encodings preserves
    # its size guarantee. Each selected value is considered at most once.
    pending = set(best_references) - considered
    while pending:
        raw = min(pending, key=lambda item: (-len(item), item))
        pending.remove(raw)
        considered.add(raw)
        candidate_size, candidate_references = measure(chosen - {raw})
        if candidate_size < best_size:
            chosen.remove(raw)
            best_size = candidate_size
            pending.update(set(candidate_references) - considered)
    best, _ = pack(chosen)
    require(len(encoded(best)) == best_size, 'startup detail trial size differs from final encoding')
    value.update(best)
    return value


def _compressed_list(raw, *, level=zlib.Z_DEFAULT_COMPRESSION):
    require(len(raw) <= MAX_RESULT, 'startup detail table exceeds its wire bound')
    try:
        packed = zlib.compress(raw, level)
    except zlib.error as error:
        raise ValueError('startup detail compression failed') from error
    return {'format': 1, 'encoding': 'zlib-base64', 'raw_bytes': len(raw),
            'sha256': backing.sha256(raw), 'data': base64.b64encode(packed).decode('ascii')}


def compact_detail_table(value, *, budget=MAX_RESULT, level=zlib.Z_DEFAULT_COMPRESSION):
    """Use a bounded transport envelope only when the flat receipt is too large."""
    previous_size = len(encoded(value))
    if previous_size <= budget:
        return value
    table = value.get('detail_table')
    require(isinstance(table, list) and len(table) <= MAX_DETAIL_ENTRIES,
            'startup detail table exceeds its bound')
    envelope = _compressed_list(encoded(table), level=level)
    candidate = {**value, 'detail_table': envelope}
    if len(encoded(candidate)) < previous_size:
        value['detail_table'] = envelope
    return value


# Fixed order for compact_command_duplicates records only. A case can run
# build, remove-ref, two retained lock/GC pairs and up to 26 locks plus GC.
PROBE_FIELDS = ('label', 'argv', 'returncode', 'stderr', 'terminal_observed',
                'elapsed_ms', 'stdout_bytes', 'stdout_sha256', 'stdout_json_at')
MAX_PROBE_ROWS = 2 + 2 * 2 + 26 + 1


def _pack_inline_commands(value, *, probe_rows=False, retry_budget=None):
    # Late retirement can fill the flat table before all command lists fit.
    # Keep the table unchanged. Only move the remaining inline lists, which
    # can still contain references to the same flat provenance entries.
    if 'detail_table' not in value or 'command_lists' in value:
        return value
    cases = {name: dict(row) for name, row in value['cases'].items()}
    lists = []
    fields = set(PROBE_FIELDS)
    for name in CASES:
        if name not in cases or not isinstance(cases[name].get('commands'), list):
            continue
        commands = cases[name]['commands']
        if probe_rows:
            if not (0 < len(commands) <= MAX_PROBE_ROWS and
                    all(isinstance(item, dict) and item.keys() == fields for item in commands)):
                continue
            commands = {'probe_rows_v1': [[item[key] for key in PROBE_FIELDS] for item in commands]}
        cases[name]['commands'] = commands
        lists.append([name, commands])
    if not lists:
        return value
    if probe_rows and len(encoded({**value, 'cases': cases})) > MAX_RESULT:
        return value
    for name, _ in lists:
        del cases[name]['commands']
    raw = encoded(lists)
    if len(raw) > MAX_RESULT:
        return value
    packed = {**value, 'cases': cases, 'command_lists': _compressed_list(raw)}
    # Mixed retirement histories can leave most probe rows in this second
    # envelope. Retry only after the last ordinary layout misses the budget.
    if retry_budget is not None and len(encoded(packed)) > retry_budget:
        smaller = _compressed_list(raw, level=zlib.Z_BEST_COMPRESSION)
        if len(smaller['data']) < len(packed['command_lists']['data']):
            packed['command_lists'] = smaller
    return packed


def _startup_layouts(value, original, budget):
    metadata = None
    for grouping in ('commands', 'metadata', *PRIORITIZED_LAYOUTS):
        candidate = compact_details(dict(original), grouping=grouping)
        table = candidate['detail_table']
        if len(table) > MAX_DETAIL_ENTRIES or len(encoded(table)) > MAX_RESULT:
            return
        prioritize = grouping in PRIORITIZED_LAYOUTS
        level = zlib.Z_BEST_COMPRESSION if prioritize else zlib.Z_DEFAULT_COMPRESSION
        compact_detail_table(candidate, budget=budget, level=level)
        if grouping == 'commands' and len(encoded(candidate)) > budget:
            candidate = _pack_inline_commands(value)
        if grouping == 'metadata':
            metadata = candidate
        if prioritize and len(encoded(candidate)) > budget:
            # Mixed retirement delays can fill the table with probe lists.
            # Only those lists have a second envelope, so the final attempts
            # reserve table space for launch arguments and then builds.
            candidate = _pack_inline_commands(candidate, probe_rows=True,
                retry_budget=budget if grouping in ('launches', 'builds') else None)
        yield candidate
        # Preserve the existing fallback for partly grouped lists before
        # trying a different order for the limited flat table.
        if grouping == 'frequency' and len(encoded(metadata)) <= MAX_RESULT:
            yield _pack_inline_commands(metadata)


def fit_startup_details(value, budget):
    """Return the first fit or the smallest verified attempt for failure diagnostics."""
    original = expanded_details(value)
    best = value
    best_size = len(encoded(value))
    for candidate in _startup_layouts(value, original, budget):
        size = len(encoded(candidate))
        if size > MAX_RESULT:
            continue
        if size <= budget:
            best = candidate
            break
        if size < best_size:
            best, best_size = candidate, size
    if best is not value:
        require(encoded(expanded_details(best)) == encoded(original),
                'startup command regrouping changed measured evidence')
    return best


def bounded_startup_result(original):
    # Keep the measured source until the ordinary encoding fits. The decoder
    # cannot accept an oversized intermediate receipt as a regrouping input.
    normal = compact_details(dict(original))
    compact_detail_table(normal)
    if len(encoded(normal)) > MAX_RESULT:
        candidate = fit_startup_details(original, MAX_RESULT)
        if candidate is not original:
            return require_result_size(candidate)
    return require_result_size(normal)


def _decoded_detail_table(value):
    table = value.get('detail_table', [])
    if not isinstance(table, dict):
        return table
    return _decoded_list(value, table)


def _decoded_list(value, table):
    require(isinstance(table, dict) and set(table) == {'format', 'encoding', 'raw_bytes', 'sha256', 'data'} and
            type(table['format']) is int and table['format'] == 1 and
            table['encoding'] == 'zlib-base64' and
            type(table['raw_bytes']) is int and 0 < table['raw_bytes'] <= MAX_RESULT and
            isinstance(table['sha256'], str) and re.fullmatch('[0-9a-f]{64}', table['sha256']) and
            isinstance(table['data'], str) and len(table['data']) <= MAX_RESULT,
            'startup compressed detail envelope differs')
    try:
        # Bound the original wire object before decoding or inflating anything.
        # Keep it unchanged: the final wire check must measure this envelope,
        # not the larger reconstructed table alongside the original cases.
        require(len(encoded(value)) <= MAX_RESULT, 'startup compact details exceed their wire bound')
        packed = base64.b64decode(table['data'], validate=True)
        require(base64.b64encode(packed).decode('ascii') == table['data'],
                'startup compressed detail base64 is not canonical')
        decoder = zlib.decompressobj()
        raw = decoder.decompress(packed, table['raw_bytes'] + 1)
        require(len(raw) == table['raw_bytes'] and decoder.eof and
                not decoder.unused_data and not decoder.unconsumed_tail,
                'startup compressed detail stream differs from its bounded length')
        require(backing.sha256(raw) == table['sha256'], 'startup compressed detail digest differs')

        # Reject excessive container nesting before the JSON parser allocates
        # its object tree. Allow two wrapper levels for the list and entry.
        # The exact depth checks run again on the reconstructed structure.
        depth, quoted, escaped = 0, False, False
        for byte in raw:
            if quoted:
                if escaped:
                    escaped = False
                elif byte == 92:
                    escaped = True
                elif byte == 34:
                    quoted = False
            elif byte == 34:
                quoted = True
            elif byte in (91, 123):
                depth += 1
                require(depth <= MAX_DETAIL_DEPTH + 2, 'startup detail nesting exceeds its bound')
            elif byte in (93, 125):
                depth -= 1
                require(depth >= 0, 'startup compressed detail JSON is malformed')
        require(not quoted and depth == 0, 'startup compressed detail JSON is malformed')

        def reject_constant(unused):
            raise ValueError('startup compressed detail contains non-finite JSON')
        decoded = json.loads(raw.decode('utf-8'), parse_constant=reject_constant)
        # Canonical equality also rejects duplicate keys, alternate numeric or
        # string spellings, and additional whitespace/trailing JSON content.
        require(isinstance(decoded, list) and encoded(decoded) == raw,
                'startup compressed detail JSON is not the canonical flat table')
        return decoded
    except (binascii.Error, zlib.error, UnicodeError, RecursionError) as error:
        raise ValueError('startup compressed detail encoding is malformed') from error


def require_result_size(value):
    result_bytes = len(encoded(value))
    if result_bytes > MAX_RESULT:
        # A refused aggregate cannot be returned to the outer receipt. Preserve
        # only bounded failure context and fixed field sizes, never its body.
        status = value.get('status')
        error = value.get('error')
        cases = value.get('cases', {})
        context = {
            'prior_status': status[:32] if isinstance(status, str) else None,
            'prior_error_prefix': error.encode('utf-8', errors='replace')[:256].decode('utf-8', errors='ignore')
                if isinstance(error, str) else None,
            'cases_bytes': len(encoded(cases)),
            'detail_table_bytes': len(encoded(value.get('detail_table', []))),
            'case_bytes': {name: len(encoded(cases[name])) if isinstance(cases, dict) and name in cases else 0
                           for name in CASES}}
        raise ValueError(f'startup lifecycle receipt exceeds its transport allowance: '
                         f'{result_bytes} > {MAX_RESULT} bytes; diagnostics=' +
                         encoded(context).decode('utf-8').rstrip('\n'))
    return value


def _restore_inline_commands(value):
    require('detail_table' in value and isinstance(value.get('cases'), dict) and
            all(isinstance(row, dict) for row in value['cases'].values()),
            'startup command lists lack a compact case table')
    lists = _decoded_list(value, value['command_lists'])
    require(0 < len(lists) <= len(CASES), 'invalid startup command list count')
    cases = {name: dict(row) for name, row in value['cases'].items()}
    positional = []
    for pair in lists:
        require(isinstance(pair, list) and len(pair) == 2, 'invalid startup command list entry')
        name, commands = pair
        require(name in CASES and name in cases and 'commands' not in cases[name],
                'invalid or repeated startup command list')
        if isinstance(commands, dict):
            require(set(commands) == {'probe_rows_v1'} and isinstance(commands['probe_rows_v1'], list) and
                    0 < len(commands['probe_rows_v1']) <= MAX_PROBE_ROWS and
                    all(isinstance(row, list) and len(row) == len(PROBE_FIELDS)
                        for row in commands['probe_rows_v1']), 'invalid startup probe rows')
            positional.append(name)
        else:
            require(isinstance(commands, list), 'invalid startup command list')
        cases[name]['commands'] = commands
    names = [name for name, commands in lists]
    require(names == sorted(names, key=CASES.index), 'startup command list order differs')
    restored = dict(value, cases=cases)
    del restored['command_lists']
    # Enforce the original wire bound before decoding the flat table. Its
    # reference, depth and allocation checks apply to every restored list.
    require(len(encoded(restored)) <= MAX_RESULT, 'restored startup commands exceed their wire bound')
    return restored, positional


def expanded_details(value):
    """Restore exact measured detail before validating or inspecting a receipt."""
    require(isinstance(value, dict), 'startup lifecycle receipt is not an object')
    positional = []
    if 'command_lists' in value:
        value, positional = _restore_inline_commands(value)
    table = _decoded_detail_table(value)
    require(isinstance(table, list) and len(table) <= MAX_DETAIL_ENTRIES, 'startup detail table exceeds its bound')
    sizes, depths, used = [], [], set()
    def measure(item, depth=0, path=(), references=False):
        require(depth <= MAX_DETAIL_DEPTH, 'startup detail nesting exceeds its bound')
        allowed = references and len(path) >= 3 and path[0] == 'cases' and path[2] in DETAIL_FIELDS
        if isinstance(item, dict) and 'detail_ref' in item:
            index = item['detail_ref']
            require(allowed and set(item) == {'detail_ref'} and type(index) is int and 0 <= index < len(sizes),
                    'startup detail reference is malformed or outside provenance fields')
            require(depth + depths[index] <= MAX_DETAIL_DEPTH, 'startup expanded detail nesting exceeds its bound')
            used.add(index)
            return sizes[index], depths[index]
        if isinstance(item, dict):
            require('detail_table' not in item and all(type(key) is str for key in item),
                    'nested startup detail table or invalid JSON key')
            size, subtree_depth = 2 + max(0, len(item) - 1), 0
            children = ((key, child) for key, child in item.items())
        elif isinstance(item, list):
            size, subtree_depth = 2 + max(0, len(item) - 1), 0
            children = enumerate(item)
        else:
            require(item is None or type(item) in (str, int, float, bool), 'startup detail is not JSON data')
            size = len(encoded(item)) - 1
            require(size + 1 <= MAX_EXPANDED_DETAILS, 'startup restored details exceed their allocation bound')
            return size, 0
        for key, child in children:
            if isinstance(item, dict):
                size += len(encoded(key))  # Quoted key plus colon, replacing encoded's final LF.
            child_size, child_depth = measure(child, depth + 1, path + (key,), references)
            size += child_size
            subtree_depth = max(subtree_depth, child_depth + 1)
            require(size + 1 <= MAX_EXPANDED_DETAILS, 'startup restored details exceed their allocation bound')
        return size, subtree_depth
    table_bytes = 2
    for entry in table:
        require(isinstance(entry, dict) and set(entry) == {'sha256', 'value'}, 'startup detail entry fields differ')
        size, depth = measure(entry['value'])
        entry_size, unused_depth = measure(entry)
        table_bytes += entry_size + (1 if sizes else 0)
        require(table_bytes <= MAX_RESULT, 'startup detail table exceeds its wire bound')
        require(entry['sha256'] == backing.sha256(encoded(entry['value'])), 'startup detail content digest differs')
        sizes.append(size)
        depths.append(depth)
    output = {key: child for key, child in value.items() if key != 'detail_table'}
    if positional:
        # Only unwrap the bounded rows from this envelope. Charge all field
        # names and references to the normal expanded-size and depth checks.
        output['cases'] = dict(output['cases'])
        for name in positional:
            case = output['cases'][name]
            records = [dict(zip(PROBE_FIELDS, row)) for row in case['commands']['probe_rows_v1']]
            output['cases'][name] = dict(case, commands=records)
    # Complete the allocation and depth preflight before making any expanded
    # copies. Count punctuation and keys once, and each reference's full value.
    size, unused_depth = measure(output, references='detail_table' in value)
    require(size + 1 <= MAX_EXPANDED_DETAILS and used == set(range(len(table))),
            'startup restored details exceed their bound or contain unreferenced content')
    if 'detail_table' not in value:
        return value
    require(len(encoded(value)) <= MAX_RESULT, 'startup compact details exceed their wire bound')
    require(isinstance(output.get('cases'), dict) and all(isinstance(row, dict) for row in output['cases'].values()),
            'startup detail case objects are absent')
    def restore(item):
        if isinstance(item, dict) and 'detail_ref' in item:
            return copy.deepcopy(table[item['detail_ref']]['value'])
        if isinstance(item, dict):
            return {key: restore(child) for key, child in item.items()}
        if isinstance(item, list):
            return [restore(child) for child in item]
        return item
    output['cases'] = {name: {key: restore(child) if key in DETAIL_FIELDS else child for key, child in row.items()}
                       for name, row in output.get('cases', {}).items()}
    require(len(encoded(output)) == size + 1 <= MAX_EXPANDED_DETAILS,
            'startup restored detail size differs from its preflight')
    return output


def _enter_instance():
    """Stand in for the existing instance namespace, before launchd's clone."""
    shared.bind_parent_lifetime(1)
    native.checked(native.LIBC.unshare(native.NEWNS), 'startup instance mount namespace')
    native.checked(native.LIBC.mount(ctypes.c_void_p(), ctypes.c_char_p(b'/'), ctypes.c_void_p(),
        ctypes.c_ulong(0x80000 | 16384), ctypes.c_void_p()), 'startup recursive slave mount propagation')


def wait_native_readable(actor, descriptors, seconds):
    """Service only this actor's owned exec stops while a native reply waits."""
    deadline = time.monotonic() + seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return []
        observer = getattr(actor, '_native_exec_observer', None)
        wake = observer.fileno() if observer is not None and observer.active else None
        ready = select.select(list(descriptors) + ([wake] if wake is not None else []), [], [], remaining)[0]
        if wake is not None and wake in ready:
            observer.dispatch(actor)
            actor._retire_native_exec_service()
            ready.remove(wake)
        if ready or not observer or not observer.active:
            return ready


class Actor:
    """Bounded staged protocol with exact-process signalling and group cleanup."""
    _stdout_eof = False

    def __init__(self, command, *, instance=True, memory_owner_socket=None, initial_image_memory=False,
                 replacement_memory_socket=None, selected_fork_sockets=None, native_snapshot_descriptor=None):
        require(type(initial_image_memory) is bool and (not initial_image_memory or memory_owner_socket is not None),
                'initial image memory requires its exact typed channel')
        require(replacement_memory_socket is None or initial_image_memory,
                'replacement image memory requires the initial image memory owner')
        inherited = ()
        environment = ENVIRONMENT
        if native_snapshot_descriptor is not None:
            require(type(native_snapshot_descriptor) is int and native_snapshot_descriptor > 2 and
                    not os.get_inheritable(native_snapshot_descriptor) and
                    memory_owner_socket is None and replacement_memory_socket is None and
                    selected_fork_sockets is None and not initial_image_memory,
                    'native session requires only its private selected snapshot carrier')
            inherited = (native_snapshot_descriptor,)
            environment = {**ENVIRONMENT, 'DARLING_NATIVE_INITIAL_SNAPSHOT_FD': str(native_snapshot_descriptor)}
        if memory_owner_socket is not None:
            require(isinstance(memory_owner_socket, socket.socket) and
                    memory_owner_socket.family == socket.AF_UNIX and
                    memory_owner_socket.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_SEQPACKET and
                    memory_owner_socket.getsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED) == 1 and
                    memory_owner_socket.fileno() > 2 and not os.get_inheritable(memory_owner_socket.fileno()),
                    'fixture memory-owner channel is not the exact private typed socket')
            inherited = (memory_owner_socket.fileno(),)
            if initial_image_memory:
                environment = {**ENVIRONMENT, 'DARLING_INITIAL_MEMORY_OWNER_FD': str(memory_owner_socket.fileno())}
        if replacement_memory_socket is not None:
            require(isinstance(replacement_memory_socket, socket.socket) and
                    replacement_memory_socket.family == socket.AF_UNIX and
                    replacement_memory_socket.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_SEQPACKET and
                    replacement_memory_socket.getsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED) == 1 and
                    replacement_memory_socket.fileno() > 2 and not os.get_inheritable(replacement_memory_socket.fileno()),
                    'fixture replacement-memory channel is not the exact private typed socket')
            initial_identity = os.fstat(memory_owner_socket.fileno())
            replacement_identity = os.fstat(replacement_memory_socket.fileno())
            require((initial_identity.st_dev, initial_identity.st_ino) !=
                    (replacement_identity.st_dev, replacement_identity.st_ino),
                    'replacement memory requires a distinct channel from initial capture')
            inherited += (replacement_memory_socket.fileno(),)
            environment = {**environment,
                'DARLING_REPLACEMENT_MEMORY_OWNER_FD': str(replacement_memory_socket.fileno())}
        if selected_fork_sockets is not None:
            require(type(selected_fork_sockets) is tuple and len(selected_fork_sockets) == 2,
                    'selected fork requires two private child channels')
            identities = []
            for endpoint in selected_fork_sockets:
                require(isinstance(endpoint, socket.socket) and endpoint.family == socket.AF_UNIX and
                        endpoint.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_SEQPACKET and
                        endpoint.getsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED) == 1 and
                        endpoint.fileno() > 2 and not os.get_inheritable(endpoint.fileno()),
                        'selected fork channel is not a private typed socket')
                state = os.fstat(endpoint.fileno())
                identities.append((state.st_dev, state.st_ino))
            require(identities[0] != identities[1] and
                    not set(endpoint.fileno() for endpoint in selected_fork_sockets).intersection(inherited),
                    'selected fork channels alias an existing capture channel')
            inherited += tuple(endpoint.fileno() for endpoint in selected_fork_sockets)
            environment = {**environment,
                'DARLING_TEST_SELECTED_FORK_CHANNELS': '1',
                'DARLING_SELECTED_FORK_INITIAL_MEMORY_OWNER_FD': str(selected_fork_sockets[0].fileno()),
                'DARLING_SELECTED_FORK_REPLACEMENT_MEMORY_OWNER_FD': str(selected_fork_sockets[1].fileno())}
        # Reserve the event loop before a child can outlive failed setup.
        self.selector = selectors.DefaultSelector()
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, env=environment, cwd='/', close_fds=True, bufsize=0,
                start_new_session=True, preexec_fn=_enter_instance if instance else None, pass_fds=inherited)
        except BaseException:
            self.selector.close()
            raise
        self.pid = self.process.pid
        self.pidfd = None
        self.launchd_pid = None
        self.launchd_pidfd = None
        self.helper_pid = self.helper_pidfd = None
        self.helper_reaped = False
        self._close_error = None
        self.pending = bytearray()
        self.last_record = b''
        self.error = bytearray()
        self.output_bytes = 0
        self.records = []
        self.reaped = False
        self.launchd_reaped = False
        self._replacement_memory_configured = replacement_memory_socket is not None
        self._replacement_memory_owner = None
        self._selected_replacement_memory_owner = None
        self._native_exec_observer = None
        self._native_exec_key = None
        try:
            self.pidfd = os.pidfd_open(self.pid)
            for name, stream in (('stdout', self.process.stdout), ('stderr', self.process.stderr)):
                os.set_blocking(stream.fileno(), False)
                self.selector.register(stream, selectors.EVENT_READ, name)
        except BaseException:
            self.close()
            raise

    def _read(self, deadline):
        self._retire_native_exec_service()
        remaining = deadline - time.monotonic()
        require(remaining > 0 and self.selector.get_map(), 'startup actor protocol deadline or premature EOF')
        events = self.selector.select(remaining)
        require(events, 'startup actor protocol deadline expired')
        for key, unused in events:
            if getattr(key.data, '_selected_fork_initial', False):
                self.selector.unregister(key.fd)
                key.data.dispatch(self)
                continue
            if key.data is self._native_exec_observer:
                if key.data.active:
                    key.data.dispatch(self)
                self._retire_native_exec_service()
                continue
            if key.data is self._replacement_memory_owner or key.data is self._selected_replacement_memory_owner:
                if not key.data.dispatch(self):
                    self.selector.unregister(key.fd)
                self._retire_native_exec_service()
                continue
            block = os.read(key.fileobj.fileno(), 4096)
            if not block:
                if key.data == 'stdout':
                    self._stdout_eof = True
                self.selector.unregister(key.fileobj)
                continue
            self.output_bytes += len(block)
            require(self.output_bytes <= MAX_OUTPUT, 'startup actor output exceeds bound')
            (self.pending if key.data == 'stdout' else self.error).extend(block)

    def observe_native_execs(self, source_owner, *, terminal_refusal=False, observe_exec_returns=False):
        require(self._native_exec_observer is None and self._replacement_memory_configured and
                self.launchd_pidfd is not None and source_owner.source_fd is not None,
                'native exec observation requires the held original child and retained replacement source')
        def validate_image():
            with source_owner._bound_image_directory(self) as selected:
                unused_directory, outer_actor, outer_child, unused_credentials, unused_readonly = selected
                return outer_actor, outer_child
        observer = native_exec.NativeExecObserver(self.launchd_pid, self.launchd_pidfd, self.pid,
            validate_image, source_owner.source_identity, source_owner.source_reference,
            terminal_refusal=terminal_refusal, observe_exec_returns=observe_exec_returns)
        self._native_exec_observer = observer
        try:
            self._native_exec_key = observer.fileno()
            self.selector.register(self._native_exec_key, selectors.EVENT_READ, observer)
        except BaseException:
            observer.close()
            raise
        return observer

    def observe_selected_native_execs(self, source_owner):
        selected = source_owner.selected_actor
        require(self._native_exec_observer is None and
                self._selected_replacement_memory_owner is source_owner and
                selected.pid == self.pid and selected.launchd_pidfd is not None and
                source_owner.source_fd is not None,
                'selected native exec requires its retained fork child and replacement source')
        def validate_image():
            with source_owner._bound_image_directory(selected) as image:
                unused_directory, outer_actor, outer_child, unused_credentials, unused_readonly = image
                return outer_actor, outer_child
        observer = native_exec.NativeExecObserver(selected.launchd_pid, selected.launchd_pidfd, self.pid,
            validate_image, source_owner.source_identity, source_owner.source_reference)
        self._native_exec_observer = observer
        selected._native_exec_observer = observer
        try:
            self._native_exec_key = observer.fileno()
            self.selector.register(self._native_exec_key, selectors.EVENT_READ, observer)
        except BaseException:
            observer.close()
            self._native_exec_observer = None
            selected._native_exec_observer = None
            raise
        return observer

    def _retire_native_exec_service(self):
        if self._native_exec_key is not None and not self._native_exec_observer.active:
            try:
                self.selector.unregister(self._native_exec_key)
            except KeyError:
                pass
            self._native_exec_key = None

    def serve_memory_replacements(self, owner, initial_proof):
        require(self._replacement_memory_configured and self._replacement_memory_owner is None,
                'replacement memory service requires its configured unused channel')
        owner.bind_initial(self, initial_proof)
        self.selector.register(owner.parent, selectors.EVENT_READ, owner)
        self._replacement_memory_owner = owner

    def serve_selected_memory_replacements(self, owner, initial_proof):
        require(self._selected_replacement_memory_owner is None and self._native_exec_observer is None and
                owner is not self._replacement_memory_owner and owner.selected_actor.pid == self.pid,
                'selected replacement service already has an owner or observer')
        owner.bind_selected_initial(self, initial_proof)
        self.selector.register(owner.parent, selectors.EVENT_READ, owner)
        self._selected_replacement_memory_owner = owner

    def _wait_for_line(self, deadline):
        # Stderr and observer channels can outlive stdout. They cannot
        # complete a missing record, but finish() still needs to drain them.
        while b'\n' not in self.pending:
            require(not self._stdout_eof, 'startup actor stdout closed before a complete record')
            self._read(deadline)

    def receive(self, *, seconds=20):
        self._wait_for_line(time.monotonic() + seconds)
        raw, remainder = self.pending.split(b'\n', 1)
        require(not remainder, 'startup actor emitted a record before its release gate')
        self.last_record = bytes(raw)
        self.pending.clear()
        return self._decode_record(raw)

    def _decode_record(self, raw, error='startup actor record is not an object'):
        value = json.loads(raw)
        require(isinstance(value, dict) and not self.pending, error)
        self.records.append(value)
        return value

    def release(self, command):
        require(command in (b'M', b'G'), 'unknown startup release gate')
        require(not self.pending, 'startup actor has unconsumed output before release')
        require(os.write(self.process.stdin.fileno(), command) == 1, 'startup release write failed')

    def bind_launchd(self, pid):
        require(type(pid) is int and pid > 1 and pid != self.pid and self.launchd_pid is None,
                'invalid or repeated launchd identity')
        status = native.host_status(pid)
        require(int(status['Pid']) == pid and int(status['PPid']) == self.pid,
                'launchd readiness does not name this exact actor child')
        self.launchd_pidfd = os.pidfd_open(pid)
        self.launchd_pid = pid

    def kill_parent(self):
        signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)

    def finish(self, expected, *, seconds=15):
        deadline = time.monotonic() + seconds
        while self.selector.get_map():
            self._read(deadline)
        require(not self.pending, 'startup actor emitted unexpected terminal stdout')
        status = self.process.wait(timeout=max(0.01, deadline - time.monotonic()))
        self.reaped = True
        require(status == expected, 'startup actor terminal status differs: ' + str(status))
        child = self._reap_launchd(deadline)
        helper = self._reap_helper(deadline)
        return {'returncode': status, 'parent_reaped': True, 'launchd': child,
                'stderr': self.error.decode('utf-8', 'replace'), 'stdout_records': len(self.records),
                'terminal_stdout_empty': True, 'observed_helper': helper}

    def _reap_helper(self, deadline):
        if self.helper_pid is None:
            return None
        poller = selectors.DefaultSelector()
        try:
            poller.register(self.helper_pidfd, selectors.EVENT_READ)
            require(poller.select(max(0, deadline - time.monotonic())), 'blocked helper did not retire')
        finally:
            poller.close()
        try:
            waited, status = os.waitpid(self.helper_pid, os.WNOHANG)
            require(waited == self.helper_pid, 'retired helper could not be reaped')
            exitcode, adopted = os.waitstatus_to_exitcode(status), True
        except ChildProcessError:
            exitcode, adopted = None, False
        self.helper_reaped = True
        require(not Path('/proc', str(self.helper_pid)).exists(), 'helper remains after retirement')
        return {'pid': self.helper_pid, 'reaped': True, 'adopted_by_observer': adopted,
                'returncode': exitcode}

    def _reap_launchd(self, deadline):
        if self.launchd_pid is None:
            return None
        poller = selectors.DefaultSelector()
        try:
            poller.register(self.launchd_pidfd, selectors.EVENT_READ)
            require(poller.select(max(0, deadline - time.monotonic())), 'launchd did not retire with its instance')
        finally:
            poller.close()
        try:
            waited, status = os.waitpid(self.launchd_pid, os.WNOHANG)
            require(waited == self.launchd_pid, 'retired launchd could not be reaped')
            exitcode = os.waitstatus_to_exitcode(status)
            adopted = True
        except ChildProcessError:
            exitcode, adopted = None, False
        self.launchd_reaped = True
        require(not Path('/proc', str(self.launchd_pid)).exists(), 'launchd remains visible after retirement')
        return {'pid': self.launchd_pid, 'reaped': True, 'adopted_by_observer': adopted,
                'returncode': exitcode}

    def diagnostics(self, *, collect_stderr=False):
        # A refused stdout record can end the selector loop with a native
        # failure message still queued. Take one nonblocking read before
        # teardown, without dispatching any more protocol or observer work.
        remaining = MAX_OUTPUT - self.output_bytes
        if collect_stderr and remaining > 0:
            try:
                fd = self.process.stderr.fileno()
                if not os.get_blocking(fd):
                    block = os.read(fd, remaining)
                    self.error.extend(block)
                    self.output_bytes += len(block)
            except (OSError, ValueError):
                # An empty or closed pipe must not replace the case error.
                pass

        def bounded(raw):
            raw = bytes(raw)
            return {'bytes': len(raw), 'sha256': backing.sha256(raw),
                    'text': raw[:8192].decode('utf-8', 'replace'), 'truncated': len(raw) > 8192}
        value = {'stderr': bounded(self.error), 'pending_stdout': bounded(self.pending),
                'last_record': bounded(self.last_record),
                'records_received': len(self.records), 'output_bytes_observed': self.output_bytes}
        if self._native_exec_observer is not None:
            value['native_exec_observer'] = self._native_exec_observer.diagnostics()
        return value

    def close(self):
        # A second close from a caller's finally block must not turn a failed
        # retirement into evidence that the fixture is safe to remove.
        if self._close_error is not None:
            raise self._close_error

        def release(operation, *args):
            try:
                operation(*args)
            except Exception as error:
                if self._close_error is None:
                    self._close_error = error

        def retire_child(pidfd, reap):
            try:
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
            except ProcessLookupError:
                pass
            reap(time.monotonic() + 5)

        # An invalid helper receipt can follow a successful mount. Kill the
        # entire still-owned instance group before reaping its leader; cleanup
        # never assumes that an unsuccessful receipt means no mount occurred.
        try:
            if self._native_exec_observer is not None:
                release(self._native_exec_observer.close)
                release(self._retire_native_exec_service)
            if not self.reaped:
                try:
                    os.killpg(self.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=5)
                self.reaped = True
            # After the leader is reaped, a failed child wait must not skip
            # its sibling or the group drain. Keep the first failure sticky.
            if self.launchd_pidfd is not None and not self.launchd_reaped:
                release(retire_child, self.launchd_pidfd, self._reap_launchd)
            if self.helper_pidfd is not None and not self.helper_reaped:
                release(retire_child, self.helper_pidfd, self._reap_helper)
            # Covers an invalid/absent initial record, before a child PID could
            # be trusted. The per-instance session is private to this actor.
            deadline = time.monotonic() + 5
            while True:
                try:
                    pid, unused = os.waitpid(-self.pid, os.WNOHANG)
                except ChildProcessError:
                    break
                if pid == 0:
                    require(time.monotonic() < deadline, 'instance descendants did not retire')
                    time.sleep(0.01)
        except Exception as error:
            if self._close_error is None:
                self._close_error = error
        finally:
            release(self.selector.close)
            descriptors = self.pidfd, self.launchd_pidfd, self.helper_pidfd
            self.pidfd = self.launchd_pidfd = self.helper_pidfd = None
            for descriptor in descriptors:
                if descriptor is not None:
                    release(os.close, descriptor)
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None:
                    release(stream.close)
        if self._close_error is not None:
            raise self._close_error


def ordinary_credentials(pid, uid, gid):
    value = shared.credentials(pid)
    require(value['uids'] == [uid] * 4 and value['gids'] == [gid] * 4 and
            value['groups'] == [gid] and not any(value['capabilities'].values()) and
            value['no_new_privileges'] == 1, 'independent startup ordinary credentials differ')
    return value


def protocol_descriptors(value):
    descriptors = value.get('protocol_fds')
    require(isinstance(descriptors, list) and len(descriptors) == 1 and
            type(descriptors[0]) is int and descriptors[0] > 2,
            'startup owner did not declare exactly one launchd control descriptor')
    return descriptors


def descriptor_observation(pid, expected, *, socket_fds=(), path_fds=(), pid_fds=(), namespace_fds=()):
    base = Path('/proc', str(pid), 'fd')
    actual = sorted(int(name) for name in os.listdir(base))
    require(actual == sorted(expected), 'startup process retained unexpected descriptors')
    targets = {str(number): os.readlink(base / str(number)) for number in actual}
    require(all(targets[str(number)].startswith('socket:[') for number in socket_fds),
            'startup launchd control is not a socket')
    require(all(targets[str(number)] == 'anon_inode:[pidfd]' for number in pid_fds),
            'startup child lifetime guard is not an exact pidfd')
    require(all(re.fullmatch(r'mnt:\[[0-9]+\]', targets[str(number)]) is not None
                for number in namespace_fds),
            'startup namespace reservation is not an nsfs mount descriptor')
    flags = {}
    for number in (*path_fds, *pid_fds, *namespace_fds):
        match = re.search(r'^flags:\s+([0-7]+)$', Path('/proc', str(pid), 'fdinfo', str(number)).read_text(), re.M)
        require(match is not None, 'startup retained descriptor flags are absent')
        flags[str(number)] = int(match[1], 8)
        require(flags[str(number)] & os.O_CLOEXEC, 'startup reference is not close-on-exec')
        if number in path_fds:
            require(flags[str(number)] & os.O_PATH, 'startup directory is not an O_PATH reference')
    for number in namespace_fds:
        descriptor = os.stat(base / str(number))
        current = os.stat('/proc/' + str(pid) + '/ns/mnt')
        require((descriptor.st_dev, descriptor.st_ino) == (current.st_dev, current.st_ino),
                'startup namespace reservation pins a different mount namespace')
    return {'descriptors': actual, 'targets': targets, 'flags': flags}

def namespace_identity(pid):
    value = os.stat('/proc/' + str(pid) + '/ns/mnt')
    return {'device': value.st_dev, 'inode': value.st_ino}


def legacy_descriptors(value):
    result = value.get('startup_directory_fds')
    require(isinstance(result, list) and len(result) == 2 and len(set(result)) == 2 and
            all(type(number) is int and number > 2 for number in result),
            'real startup directory reference inventory differs')
    return result


def _memory_channel_descriptors(pid, value, channel, field, occupied):
    if channel is None:
        require(field not in value, 'unrequested startup memory-owner channel: ' + field)
        return []
    require(isinstance(channel, (tuple, list)) and len(channel) == 2,
            'startup memory-owner channel identity is absent: ' + field)
    descriptor, inode = channel
    require(type(descriptor) is type(inode) is int and descriptor > 2 and inode > 0 and
            value.get(field) == [descriptor] and descriptor not in occupied and
            os.readlink(f'/proc/{pid}/fd/{descriptor}') == f'socket:[{inode}]',
            'startup memory-owner channel differs from its retained endpoint: ' + field)
    return [descriptor]


def instance_observation(actor, initial, uid, gid, outer_namespace, *, memory_owner_channel=None,
                         replacement_memory_channel=None, selected_fork_channels=(), native_snapshot=None):
    require(initial.get('phase') == 'instance' and type(initial.get('host_pid')) is int and
            initial['host_pid'] == actor.pid and initial.get('launchd_waiting') is True and
            initial.get('real_startup_directories') is True,
            'startup consumer did not expose its real pre-mount instance phase')
    actor.bind_launchd(initial.get('launchd_pid'))
    owner_status = native.host_status(actor.pid)
    require(int(owner_status['PPid']) == os.getpid(), 'startup parent is not the direct observer child')
    owner_identity = shared.credentials(actor.pid)
    require(owner_identity['uids'] == owner_identity['gids'] == [0] * 4,
            'startup owner was not native root before mounting')
    namespace = namespace_identity(actor.pid)
    require(namespace != outer_namespace and namespace_identity(actor.launchd_pid) == namespace,
            'startup instance or launchd mount namespace differs')
    controls, legacy = protocol_descriptors(initial), legacy_descriptors(initial)
    require(not set(controls) & set(legacy), 'startup control aliases a directory reference')
    require(replacement_memory_channel is None or memory_owner_channel is not None,
            'replacement memory channel requires its initial capture channel')
    memory_channels = _memory_channel_descriptors(actor.pid, initial, memory_owner_channel,
        'memory_owner_channel_fds', controls + legacy)
    replacement_channels = _memory_channel_descriptors(actor.pid, initial, replacement_memory_channel,
        'replacement_memory_owner_channel_fds', controls + legacy + memory_channels)
    if replacement_channels:
        require(replacement_memory_channel[1] != memory_owner_channel[1],
                'replacement and initial memory channels alias the same socket')
    memory_channels += replacement_channels
    require(type(selected_fork_channels) is tuple and len(selected_fork_channels) in (0, 2),
            'selected fork startup requires exactly two child channels')
    selected_descriptors = []
    selected_inodes = set()
    for channel in selected_fork_channels:
        require(type(channel) is tuple and len(channel) == 2 and
                all(type(number) is int and number > 0 for number in channel),
                'selected fork child channel identity is absent')
        descriptor, inode = channel
        require(descriptor > 2 and descriptor not in controls + legacy + memory_channels + selected_descriptors and
                inode not in selected_inodes and
                os.readlink(f'/proc/{actor.pid}/fd/{descriptor}') == f'socket:[{inode}]',
                'selected fork child channel differs from its retained endpoint')
        selected_descriptors.append(descriptor)
        selected_inodes.add(inode)
    if selected_descriptors:
        require(initial.get('selected_fork_channel_fds') == selected_descriptors,
                'startup selected fork receipt differs from inherited child channels')
    else:
        require('selected_fork_channel_fds' not in initial,
                'unrequested startup selected fork receipt')
    child_control = initial.get('child_control_fd')
    require(type(child_control) is int and child_control > 2, 'launchd control descriptor is absent')
    child_status = native.host_status(actor.launchd_pid)
    require(child_status['NSpid'].split() == [str(actor.launchd_pid), '1'],
            'launchd is not PID 1 in the newly cloned child PID namespace')
    snapshot_descriptors = []
    if native_snapshot is not None:
        require(type(native_snapshot) is tuple and len(native_snapshot) == 3 and
                all(type(number) is int for number in native_snapshot), 'native snapshot identity is incomplete')
        descriptor, device, inode = native_snapshot
        require(descriptor > 2 and descriptor not in controls + legacy + memory_channels + selected_descriptors + [child_control]
                and not memory_channels and not selected_descriptors and
                initial.get('native_initial_snapshot_fd') == descriptor,
                'native snapshot does not match its sole explicitly selected carrier')
        selected = os.fstat(descriptor)
        require((selected.st_dev, selected.st_ino) == (device, inode) and stat.S_ISREG(selected.st_mode) and
                fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY and
                not os.get_inheritable(descriptor), 'native supervisor snapshot ownership differs')
        seals = fcntl.F_SEAL_SEAL | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_GROW | fcntl.F_SEAL_WRITE
        require(fcntl.fcntl(descriptor, fcntl.F_GET_SEALS) & seals == seals,
                'native supervisor snapshot is not completely sealed')
        observed = Path('/proc', str(actor.launchd_pid), 'fd', str(descriptor)).stat()
        require((observed.st_dev, observed.st_ino) == (device, inode), 'child inherited a different snapshot object')
        information = Path('/proc', str(actor.launchd_pid), 'fdinfo', str(descriptor)).read_text()
        flags = re.search(r'^flags:\s+([0-7]+)$', information, re.M)
        require(flags and int(flags[1], 8) & os.O_ACCMODE == os.O_RDONLY,
                'child snapshot alias is not read-only')
        snapshot_descriptors = [descriptor]
    else:
        require('native_initial_snapshot_fd' not in initial, 'unselected native snapshot carrier')
    child_descriptors = descriptor_observation(actor.launchd_pid,
        [0, 1, 2, child_control] + selected_descriptors + snapshot_descriptors,
        socket_fds=[child_control] + selected_descriptors)
    for descriptor, inode in selected_fork_channels:
        require(child_descriptors['targets'][str(descriptor)] == f'socket:[{inode}]',
                'selected fork channel changed in the initial child')
    return {'namespace': namespace, 'owner_credentials': owner_identity,
            'owner_descriptors': descriptor_observation(actor.pid,
                [0, 1, 2] + controls + legacy + memory_channels + selected_descriptors,
                socket_fds=controls + memory_channels + selected_descriptors, path_fds=legacy),
            'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': child_descriptors,
            'launchd_waiting_before_mount': True, 'child_pid_namespace_init': True,
            'real_startup_directories': True, 'slave_transition_in_existing_instance': True,
            'shared_master_topology_reproduced': False}


def installation_refusal(value, name):
    require(name in FACTORY_ERRORS and isinstance(value, dict) and
            value.get('phase') == 'installation-refused' and type(value.get('error')) is int and
            value['error'] == FACTORY_ERRORS[name] and value.get('child_reaped') is True and
            value.get('descriptors_retired') is True and value.get('selector_invoked') is True and
            value.get('installed_selector_joined') is True and
            value.get('selector_record_replaced') is (name == 'stale-selection') and
            value.get('capture_entered') is False and value.get('helper_started') is False and
            value.get('startup_coordinator_joined') is True,
            'protected installation refusal or child retirement differs')
    return value


def terminal_failure(terminal, stage, native_errno):
    require(terminal.get('returncode') == 71 and terminal.get('terminal_stdout_empty') is True and
            re.search(r'^Cannot complete protected Composefs startup: ' + re.escape(stage) +
                r': [^\n]+ \(errno=' + str(native_errno) + r'\)$', terminal.get('stderr', ''), re.M),
            'coordinator terminal stage or original native errno differs')
    return {'stage': stage, 'errno': native_errno, 'terminal_status': 71}


def blocked_helper_observation(actor, helper, repo, target, selected, namespace):
    # An exclusive observer flock holds the real helper in upstream Repo::open_path.
    # Observe the fixed executable and its actual blocking syscall before a kill
    # or the coordinator deadline. This is not a fake-helper response control.
    expected = helper.stat()
    deadline = time.monotonic() + 5
    while True:
        children = Path('/proc', str(actor.pid), 'task', str(actor.pid), 'children').read_text().split()
        for child in children:
            pid = int(child)
            if pid == actor.launchd_pid:
                continue
            try:
                observed = Path('/proc', child, 'exe').stat()
                syscall = Path('/proc', child, 'syscall').read_text().strip()
            except FileNotFoundError:
                continue
            fields = syscall.split()
            if (observed.st_dev, observed.st_ino) != (expected.st_dev, expected.st_ino) or len(fields) < 3:
                continue
            # The bound static helper ABI and native VM are x86-64 Linux.
            if fields[0] != '73' or int(fields[1], 16) != 5 or int(fields[2], 16) != 1:
                continue
            require(actor.helper_pid is None, 'repeated helper identity binding')
            actor.helper_pidfd, actor.helper_pid = os.pidfd_open(pid), pid
            require(int(native.host_status(pid)['PPid']) == actor.pid and namespace_identity(pid) == namespace,
                    'blocked helper parent or established namespace differs')
            descriptors = descriptor_observation(pid, list(range(6)))
            require(descriptors['targets']['0'] == '/dev/null' and
                    all(descriptors['targets'][str(fd)].startswith('pipe:[') for fd in (1, 2)) and
                    descriptors['targets']['3'] == descriptors['targets']['5'] == str(repo) and
                    descriptors['targets']['4'] == str(target),
                    'dedicated helper inherited a source capability beyond its fixed ABI')
            raw_arguments = Path('/proc', child, 'cmdline').read_bytes().split(b'\0')
            require(raw_arguments == [b'darling-composefs-mount', selected.encode(), b''],
                    'dedicated helper argument vector differs')
            environment = sorted(Path('/proc', child, 'environ').read_bytes().split(b'\0')[:-1])
            require(environment == [b'LC_ALL=C', b'OPENSSL_CONF=/dev/null'],
                    'dedicated helper inherited an uncontrolled runtime environment')
            identity = shared.credentials(pid)
            require(identity['uids'] == identity['gids'] == [0] * 4 and
                    int(native.host_status(pid)['CapInh'], 16) == 0 and
                    int(native.host_status(pid)['CapAmb'], 16) == 0,
                    'dedicated helper native identity or inheritable capabilities differ')
            return {'pid': pid, 'executable_identity': list(shared.identity(observed)),
                'executable_sha256': backing.sha256(backing.read_regular(helper, backing.MAX_PROBE)),
                'descriptors': descriptors, 'credentials': identity, 'syscall': syscall,
                'blocked_on_real_repository_lock': True, 'fixed_abi_only': True,
                'legacy_and_control_references_not_inherited': True,
                'inheritable_and_ambient_capabilities_empty': True, 'namespace_unchanged': True}
        require(time.monotonic() < deadline, 'real helper did not reach its bounded repository lock observation')
        time.sleep(0.01)


def owner_observation(actor, value, initial, target, uid, gid, namespace):
    require(value.get('ready') is True and value.get('startup_owner') is True and
            value.get('native_transition') is True and value.get('typed_handoff_completed') is True and
            value.get('startup_owner_consumed') is True and value.get('launchd_waiting') is True and
            value.get('startup_coordinator_joined') is True and value.get('strict_helper_policy_enforced') is True and
            value.get('installed_selector_joined') is True and value.get('selector_invoked') is True and
            value.get('startup_filesystem_prepared') is True and value.get('legacy_declarations_unused') is True and
            value.get('host_pid') == actor.pid and value.get('launchd_pid') == actor.launchd_pid and
            value.get('dumpable') == 0 and type(value.get('retained_descriptors')) is int and
            value['retained_descriptors'] == 1, 'startup coordinator did not complete its confined typed handoff')
    roots = value.get('root_fds')
    require(isinstance(roots, list) and len(roots) == 1 and type(roots[0]) is int and roots[0] > 2 and
            value.get('root_fd') == roots[0], 'startup owner retained root inventory differs')
    controls, legacy = protocol_descriptors(value), legacy_descriptors(value)
    guards = value.get('child_guard_fds')
    require(isinstance(guards, list) and len(guards) == 1 and type(guards[0]) is int and guards[0] > 2,
            'startup owner did not retain its exact child lifetime guard')
    process_fds = value.get('startup_process_fds')
    require(isinstance(process_fds, list) and len(process_fds) == 1 and
            type(process_fds[0]) is int and process_fds[0] > 2,
            'startup filesystem did not retain the original initial-process lifetime')
    expected = [0, 1, 2] + controls + roots + legacy + guards + process_fds
    require(len(expected) == len(set(expected)) and controls == protocol_descriptors(initial) and
            legacy == legacy_descriptors(initial), 'startup reference ownership changed')
    base = Path('/proc', str(actor.pid), 'fd')
    actual = sorted(int(number) for number in os.listdir(base))
    extra = sorted(set(actual) - set(expected))
    require(len(extra) == 1, 'startup owner did not retain exactly one additional namespace reservation')
    namespace_fds = extra
    expected += namespace_fds
    observed = descriptor_observation(actor.pid, expected, socket_fds=controls,
        path_fds=legacy + roots, pid_fds=guards + process_fds, namespace_fds=namespace_fds)
    namespace_probe = os.open('/proc/' + str(actor.pid) + '/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
    try:
        try:
            fcntl.flock(namespace_probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            require(error.errno in (errno.EAGAIN, errno.EWOULDBLOCK),
                    'mount namespace reservation failed with an unexpected error')
        else:
            fcntl.flock(namespace_probe, fcntl.LOCK_UN)
            raise ValueError('startup owner did not retain exclusive mount-namespace ownership')
    finally:
        os.close(namespace_probe)
    pidfds = {}
    for descriptor in guards + process_fds:
        raw = Path('/proc', str(actor.pid), 'fdinfo', str(descriptor)).read_text()
        matched = re.search(r'^Pid:\s+([0-9]+)$', raw, re.M)
        require(matched is not None and int(matched[1]) == actor.launchd_pid,
                'startup retained pidfd does not identify the actual initial child')
        pidfds[str(descriptor)] = int(matched[1])
    require(observed['targets'][str(roots[0])] == str(target), 'startup owner retained a different root')
    require(namespace_identity(actor.pid) == namespace_identity(actor.launchd_pid) == namespace,
            'startup coordinator changed the established instance namespace')
    child_control = initial['child_control_fd']
    return {'independent_credentials': ordinary_credentials(actor.pid, uid, gid),
            'descriptors': observed, 'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'no_data_descriptor_before_release': True, 'namespace_unchanged': True,
            'namespace_reservation_exclusive': True, 'namespace_reservation_fds': namespace_fds,
            'real_startup_directories_preserved': True, 'ready_child_guard_retained': True,
            'initial_process_lifetime_retained': True, 'pidfd_processes': pidfds,
            'same_uid_sibling': native.sibling(uid, gid, target, value)}


def validate_owner_final(value, entry_count):
    require(isinstance(value, dict) and value.get('passed') is True, 'startup owner final result failed')
    observations = value.get('observations')
    require(isinstance(observations, dict) and type(observations.get('checks')) is int and
            observations['checks'] > 0 and type(observations.get('entry_count')) is int and
            observations['entry_count'] == entry_count and type(observations.get('child_status')) is int and
            observations['child_status'] == 0 and
            observations.get('runtime_admitted') is False and observations.get('production_startup') is False and
            all(observations.get(key) is True for key in ('child_reaped', 'typed_handoff_completed',
                'startup_owner_consumed', 'native_transition_completed', 'descriptors_retired',
                'explicit_guest_policy_enforced', 'shared_paths_and_descriptions', 'signal_mask_restored',
                'launchd_access_denied', 'instance_mount_namespace_preserved', 'startup_coordinator_joined',
                'installed_selector_joined', 'selector_invoked',
                'startup_filesystem_prepared', 'legacy_declarations_unused', 'initial_process_lifetime_verified',
                'real_startup_directories_preserved', 'coordinator_ready_guard_completed',
                'namespace_reservation_exclusive')),
            'startup owner did not demonstrate the complete selected handoff and retirement')
    return observations


def gc_observation(probe, repo, selected, parts, images, *, retained):
    # The observer inspects object metadata without opening the mounted root or
    # payloads or pinning/entering the tested namespace. Repository/image handles
    # belong to separate reaped helpers; none survive into the next GC command.
    # Capture already hashed regular payloads; this is not a cold-access proof.
    attempts, deadline = [], time.monotonic() + 5
    while True:
        lock = probe.call('object-lock', repo, selected)
        attempts.append(lock)
        if retained or lock.get('locked') is not True:
            break
        # Linux can defer final mount teardown to task_work/delayed_mntput_work.
        # Wait for that teardown; never alter the repository to force a result.
        require(len(attempts) < 26 and time.monotonic() < deadline,
                'selected image lock survived the bounded final namespace retirement')
        time.sleep(min(0.2, max(0, deadline - time.monotonic())))
    require(lock.get('locked') is retained, 'upstream image lock differs from instance lifetime')
    collected = probe.call('gc', repo)
    presence = backing.object_presence(parts)
    image_presence = {label: {'object': Path(row['object_path']).is_file(),
        'registration': os.path.lexists(repo / 'images' / row['digest'])}
        for label, row in images.items()}
    require(all(presence[row['digest']] is retained for row in backing.unique_rows(parts, 'a')) and
            all(presence[row['digest']] is True for row in backing.unique_rows(parts, 'b')) and
            all(presence[row['digest']] is True for row in parts['shared']) and
            all(flag is retained for flag in image_presence['a'].values()) and
            all(flag is True for flag in image_presence['b'].values()),
            'upstream GC did not follow the selected instance lifetime')
    return {'image_lock': lock, 'lock_observations': attempts, 'gc': collected, 'presence': presence,
            'image_presence': image_presence, 'selected_image_retained': retained,
            'selected_unique_retained': retained, 'remaining_generation_preserved': True,
            'observer_outside_instance': True}


def selector_observation(path):
    try:
        state = path.lstat()
    except FileNotFoundError:
        return {'present': False, 'path': str(path)}
    require(stat.S_ISREG(state.st_mode) and state.st_nlink == 1 and state.st_uid == state.st_gid == 0 and
            stat.S_IMODE(state.st_mode) == 0o600 and 0 < state.st_size <= 4096,
            'fixture selector native protection or bound differs')
    raw = backing.read_regular(path, 4096)
    require(len(raw) == state.st_size and shared.identity(path.lstat()) == shared.identity(state),
            'fixture selector changed during observation')
    try:
        record = selector_author.contract.json_input(raw)
    except (ValueError, UnicodeError):
        record = None
    return {'present': True, 'path': str(path), 'identity': list(shared.identity(state)),
        'uid': state.st_uid, 'gid': state.st_gid, 'mode': stat.S_IMODE(state.st_mode), 'links': state.st_nlink,
        'bytes': len(raw), 'sha256': backing.sha256(raw), 'record': record}


def fixture_generation_roles(name, generation_label='a'):
    """Choose policy and mounted-image labels before authoring a selector.

    The existing capture-failure control deliberately mounts B with policy A.
    An ordinary selected B case instead needs both the B policy and B image.
    Do not silently extend the negative-control profiles to generation B.
    """
    require(generation_label in ('a', 'b') and
            (generation_label == 'a' or name == 'normal'),
            'unsupported selected fixture generation or control')
    mounted = 'b' if name == 'capture-failure' else generation_label
    preserved = 'a' if mounted == 'b' else 'b'
    return generation_label, mounted, preserved


def collection_view(subject, preserved, parts, images):
    """Present actual selected/preserved objects to the existing GC observer."""
    require((subject, preserved) in (('a', 'b'), ('b', 'a')),
            'invalid collection generations')
    selected_parts = ({**parts, 'a_only': parts['b_only'], 'b_only': parts['a_only']}
                      if subject == 'b' else parts)
    if subject == 'b' and 'a_additional' in parts:
        selected_parts.update(a_additional=parts['b_additional'], b_additional=parts['a_additional'])
    return selected_parts, {'a': images[subject], 'b': images[preserved]}


def installation_fixture(case_root, fixture, probe, name, uid, gid, *, generation_label='a'):
    policy_label, mounted_label, _ = fixture_generation_roles(name, generation_label)
    installed = case_root / 'installed'
    installed.mkdir(mode=0o700)
    code, target, generation = installed / 'code', installed / 'mount', installed / 'generation'
    for directory in (code, target, generation):
        directory.mkdir(mode=0o700)
    (generation / 'metadata').mkdir(mode=0o700)
    selected = fixture['generations'][policy_label]['selection']
    source = Path(selected['directory'])
    for relative in ('generation.json', 'input.json'):
        shared.write_new(generation / relative, backing.read_regular(source / relative), 0o600)
    catalogs = sorted((source / 'metadata').iterdir())
    require(0 < len(catalogs) <= 256, 'startup policy catalog count differs')
    for catalog in catalogs:
        shared.write_new(generation / 'metadata' / catalog.name, backing.read_regular(catalog), 0o600)
    require(backing.sha256(backing.read_regular(generation / 'generation.json')) == selected['manifest_sha256'],
            'startup installed policy does not bind the independent selection')
    helper = code / 'darling-composefs-mount'
    helper_bytes = backing.read_regular(Path(fixture['mount_helper']), backing.MAX_PROBE)
    require(backing.sha256(helper_bytes) == fixture['mount_helper_sha256'], 'startup fixed mount helper changed')
    if name == 'runtime-mismatch':
        helper_bytes = backing.read_regular(Path(fixture['consumer']), backing.MAX_PROBE)
    shared.write_new(helper, helper_bytes, 0o555)
    repo = installed / 'repo'
    built = probe.call('build', repo, fixture['generations']['a']['tree'], fixture['generations']['b']['tree'])
    parts = backing.partition(repo, built, fixture)
    image = built['images'][mounted_label]
    image_path = backing.object_path(repo, image['object_path'])
    prefix = case_root / 'legacy-prefix'
    prefix.mkdir(mode=0o700)
    choice = selector_author.authored(selected['generation_id'], selected['manifest_sha256'],
        image['digest'], VOLUME_ID, backing.sha256(helper_bytes), uid, gid,
        guest_device=301, guest_stat_source='backing-observation',
        guest_stat_flags=0, guest_stat_generation=57)
    expected_choice = dict(choice)
    publication = selector_author.publish_native(installed, choice)
    require(publication.get('status') == 'selection-published-unadmitted' and
            publication.get('selection_published') is True and publication.get('image_fsverity_measured') is True,
            'actual native selector authoring did not publish the explicit protected choice')
    record_path = installed / 'selection.json'
    valid_raw = backing.read_regular(record_path, 4096)
    require(selector_author.contract.json_input(valid_raw) == choice and
            publication.get('selection_sha256') == backing.sha256(valid_raw),
            'actual native selector publication readback differs')
    if name == 'selection-mismatch':
        choice['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        choice['launcher_uid'] = uid + 1
    elif name == 'helper-hash-mismatch':
        choice['helper_sha256'] = ('1' if choice['helper_sha256'][0] != '1' else '2') + choice['helper_sha256'][1:]
    if name == 'missing-selection':
        record_path.unlink()
    elif name == 'malformed-selection':
        record_path.write_bytes(b'{invalid-selection\n')
    elif name in ('selection-mismatch', 'launcher-mismatch', 'helper-hash-mismatch'):
        record_path.write_bytes(encoded(choice))
    elif name == 'stale-selection':
        shared.write_new(installed / 'selection.next', valid_raw, 0o600)
    selector = {'publication': publication, 'expected': expected_choice, 'before': selector_observation(record_path)}
    if name == 'unprotected-helper':
        helper.chmod(0o777)
    elif name == 'unprotected-ancestry':
        installed.chmod(0o777)
    metadata_original = None
    if name == 'helper-failure':
        original = repo / 'meta.json'
        metadata_original = {'identity': list(shared.identity(original.lstat())),
            'sha256': backing.sha256(backing.read_regular(original))}
        original.rename(repo / 'meta.json.original')
        shared.write_new(original, b'{invalid-json\n', 0o600)
    return {'installed': installed, 'helper': helper, 'target': target, 'generation': generation,
        'repo': repo, 'built': built, 'parts': parts, 'image': image, 'image_path': image_path,
        'selection': selected, 'legacy_lower': fixture['generations'][policy_label]['tree'], 'legacy_prefix': prefix,
        'selector': selector,
        'metadata_original': metadata_original, 'metadata_restored': False,
        'helper_sha256': backing.sha256(helper_bytes)}


def restore_installation(inputs):
    # Restore the original protected metadata inode before upstream GC opens it.
    # Other deliberately refused protections are restored before bounded cleanup.
    repo = inputs['repo']
    original = inputs.get('metadata_original')
    if original is not None and not inputs['metadata_restored']:
        (repo / 'meta.json').unlink()
        (repo / 'meta.json.original').rename(repo / 'meta.json')
        require(list(shared.identity((repo / 'meta.json').lstat())) == original['identity'] and
                backing.sha256(backing.read_regular(repo / 'meta.json')) == original['sha256'],
                'helper refusal fixture did not restore the exact repository metadata')
        inputs['metadata_restored'] = True
    inputs['installed'].chmod(0o700)
    inputs['helper'].chmod(0o555)


@contextmanager
def cleanup_step(result):
    """Keep the original case error and the first independent teardown failure."""
    try:
        yield
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        result['status'] = 'failed'
        result.setdefault('cleanup_error', type(error).__name__ + ': ' + str(error))


def close_case_actor(result, actor):
    with cleanup_step(result):
        actor.close()
        result['all_children_reaped'] = True
    if not result['all_children_reaped'] and 'actor_diagnostics' not in result:
        with cleanup_step(result):
            result['actor_diagnostics'] = actor.diagnostics()


def _case(root, fixture, uid, gid, name, outer_namespace):
    result = {'name': name, 'status': 'failed', 'commands': [], 'all_children_reaped': False,
              'namespace_retired': False, 'root_fixture_removed': False,
              'startup_owner_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'production_startup': False, **backing.UNQUALIFIED}
    actor, namespace_pin, case_root, pin, repository_lock, inputs = None, None, None, None, None, None

    def close_pin(descriptor, flag):
        with cleanup_step(result):
            os.close(descriptor)
            result[flag] = True

    try:
        # Every repository and private namespace retires before the next case.
        # Preserve the established cleanup object/byte/depth and identity bounds.
        require(root.parent == Path('/root'), 'startup shared fixture has unexpected ancestry')
        case_root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(case_root, native.DIRECTORY)
        state = os.fstat(pin)
        require(case_root.parent == Path('/root') and
                re.fullmatch('darling-image-control-[a-z0-9_]+', case_root.name) and
                shared.identity(case_root.lstat()) == shared.identity(state) and
                state.st_uid == state.st_gid == 0 and stat.S_IMODE(state.st_mode) == 0o700,
                'startup case fixture protection or identity differs')
        result['fixture'] = {'path': str(case_root), 'identity': list(shared.identity(state)),
            'uid': state.st_uid, 'gid': state.st_gid, 'mode': stat.S_IMODE(state.st_mode),
            'object_limit': native.OBJECT_LIMIT, 'total_byte_limit': native.TOTAL_LIMIT}
        probe = backing.Probe(fixture['probe'], fixture['runtime'], result['commands'])
        inputs = installation_fixture(case_root, fixture, probe, name, uid, gid)
        target, repo, built, parts = (inputs[key] for key in ('target', 'repo', 'built', 'parts'))
        selected = inputs['image']['digest']
        _, subject, preserved = fixture_generation_roles(name)
        # gc_observation calls its collected/preserved roles a/b. The image-B,
        # policy-A capture refusal must collect the image that was mounted.
        gc_parts, gc_images = collection_view(subject, preserved, parts, built['images'])
        collection_digest = gc_images['a']['digest']
        require(collection_digest == selected, 'startup GC subject is not the independently selected image')
        selection = inputs['selection']
        result.update(build=built, external_objects=parts, installed_helper_sha256=inputs['helper_sha256'],
            independently_selected_digest=selected, collection_subject_digest=collection_digest,
            collection_subject_generation=subject, preserved_generation=preserved, selector=inputs['selector'])
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
            str(fixture['consumer']), '--startup-owner', str(inputs['generation']), selection['generation_id'],
            selection['manifest_sha256'], str(inputs['image_path']), selected, str(target), str(uid), str(gid),
            str(inputs['installed']), str(inputs['legacy_lower']), str(inputs['legacy_prefix'])]
        if name != 'normal':
            command.append('--' + name)
        result['command'] = command
        if name in BLOCKED_HELPER_CASES:
            repository_lock = os.open(repo, native.DIRECTORY)
            fcntl.flock(repository_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        actor = Actor(command)
        initial = actor.receive()
        result['initial'] = initial
        observed = instance_observation(actor, initial, uid, gid, outer_namespace)
        result['instance'] = observed
        namespace = observed['namespace']
        if name == 'namespace-pin':
            namespace_pin = os.open('/proc/' + str(actor.pid) + '/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
            pinned = os.fstat(namespace_pin)
            require({'device': pinned.st_dev, 'inode': pinned.st_ino} == namespace,
                    'external namespace pin did not bind the measured instance')
            result['explicit_namespace_pin'] = namespace
        actor.release(b'M')
        if name in FACTORY_ERRORS:
            result['installation_refusal'] = installation_refusal(actor.receive(), name)
            result['terminal'] = actor.finish(72)
            result.update(installation_refused=True, capture_entered=False, readiness_published=False,
                helper_started=False)
        elif name == 'helper-failure':
            result['terminal'] = actor.finish(71)
            result['failure'] = terminal_failure(result['terminal'], 'helper', errno.EINVAL)
            result.update(helper_failure_refused=True, capture_entered=False, readiness_published=False,
                helper_failure_uses_real_binary=True)
        elif name in BLOCKED_HELPER_CASES:
            result['blocked_helper'] = blocked_helper_observation(actor, inputs['helper'], repo, target,
                selected, namespace)
            if name == 'helper-parent-kill':
                actor.kill_parent()
                result['terminal'] = actor.finish(-signal.SIGKILL)
                helper = result['terminal']['observed_helper']
                require(helper['adopted_by_observer'] is True and helper['returncode'] == -signal.SIGKILL,
                        'real blocked helper did not die with its exact parent')
                result['helper_parent_death_observed'] = True
            else:
                result['terminal'] = actor.finish(71, seconds=25)
                result['failure'] = terminal_failure(result['terminal'], 'helper', errno.ETIMEDOUT)
                require(result['terminal']['observed_helper']['adopted_by_observer'] is False,
                        'timed-out helper was not reaped by its coordinator')
                result['bounded_helper_timeout_observed'] = True
            result.update(capture_entered=False, readiness_published=False)
        elif name == 'capture-failure':
            result['terminal'] = actor.finish(71)
            require('Cannot complete protected generation startup:' in result['terminal']['stderr'],
                    'capture refusal did not reach the real native capture terminal boundary')
            result.update(post_mutation_failure_terminal=True, capture_entered=True, readiness_published=False,
                mounted_image_policy_mismatch=True)
        else:
            ready = actor.receive()
            result['ready'] = ready
            result['owner'] = owner_observation(actor, ready, initial, target, uid, gid, namespace)
            result['remove_ref'] = probe.call('remove-ref', repo, subject)
            result['live_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=True)
            require(namespace_identity('self') == outer_namespace, 'GC observer entered the instance namespace')
            if name == 'parent-kill':
                actor.kill_parent()
                result['terminal'] = actor.finish(-signal.SIGKILL)
                result['abrupt_parent_death_observed'] = True
            else:
                actor.release(b'G')
                final = actor.receive()
                count = len(json.loads(fixture['generations']['a']['published_manifest'])['entries'])
                result['observations'] = validate_owner_final(final, count)
                result['terminal'] = actor.finish(0)
        close_case_actor(result, actor)
        actor = None
        require(result['all_children_reaped'], 'startup actor teardown failed')
        result['selector']['after'] = selector_observation(inputs['installed'] / 'selection.json')
        validate_selector(result)
        if repository_lock is not None:
            descriptor, repository_lock = repository_lock, None
            close_pin(descriptor, 'observer_repository_lock_retired')
            require(result.get('observer_repository_lock_retired') is True, 'repository lock close failed')
        restore_installation(inputs)
        if inputs.get('metadata_original') is not None:
            result.update(repository_metadata_restored=inputs['metadata_restored'],
                repository_original_metadata=inputs['metadata_original'])
        if 'remove_ref' not in result:
            result['remove_ref'] = probe.call('remove-ref', repo, subject)
        if namespace_pin is not None:
            result['namespace_only_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=True)
            result['namespace_pin_outlived_all_processes'] = True
            descriptor, namespace_pin = namespace_pin, None
            close_pin(descriptor, 'namespace_pin_closed')
            require(result.get('namespace_pin_closed') is True, 'namespace pin close failed')
        result['retired_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=False)
        require(not list(target.iterdir()) and namespace_identity('self') == outer_namespace,
                'startup mount escaped the instance namespace')
        result.update(namespace_retired=True, outside_mountpoint_empty=True, status='completed',
                      startup_owner_joined=True, startup_coordinator_joined=True, installed_selector_joined=True)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error))
        if isinstance(error, selector_author.SelectionError):
            result['selector_publication_failure'] = error.receipt
        if actor is not None:
            result['actor_diagnostics'] = actor.diagnostics(collect_stderr=True)
    finally:
        try:
            if actor is not None:
                close_case_actor(result, actor)
            if repository_lock is not None:
                close_pin(repository_lock, 'observer_repository_lock_retired')
            if namespace_pin is not None:
                close_pin(namespace_pin, 'namespace_pin_closed')
            if case_root is not None and 'cleanup_error' not in result:
                with cleanup_step(result):
                    require(pin is not None, 'startup case fixture cannot retire before its owned resources')
                    if inputs is not None:
                        restore_installation(inputs)
                    native.cleanup(case_root, pin)
                    require(not case_root.exists(), 'startup case fixture survived bounded cleanup')
                    result['root_fixture_removed'] = True
        finally:
            if pin is not None:
                with cleanup_step(result):
                    os.close(pin)
    if result['status'] != 'completed' or result['root_fixture_removed'] is not True:
        result['startup_owner_joined'] = result['startup_coordinator_joined'] = result['installed_selector_joined'] = False
    backing.compact_command_duplicates(result)
    return result


def validate_selector(row, *, invocation='--startup-owner'):
    """Join actual authoring, protected file readback and native selector outcome."""
    name, selector = row['name'], row.get('selector')
    require(isinstance(selector, dict), 'installed selector observations are absent')
    expected, published = selector.get('expected'), selector.get('publication')
    require(isinstance(expected, dict) and selector_author.validated_choice(expected) == expected,
            'independent installed selection is not canonical')
    require(expected['format'] == 2 and expected['guest_device'] == 301 and
            expected['guest_stat_source'] == 'backing-observation' and
            expected['guest_stat_flags'] == 0 and expected['guest_stat_generation'] == 57 and
            expected['image_fsverity_sha256'] == row['independently_selected_digest'] and
            expected['helper_sha256'] == row['installed_helper_sha256'] and expected['volume_id'] == VOLUME_ID and
            expected['launcher_uid'] == expected['launcher_gid'] == 1001,
            'installed selection does not bind protected stat policy, measured helper/image and current launcher')
    command = row.get('command')
    require(invocation in ('--startup-owner', '--installed') and
            isinstance(command, list) and command.count(invocation) == 1,
            'startup invocation evidence is absent')
    at = command.index(invocation)
    ready = row.get('ready')
    channels = ready.get('memory_owner_channel_fds') if isinstance(ready, dict) else None
    memory_owner_tail = invocation == '--installed' and row.get('kind') == 'darling-composefs-actual-native-server' and \
        isinstance(channels, list) and len(channels) == 1 and type(channels[0]) is int and channels[0] > 2 and \
        command[at + 12:] == ['--memory-owner-fd', str(channels[0]), '--counted-read-fixture']
    require((len(command) - at in (12, 13) or memory_owner_tail) and command[at + 2] == expected['generation_id'] and
            command[at + 3] == expected['manifest_sha256'] and command[at + 5] == expected['image_fsverity_sha256'] and
            command[at + 7:at + 9] == [str(expected['launcher_uid']), str(expected['launcher_gid'])] and
            command[at + 9] == str(Path(row['fixture']['path']) / 'installed'),
            'installed selector does not bind the independently invoked generation and launcher')
    require(isinstance(published, dict) and published.get('status') == 'selection-published-unadmitted' and
            published.get('publication_attempted') is True and published.get('selection_published') is True and
            published.get('native_root_protection_observed') is True and published.get('development_untrusted') is False and
            published.get('image_fsverity_measured') is True and published.get('pending_cleanup') == 'published-retained' and
            all(published.get(key) is False for key in selector_author.contract.FALSE_QUALIFICATIONS) and
            published.get('trusted_selection_qualified') is False and
            published.get('selection_sha256') == backing.sha256(encoded(expected)),
            'actual native installer publication is incomplete or admits a guest')
    before, after = selector.get('before'), selector.get('after')
    path = str(Path(row['fixture']['path']) / 'installed' / 'selection.json')
    require(isinstance(before, dict) and isinstance(after, dict) and
            before.get('path') == after.get('path') == published.get('selection_path') == path,
            'installed selector pathname differs from the fixed instance')
    if name == 'missing-selection':
        require(before == after == {'present': False, 'path': path}, 'missing selector was substituted or recreated')
        return
    require(before.get('present') is True and after.get('present') is True and
            before.get('uid') == before.get('gid') == 0 and type(before.get('mode')) is int and
            before['mode'] == 0o600 and type(before.get('links')) is int and before['links'] == 1 and
            isinstance(before.get('identity'), list) and len(before['identity']) == 2 and
            all(type(number) is int and number >= 0 for number in before['identity']),
            'installed selector protection or identity differs')
    observed = dict(expected)
    if name == 'selection-mismatch':
        observed['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        observed['launcher_uid'] += 1
    elif name == 'helper-hash-mismatch':
        original = observed['helper_sha256']
        observed['helper_sha256'] = ('1' if original[0] != '1' else '2') + original[1:]
    raw = b'{invalid-selection\n' if name == 'malformed-selection' else encoded(observed)
    require(before.get('record') == (None if name == 'malformed-selection' else observed) and
            type(before.get('bytes')) is int and before['bytes'] == len(raw) and
            before.get('sha256') == backing.sha256(raw), 'installed selector bytes differ from the controlled authored choice')
    if name == 'stale-selection':
        require(after.get('identity') != before['identity'] and isinstance(after.get('identity'), list) and
                len(after['identity']) == 2 and all(type(number) is int and number >= 0 for number in after['identity']) and
                {key: item for key, item in after.items() if key != 'identity'} ==
                {key: item for key, item in before.items() if key != 'identity'},
                'stale selector case did not replace only the exact protected inode')
    else:
        require(after == before, 'installed selector changed while the native case ran')


def validate_result(value):
    value = expanded_details(value)
    require(isinstance(value, dict) and value.get('kind') == 'darling-composefs-startup-lifecycle' and
            value.get('status') == 'completed' and value.get('startup_owner_joined') is True and
            value.get('startup_coordinator_joined') is True and value.get('production_startup') is False and
            value.get('installed_selector_joined') is True and
            all(value.get(key) is False for key in backing.UNQUALIFIED) and
            all(value.get(key) is True for key in ('all_children_reaped', 'outer_mounts_unchanged',
                'same_existing_namespace_through_capture', 'upstream_gc_lifetime_verified')),
            'startup lifecycle result is incomplete or expands qualification')
    require(type(value.get('entry_count')) is int and 0 < value['entry_count'] <= 256,
            'startup lifecycle declared entry count differs')
    cases = value.get('cases')
    require(isinstance(cases, dict) and set(cases) == set(CASES), 'startup lifecycle case set differs')
    for name, row in cases.items():
        require(isinstance(row, dict) and row.get('name') == name and row.get('status') == 'completed' and
                row.get('production_startup') is False and all(row.get(key) is False for key in backing.UNQUALIFIED) and
                all(row.get(key) is True for key in ('startup_owner_joined', 'startup_coordinator_joined', 'installed_selector_joined',
                    'all_children_reaped', 'namespace_retired', 'outside_mountpoint_empty', 'root_fixture_removed')) and
                row.get('retired_gc', {}).get('selected_unique_retained') is False and
                row['retired_gc'].get('selected_image_retained') is False and
                row['retired_gc'].get('remaining_generation_preserved') is True,
                'startup lifecycle case or retired-GC proof is incomplete: ' + name)
        validate_selector(row)
        subject = 'b' if name == 'capture-failure' else 'a'
        require(row.get('collection_subject_generation') == subject and
                row.get('preserved_generation') == ('a' if subject == 'b' else 'b') and
                isinstance(row.get('independently_selected_digest'), str) and
                re.fullmatch('[0-9a-f]{64}', row['independently_selected_digest']) is not None and
                row.get('collection_subject_digest') == row['independently_selected_digest'],
                'startup GC did not collect the actual independently selected image: ' + name)
        expected = 72 if name in FACTORY_ERRORS else 71 if name in ('helper-failure', 'capture-failure', 'helper-timeout') else \
            -signal.SIGKILL if name in ('parent-kill', 'helper-parent-kill') else 0
        terminal = row.get('terminal', {})
        require(type(terminal.get('returncode')) is int and terminal['returncode'] == expected and
                terminal.get('parent_reaped') is True and terminal.get('terminal_stdout_empty') is True and
                isinstance(terminal.get('launchd'), dict) and terminal['launchd'].get('reaped') is True,
                'startup lifecycle process retirement differs: ' + name)
        if name in FACTORY_ERRORS:
            installation_refusal(row.get('installation_refusal'), name)
            require(row.get('installation_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and row.get('helper_started') is False,
                    'protected installation refusal reached helper, capture or readiness')
        elif name == 'helper-failure':
            terminal_failure(terminal, 'helper', errno.EINVAL)
            require(row.get('helper_failure_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and row.get('repository_metadata_restored') is True and
                    row.get('helper_failure_uses_real_binary') is True,
                    'real helper failure reached capture/readiness or lost repository metadata')
        elif name in BLOCKED_HELPER_CASES:
            helper = row.get('blocked_helper', {})
            require(all(helper.get(key) is True for key in ('blocked_on_real_repository_lock', 'fixed_abi_only',
                    'legacy_and_control_references_not_inherited', 'inheritable_and_ambient_capabilities_empty',
                    'namespace_unchanged')) and row.get('observer_repository_lock_retired') is True and
                    row.get('capture_entered') is False and row.get('readiness_published') is False and
                    terminal.get('observed_helper', {}).get('reaped') is True,
                    'real helper cancellation lacks bounded isolation and retirement evidence')
            if name == 'helper-timeout':
                terminal_failure(terminal, 'helper', errno.ETIMEDOUT)
                require(row.get('bounded_helper_timeout_observed') is True and
                        terminal['observed_helper'].get('adopted_by_observer') is False,
                        'helper timeout was not owned by the real coordinator')
            else:
                require(row.get('helper_parent_death_observed') is True and
                        terminal['observed_helper'].get('adopted_by_observer') is True and
                        terminal['observed_helper'].get('returncode') == -signal.SIGKILL,
                        'real helper did not die with its exact parent')
        elif name == 'capture-failure':
            require(row.get('post_mutation_failure_terminal') is True and row.get('capture_entered') is True and
                    row.get('mounted_image_policy_mismatch') is True and row.get('readiness_published') is False,
                    'capture failure did not reach the native terminal boundary')
        else:
            ready = row.get('ready', {})
            process_fds, guard_fds = ready.get('startup_process_fds'), ready.get('child_guard_fds')
            child = ready.get('launchd_pid')
            require(type(child) is int and child > 0 and row.get('initial', {}).get('launchd_pid') == child and
                    isinstance(process_fds, list) and len(process_fds) == 1 and
                    isinstance(guard_fds, list) and len(guard_fds) == 1 and
                    all(type(fd) is int and fd > 2 for fd in process_fds + guard_fds) and
                    len(set(process_fds + guard_fds)) == 2 and
                    row.get('owner', {}).get('pidfd_processes') == {str(fd): child for fd in process_fds + guard_fds},
                    'startup process lifetime differs from original child/guard')
            require(row.get('ready', {}).get('startup_coordinator_joined') is True and
                    row['ready'].get('strict_helper_policy_enforced') is True and
                    row['ready'].get('installed_selector_joined') is True and row['ready'].get('selector_invoked') is True and
                    row['ready'].get('startup_filesystem_prepared') is True and
                    row['ready'].get('legacy_declarations_unused') is True and
                    row.get('live_gc', {}).get('selected_unique_retained') is True and
                    row['live_gc'].get('selected_image_retained') is True and
                    all(row.get('owner', {}).get(key) is True for key in ('namespace_unchanged',
                        'no_data_descriptor_before_release', 'real_startup_directories_preserved',
                        'ready_child_guard_retained', 'initial_process_lifetime_retained',
                        'namespace_reservation_exclusive')),
                    'startup live GC, strict helper or owned namespace handoff is incomplete')
            if name == 'parent-kill':
                require(row.get('abrupt_parent_death_observed') is True, 'startup kill control was not observed')
            else:
                validate_owner_final({'passed': True, 'observations': row.get('observations', {})}, value['entry_count'])
        if name == 'namespace-pin':
            require(row.get('namespace_only_gc', {}).get('selected_unique_retained') is True and
                    row['namespace_only_gc'].get('selected_image_retained') is True and
                    row.get('namespace_pin_outlived_all_processes') is True and
                    row.get('namespace_pin_closed') is True, 'namespace-only mount lifetime is incomplete')


def run_cases(root, fixture, uid, gid):
    result = {'kind': 'darling-composefs-startup-lifecycle', 'status': 'failed', 'cases': {},
              'startup_owner_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'all_children_reaped': False, 'outer_mounts_unchanged': False,
              'same_existing_namespace_through_capture': False, 'upstream_gc_lifetime_verified': False,
              'production_startup': False, **backing.UNQUALIFIED}
    result['entry_count'] = len(json.loads(fixture['generations']['a']['published_manifest'])['entries'])
    started = time.monotonic()
    mountinfo = Path('/proc/self/mountinfo').read_bytes()
    namespace = namespace_identity('self')
    try:
        require(os.getpid() == 1 and uid == gid == 1001, 'startup lifecycle requires the fixed native supervisor')
        for name in CASES:
            row = _case(root, fixture, uid, gid, name, namespace)
            result['cases'][name] = row
            require(row.get('status') == 'completed' and row.get('startup_owner_joined') is True and
                    row.get('startup_coordinator_joined') is True and row.get('installed_selector_joined') is True,
                    'startup lifecycle case failed: ' + name)
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        result['outer_mounts_unchanged'] = mountinfo == Path('/proc/self/mountinfo').read_bytes() and \
            namespace == namespace_identity('self')
        require(result['all_children_reaped'] and result['outer_mounts_unchanged'],
                'startup lifecycle cleanup did not preserve the outer supervisor')
        result.update(status='completed', startup_owner_joined=True, startup_coordinator_joined=True, installed_selector_joined=True,
                      same_existing_namespace_through_capture=True, upstream_gc_lifetime_verified=True)
        validate_result(result)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(status='failed', startup_owner_joined=False, startup_coordinator_joined=False, installed_selector_joined=False,
                      error=type(error).__name__ + ': ' + str(error))
    result['elapsed_ms'] = round((time.monotonic() - started) * 1000, 3)
    return bounded_startup_result(result)
