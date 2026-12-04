#!/usr/bin/env python3
"""Bounded native capture/drop qualification; no guest or authority activation."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SERVER = 'src/external/darlingserver'
REF = 'refs/heads/test/sudo-native-capture'
WORKFLOW = 'Native image generation and identity'


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


native = load('native_transition_publication', HERE / 'native.py')
spec = native.spec
require = native.require
ROOT_SOURCES = spec.PROGRAMS + tuple(spec.MODULE + '/' + name for name in
    ('native.py', 'spec.py', 'transition.py', 'transition-tests.py')) + (spec.WORKFLOW_PATH,)
UNITS = ('image-generation', 'guest-metadata', 'startup-directories', 'protected-installation',
         'filesystem-object', 'readable-object', 'filesystem-authority', 'filesystem-records',
         'filesystem-path-context', 'filesystem-path-resolver', 'utility')
SERVER_SOURCES = tuple('src/' + unit + '.cpp' for unit in UNITS) + (
    'tests/host/native_generation_native.cpp', 'tests/build-native-generation-transition.sh')


def git(root, *arguments):
    return subprocess.check_output(['/usr/bin/git', '-C', str(root), *arguments], timeout=15).decode().strip()


def read_regular(path):
    descriptor = os.open(path, native.READ)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= native.MAX_BYTES,
                'input is not a bounded regular file: ' + str(path))
        value = native.read_bounded(descriptor)
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        require(len(value) == before.st_size and all(getattr(before, field) == getattr(after, field) for field in fields),
                'input changed while reading: ' + str(path))
        return value
    finally:
        os.close(descriptor)


def files(root):
    """Bound the compiled units, every private header, and publisher/runner code."""
    server = root / SERVER
    names = list(ROOT_SOURCES) + [SERVER + '/' + name for name in SERVER_SOURCES]
    names += [str(path.relative_to(root)) for path in sorted((server / 'internal-include').rglob('*')) if path.is_file()]
    require(0 < len(names) <= 512 and len(names) == len(set(names)), 'invalid source membership')
    result = {}
    for relative in names:
        path = root / relative
        result[relative] = spec.digest(read_regular(path))
    return result


def source_identity(root):
    require(root.is_absolute() and root.resolve(strict=True) == root and HERE == root / spec.MODULE,
            'source checkout is not canonical')
    commit = os.environ['GITHUB_SHA']
    require(re.fullmatch('[0-9a-f]{40}', commit) and git(root, 'rev-parse', 'HEAD') == commit,
            'checkout does not match exact source commit')
    pin = git(root, 'ls-tree', 'HEAD', '--', SERVER).split()
    require(len(pin) == 4 and pin[:2] == ['160000', 'commit'] and pin[3] == SERVER,
            'missing exact server gitlink')
    server = root / SERVER
    require(git(server, 'rev-parse', 'HEAD') == pin[2], 'server differs from root gitlink')
    subprocess.run(['/usr/bin/git', '-C', str(server), 'diff', '--exit-code', 'HEAD', '--',
                    'src', 'internal-include', *SERVER_SOURCES[-2:]], check=True, stdout=subprocess.DEVNULL, timeout=15)
    require(not git(server, 'ls-files', '--others', '--', 'src', 'internal-include', *SERVER_SOURCES[-2:]),
            'untracked compilation inputs are not permitted')
    observed = files(root)
    for relative in ROOT_SOURCES:
        expected = subprocess.check_output(['/usr/bin/git', '-C', str(root), 'show', commit + ':' + relative], timeout=15)
        require(spec.digest(expected) == observed[relative], 'root source differs from commit: ' + relative)
    return {'root_commit': commit, 'server_commit': pin[2], 'files': observed}


def binary_hash(path):
    return spec.digest(read_regular(path))


def compiler_identity(driver):
    # Driver spelling selects C++ linking when clang++ is a symlink to clang.
    # Resolve only the file whose bytes are inventoried, not its invocation.
    binary = driver.resolve(strict=True)
    return {'path': str(driver), 'resolved_path': str(binary),
            'sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
            'version': subprocess.check_output([str(driver), '--version'], timeout=10).decode()}


def write_result(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def actor(program, generation, identifier, digest, uid, gid, wrong_digest=False):
    command = [str(program), str(generation), identifier, digest, str(uid), str(gid)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}, close_fds=True, bufsize=0)
    descriptor = None
    reaped = False
    result = {'wrong_digest': wrong_digest}
    try:
        descriptor = os.pidfd_open(process.pid)
        if wrong_digest:
            output, error = process.communicate(timeout=15)
            reaped = True
            require(len(output) <= 65536 and len(error) <= 65536, 'negative control output exceeds bound')
            result.update(returncode=process.returncode, stdout=output.decode(), stderr=error.decode())
            require(process.returncode == 71 and not output,
                    'wrong-digest capture did not terminate with EX_OSERR after mutation')
        else:
            ready = native.receive(process.stdout.fileno())
            require(set(ready) == {'ready', 'retained_descriptors', 'dumpable'} and ready['ready'] is True and
                    type(ready['retained_descriptors']) is int and ready['retained_descriptors'] > 0 and ready['dumpable'] == 0,
                    'consumer did not retain a successful protected capsule')
            observed = native.credentials(process.pid)
            require(observed['uids'] == [uid] * 4 and observed['gids'] == [gid] * 4 and
                    observed['groups'] == [gid] and not any(observed['capabilities'].values()),
                    'independent native credential observation differs after capture')
            process.stdin.write(b'G')
            process.stdin.close()
            process.stdin = None
            final = native.receive(process.stdout.fileno())
            require(final == {'passed': True, 'descriptors_retired': True, 'runtime_admitted': False},
                    'consumer did not retire its actual captured descriptors')
            require(select.select([descriptor], [], [], 10)[0], 'consumer did not terminate')
            output, error = process.communicate(timeout=5)
            reaped = True
            require(process.returncode == 0 and not output and len(error) <= 65536,
                    'consumer failed or emitted trailing protocol data')
            result.update(ready=ready, parent_observed_credentials=observed, final=final,
                          returncode=process.returncode, stderr=error.decode())
        result['child_reaped'] = True
        return result
    finally:
        try:
            if not reaped:
                if process.poll() is None:
                    process.kill()
                process.communicate(timeout=5)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    stream.close()


def native_run(args):
    result = {'kind': 'darling-native-capture-transition', 'nonce': args.nonce, 'status': 'failed',
              'native_capture_observed': False, 'root_fixture_removed': False, 'all_children_reaped': False,
              'commands': [], **spec.UNQUALIFIED}
    root, pin = None, None
    try:
        require(os.getresuid() == (0, 0, 0) and os.getresgid() == (0, 0, 0), 'actual native root IDs are required')
        require(sys.flags.isolated and sys.dont_write_bytecode, 'native driver requires python3 -I -B')
        require(args.checkout.is_absolute() and args.checkout.resolve(strict=True) == args.checkout and
                HERE == args.checkout / spec.MODULE, 'native driver must use its canonical checkout')
        require(0 < args.actor_uid < 4294967295 and 0 < args.actor_gid < 4294967295,
                'ordinary actor identity is required')
        require(re.fullmatch('[0-9a-f]{32}', args.nonce), 'invalid invocation identity')
        observed = files(args.checkout)
        require(spec.source_digest(observed) == args.source_digest, 'source changed before native execution')
        require(binary_hash(args.consumer) == args.consumer_hash, 'compiled consumer changed before native execution')
        result.update(source_files=observed, consumer_sha256=args.consumer_hash,
                      suid_dumpable_before=Path('/proc/sys/fs/suid_dumpable').read_text().strip())
        root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        os.chmod(root, 0o700)
        pin = os.open(root, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        code = root / 'code'
        code.mkdir(mode=0o700)
        for name in spec.PROGRAMS:
            target = code / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            raw = read_regular(args.checkout / name)
            require(spec.digest(raw) == observed[name], 'publisher source changed while copying')
            native.write_new(target, raw, 0o644)
        consumer = code / 'native-generation-transition'
        raw = read_regular(args.consumer)
        require(spec.digest(raw) == args.consumer_hash, 'consumer changed while copying')
        native.write_new(consumer, raw, 0o700)
        stage, declarations = native.stage_fixture(root, 'stage-transition', spec.FIRST)
        store = root / 'generations'
        store.mkdir(mode=0o700)
        completed = native.cli(code / spec.PROGRAMS[1], ['--staging', str(stage), '--declarations', str(declarations),
                    '--staging-id', args.nonce], 0, result['commands'], 'complete-transition-input')
        require(completed.get('completed') is True, 'complete image envelope was not produced')
        published = native.cli(code / spec.PROGRAMS[0], ['--staging', str(stage), '--store', str(store)],
                    0, result['commands'], 'publish-transition-input')
        generation = Path(published['generation_path'])
        require(generation.parent == store and re.fullmatch('generation-[0-9a-f]{32}', generation.name) and
                published.get('published') is True and published.get('selected') is False and
                published.get('native_root_protection_observed') is True and published.get('development_untrusted') is False,
                'input is not an actual unselected production publication')
        manifest = (generation / 'generation.json').read_bytes()
        digest = spec.digest(manifest)
        expected = json.loads(manifest)
        require(expected['entries'] == sorted(sum(spec.catalogs().values(), []), key=lambda value: value['path']),
                'published guest metadata differs from the fixed declaration policy')
        before = native.inventory(generation)
        result['publication'] = published
        result['positive'] = actor(consumer, generation, published['generation_id'], digest, args.actor_uid, args.actor_gid)
        # A syntactically valid independent digest mismatch is encountered after
        # the real credential changes. It must retire and exit, never return.
        changed = ('0' if digest[0] != '0' else '1') + digest[1:]
        result['wrong_digest'] = actor(consumer, generation, published['generation_id'], changed,
                                     args.actor_uid, args.actor_gid, wrong_digest=True)
        require(native.inventory(generation) == before, 'native fixture changed the publication')
        require(files(args.checkout) == observed and binary_hash(args.consumer) == args.consumer_hash,
                'source or consumer changed during native execution')
        result['suid_dumpable_after'] = Path('/proc/sys/fs/suid_dumpable').read_text().strip()
        require(result['suid_dumpable_after'] == result['suid_dumpable_before'], 'observed dumpability policy changed during fixture')
        result.update(native_capture_observed=True, all_children_reaped=True, status='passed')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if root is not None and pin is not None:
            try:
                native.cleanup_owned(root, pin)
                result['root_fixture_removed'] = True
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
            os.close(pin)
    return result


def controller(args):
    result = {'kind': 'darling-native-capture-run', 'status': 'blocked', 'native_launched': False,
              'native_capture_observed': False, **spec.UNQUALIFIED}
    work = None
    try:
        require(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                os.environ.get('GITHUB_REPOSITORY') == spec.REPOSITORY and os.environ.get('GITHUB_REF') == REF and
                os.environ.get('GITHUB_WORKFLOW') == WORKFLOW,
                'capture run requires the approved fork, branch, workflow and hosted runner')
        require(sys.flags.isolated and sys.dont_write_bytecode, 'controller requires python3 -I -B')
        uids, gids = os.getresuid(), os.getresgid()
        require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
                'controller requires actual ordinary native IDs')
        checkout = Path(os.environ['GITHUB_WORKSPACE'])
        source = source_identity(checkout)
        parent = Path(os.environ['RUNNER_TEMP'])
        name = 'native-capture-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
        require(re.fullmatch('native-capture-[0-9]+-[0-9]+', name) and parent.is_absolute() and
                parent.resolve(strict=True) == parent and args.work == parent / name, 'unexpected work namespace')
        args.work.mkdir(mode=0o700)
        work = args.work
        result['status'] = 'failed'
        write_result(work / 'sources-before.json', source)
        consumer = work / 'consumer'
        result['compiler'] = compiler_identity(Path('/usr/bin/clang++'))
        with (work / 'build.log').open('xb') as output:
            subprocess.run(['/bin/sh', str(checkout / SERVER / SERVER_SOURCES[-1]), str(consumer)],
                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'CXX': result['compiler']['path']}, stdin=subprocess.DEVNULL,
                stdout=output, stderr=subprocess.STDOUT, check=True, timeout=120)
        ordinary = subprocess.run([str(consumer), '--ordinary-refusal'], stdin=subprocess.DEVNULL,
                                  capture_output=True, check=True, timeout=10)
        (work / 'ordinary-refusal.log').write_bytes(ordinary.stdout + ordinary.stderr)
        require(source_identity(checkout) == source, 'source changed during compilation')
        artifact = binary_hash(consumer)
        nonce = os.urandom(16).hex()
        command = ['/usr/bin/sudo', '-n', '/usr/bin/timeout', '-s', 'KILL', '75', '/usr/bin/python3', '-I', '-B',
                   str(HERE / 'transition.py'), '--native', '--checkout', str(checkout), '--consumer', str(consumer),
                   '--consumer-hash', artifact, '--actor-uid', str(uids[0]), '--actor-gid', str(gids[0]),
                   '--nonce', nonce, '--source-digest', spec.source_digest(source['files'])]
        result.update(command=command, source=source, consumer_sha256=artifact, nonce=nonce, native_launched=True)
        with (work / 'native.json').open('xb') as output, (work / 'native.stderr').open('xb') as error:
            process = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=output, stderr=error,
                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}, close_fds=True, timeout=85)
        require((work / 'native.json').stat().st_size <= 1024 * 1024 and
                (work / 'native.stderr').stat().st_size <= 65536, 'native output exceeds bound')
        observation = json.loads((work / 'native.json').read_bytes())
        require(process.returncode == 0 and observation.get('status') == 'passed' and observation.get('nonce') == nonce and
                observation.get('native_capture_observed') is True and observation.get('root_fixture_removed') is True and
                observation.get('all_children_reaped') is True and observation.get('source_files') == source['files'] and
                observation.get('consumer_sha256') == artifact and all(observation.get(key) is False for key in spec.UNQUALIFIED),
                'native capture, cleanup or bound observations did not pass')
        after = source_identity(checkout)
        write_result(work / 'sources-after.json', after)
        require(after == source and binary_hash(consumer) == artifact, 'source or consumer changed after execution')
        result.update(status='passed', native_capture_observed=True, source_stable=True)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error))
        if result['native_launched']:
            result['status'] = 'failed'
    finally:
        if work is not None:
            write_result(work / 'report.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--native', action='store_true')
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--consumer', type=Path)
    parser.add_argument('--consumer-hash')
    parser.add_argument('--actor-uid', type=int)
    parser.add_argument('--actor-gid', type=int)
    parser.add_argument('--nonce')
    parser.add_argument('--source-digest')
    args = parser.parse_args()
    if args.native:
        if any(getattr(args, name) is None for name in
               ('checkout', 'consumer', 'consumer_hash', 'actor_uid', 'actor_gid', 'nonce', 'source_digest')):
            parser.error('native mode requires the fixed controller inputs')
        result = native_run(args)
    else:
        if args.work is None:
            parser.error('--work is required')
        result = controller(args)
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'passed' else 2 if result['status'] == 'blocked' else 1


if __name__ == '__main__':
    raise SystemExit(main())
