#!/usr/bin/env python3
"""Set aside one unchanged old dylib in a stopped NonRoot test prefix."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import delivery

spec = importlib.util.spec_from_file_location(
    'publisher', HERE.parent / 'install/publish-image-generation.py')
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
require = publisher.require


def prepare(runtime, prefix, library, previous):
    uid, gid = os.geteuid(), os.getegid()
    require(uid and gid and os.getresuid() == (uid,) * 3 and os.getresgid() == (gid,) * 3,
            'ordinary native IDs required')
    require(runtime != prefix and runtime not in prefix.parents and prefix not in runtime.parents
            and previous.is_absolute() and previous == previous.resolve(strict=True)
            and prefix not in previous.parents, 'use independent inputs')
    with publisher.BoundDirectory(runtime) as lower, publisher.BoundDirectory(prefix, private=True) as upper:
        fcntl.flock(upper.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        receipt = delivery.inspect_startup(runtime)
        require(not receipt['blockers'], 'installed startup inputs are incomplete')
        item = receipt['dependencies'].get(library)
        require(item and library.startswith('/usr/lib/') and library.endswith('.dylib')
                and item['path'] == library, 'expected a physical startup library')
        delivery.check_copied_runtime(receipt, prefix, runtime)
        require(receipt['blockers'] == ['Copied runtime bytes differ: ' + library],
                'expected only one stale startup library')
        with publisher.opened(previous, publisher.READ) as source:
            original = os.fstat(source)
            require(stat.S_ISREG(original.st_mode), 'previous library must be regular')
            _, old_hash = publisher.hash_descriptor(source, publisher.MAX_FILE)
            publisher.same_named(None, previous, source, original)
        require(old_hash == receipt['copied_runtime'][library]['sha256'],
                'copied library differs from previous installation')

        relative = library[1:]
        with publisher.parent_of(lower.fd, relative) as (src, leaf), \
                publisher.parent_of(upper.fd, relative) as (dst, name), \
                publisher.opened(leaf, publisher.READ, src) as new, \
                publisher.opened(name, publisher.READ, dst) as old:
            found, wanted = os.fstat(old), os.fstat(new)
            require(stat.S_ISREG(found.st_mode) and stat.S_ISREG(wanted.st_mode)
                    and found.st_nlink == wanted.st_nlink == 1 and not os.path.samestat(original, found)
                    and found.st_uid == uid and found.st_gid == gid
                    and found.st_mtime_ns == wanted.st_mtime_ns
                    and stat.S_IMODE(found.st_mode) == stat.S_IMODE(wanted.st_mode)
                    and not found.st_mode & 0o7022 and not os.listxattr(old)
                    and publisher.mount_id(old) == publisher.mount_id(upper.fd)
                    and publisher.mount_id(new) == publisher.mount_id(lower.fd),
                    'expected unchanged single-link library metadata on each filesystem')
            require(publisher.hash_descriptor(old, publisher.MAX_FILE)[1] == old_hash
                    and publisher.hash_descriptor(new, publisher.MAX_FILE)[1] == item['sha256'],
                    'library changed during inspection')
            launcher = runtime.parent.parent / 'bin/darling'
            subprocess.run([sys.executable, '-I', '-B', str(HERE / 'runtime-stopped.py'),
                            str(prefix), str(launcher)], check=True, stdout=subprocess.PIPE)
            lower.revalidate()
            upper.revalidate()
            publisher.same_named(src, leaf, new, wanted)
            publisher.same_named(dst, name, old, found)
            backup = '.darling-previous-' + old_hash
            publisher.rename_no_replace(dst, name, backup)
            os.fsync(dst)
            require(os.path.samestat(found, os.stat(backup, dir_fd=dst, follow_symlinks=False)),
                    'backup identity changed, inspect the stopped prefix')
            return {'backup': backup, 'library': library, 'previous': old_hash,
                    'expected': item['sha256'], 'replacement_qualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', required=True, type=Path)
    parser.add_argument('--copied-runtime-root', required=True, type=Path)
    parser.add_argument('--library', required=True)
    parser.add_argument('--previous-library', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.runtime_root, args.copied_runtime_root,
                             args.library, args.previous_library), sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, struct.error) as error:
        sys.exit(str(error))
