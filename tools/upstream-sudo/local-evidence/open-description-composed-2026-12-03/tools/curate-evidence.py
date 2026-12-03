#!/usr/bin/env python3
"""Curate the composed gate from immutable execution snapshots; no source edits."""
import datetime
import difflib
import hashlib
import json
import pathlib
import subprocess

source = pathlib.Path(__file__).resolve().parent
server = pathlib.Path('/workspace/scratch/8c7f57c41726/darling/src/external/darlingserver')
root = server.parents[2]
target = root / 'tools/upstream-sudo/local-evidence/open-description-composed-2026-12-03'
parent = 'e71d4d8961414a502c8034f5d9ea3185465753c5'
published = '769103c4834a25f42d2e36be0c8b385f57f9b923'
expected_tree = 'a5b70cea02377ec0be36319d38b3737e163cad20'
run_names = ['composed-clang-cmake-configure', 'composed-clang-cmake-build', 'composed-clang-cmake-ctest', 'production-tu-compile']
target.mkdir(parents=True, exist_ok=True)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def put(relative, data):
    if isinstance(data, str):
        data = data.encode()
    data.decode('utf-8')
    if b'\0' in data:
        raise RuntimeError('non-text data: ' + relative)
    path = target / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != data:
        raise RuntimeError('refusing to overwrite different curated evidence: ' + str(path))
    path.write_bytes(data)
    return {'path': relative, 'bytes': len(data), 'sha256': sha(data)}

def save_json(relative, obj):
    return put(relative, json.dumps(obj, indent=2) + '\n')

def copy(relative, destination=None):
    return put(destination or relative, (source / relative).read_bytes())

def git(*args):
    return subprocess.check_output(['git', *args], cwd=server)

runs = {}
external_inputs = {}
server_snapshot = None
for name in run_names:
    run = source / name
    receipt = json.loads((run / 'execution.json').read_text())
    assert receipt['returncode'] == 0 and receipt['source_stable'] is True
    assert receipt['repository_head'] == parent
    assert receipt['source_snapshot_before_execution'] is True
    copy(name + '/execution.json', 'executions/' + name + '/execution.json')
    output = (run / 'output.log').read_bytes()
    assert sha(output) == receipt['output_sha256']
    put('executions/' + name + '/output.log', output)
    links = {}
    for phase in ['before', 'after']:
        data = (run / ('sources-' + phase + '.json')).read_bytes()
        digest = sha(data)
        links[phase] = put('source-manifests/' + digest + '.json', data)
        items = json.loads(data)
        scoped = [item for item in items if item['path'].startswith(str(server) + '/')]
        if server_snapshot is None:
            server_snapshot = scoped
        else:
            assert scoped == server_snapshot, (name, phase)
        for item in items:
            original = pathlib.Path(item['path'])
            relative = str(original.relative_to(root)) if original.is_relative_to(root) else None
            if relative in ['AGENTS.md', 'tests/image-generation.py', 'tests/image-generation-authority.py', 'tools/install/publish-image-generation.py', 'cmake/guest-metadata-payloads.py']:
                blob = (source / 'source-objects' / item['sha256']).read_bytes()
                assert sha(blob) == item['sha256']
                saved = put('enclosing-inputs/' + relative, blob)
                external_inputs[relative] = dict(saved, original_path=item['path'], mode=item['mode'])
    assert links['before']['sha256'] == links['after']['sha256']
    save_json('executions/' + name + '/source-manifest-links.json', links)
    runs[name] = {'receipt': 'executions/' + name + '/execution.json', 'sources': links, 'returncode': 0, 'source_stable': True, 'elapsed_seconds': receipt['elapsed_seconds']}

# Preserve the exact executed overlay, not a reconstruction from the later HEAD.
execution = json.loads((source / 'production-tu-compile/execution.json').read_text())
manifest = {item['path']: item for item in json.loads((source / 'production-tu-compile/sources-before.json').read_text())}
overlays = []
patch = []
for line in execution['repository_status'].splitlines():
    relative = line[3:]
    item = manifest[str(server / relative)]
    data = (source / 'source-objects' / item['sha256']).read_bytes()
    assert sha(data) == item['sha256'] and not item.get('symlink')
    base_result = subprocess.run(['git', 'show', parent + ':' + relative], cwd=server, capture_output=True)
    base = base_result.stdout if base_result.returncode == 0 else b''
    assert data != base or base_result.returncode != 0
    stored = put('executed-candidate/server/' + relative, data)
    overlays.append(dict(stored, path=relative, source=stored['path'], mode=item['mode'], new_file=base_result.returncode != 0, base_sha256=sha(base) if base_result.returncode == 0 else None))
    patch.append('diff --git a/' + relative + ' b/' + relative + '\n')
    if base_result.returncode != 0:
        patch.append('new file mode ' + ('100755' if int(item['mode'], 8) & 0o111 else '100644') + '\n')
    patch.extend(difflib.unified_diff(base.decode().splitlines(keepends=True), data.decode().splitlines(keepends=True), fromfile='a/' + relative if base_result.returncode == 0 else '/dev/null', tofile='b/' + relative))
assert len(overlays) == 27
save_json('executed-candidate/manifest.json', {'kind': 'exact-pre-execution-source-overlay', 'parent': parent, 'files': overlays, 'source_manifest': runs['production-tu-compile']['sources']['before'], 'note': 'These bytes were captured before execution. Later commit identities do not replace the recorded e71d-plus-overlay execution identity.'})
put('executed-candidate/changes.patch', ''.join(patch))
save_json('executed-candidate/all-server-inputs.json', server_snapshot)

# Independently verify the published tree is byte-equivalent, without changing
# the original execution receipts or claiming a rerun on the later commit.
assert git('rev-parse', published + '^{tree}').decode().strip() == expected_tree
assert git('rev-parse', published + '^').decode().strip() == parent
changed = set(git('diff-tree', '--no-commit-id', '--name-only', '-r', parent, published).decode().splitlines())
assert changed == {entry['path'] for entry in overlays}
checked = []
for item in server_snapshot:
    if 'sha256' not in item:
        continue
    relative = str(pathlib.Path(item['path']).relative_to(server))
    published_data = git('show', published + ':' + relative)
    assert sha(published_data) == item['sha256'], relative
    checked.append(relative)
assert len(checked) == 2512
save_json('published-tree-equivalence.json', {'kind': 'post-execution-byte-equivalence-check', 'executed_parent': parent, 'executed_overlay': 'executed-candidate/manifest.json', 'published_commit': published, 'published_tree': expected_tree, 'published_parent': parent, 'compared_server_files': len(checked), 'all_byte_hashes_match': True, 'changed_paths_match_overlay': True, 'files': checked, 'not_a_new_execution': True})

for filename in ['record-run.py', 'run-cmake-gate.py', 'compile-production-units.py', 'run-production-gate.py', 'cmake-gate-planned-commands.json', 'production-tu-commands.json', 'production-dependency-coverage.json']:
    copy(filename, 'tools/' + filename)
for filename in ['CMakeLists.txt', 'construction.json']:
    copy('cmake-normal-parent-fixture/' + filename, 'cmake-fixture/' + filename)
for filename in ['CMakeCache.txt', 'compile_commands.json', 'server-tests/CTestTestfile.cmake', 'Testing/Temporary/LastTest.log']:
    copy('cmake-normal-parent-build/' + filename, 'cmake/' + filename)
cmake_targets = ['dserver_process_filesystem_test', 'dserver_open_file_description_test', 'dserver_image_generation_authority_test', 'dserver_filesystem_records_test', 'dserver_filesystem_account_test']
for name in cmake_targets:
    for filename in ['flags.make', 'link.txt']:
        copy('cmake-normal-parent-build/server-tests/CMakeFiles/' + name + '.dir/' + filename, 'cmake/' + name + '/' + filename)
for path in sorted((source / 'production-objects').iterdir()):
    if path.suffix in ['.d', '.log']:
        put('production/' + path.name, path.read_bytes())
normal_flags = pathlib.Path('/workspace/scratch/b727ada4b839/normal-cli-build-520b102/target-include-recovery/corrected-target-flags.make')
assert sha(normal_flags.read_bytes()) == json.loads((source / 'cmake-normal-parent-fixture/construction.json').read_text())['normal_flags_sha256']
put('cmake-fixture/normal-parent-flags.make', normal_flags.read_bytes())
prior = pathlib.Path('/workspace/scratch/b727ada4b839/process-tu-compile-final/receipt.json')
commands = json.loads((source / 'production-tu-commands.json').read_text())
assert sha(prior.read_bytes()) == commands['prior_receipt_sha256']
put('production/normal-flags-origin-receipt.json', prior.read_bytes())
coverage = json.loads((source / 'production-dependency-coverage.json').read_text())
assert coverage == {'units': 7, 'passed': 7, 'dependencies': 51, 'all_captured_before': True, 'uncovered': []}
assert len(commands['units']) == 7 and all(unit['returncode'] == 0 for unit in commands['units'])

receipt = {
 'kind': 'composed-open-description-image-capacity-validation',
 'curated_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'execution_identity': {'server_parent': parent, 'changed_or_new_files': 27, 'server_files_captured': 2512, 'overlay': 'executed-candidate/manifest.json'},
 'later_equivalent_published_tree': {'commit': published, 'tree': expected_tree, 'proof': 'published-tree-equivalence.json', 'not_a_rerun': True},
 'qualified_results': {
  'clang19_actual_cmake': {'targets': cmake_targets, 'parallel_compile_jobs': 2, 'configure': True, 'build': True, 'ctest_passed': 5, 'ctest_total': 5, 'controls': {'filesystem_records': 83, 'filesystem_account': 2, 'image_generation_authority_python': 57, 'process_filesystem': 146, 'open_file_description': 218}},
  'production_translation_units': dict(coverage, sources=[str(pathlib.Path(unit['source']).relative_to(server)) for unit in commands['units']], no_link_or_guest_claim=True)
 },
 'all_four_executions_source_stable': True,
 'failed_executions_in_this_gate': [],
 'preserved_curation_only_failure': 'curation-failure-1/failure.json: the first curator compared all 2512 captured server hashes successfully, then failed a mistaken 339-file count assumption borrowed from a narrower root scope. The exact failing curator is retained; no test/compile failed and no server source changed.',
 'execution_metadata': 'Exact argv, working directory, explicit and selected build environment, tool hashes/version output, timeout, elapsed time and pre/post source manifests were recorded at execution time.',
 'source_preservation': {'native_binaries_included': False, 'full_overlay': 'executed-candidate/server', 'source_manifests': 'source-manifests/<sha256>.json', 'additional_enclosing_inputs': list(external_inputs.values())},
 'limits': ['Focused actual CMake test targets under preserved normal enclosing definitions/warnings/includes and actual unchanged generated RPC headers; not a full Darling build.', 'The fixture construction receipt inherited an obsolete two-target phrase in its limits field; its explicit scope, exact build argv, five target flags/link files and CTest log establish the five-target run. The original receipt is preserved unedited.', 'Production translation-unit compilation uses real Process/Thread headers and normal Clang19 flags; it does not prove linkage or guest execution.', 'No new sanitizer run is claimed for this composition. The separately curated pre-composition ASan/UBSan run and LeakSanitizer limitation remain separate evidence.', 'No native startup, public RPC, native FD export, fork/exec activation, held StackPool or libkqueue changes are claimed by this gate.'],
 'related_parent_reported_results': {'ordinary_drivers': '56/56', 'stable_scoped_inputs': 3977, 'combined_report_sha256': '1e0c2518fe21b1b9f59ff284c6c93a61ed3df20876056f4563b071530d2cdd80', 'acceptance': '76/76', 'attribution': 'Reported and independently curated by the root agent; not executed by this gate.'},
 'runs': runs
}
save_json('receipt.json', receipt)
put('README.md', '''# Composed open-description and image-capacity validation

The composed source passed all five actual CMake test targets under Clang 19,
and all seven actual production translation-unit compiles. Every execution
retained stable source inputs. No native binaries or object files are stored.

## Exact source identity

The executed source was server parent
`e71d4d8961414a502c8034f5d9ea3185465753c5` plus the 27 changed/new files preserved
under `executed-candidate/server`. The original execution receipts retain that
identity. The complete pre-execution overlay, modes and hashes are in
`executed-candidate/manifest.json`; the other server inputs are bound to the Git
parent and the captured source manifests.

The subsequently published server commit
`769103c4834a25f42d2e36be0c8b385f57f9b923` has tree
`a5b70cea02377ec0be36319d38b3737e163cad20` and the same parent. A separate
post-execution comparison verified all 2512 captured server file hashes against
that published Git tree, and its changed paths exactly match the 27-file overlay.
This proves byte equivalence; it does not rewrite the original run as an
execution on a commit that did not yet exist.

## Results

| Check | Result | Scope |
|---|---:|---|
| Actual CMake configure and build | Passed | Five real server test targets, Clang 19, at most two compile jobs |
| Actual CTest gate | 5/5 | Records 83 controls, account 2, image generation/authority 57 Python cases, Process 146 controls, OFD 218 controls |
| Actual production translation units | 7/7 | Description, authority, Process state, Process filesystem, Process, Thread and image generation |
| Production non-system dependency coverage | 51/51 | Every reported dependency was captured before compilation; no uncovered input |
| Source stability | 4/4 executions | Configure, build, CTest and production compilation all have identical before/after source manifests |

The CMake fixture adds the actual server test directory. It supplies the normal
parent definitions, warning/optimization options and inherited generated-header
include path, and exercises the normal generated-header target guard. It uses
the real unchanged normal RPC headers. Exact compile/link commands and five
target flags files are retained. This is a focused target build, not a complete
Darling build. One inherited phrase in the unedited fixture construction receipt
still says two targets; the explicit composed scope, exact build argv, target
files and CTest log establish the five targets actually built and run.

The production compilation uses real Process and Thread headers and normal
Clang 19 flags, with dependency files. It establishes translation-unit/header
compatibility and records no production link or guest runtime claim.

## Evidence layout and limits

`receipt.json` indexes every result. Each `executions/<name>/execution.json`
contains the exact command, working directory, selected environment, toolchain
version/hash, timeout and outcome recorded at execution time. The adjacent
source links point to deduplicated before/after manifests. Native test binaries
and production objects appear only as hashes in receipts; none is copied here.

Files larger than 160,000 bytes are retained as UTF-8 parts under `segments`.
`large-file-reassembly.json` maps their logical paths to ordered parts, byte
offsets, part hashes and the exact reassembled hash. Concatenating part bytes
without separators reproduces each original receipt/source file unchanged.

The source overlay comes from the immutable pre-run content-addressed snapshots,
not from a later live checkout. Exact enclosing publisher/metadata/authority-test
inputs are retained as text. CMake fixture/cache/commands/flags/logs, the seven
production dependency files/logs and the recorder/helper scripts are included.

There was no failed execution in this composed gate. The first curation script
had a mistaken 339-file count assumption from a narrower root scope; it had
already compared all 2512 server input hashes successfully before that assertion
failed. Its exact source is preserved under `curation-failure-1`. Fixing the
curation count did not alter server source or any execution receipt.

 Earlier failed or
nonqualifying pre-composition checks, the qualified 218-control ASan/UBSan run,
and the demonstrated LeakSanitizer runtime limitation remain in the separate
`open-description-2026-12-03` evidence package. No composed sanitizer run is
claimed here.

The root agent separately reports and curates 56/56 combined ordinary drivers
with 3977 stable scoped inputs and 76/76 acceptance checks. Those are separate
executions, not additional results produced by this gate.

The implementation remains a development-only internal filesystem layer.
Production activation stays unavailable; this gate does not activate native
startup, public RPC, native FD export, guest descriptor numbering or fork/exec,
and does not modify held StackPool or libkqueue work.
''')
copy('curate-evidence.py', 'tools/curate-evidence.py')
for filename in ['curate-evidence.py', 'failure.json']:
    copy('curation-failure-1/' + filename)
# Bound every physical UTF-8 file while preserving each logical file exactly.
reassembly = {}
for path in sorted(target.rglob('*')):
    if not path.is_file():
        continue
    data = path.read_bytes()
    if len(data) <= 160000:
        continue
    relative = str(path.relative_to(target))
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
        chunk = data[offset:end]
        part = put('segments/' + relative.replace('/', '__') + '.part-' + str(len(parts) + 1).zfill(3) + '.txt', chunk)
        part['offset'] = offset
        parts.append(part)
        offset = end
    assert b''.join((target / part['path']).read_bytes() for part in parts) == data
    reassembly[relative] = {'bytes': len(data), 'sha256': sha(data), 'parts': parts, 'reassembly': 'Concatenate part bytes in listed order with no separators.'}
    path.unlink()
save_json('large-file-reassembly.json', reassembly)
inventory = []
for path in sorted(target.rglob('*')):
    if path.is_file() and path.name != 'inventory.json':
        data = path.read_bytes()
        data.decode('utf-8')
        assert b'\0' not in data and len(data) <= 160000
        inventory.append({'path': str(path.relative_to(target)), 'bytes': len(data), 'sha256': sha(data)})
save_json('inventory.json', {'files': inventory, 'total_bytes': sum(item['bytes'] for item in inventory), 'text_only': True})
print(json.dumps({'directory': str(target), 'files': len(inventory) + 1, 'bytes': sum(item['bytes'] for item in inventory), 'receipt_sha256': sha((target / 'receipt.json').read_bytes()), 'inventory_sha256': sha((target / 'inventory.json').read_bytes())}, indent=2))
