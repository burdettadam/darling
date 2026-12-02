#!/usr/bin/env python3
"""Inspect the pinned historical shim release without installing or executing it.

This is a read-only archive preflight, not a package lifecycle producer. Only
the repository's fixed official-release specification is accepted by the CLI.
Temporary files contain opaque Debian archives, never extracted package trees.
"""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
import package_artifacts as artifacts
import package_candidate as candidate

SPEC = Path(__file__).resolve().parent / 'package-baseline/official-20260608.json'
CONTROL_FIELDS = ('package', 'version', 'architecture', 'source', 'depends',
                  'pre-depends', 'conflicts', 'breaks', 'replaces', 'provides',
                  'multi-arch', 'essential')
MAX_ZIP_BYTES = 256 * 1024 ** 2
MAX_ZIP_MEMBERS = 64
MAX_CANDIDATE_BYTES = 256 * 1024 ** 2
COMMAND_TIMEOUT = 600


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def load_spec(*, with_digest=False):
    artifacts.regular(SPEC)
    with SPEC.open('rb') as stream:
        data = stream.read(1024 ** 2 + 1)
    if len(data) > 1024 ** 2:
        raise ValueError('Baseline specification exceeds its size bound')
    value = json.loads(data)
    if (value.get('format') != 1 or
            value.get('kind') != 'darling-official-shim-baseline-spec' or
            value['source_association']['independent_source_to_binary_provenance_verified'] is not False or
            value['source_association']['recursive_checkout_verified'] is not False or
            value['published_build']['release_asset_binding_verified'] is not False):
        raise ValueError('Unsupported historical baseline specification or provenance claim')
    return (value, hashlib.sha256(data).hexdigest()) if with_digest else value


def check_zip_members(archive, expected):
    """Require the complete published container, including excluded packages."""
    infos = archive.infolist()
    if not 0 < len(infos) <= MAX_ZIP_MEMBERS or len(infos) != len(expected):
        raise ValueError('Historical ZIP has a missing or additional member')
    pins = {entry['path']: entry for entry in expected}
    if len(pins) != len(expected) or len({item.filename for item in infos}) != len(infos):
        raise ValueError('Historical ZIP has duplicate members')
    if {item.filename for item in infos} != set(pins):
        raise ValueError('Historical ZIP member names differ from the published archive')
    total = 0
    for item in infos:
        name = item.filename
        if item.orig_filename != name or not name.isascii():
            raise ValueError('Historical ZIP has an ambiguous member name')
        artifacts.member_name(name, directory=item.is_dir())
        pin = pins[name]
        mode = item.external_attr >> 16
        kind = 'directory' if item.is_dir() else 'file'
        if (pin['kind'] != kind or item.file_size != pin['size'] or item.flag_bits & 1 or
                item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) or
                (kind == 'directory' and (not stat.S_ISDIR(mode) or item.file_size != 0)) or
                (kind == 'file' and not stat.S_ISREG(mode))):
            raise ValueError('Historical ZIP member type, size or encoding differs: ' + name)
        total += item.file_size
    if total > MAX_ZIP_BYTES:
        raise ValueError('Historical ZIP uncompressed size exceeds its inspection bound')
    return infos


def inspect_release(archive_path, specification):
    """Archive checks shared with synthetic controls; callers supply trust pins.

    The command-line caller always uses load_spec(), never a user-supplied
    specification. This function alone establishes no release provenance.
    """
    artifacts.regular(archive_path)
    pin = specification['archive']
    if (not 0 < pin['size'] <= MAX_ZIP_BYTES or archive_path.stat().st_size != pin['size'] or
            artifacts.digest(archive_path) != pin['sha256']):
        raise ValueError('Historical ZIP size or SHA-256 differs from the pinned release')
    pins = {entry['path']: entry for entry in pin['members']}
    selected = {value['archive_member']: name
                for name, value in specification['cli_packages'].items()}
    if len(selected) != len(specification['cli_packages']) or not set(selected).issubset(pins):
        raise ValueError('Baseline CLI archive selection is missing or ambiguous')
    parsed = {}
    with tempfile.TemporaryDirectory(prefix='darling-baseline-inspection-') as temporary:
        with zipfile.ZipFile(archive_path) as archive:
            infos = check_zip_members(archive, pin['members'])
            for index, info in enumerate(infos):
                if info.is_dir():
                    continue
                output = None
                try:
                    # Never use an archive-controlled filename as a filesystem path.
                    path = Path(temporary).resolve() / ('archive-' + str(index) + '.deb')
                    if info.filename in selected:
                        output = path.open('xb')
                    checksum, count = hashlib.sha256(), 0
                    with archive.open(info) as stream:
                        for block in iter(lambda: stream.read(1024 ** 2), b''):
                            count += len(block)
                            if count > pins[info.filename]['size']:
                                raise ValueError('Historical ZIP member exceeds its declared size')
                            checksum.update(block)
                            if output is not None:
                                output.write(block)
                finally:
                    if output is not None:
                        output.close()
                if count != pins[info.filename]['size'] or checksum.hexdigest() != pins[info.filename]['sha256']:
                    raise ValueError('Historical Debian archive bytes differ: ' + info.filename)
                if info.filename in selected:
                    name = selected[info.filename]
                    value = artifacts.inspect_deb(path)
                    expected = specification['cli_packages'][name]
                    fields = {field: value['control'].get(field) for field in CONTROL_FIELDS}
                    if (value['sha256'] != expected['archive_sha256'] or
                            value['size'] != expected['archive_size'] or
                            fields != expected['control_fields'] or
                            value['conffiles'] != expected['conffiles'] or
                            value['control_members'] != expected['control_members']):
                        raise ValueError('Historical native package identity, relationships or control payload differs: ' + name)
                    value['archive_member'] = info.filename
                    # The temporary filename is not a reusable input or package identity.
                    del value['path']
                    parsed[name] = value
    if artifacts.digest(archive_path) != pin['sha256'] or archive_path.stat().st_size != pin['size']:
        raise ValueError('Historical ZIP changed during inspection')
    if set(parsed) != set(specification['cli_packages']):
        raise ValueError('Historical CLI archive set is incomplete')
    return parsed


def baseline_closure(packages):
    """Resolve the old concrete CLI edges without imposing the new core split."""
    pending, selected, edges, external = ['darling-cli'], set(), [], []
    while pending:
        name = pending.pop(0)
        if name in selected:
            continue
        if name not in packages:
            raise ValueError('Historical CLI dependency is absent: ' + name)
        selected.add(name)
        fields = packages[name]['control']
        if (fields['architecture'] != 'amd64' or fields.get('source') != 'darling' or
                fields.get('provides', '').strip()):
            raise ValueError('Unsupported historical package architecture, source or provider')
        for field in ('pre-depends', 'depends'):
            for clause in candidate.relationships(fields.get(field, '')):
                options = clause['alternatives']
                internal = [value for value in options if value['package'] == 'darling' or
                            value['package'].startswith('darling-')]
                if not internal:
                    external.append(dict(clause, package=name, field=field))
                    continue
                if len(internal) != 1 or len(options) != 1:
                    raise ValueError('Historical dependency alternatives need native resolution')
                target = internal[0]['package']
                if target not in packages or not candidate.satisfies(internal[0], packages[target]):
                    raise ValueError('Historical CLI dependency is missing or unsatisfied: ' + target)
                edges.append(dict(clause, package=name, field=field, selected_package=target))
                pending.append(target)
    if selected != set(packages):
        raise ValueError('Historical package set contains an unrelated CLI component')
    versions = {value['control']['version'] for value in packages.values()}
    if len(versions) != 1:
        raise ValueError('Historical package versions differ')
    return {'root': 'darling-cli', 'packages': sorted(selected), 'edges': edges,
            'external_dependencies': external, 'native_dependency_resolution_qualified': False}


def anchor_projection(packages, specification):
    projected = {}
    for path, expected in specification['anchors'].items():
        value = candidate.resolve_runtime(packages, path)
        comparable = {key: item for key, item in value['file'].items() if key != 'header64'}
        if (value['package'] != expected['package'] or comparable != expected['file'] or value['links']):
            raise ValueError('Historical packaged anchor owner, bytes or metadata differs: ' + path)
        if expected['native_elf']:
            value['native_elf'] = candidate.native_elf(value['file'])
        projected[path] = value
    return {'kind': 'archive-derived-baseline-expectation', 'files': projected,
            'observed_runtime': False, 'runtime_qualified': False}


def compare_candidate(path, baseline_version):
    """Compare actual archive versions; no candidate source/payload qualification."""
    artifacts.regular(path)
    if path.stat().st_size > MAX_CANDIDATE_BYTES:
        raise ValueError('Candidate CLI archive exceeds its inspection bound')
    value = artifacts.inspect_deb(path)
    fields = value['control']
    if (fields['package'] != 'darling-cli' or fields['architecture'] != 'all' or
            fields.get('source') not in ('darling', 'darling (' + fields['version'] + ')')):
        raise ValueError('Expected the actual current darling-cli architecture-all archive')
    command = [candidate.DPKG, '--compare-versions', baseline_version, 'lt', fields['version']]
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    if result.returncode != 0:
        raise ValueError('Historical package version is not strictly older, or native comparison failed')
    return {'baseline_version': baseline_version, 'candidate': candidate.identity(value),
            'command': command, 'status': result.returncode, 'strictly_older': True,
            'candidate_source_or_selected_payload_verified': False,
            'upgrade_qualified': False}


def inspect_baseline(archive_path, candidate_path=None):
    specification, spec_digest = load_spec(with_digest=True)
    packages = inspect_release(archive_path, specification)
    closure = baseline_closure(packages)
    projection = anchor_projection(packages, specification)
    comparison = (compare_candidate(candidate_path, packages['darling-cli']['control']['version'])
                  if candidate_path is not None else None)
    if artifacts.digest(SPEC) != spec_digest:
        raise ValueError('Historical baseline specification changed during inspection')
    summarized = {}
    for name, value in sorted(packages.items()):
        summarized[name] = {key: value[key] for key in
                           ('archive_member', 'sha256', 'size', 'control', 'control_members', 'conffiles')}
        summarized[name].update(payload_member_count=len(value['members']),
                               payload_inventory_sha256=canonical_digest(value['members']))
    return {'format': 1, 'kind': 'darling-historical-package-baseline-inspection',
            'baseline_id': specification['id'], 'specification_sha256': spec_digest,
            'archive': {'path': str(archive_path), 'sha256': specification['archive']['sha256'],
                        'size': specification['archive']['size'],
                        'all_member_hashes_verified': True},
            'release_association': specification['release'],
            'source_association': specification['source_association'],
            'published_build': specification['published_build'],
            'provenance_scope': 'pinned official release bytes and reviewed tag metadata; no independent source-to-binary build proof',
            'packages': summarized, 'cli_closure': closure, 'anchor_projection': projection,
            'candidate_version_comparison': comparison,
            'archive_inspection_passed': True, 'guest_execution': False,
            'installation_changed': False, 'package_manager_qualified': False,
            'native_dependency_resolution_qualified': False, 'runtime_qualified': False,
            'rollback_qualified': False, 'original_runtime_restoration_qualified': False,
            'qualification_scope': 'archive preflight only; no package lifecycle status or JUnit is produced'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--candidate-cli', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists() or output.is_symlink() or output.parent.resolve() != output.parent or not output.parent.is_dir():
        parser.error('Output must be a new file in an existing canonical directory')

    def expired(unused_signum, unused_frame):
        raise TimeoutError('Historical baseline inspection exceeded its command bound')

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(COMMAND_TIMEOUT)
    try:
        receipt = inspect_baseline(args.archive.absolute(),
                                   args.candidate_cli.absolute() if args.candidate_cli else None)
        with output.open('x') as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.write('\n')
        print('Historical baseline archive inspection passed; native lifecycle remains unqualified.')
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile,
            subprocess.SubprocessError) as error:
        print('Historical baseline inspection failed: ' + str(error), file=sys.stderr)
        return 1
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


if __name__ == '__main__':
    raise SystemExit(main())
