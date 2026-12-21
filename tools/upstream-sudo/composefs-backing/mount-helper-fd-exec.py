#!/usr/bin/env python3
"""Test-only adapter for tracing the dedicated helper's fixed descriptor ABI.

The bounded native observer supplies its protected fixture paths. Production
startup uses the C++ coordinator and never executes this Python adapter.
"""
import fcntl
import os
from pathlib import Path
import re
import sys


def main():
    if len(sys.argv) != 5:
        raise ValueError('expected helper, repository, target, selected digest')
    helper, repository, target, digest = sys.argv[1:]
    if not all(Path(value).is_absolute() for value in (helper, repository, target)) or \
            re.fullmatch('[0-9a-f]{64}', digest) is None:
        raise ValueError('invalid fixed helper fixture invocation')
    # Keep both originals above the ABI slots before either dup2. This also
    # handles a caller whose first open did not happen to return descriptor 3.
    held = []
    for path in (repository, target):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            held.append(fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 5))
        finally:
            os.close(fd)
    os.dup2(held[0], 3, inheritable=True)
    os.dup2(held[1], 4, inheritable=True)
    for fd in held:
        os.close(fd)
    os.execve(helper, [helper, digest], {'LC_ALL': 'C', 'OPENSSL_CONF': '/dev/null'})


if __name__ == '__main__':
    main()
