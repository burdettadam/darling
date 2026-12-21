#!/usr/bin/env python3
"""Select bounded compiler/linker diagnostics from a completed CI build log.

The full file is scanned for error locations; only small, merged line windows
are printed. Make/ninja summaries are separate from the underlying diagnostics.
This helper does not change the build result or retain artifacts.
"""
import hashlib
from pathlib import Path
import re

MAX_OUTPUT_BYTES = 32768
MAX_MATCHES = 24
BEFORE = 3
AFTER = 4
ANSI = re.compile(rb'\x1b\[[0-?]*[ -/]*[@-~]')
ERROR = re.compile(
    rb'(?:^|:\s+)(?:fatal\s+)?error:|undefined reference to|undefined symbol|'
    rb'^Undefined symbols for architecture|^CMake Error(?: at | in |:|$)|'
    rb'^(?:Killed|Segmentation fault|Aborted)(?: \(core dumped\))?\s*$|'
    rb'(?:^|/)(?:ld(?:\.(?:lld|gold|bfd))?|lld|collect2):.*'
    rb'(?:fatal|cannot find|not found)', re.I)
WRAPPER = re.compile(rb'^(?:g?make(?:\[\d+\])?:\s+\*\*\*|ninja: build stopped:|FAILED:)', re.I)
CLIPPED = b'\n[excerpt truncated at byte limit]\n'


def utf8_prefix(raw, limit):
    return raw[:max(0, limit)].decode('utf-8', 'ignore').encode('utf-8')


def intervals(matches, total_lines):
    result = []
    for number in matches:
        first, last = max(1, number - BEFORE), min(total_lines, number + AFTER)
        if result and first <= result[-1][1] + 1:
            result[-1][1] = max(result[-1][1], last)
        else:
            result.append([first, last])
    return result


def render_windows(path, windows, limit):
    result = bytearray()
    index = 0

    def append(value):
        available = limit - len(result) - len(CLIPPED)
        if len(value) > available:
            result.extend(utf8_prefix(value, available))
            result.extend(CLIPPED)
            return False
        result.extend(value)
        return True

    with path.open('rb') as stream:
        for number, raw in enumerate(stream, 1):
            while index < len(windows) and number > windows[index][1]:
                index += 1
            if index == len(windows):
                break
            first, last = windows[index]
            if number < first:
                continue
            if number == first and not append(('[lines %d-%d]\n' % (first, last)).encode()):
                break
            line = raw.decode('utf-8', 'replace').rstrip('\r\n')
            if not append(('%d: %s\n' % (number, line)).encode('utf-8')):
                break
    return bytes(result)


def fallback(path, size, limit):
    marker = b'\n[no compiler/linker error marker found; middle input omitted]\n'
    with path.open('rb') as stream:
        if size <= limit - len(CLIPPED):
            raw = stream.read().decode('utf-8', 'replace').encode('utf-8')
            if len(raw) <= limit:
                return raw
            return utf8_prefix(raw, limit - len(CLIPPED)) + CLIPPED
        half = (limit - len(marker)) // 2
        head = stream.read(half).decode('utf-8', 'replace').encode('utf-8')
        stream.seek(-half, 2)
        tail = stream.read(half).decode('utf-8', 'replace').encode('utf-8')
    return utf8_prefix(head, half) + marker + tail[-half:].decode('utf-8', 'ignore').encode('utf-8')


def render_build_diagnostics(path, limit=MAX_OUTPUT_BYTES):
    """Return valid UTF-8 text of at most limit bytes, including omission labels."""
    if not 1024 <= limit <= MAX_OUTPUT_BYTES:
        raise ValueError('diagnostic byte limit must be between 1024 and 32768')
    path = Path(path)
    selected = {'compiler/linker': [], 'build wrapper': []}
    counts = {key: 0 for key in selected}
    size = total_lines = 0
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for total_lines, raw in enumerate(stream, 1):
            size += len(raw)
            digest.update(raw)
            clean = ANSI.sub(b'', raw)
            kind = 'build wrapper' if WRAPPER.search(clean) else 'compiler/linker' if ERROR.search(clean) else None
            if kind is not None:
                counts[kind] += 1
                if len(selected[kind]) < MAX_MATCHES:
                    selected[kind].append(total_lines)
    header = ('Build diagnostic windows; original bytes: %d; lines: %d; SHA-256: %s\n'
              'Only selected context is shown; other input is omitted. This does not establish build success.\n'
              'Compiler/linker matches: %d; first %d selected. Build wrapper matches: %d; first %d selected.\n'
              'Additional matches beyond these selections are omitted. Output limit: %d UTF-8 bytes.\n' %
              (size, total_lines, digest.hexdigest(), counts['compiler/linker'], len(selected['compiler/linker']),
               counts['build wrapper'], len(selected['build wrapper']), limit)).encode()
    primary_title = b'\nCompiler/linker context:\n' if selected['compiler/linker'] else b'\nNo compiler/linker error marker found; bounded fallback context:\n'
    wrapper_title = b'\nBuild wrapper context (secondary failure summaries):\n' if selected['build wrapper'] else b''
    # Include the final newline needed before the workflow resumes commands.
    remaining = limit - len(header) - len(primary_title) - len(wrapper_title) - 1
    wrapper_limit = remaining // 4 if wrapper_title else 0
    primary_limit = remaining - wrapper_limit
    primary = (render_windows(path, intervals(selected['compiler/linker'], total_lines), primary_limit)
               if selected['compiler/linker'] else fallback(path, size, primary_limit))
    wrappers = (render_windows(path, intervals(selected['build wrapper'], total_lines), wrapper_limit)
                if wrapper_title else b'')
    result = header + primary_title + primary + wrapper_title + wrappers
    if not result.endswith(b'\n'):
        result += b'\n'
    if len(result) > limit:
        raise ValueError('diagnostic output exceeded its byte limit')
    return result.decode('utf-8')
