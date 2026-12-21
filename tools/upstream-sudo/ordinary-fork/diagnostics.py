#!/usr/bin/env python3
"""Bounded diagnostic-only output, including when the ordinary job fails before boot."""
import json
import os
from pathlib import Path
import sys

MAX_JSON = 1024 * 1024
MAX_TAIL = 32768


def snapshot(work, outcome):
    result = {'format': 1, 'scope': 'diagnostic-only', 'outcome': outcome, 'files': {}}
    for name in ('fork-report.json', 'commands.json', 'serial.log', 'indexed-serial.log', 'build.log'):
        path = work / name
        if not path.is_file() or path.is_symlink():
            continue
        size = path.stat().st_size
        entry = {'bytes': size}
        if name.endswith('.json') and size <= MAX_JSON:
            try:
                with path.open('rb') as stream:
                    raw = stream.read(MAX_JSON + 1)
                if len(raw) <= MAX_JSON:
                    entry['json'] = json.loads(raw)
            except (ValueError, OSError):
                entry['parse_error'] = True
        elif outcome != 'success' and name.endswith('.log'):
            with path.open('rb') as stream:
                stream.seek(max(0, size - MAX_TAIL))
                entry['tail'] = stream.read(MAX_TAIL).decode('utf-8', errors='replace')
        result['files'][name] = entry
    return result


def main():
    work, outcome = Path(sys.argv[1]), sys.argv[2]
    data = snapshot(work, outcome)
    # A single escaped JSON line cannot be interpreted as workflow commands.
    print(json.dumps(data, ensure_ascii=True, sort_keys=True))
    with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a') as summary:
        summary.write('# Ordinary fork/birth diagnostics\n\n')
        summary.write('Diagnostic-only; not qualification evidence.\n\n')
        summary.write('Available bounded files: ' + ', '.join(data['files']) + '\n')


if __name__ == '__main__':
    main()
