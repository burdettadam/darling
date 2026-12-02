#!/usr/bin/env python3
"""Build and inspect Debian artifacts only after every earlier guest gate passes.

Run once through run-phase.py --phase package-artifacts. This uses the existing
Debian recipe in a separate exact source copy. It never invokes a package
installation command or starts a guest. Native lifecycle evidence stays absent.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
import acceptance
import package_artifacts as artifacts
import package_producer as producer

RECIPE = Path(__file__).resolve().parent
LOG_TAIL_BYTES = 16 * 1024
LOG_TAIL_LINES = 60
PUBLISHED_OUTPUTS = 64


def write_json(path, value):
    temporary = path.with_name(path.name + '.new')
    artifacts.write_new(temporary, value)
    temporary.replace(path)


def copy_sources(checkout, destination, submodules):
    """Copy tracked, materialized files, preserving links without copying .git."""
    if destination.exists() or destination.is_symlink():
        raise ValueError('Package source copy must be new')
    destination.mkdir(mode=0o700)
    summary, count = hashlib.sha256(), 0
    for prefix in ('', *sorted(submodules)):
        directory = checkout / prefix
        records = subprocess.check_output(['git', '-C', str(directory), 'ls-tree', '-rz', 'HEAD'])
        for record in filter(None, records.decode().split('\0')):
            metadata, name = record.split('\t', 1)
            mode, kind, unused = metadata.split()
            if mode == '160000':
                continue
            if kind != 'blob':
                raise ValueError('Unexpected tracked source object')
            relative = str(PurePosixPath(prefix) / name)
            value = producer.source_entry(checkout, relative)
            source, target = checkout / relative, destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if value[0] == 'symlink':
                target.symlink_to(value[1])
            else:
                with source.open('rb') as incoming, target.open('xb') as output:
                    shutil.copyfileobj(incoming, output)
                target.chmod(stat.S_IMODE(source.stat().st_mode))
            summary.update(json.dumps([relative, value], separators=(',', ':')).encode() + b'\n')
            count += 1
    producer.verify_source_copy(checkout, destination, submodules)
    return {'path': str(destination), 'tracked_objects': count, 'tracked_content_sha256': summary.hexdigest(),
            'git_metadata_copied': False, 'materialized_lfs_preserved': True}


def changed_archives(directory):
    changes = list(directory.glob('*.changes'))
    if len(changes) != 1:
        raise ValueError('Expected exactly one new Debian changes file')
    changes_path = artifacts.regular(changes[0])
    fields = artifacts.deb_fields(changes_path.read_bytes())
    if fields.get('source') != 'darling':
        raise ValueError('Debian changes file identifies another source package')
    listed = {}
    for line in fields.get('checksums-sha256', '').splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 3 or not re.fullmatch('[a-f0-9]{64}', parts[0]) or not parts[1].isdecimal():
            raise ValueError('Malformed Debian changes checksum entry')
        checksum, size, name = parts
        if '/' in name or artifacts.member_name(name) != name or name in listed:
            raise ValueError('Duplicate or unsafe Debian changes filename')
        path = artifacts.regular(directory / name)
        if path.stat().st_size != int(size) or artifacts.digest(path) != checksum:
            raise ValueError('Debian build output differs from its changes checksum: ' + name)
        listed[name] = {'sha256': checksum, 'size': int(size)}
    file_names = []
    for line in fields.get('files', '').splitlines():
        if line.strip():
            parts = line.split()
            if len(parts) != 5:
                raise ValueError('Malformed Debian changes Files entry')
            file_names.append(parts[-1])
    if len(set(file_names)) != len(file_names) or set(file_names) != set(listed):
        raise ValueError('Debian changes file inventories disagree')
    archives = sorted(directory / name for name in listed if name.endswith(('.deb', '.ddeb')))
    actual = set(directory.glob('*.deb')) | set(directory.glob('*.ddeb'))
    if not archives or set(archives) != actual:
        raise ValueError('Debian archive set is empty, stale or omitted from build metadata')
    return archives, {'path': str(changes_path), 'sha256': artifacts.digest(changes_path),
                      'version': fields.get('version'), 'binary': fields.get('binary'), 'outputs': listed}


def command(command, cwd, environment, phase, *, timeout=7200):
    out, err = phase / 'logs/build.stdout', phase / 'logs/build.stderr'
    with out.open('xb') as stdout, err.open('xb') as stderr:
        process = subprocess.Popen(command, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            status = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            status = 124
    return {'command_sha256': hashlib.sha256(json.dumps(command).encode()).hexdigest(),
            'working_directory': str(cwd), 'status': status, 'timeout_seconds': timeout,
            'stdout': {'path': str(out.relative_to(phase.parent)), 'sha256': artifacts.digest(out)},
            'stderr': {'path': str(err.relative_to(phase.parent)), 'sha256': artifacts.digest(err)}}


def verify_identity(work, checkout, source, source_sha, original_digest):
    """The original receipt is immutable, including on a failed native build."""
    path = artifacts.regular(work / 'runtime-inputs.json')
    if artifacts.digest(path) != original_digest:
        raise ValueError('Original runtime receipt bytes changed during package preparation')
    # Always verify the original checkout/runtime independently of a build copy.
    producer.verify_sources(work, checkout, checkout, source_sha)
    if source is not None:
        expected = json.loads(path.read_text())
        producer.verify_source_copy(checkout, source, expected['darling']['submodules'])
    if artifacts.digest(path) != original_digest:
        raise ValueError('Original runtime receipt changed during identity verification')
    return {'status': 'verified', 'source_sha': source_sha,
            'runtime_receipt_sha256': original_digest, 'source_copy_checked': source is not None}


def publish_report(phase, report):
    """Keep compact provenance and bounded diagnostics in the hosted job log."""
    keys = ('format', 'kind', 'source_sha', 'run_id', 'status', 'guest_execution',
            'installation_changed', 'package_manager_qualified', 'support_scope',
            'runtime_receipt_sha256', 'system_inventory_sha256', 'source_copy',
            'commands', 'problems', 'archive_count', 'archives_receipt_sha256',
            'generation_scope', 'identity_before', 'identity_after', 'candidate_summary')
    public = {key: report[key] for key in keys if key in report}
    metadata = report.get('debian_build_metadata')
    if metadata is not None:
        outputs = sorted(metadata['outputs'].items())
        public['debian_build_metadata'] = {
            key: metadata[key] for key in ('path', 'sha256', 'version')}
        public['debian_build_metadata'].update(outputs=dict(outputs[:PUBLISHED_OUTPUTS]),
            output_count=len(outputs), outputs_omitted=max(0, len(outputs) - PUBLISHED_OUTPUTS))
    print('Debian artifact report: ' + json.dumps(public, sort_keys=True))
    for name in ('build.stdout', 'build.stderr'):
        path = phase / 'logs' / name
        if not path.exists():
            continue
        try:
            with path.open('rb') as stream:
                size = stream.seek(0, os.SEEK_END)
                stream.seek(max(0, size - LOG_TAIL_BYTES))
                lines = stream.read(LOG_TAIL_BYTES).decode(errors='replace').splitlines()
            print('Debian artifact %s tail (at most %d lines/%d bytes; original %d bytes):'
                  % (name, LOG_TAIL_LINES, LOG_TAIL_BYTES, size))
            for line in lines[-LOG_TAIL_LINES:]:
                # JSON quoting preserves unusual compiler output without
                # interpreting it as job-log workflow command syntax.
                print('  ' + json.dumps(line))
        except OSError as error:
            # Publishing diagnostics must not change the recorded build result.
            print('Debian artifact log tail unavailable: ' + str(error), file=sys.stderr)


def prepare(work, checkout, source_sha, run_id, environment):
    phase = work / 'package-artifacts'
    phase.mkdir(mode=0o700)
    (phase / 'results').mkdir()
    (phase / 'logs').mkdir()
    report = {'format': 1, 'kind': 'sudo-package-artifact-preparation', 'source_sha': source_sha,
        'run_id': run_id, 'status': 'failed', 'guest_execution': False, 'installation_changed': False,
        'package_manager_qualified': False, 'commands': [], 'problems': [],
        'generation_scope': 'combined Debian binary packages (-b), native amd64 and x86_64 guest slices',
        'support_scope': {'intended_startup_mode': 'Root', 'observed_startup_mode': None,
                          'rootless_qualified': False, 'nonroot_qualified': False, 'storage_migration': False}}
    original_digest, copied_source, inspected = None, None, None
    try:
        prerequisites = acceptance.collect(work, source_sha, run_id)
        artifacts.write_new(phase / 'results/prerequisites.json', prerequisites)
        missing = [gate['gate'] for gate in prerequisites['gates']
                   if gate['gate'] != producer.PACKAGE_GATE and gate['status'] != 'passed']
        report['runtime_receipt_sha256'] = prerequisites['receipt'].get('sha256')
        if prerequisites['receipt']['status'] != 'passed' or missing:
            report.update(status='blocked', problems=missing or ['Source/runtime receipt is not qualified'])
        else:
            # This repeats live source/runtime verification and exact sealed
            # canonical system inventory comparison before copying or building.
            unused, checksum, runtime_checksum = producer.qualified_inventory(
                work, checkout, checkout, source_sha, run_id)
            report.update(system_inventory_sha256=checksum, runtime_receipt_sha256=runtime_checksum)
            original_digest = runtime_checksum
            report['identity_before'] = verify_identity(work, checkout, None, source_sha, original_digest)
            for path in ('/usr/bin/debuild', artifacts.DPKG_DEB, artifacts.candidate.DPKG):
                if not Path(path).is_file() or not os.access(path, os.X_OK):
                    raise ValueError('Required native Debian tool is unavailable: ' + path)
            expected = json.loads((work / 'runtime-inputs.json').read_text())
            source = phase / 'source'
            report['source_copy'] = copy_sources(checkout, source, expected['darling']['submodules'])
            copied_source = source
            producer.verify_sources(work, checkout, source, source_sha)
            build_environment = dict(environment)
            build_environment.update(DARLING_SUDO_PROVIDER='qualified-stage', DARLING_DEB_ARCHS='x86_64',
                DARLING_SUDO_WORK=str(work), DARLING_SUDO_VERIFIED_CHECKOUT=str(checkout),
                DARLING_SUDO_SOURCE_SHA=source_sha, DARLING_SUDO_RUN_ID=run_id, CCACHE_DISABLE='1')
            # The existing no-option path uses debuild -b, so both package
            # classes share one recipe-generated source version/changelog.
            result = command(['sh', str(source / 'tools/debian/make-deb')],
                             source, build_environment, phase)
            report['commands'].append(result)
            if result['status'] != 0:
                raise ValueError('Existing Debian recipe failed with status ' + str(result['status']))
            producer.verify_sources(work, checkout, source, source_sha)
            archives, changes = changed_archives(phase)
            selection = source / 'debbuild/sudo-package-selection.json'
            inspected = artifacts.inspect_artifacts(selection, archives)
            names = {item['control']['package'] for item in inspected['archives']}
            declared = set(re.split(r'[\s,]+', changes['binary'] or '')) - {''}
            if names != declared or any(item['control']['version'] != changes['version'] for item in inspected['archives']):
                raise ValueError('Native archive identities disagree with the actual build metadata')
            inspected['debian_build_metadata'] = changes
            inspected['source_copy'] = report['source_copy']
            candidate = inspected['candidate_set']
            projection = candidate['runtime_projection']
            report.update(status='inspected', archive_count=len(archives), debian_build_metadata=changes,
                candidate_summary={'source_package': candidate['source_package'], 'version': candidate['version'],
                    'native_package': candidate['native_package'], 'cli_packages': candidate['cli_closure']['packages'],
                    'excluded_packages': [item['package'] for item in candidate['cli_closure']['excluded_packages']],
                    'runtime_projection_sha256': hashlib.sha256(json.dumps(projection, sort_keys=True).encode()).hexdigest(),
                    'runtime_differing_paths': projection['differing_paths'],
                    'runtime_qualified': False, 'baseline_supplied': False})
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, artifacts.tarfile.TarError) as error:
        report['status'] = 'failed'
        report['problems'].append(str(error))
    finally:
        if original_digest is not None:
            try:
                report['identity_after'] = verify_identity(work, checkout, copied_source, source_sha, original_digest)
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                report['identity_after'] = {'status': 'failed', 'problem': str(error)}
                report['status'] = 'failed'
                report['problems'].append('Final source/original runtime verification failed: ' + str(error))
    if report['status'] == 'inspected':
        # No successful archive evidence is published until final identity
        # verification succeeds. A failing build/inspection still records it.
        artifacts.write_new(phase / 'results/archives.json', inspected)
        report['archives_receipt_sha256'] = artifacts.digest(phase / 'results/archives.json')
    write_json(phase / 'results/report.json', report)
    value = 'blocked' if report['status'] == 'blocked' else ('0' if report['status'] == 'inspected' else '1')
    with (work / 'results/package-artifacts.status').open('x') as stream:
        stream.write(value + '\n')
    print('Debian artifact preparation: ' + report['status'])
    for problem in report['problems']:
        print(problem, file=sys.stderr)
    publish_report(phase, report)
    return 0 if report['status'] == 'inspected' else 1


def main():
    if len(sys.argv) != 1:
        raise ValueError('Artifact runner uses the explicit qualification workflow environment')
    environment = dict(os.environ)
    if (environment.get('GITHUB_ACTIONS') != 'true' or environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != 'burdettadam/darling' or os.getuid() == 0 or
            environment.get('DARLING_PREFIX') != '/usr' or environment.get('DARLING_ROOT') != '/usr/libexec/darling'):
        raise ValueError('Artifact preparation requires the ordinary user on the public disposable runner')
    for name in ('SUDO_DARLING_EXPERIMENT', 'DARLING_SRC', 'GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'RUNNER_TEMP'):
        if not environment.get(name):
            raise ValueError(name + ' is required')
    work, checkout = map(Path, (environment['SUDO_DARLING_EXPERIMENT'], environment['DARLING_SRC']))
    producer.canonical(work)
    producer.canonical(checkout)
    if (Path(environment['RUNNER_TEMP']).resolve() not in work.parents or
            checkout / 'tools/upstream-sudo' != RECIPE or checkout == work or
            checkout in work.parents or work in checkout.parents):
        raise ValueError('Artifact work and exact source must be separate canonical experiment inputs')
    source_sha = environment['GITHUB_SHA']
    run_id = environment['GITHUB_RUN_ID'] + ':' + environment['GITHUB_RUN_ATTEMPT']
    if not re.fullmatch('[a-f0-9]{40}', source_sha) or not re.fullmatch('[0-9]+:[0-9]+', run_id):
        raise ValueError('Expected the full candidate SHA and GitHub run:attempt')
    os.umask(0o077)
    return prepare(work, checkout, source_sha, run_id, environment)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
