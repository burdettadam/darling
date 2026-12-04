#!/usr/bin/env python3
"""Local ordinary-process observation only; never releases the repository lock."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time


def main():
    assert len(sys.argv) == 3 and os.getuid() != 0
    helper, wrapper = (Path(value).resolve(strict=True) for value in sys.argv[1:])
    result = {'scope': 'actual ordinary-process helper observation; no coordinator or native mount qualification',
        'helper_sha256': hashlib.sha256(helper.read_bytes()).hexdigest(),
        'wrapper_sha256': hashlib.sha256(wrapper.read_bytes()).hexdigest(),
        'uid': os.getuid(), 'mount_attempted': False, 'repository_lock_released_while_helper_alive': False}
    with tempfile.TemporaryDirectory(prefix='coordinator-helper-observation-') as temporary:
        root = Path(temporary)
        repo, target = root / 'repo', root / 'mount'
        repo.mkdir()
        target.mkdir()
        lock = os.open(repo, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        proc = subprocess.Popen(['/usr/bin/python3', '-I', '-B', str(wrapper), str(helper),
            str(repo), str(target), 'a' * 64], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, close_fds=True)
        try:
            deadline = time.monotonic() + 3
            while True:
                syscall = Path('/proc', str(proc.pid), 'syscall').read_text().strip()
                fields = syscall.split()
                if len(fields) >= 3 and fields[:3] == ['73', '0x5', '0x1']:
                    break
                assert time.monotonic() < deadline, (syscall, proc.poll())
                time.sleep(0.01)
            descriptors = {path.name: os.readlink(path) for path in Path('/proc', str(proc.pid), 'fd').iterdir()}
            assert sorted(map(int, descriptors)) == list(range(6)), descriptors
            assert descriptors['0'] == '/dev/null'
            assert all(descriptors[str(fd)].startswith('pipe:[') for fd in (1, 2))
            assert descriptors['3'] == descriptors['5'] == str(repo) and descriptors['4'] == str(target)
            result.update(pid=proc.pid, syscall=syscall, descriptors=descriptors, observed=True)
        finally:
            proc.kill()
            stdout, stderr = proc.communicate(timeout=3)
            os.close(lock)
            assert proc.returncode == -signal.SIGKILL and not stdout and not stderr
            result.update(returncode=proc.returncode, helper_reaped=True, stdout_bytes=len(stdout),
                stderr_bytes=len(stderr), repository_lock_retired_after_helper=True)
    result['temporary_fixture_removed'] = not root.exists()
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
