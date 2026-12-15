#!/usr/bin/env python3
"""Curate the exact ordinary integration, acceptance and composition receipts."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

SCRATCH = Path('/workspace/scratch/b727ada4b839')
ROOT = Path('/workspace/scratch/8c7f57c41726/darling')
OUT = ROOT / 'tools/upstream-sudo/local-evidence/open-capacity-runtime-composition-2026-12-03'
COMBINED = SCRATCH / 'combined-open-description-capacity-runtime-metadata'
ACCEPTANCE = SCRATCH / 'acceptance-open-description-capacity-runtime-metadata'
COMPOSITION = SCRATCH / 'composed-open-description-capacity'
OUT.mkdir(parents=True, exist_ok=False)
large = {}
overlays = {}
git_inputs = {}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def retain(name, data):
    if isinstance(data, str):
        data = data.encode()
    data.decode('utf-8')
    if len(data) <= 160000:
        target = OUT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == data
        else:
            target.write_bytes(data)
        return
    if name in large:
        assert large[name]['sha256'] == sha(data)
        return
    parts = []
    offset = 0
    while offset < len(data):
        end = min(offset + 160000, len(data))
        if end < len(data):
            newline = data.rfind(b'\n', offset, end)
            if newline >= offset:
                end = newline + 1
            else:
                while True:
                    try:
                        data[offset:end].decode('utf-8')
                        break
                    except UnicodeDecodeError:
                        end -= 1
        piece = data[offset:end]
        relative = 'segments/' + name.replace('/', '__') + f'.part-{len(parts) + 1:03d}.txt'
        retain(relative, piece)
        parts.append(dict(path=relative, offset=offset, bytes=len(piece), sha256=sha(piece)))
        offset = end
    assert b''.join((OUT / row['path']).read_bytes() for row in parts) == data
    large[name] = dict(bytes=len(data), sha256=sha(data), parts=parts,
                       reassembly='Concatenate part bytes in listed order with no separators.')

def save(name, value):
    retain(name, json.dumps(value, indent=2, sort_keys=True) + '\n')

def git_blobs(repo_name, commit, names):
    repository = ROOT if repo_name == '.' else ROOT / repo_name
    key = (repo_name, commit)
    if key not in git_inputs:
        raw = subprocess.check_output(['git', '-C', str(repository), 'ls-tree', '-r', '-z', commit])
        tree = {}
        for row in raw.split(b'\0'):
            if not row:
                continue
            header, path = row.split(b'\t', 1)
            mode, kind, oid = header.decode().split()
            if kind == 'blob':
                tree[path.decode()] = (mode, oid)
        git_inputs[key] = (tree, {})
    tree, blobs = git_inputs[key]
    wanted = sorted({tree[name][1] for name in names if name in tree and tree[name][1] not in blobs})
    if wanted:
        data = subprocess.check_output(['git', '-C', str(repository), 'cat-file', '--batch'],
                                       input=('\n'.join(wanted) + '\n').encode())
        offset = 0
        for oid in wanted:
            end = data.index(b'\n', offset)
            actual, kind, size = data[offset:end].decode().split()
            assert actual == oid and kind == 'blob'
            size = int(size); start = end + 1
            blobs[oid] = data[start:start + size]
            assert data[start + size:start + size + 1] == b'\n'
            offset = start + size + 1
        assert offset == len(data)
    return {name: (tree[name][0], blobs[tree[name][1]]) for name in names if name in tree}

def overlay(data, observed):
    data.decode('utf-8')
    digest = sha(data)
    name = 'source-overlays/' + digest + '.txt'
    retain(name, data)
    overlays[digest] = dict(path=name, bytes=len(data), original_observed_path=observed)
    return name

report = json.loads((COMBINED / 'report.json').read_text())
acceptance = json.loads((ACCEPTANCE / 'execution.json').read_text())
assert report['passed'] and report['source_stable'] and len(report['tests']) == 56
assert all(row['status'] == 'passed' and row['exit_code'] == 0 for row in report['tests'])
assert acceptance['exit_code'] == 0 and acceptance['source_stable']
manifest = json.loads((COMBINED / 'sources-before.json').read_text())
manifest_receipts = []
for label, directory in [('combined', COMBINED), ('acceptance', ACCEPTANCE)]:
    for path in sorted(directory.iterdir()):
        assert path.is_file(), path
        retain(label + '/' + path.name, path.read_bytes())
    for name in ['sources-before.json', 'sources-after.json']:
        data = (directory / name).read_bytes()
        assert json.loads(data) == manifest
        manifest_receipts.append(dict(path=label + '/' + name, bytes=len(data), sha256=sha(data),
                                      semantically_identical_to_combined_before=True))
for key in ['sources_before', 'sources_after']:
    row = report[key]
    assert sha((COMBINED / row['file']).read_bytes()) == row['sha256']
for row in report['tests']:
    assert sha((COMBINED / row['log']).read_bytes()) == row['log_sha256']
assert sha((ACCEPTANCE / 'output.log').read_bytes()) == acceptance['log_sha256']

bindings = {}
totals = dict(files=0, git_blobs=0, overlays=0, symlinks=0)
for repository, snapshot in sorted(manifest.items()):
    available = git_blobs(repository, snapshot['head'], snapshot['files'])
    bound = {}
    for name, expected in sorted(snapshot['files'].items()):
        item = dict(expected)
        baseline = available.get(name)
        if expected['kind'] == 'symlink':
            assert baseline is not None and baseline[0] == '120000' and baseline[1].decode() == expected['target']
            actual = (ROOT if repository == '.' else ROOT / repository) / name
            assert actual.is_symlink() and os.readlink(actual) == expected['target']
            assert stat.S_IMODE(actual.lstat().st_mode) == expected['mode']
            item['source'] = 'git'
            totals['symlinks'] += 1
            totals['git_blobs'] += 1
        else:
            assert expected['kind'] == 'file'
            if baseline is not None and sha(baseline[1]) == expected['sha256']:
                item['source'] = 'git'
                totals['git_blobs'] += 1
            else:
                actual = (ROOT if repository == '.' else ROOT / repository) / name
                assert actual.is_file() and not actual.is_symlink()
                data = actual.read_bytes()
                assert sha(data) == expected['sha256'], ('Frozen code changed', repository, name)
                assert stat.S_IMODE(actual.stat().st_mode) == expected['mode']
                item['source'] = overlay(data, str(actual))
                totals['overlays'] += 1
            item['bytes'] = len(baseline[1]) if item['source'] == 'git' else len(data)
        bound[name] = item
        totals['files'] += 1
    bindings[repository] = dict(git_base=snapshot['head'], tree=snapshot['tree'], scopes=snapshot['scopes'], files=bound)
save('source-bindings/combined-and-acceptance.json', bindings)
save('source-manifest-verification.json', dict(manifests=manifest_receipts, totals=totals,
     same_measured_source_set=True, baseline_bytes_verified=True, changed_bytes_verified=True))

plan = json.loads((COMPOSITION / 'merge-plan.json').read_text())
application = json.loads((COMPOSITION / 'application.json').read_text())
assert application['all_preimages_match'] and not application['conflicts']
for name in ['merge-plan.json', 'application.json']:
    retain('composition/' + name, (COMPOSITION / name).read_bytes())
names = [row['path'] for row in plan['files']]
capacity_base = git_blobs('src/external/darlingserver', plan['capacity_base'], names)
primary_base = git_blobs('src/external/darlingserver', plan['primary_head'], names)
merge_bindings = []
post_merge_changes = []
for row in plan['files']:
    name = row['path']
    entry = dict(path=name, variants={})
    for variant, field, commit, baseline in [
        ('base', None, plan['capacity_base'], capacity_base),
        ('ours', 'before_sha256', plan['primary_head'], primary_base),
        ('theirs', 'capacity_sha256', plan['capacity_base'], capacity_base),
        ('merged', 'merged_sha256', plan['primary_head'], primary_base),
    ]:
        path = COMPOSITION / ('merged' if variant == 'merged' else 'merge-inputs') / name
        if variant != 'merged':
            path /= variant
        data = path.read_bytes()
        if field:
            assert sha(data) == row[field]
        else:
            assert data == baseline[name][1]
        source = 'git' if name in baseline and data == baseline[name][1] else overlay(data, str(path))
        entry['variants'][variant] = dict(git_base=commit, source=source, bytes=len(data), sha256=sha(data))
    assert row['merge_exit'] == 0 and not row['stderr']
    if name in manifest['src/external/darlingserver']['files']:
        measured = manifest['src/external/darlingserver']['files'][name]['sha256']
        if measured != row['merged_sha256']:
            post_merge_changes.append(dict(path=name, merged_sha256=row['merged_sha256'], measured_sha256=measured))
    merge_bindings.append(entry)
assert [row['path'] for row in post_merge_changes] == ['tests/image-generation-authority.md']
save('composition/source-bindings.json', merge_bindings)
save('composition/post-merge-measured-changes.json', post_merge_changes)
save('source-overlay-index.json', overlays)
save('checkpoint.json', dict(
    time_utc=datetime.now(timezone.utc).isoformat(), ordinary_host_drivers_passed=56,
    ordinary_host_driver_count=56, acceptance_controls_passed=76,
    source_stable=True, measured_sources=totals['files'], source_repositories=len(bindings),
    source_manifest_bindings=totals, composed_files=len(plan['files']), merge_conflicts=0,
    all_composition_preimages_matched=True,
    post_merge_documentation_amendments=post_merge_changes,
    ordinary_report_sha256=sha((COMBINED / 'report.json').read_bytes()),
    acceptance_execution_sha256=sha((ACCEPTANCE / 'execution.json').read_bytes()),
    acceptance_log_sha256=acceptance['log_sha256'],
    full_normal_build_executed=False, guest_execution=False, runtime_qualified=False,
    binaries_included=False,
    scope='Exact measured ordinary OFD/capacity/runtime-metadata composition. Focused sanitizer and historical build/stage checkpoints are recorded separately.'))
retain('README.md', '''# Ordinary OFD, capacity and runtime metadata composition

The exact composed source passed all 56 requested ordinary host drivers and all 76 acceptance controls. The driver report preserves every command, selected environment, duration, output hash, tool path/version/hash and source-manifest hash. All four source manifests agree semantically before and after the two runs. This is host-control and acceptance evidence; no full normal build, guest activation or runtime qualification is claimed by this checkpoint.

The composition archive records 15 conflict-free exact-base three-way merges. Every before/capacity/merged hash and every original base byte was independently verified. One documentation file, tests/image-generation-authority.md, was amended after the merge and before the combined run; both exact versions and their hashes are preserved. The other measured merge outputs match the combined execution manifest. The actual original merge plan/application receipts are retained.

## Source reconstruction

source-bindings/combined-and-acceptance.json binds every measured path to its repository base commit and original mode. Unchanged bytes come from that Git commit. Changed text bytes live once in source-overlays; source-overlay-index.json binds their hashes. Symlinks retain their literal targets and are never dereferenced. The separate composition binding preserves the exact base/ours/theirs/merged versions, using Git blobs where possible and the same deduplicated overlay pool otherwise. No compiled binary payload or redundant committed source copy is included.

Large JSON inputs and overlays are split into plain UTF-8 segments of at most 160,000 bytes. large-file-reassembly.json records original logical names, byte sizes, hashes and ordered parts. Reassemble by concatenating listed part bytes without separators, then verify the original SHA256 before parsing or reconstructing. The original argv/report/log hashes remain unchanged. immutable-input-index.json covers every stored payload.

## Scope and interpretation

The root and four nested repositories are pinned independently in the recorded manifests. The combined set includes all scoped CMake files and imported metadata helper code, the relevant cctools and ncurses source inputs, actual server source, and the scoped XNU client bridge. Immutable committed inputs are referenced, not copied. Exact changed-text overlays reconstruct the tested working trees atop those bases.

The acceptance log includes expected negative-control diagnostic text; its complete runner exited zero with 76 tests passing. Earlier narrower focused evidence and the corrected 57-case ASan/UBSan capacity gate are preserved in image-capacity-2026-12-03. The subsequent published tuple and normal build/private stage must be bound and measured separately.
''')
retain('curation/curate-open-capacity-runtime-composition.py', Path(__file__).read_bytes())
save('large-file-reassembly.json', large)
files = []
for path in sorted(OUT.rglob('*')):
    if path.is_file():
        data = path.read_bytes(); data.decode('utf-8'); assert len(data) <= 160000
        files.append(dict(path=str(path.relative_to(OUT)), bytes=len(data), sha256=sha(data)))
save('immutable-input-index.json', dict(files=files, file_count=len(files),
    total_payload_bytes=sum(row['bytes'] for row in files), distinct_source_overlays=len(overlays),
    large_original_files=len(large), binaries_included=False, maximum_file_bytes=160000))
print(json.dumps(dict(path=str(OUT), files=len(files), bytes=sum(row['bytes'] for row in files),
    source_inputs=totals['files'], source_overlays=len(overlays), large_original_files=len(large),
    index_sha256=sha((OUT / 'immutable-input-index.json').read_bytes())), indent=2))
