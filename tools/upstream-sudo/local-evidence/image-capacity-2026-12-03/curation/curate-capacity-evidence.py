#!/usr/bin/env python3
"""Preserve exact capacity evidence with Git bases and deduplicated text overlays."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

SCRATCH = Path('/workspace/scratch/b727ada4b839/image-capacity')
ROOT = Path('/workspace/scratch/8c7f57c41726/darling')
SERVER = SCRATCH / 'server'
OUT = ROOT / 'tools/upstream-sudo/local-evidence/image-capacity-2026-12-03'
OUT.mkdir(parents=True, exist_ok=False)
RUNS = [
    'pin-predecessor', 'pin-candidate', 'pin-sanitizer', 'capacity-candidate',
    'record-capacity-predecessor', 'record-capacity-sanitizer',
    'pin-close-review-predecessor', 'capacity-close-corrected-sanitizer',
    'pin-substitution-review/focused-predecessor',
    'pin-substitution-review/focused-sanitizer', 'pin-substitution-review/full-sanitizer',
]
BASE_SERVER = '7bdf81a3d0cbd0938647a30b3c190e592275ce30'
BASE_ROOT = 'c91f648f8e7427407c8f36ced06da10fe126c350'
material = {}
git_cache = {}
pool = {}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write(relative, data):
    if isinstance(data, str):
        data = data.encode()
    data.decode('utf-8')
    assert len(data) <= 160000, (relative, len(data))
    path = OUT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data
    else:
        path.write_bytes(data)

def json_file(relative, value):
    write(relative, json.dumps(value, indent=2, sort_keys=True) + '\n')

def collect(path):
    if path.is_file():
        data = path.read_bytes()
        material.setdefault(digest(data), (data, str(path)))

for name in RUNS:
    source = SCRATCH / name / 'source'
    if source.exists():
        for path in source.rglob('*'):
            collect(path)
for name in ['pin-sharing-before-capacity', 'duplicate-link-input-review',
             'pin-substitution-review/before', 'pin-substitution-review/frozen']:
    for path in (SCRATCH / name).rglob('*'):
        collect(path)
for name in RUNS:
    manifest = json.loads((SCRATCH / name / 'sources-before.json').read_text())
    for key in manifest:
        prefix, relative = key.split('/', 1)
        collect((SERVER if prefix == 'server' else ROOT) / relative)

def committed(prefix, commit, relative):
    key = (prefix, commit, relative)
    if key not in git_cache:
        result = subprocess.run(['git', '-C', str(SERVER if prefix == 'server' else ROOT),
                                 'show', commit + ':' + relative], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        git_cache[key] = result.stdout if result.returncode == 0 else None
    return git_cache[key]

def source_binding(manifest, commits, output_name):
    bindings = {}
    for name, expected in sorted(manifest.items()):
        prefix, relative = name.split('/', 1)
        baseline = committed(prefix, commits[prefix], relative)
        if baseline is not None and len(baseline) == expected['bytes'] and digest(baseline) == expected['sha256']:
            location = 'git'
        else:
            assert expected['sha256'] in material, ('Missing exact frozen source', output_name, name, expected)
            data, original = material[expected['sha256']]
            assert len(data) == expected['bytes']
            data.decode('utf-8')
            location = 'source-overlays/' + expected['sha256'] + '.txt'
            write(location, data)
            pool[expected['sha256']] = dict(path=location, bytes=len(data), original_observed_path=original)
        bindings[name] = dict(bytes=expected['bytes'], sha256=expected['sha256'], source=location)
    result = dict(git_bases=commits, files=bindings,
                  reconstruction='For source=git, read the named repository base commit at the path after server/ or root/. Otherwise read the stored overlay bytes. Verify SHA256 and byte length before writing the logical path.')
    json_file('source-bindings/' + output_name + '.json', result)
    return dict(files=len(bindings), committed_files=sum(row['source'] == 'git' for row in bindings.values()),
                overlaid_files=sum(row['source'] != 'git' for row in bindings.values()))

summary = []
for name in RUNS:
    folder = SCRATCH / name
    receipt = json.loads((folder / 'execution.json').read_text())
    before = json.loads((folder / 'sources-before.json').read_text())
    after = json.loads((folder / 'sources-after.json').read_text())
    assert before == after and receipt['source_stable']
    assert digest((folder / 'output.log').read_bytes()) == receipt['output_sha256']
    label = name.replace('/', '--')
    for path in sorted(folder.iterdir()):
        if path.is_file():
            write('runs/' + label + '/' + path.name, path.read_bytes())
    count = source_binding(before, dict(root=receipt['root_head'], server=receipt['server_head']), label)
    text = (folder / 'output.log').read_text()
    cases = re.search(r'Ran (\d+) tests?', text)
    summary.append(dict(run=label, exit_code=receipt['exit_code'], seconds=receipt['elapsed_seconds'],
                        python_cases=int(cases[1]) if cases else None, source_stable_within_recorded_scope=True,
                        output_sha256=receipt['output_sha256'], source_binding=count,
                        imported_payload_helper_bound='root/cmake/guest-metadata-payloads.py' in before,
                        filesystem_sanitizer_switch_recorded='FILESYSTEM_AUTHORITY_SANITIZE' in receipt['environment']))

# Supplementary frozen snapshots bind earlier passing variants and static findings.
pin_index = json.loads((SCRATCH / 'pin-sharing-before-capacity/index.json').read_text())
write('review/pin-sharing-before-capacity-index.json', (SCRATCH / 'pin-sharing-before-capacity/index.json').read_bytes())
source_binding(pin_index['files'], dict(server=pin_index['server_base'], root=BASE_ROOT), 'pin-sharing-before-capacity')
write('review/duplicate-link-input-finding.json', (SCRATCH / 'duplicate-link-input-review/finding.json').read_bytes())
duplicate = {}
for name in ['tests/CMakeLists.txt', 'tests/run-process-filesystem.sh']:
    data = (SCRATCH / 'duplicate-link-input-review' / name).read_bytes()
    duplicate['server/' + name] = dict(bytes=len(data), sha256=digest(data))
source_binding(duplicate, dict(server=BASE_SERVER, root=BASE_ROOT), 'duplicate-link-input-before')
for name in ['control.patch', 'edit-baseline.json', 'sources-frozen.json', 'independent-review.json',
             'predecessor-provenance.json', 'review-input-index.json']:
    write('review/' + name, (SCRATCH / 'pin-substitution-review' / name).read_bytes())
for phase, index_name in [('before', 'edit-baseline.json'), ('frozen', 'sources-frozen.json')]:
    index = json.loads((SCRATCH / 'pin-substitution-review' / index_name).read_text())
    source_binding(index, dict(server=BASE_SERVER, root=BASE_ROOT), 'substitution-control-' + phase)

# Freeze the reviewed final capacity patch files. This is a source snapshot,
# separate from the subsequent composed OFD/capacity integration result.
review = json.loads((SCRATCH / 'pin-substitution-review/independent-review.json').read_text())
final_manifest = {}
server_changes = subprocess.check_output(['git', '-C', str(SERVER), 'diff', '--name-only', BASE_SERVER], text=True).splitlines()
for name in server_changes:
    data = (SERVER / name).read_bytes()
    collect(SERVER / name)
    final_manifest['server/' + name] = dict(bytes=len(data), sha256=digest(data))
for key, expected in review['reviewed_source_hashes'].items():
    if not key.startswith('root/'):
        continue
    path = ROOT / key[len('root/'):]
    data = path.read_bytes()
    assert len(data) == expected['bytes'] and digest(data) == expected['sha256'], ('Reviewed root source changed', key)
    collect(path)
    final_manifest[key] = expected
source_binding(final_manifest, dict(server=BASE_SERVER, root=BASE_ROOT), 'final-reviewed-capacity-files')
json_file('review/final-reviewed-capacity-file-hashes.json', final_manifest)
write('evidence-scope-note.json', (SCRATCH / 'evidence-scope-note.json').read_bytes())
write('curation/curate-capacity-evidence.py', Path(__file__).read_bytes())
json_file('source-overlay-index.json', pool)
json_file('run-summary.json', summary)
json_file('checkpoint.json', dict(
    time_utc=datetime.now(timezone.utc).isoformat(), server_base=BASE_SERVER, root_base=BASE_ROOT,
    limits=dict(image_entries=16384, authority_objects_including_root=16385, record_bytes=33554432),
    maximum_width_record_bytes=19890962,
    predecessor_607=dict(cpp_passed=3, cpp_failed=1),
    record_bound_predecessor=dict(cpp_passed=75, cpp_total=77),
    close_regression_predecessor=dict(image_entry_counts=[607, 12288], failures_each=2, total_failed_assertions=4),
    substitution_predecessor=dict(cpp_passed=5, cpp_failed=1, replacement_capture=13, final_capture=20),
    substitution_corrected=dict(cpp_passed=6, cpp_failed=0, replacement_capture=13, final_capture=13),
    final_corrected_asan_ubsan_python_cases=57, final_corrected_source_stable=True,
    final_run_includes_indirect_payload_helper=True,
    static_duplicate_link_finding_preserved=True, static_duplicate_failure_execution_claimed=False,
    independent_review_conclusion='No remaining production correctness issue found after the fixes and focused native-substitution control.',
    system_installation=False, guest_execution=False, production_activation=False, runtime_qualification_changed=False,
    binary_artifacts_included=False,
    limitation='Earlier source/environment scope is explicitly narrower; see evidence-scope-note.json. Source overlays preserve exact measured bytes, with unchanged files supplied by recorded Git commits.'))
write('README.md', '''# Finite image capacity and retained native pins

This checkpoint preserves the independent review and actual local controls for a development-only image capacity change: 16,384 namespace entries, 16,385 authority objects including the root, and 32 MiB of encoded records. The maximum-width record/store control encoded 19,890,962 bytes. No guest activation, system installation, native-handle success fabrication, or runtime qualification is claimed.

The descriptor-saving change shares immutable retained Objects from the typed read-only generation with its authority. Mutable components retain their existing owned descriptors. A successful confirmed close releases the shared pin map as well as the generation callback; failure and indeterminate publication paths retain their original behavior.

## Preserved observations

| Control | Actual result |
| --- | --- |
| Exact old production, 607-entry fixed FD headroom | 3 C++ controls passed, 1 failed |
| Old record bounds with maximum graph control | 75/77 passed, two capacity assertions failed |
| Corrected maximum record/store suite | 83 records, 2 account, 124 authority, 30 path controls and 1 independent-resume child passed |
| Pre-fix confirmed-close retirement | Both 607- and 12,288-entry images failed two immediate-retirement assertions, four failures total |
| Exact old production with real key substitution | 5/6 passed; captured the replacement at 13 and continued to 20 before later refusal |
| Corrected real key substitution | 6/6 passed; stopped at replacement key 13, returned ESTALE, left output/checkpoint unchanged and balanced FDs |
| Final corrected sanitizer suite | 57/57 Python cases passed under ASan/UBSan with stable recorded sources |

The new substitution hook forwards the actual native return and errno unchanged, counts successful native captures, and only then replaces a nonaliased fixture file with a different actual object containing copied bytes. No successful native key is invented. The duplicate Process shell link input was found by static review; its exact preimage is retained without inventing a failing execution.

## Exact source reconstruction

Every run retains its original log, execution receipt and source manifests. source-bindings lists the exact root/server base commits and each logical input path. A `git` input comes directly from its named repository and base commit; changed bytes are deduplicated in source-overlays. Verify byte length and SHA256 before reconstruction. This preserves every failed measured source without repeating unchanged committed files. No binaries, Git checkouts or object databases are included. The original review index refers to its scratch layout; corresponding inputs are retained here directly or through these source bindings.

The final reviewed capacity-file snapshot is separate from the later composed OFD/capacity integration. These receipts do not claim that a future or differently composed source tuple was tested.

## Evidence scope

Earlier focused receipts omitted the indirectly imported payload helper from their source manifests and omitted the filesystem sanitizer selector from their chosen environment dictionary. They are preserved with their original narrower claims. evidence-scope-note.json states that limitation. The final 57-case sanitizer receipt includes the imported payload helper and both sanitizer selectors; it is the corrected final focused gate. Later composed integration is recorded independently.

All retained artifacts are UTF-8 text and at most 160,000 bytes each. immutable-input-index.json binds this complete package.
''')

files = []
for path in sorted(OUT.rglob('*')):
    if path.is_file():
        data = path.read_bytes()
        data.decode('utf-8')
        assert len(data) <= 160000
        files.append(dict(path=str(path.relative_to(OUT)), bytes=len(data), sha256=digest(data)))
index = dict(files=files, file_count=len(files), total_payload_bytes=sum(row['bytes'] for row in files),
             distinct_source_overlays=len(pool), binaries_included=False, maximum_file_bytes=160000)
json_file('immutable-input-index.json', index)
print(json.dumps(dict(path=str(OUT), files=index['file_count'], bytes=index['total_payload_bytes'],
                      source_overlays=len(pool), index_sha256=digest((OUT / 'immutable-input-index.json').read_bytes())), indent=2))
