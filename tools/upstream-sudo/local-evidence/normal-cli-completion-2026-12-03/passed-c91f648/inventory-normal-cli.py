from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import posixpath
import resource
import subprocess
import tarfile


base = Path('/workspace/scratch/77906fa79d60')
source = base / 'normal-cli-source'
build = base / 'normal-cli-build'
evidence = Path('/workspace/scratch/b727ada4b839/normal-cli-build-c91f648')
label = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()[:7]
output = evidence / ('configured-inventory-' + label + '.json')
archive = evidence / ('configured-file-api-' + label + '.tar.gz')
if output.exists() or archive.exists():
    raise SystemExit('Refusing to overwrite a preserved configured inventory')
reply = build / '.cmake/api/v1/reply'
index_path = max(reply.glob('index-*.json'))
index = json.loads(index_path.read_text())
objects = {row['kind']: reply / row['jsonFile'] for row in index['objects']}
codemodel = json.loads(objects['codemodel'].read_text())
configuration = codemodel['configurations'][0]


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def git(*args):
    return subprocess.check_output(['git', '-C', str(source), *args], text=True).strip()


def backtrace(directory, position):
    graph = directory.get('backtraceGraph', {})
    nodes = graph.get('nodes', [])
    result = []
    while position is not None:
        node = nodes[position]
        result.append({key: value for key, value in {
            'file': graph['files'][node['file']],
            'line': node.get('line'),
            'command': graph.get('commands', [])[node['command']] if 'command' in node else None,
        }.items() if value is not None})
        position = node.get('parent')
    return result


graph = defaultdict(set)
makefile = build / 'CMakeFiles/Makefile2'
for line in makefile.read_text().splitlines():
    if line and not line[0].isspace() and ':' in line and not line.startswith('#'):
        target, dependencies = line.split(':', 1)
        if '$' not in target:
            graph[target].update(dependencies.split())
reachable = set()
pending = ['all']
while pending:
    target = pending.pop()
    if target not in reachable:
        reachable.add(target)
        pending.extend(graph[target])

targets = []
compiled_source_paths = set()
missing_compiled_sources = []
artifacts = {}
compile_entries = 0
generated_compile_entries = 0
for specification in configuration['targets']:
    target = json.loads((reply / specification['jsonFile']).read_text())
    rule = posixpath.normpath(target['paths']['build'] + '/CMakeFiles/' + target['name'] + '.dir/all')
    target_artifacts = []
    for artifact in target.get('artifacts', []):
        path = build / artifact['path']
        present = path.exists()
        row = dict(path=artifact['path'], exists=present,
                   bytes=path.stat().st_size if present and path.is_file() else None)
        artifacts[artifact['path']] = row
        target_artifacts.append(row)
    target_compile_count = 0
    for entry in target.get('sources', []):
        if 'compileGroupIndex' not in entry:
            continue
        compile_entries += 1
        target_compile_count += 1
        if entry.get('isGenerated', False):
            generated_compile_entries += 1
            continue
        path = source / entry['path']
        compiled_source_paths.add(str(path))
        if not path.is_file():
            missing_compiled_sources.append(dict(target=target['name'], path=str(path)))
    targets.append(dict(name=target['name'], id=target['id'], type=target['type'],
                        source_directory=target['paths']['source'],
                        build_directory=target['paths']['build'],
                        default_all=rule in reachable,
                        compile_entries=target_compile_count, artifacts=target_artifacts,
                        install=target.get('install')))

installers = []
explicit_install_paths = []
for specification in configuration['directories']:
    directory = json.loads((reply / specification['jsonFile']).read_text())
    for installer in directory.get('installers', []):
        row = dict(installer, source_directory=directory['paths']['source'],
                   build_directory=directory['paths']['build'],
                   origin=backtrace(directory, installer.get('backtrace')))
        installers.append(row)
        if installer['type'] not in ['file', 'target', 'export', 'fileSet']:
            continue
        for entry in installer.get('paths', []):
            if isinstance(entry, dict):
                input_name, output_name = entry['from'], entry['to']
            else:
                input_name, output_name = entry, posixpath.basename(entry.rstrip('/'))
            input_root = build if installer['type'] in ['target', 'export'] else source
            input_path = input_root / input_name
            destination = posixpath.normpath(posixpath.join('/usr', installer['destination'], output_name))
            explicit_install_paths.append(dict(
                component=installer['component'], type=installer['type'],
                destination=destination, source=str(input_path),
                source_exists=input_path.exists(), optional=installer.get('isOptional', False),
                excludes_all=installer.get('isExcludeFromAll', False),
                target_id=installer.get('targetId'), origin=row['origin']))

host_names = ['x86_64-apple-darwin20-ld', 'x86_64-apple-darwin20-ar', 'ranlib', 'lipo', 'adhoc-sign']
host_outputs = []
for name in host_names:
    target = next(target for target in targets if target['name'] == name)
    for artifact in target['artifacts']:
        path = build / artifact['path']
        host_outputs.append(dict(target=name, path=str(path), exists=path.is_file(),
                                 bytes=path.stat().st_size, sha256=digest(path),
                                 format=subprocess.check_output(['file', '--brief', str(path)], text=True).strip()))

fs = os.statvfs(base)
memory = {}
for line in Path('/proc/meminfo').read_text().splitlines():
    key, value = line.split(':', 1)
    if key in ['MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree']:
        memory[key] = int(value.split()[0]) * 1024
capacity = dict(
    available_bytes=fs.f_bavail * fs.f_frsize,
    available_inodes=fs.f_favail,
    allocated_bytes={name: int(subprocess.check_output(['du', '-s', '-B1', str(base / name)], text=True).split()[0])
                     for name in ['normal-cli-source', 'normal-cli-build', 'native-prerequisites']},
    cpu_affinity_count=len(os.sched_getaffinity(0)), rlimit_nofile=resource.getrlimit(resource.RLIMIT_NOFILE),
    proc_meminfo_bytes=memory, cgroup_memory_limit_observed=False,
    full_build_peak_measured=False,
    planning_note='This configuration-only census reports current capacity. Separate bounded build receipts record actual execution, with two jobs and a three-GiB disk reserve.')

reports = [path.name for path in sorted(evidence.glob('configure-*.json'))] + ['host-tools-build-1.json']
report_inputs = {str(path): digest(path) for path in [evidence / name for name in reports] if path.exists()}
for name in ['normal-cli-hydration/summary.json', 'normal-cli-hydration-nested/summary.json',
             'normal-cli-hydration-headers/summary.json', 'normal-cli-hydration-headers/header-closure-final.json']:
    report_inputs[name] = digest(base / name)

summary = dict(
    configured_targets=len(targets), default_all_targets=sum(row['default_all'] for row in targets),
    target_types=dict(Counter(row['type'] for row in targets)),
    nondefault_targets=[row['name'] for row in targets if not row['default_all']],
    artifact_entries=sum(len(row['artifacts']) for row in targets),
    unique_artifact_paths=len(artifacts), present_artifact_paths=sum(row['exists'] for row in artifacts.values()),
    compile_entries=compile_entries, generated_compile_entries=generated_compile_entries,
    unique_nongenerated_compile_paths=len(compiled_source_paths),
    missing_nongenerated_compile_paths=len(set(row['path'] for row in missing_compiled_sources)),
    install_rules=len(installers), installer_types=dict(Counter(row['type'] for row in installers)),
    installer_components=dict(Counter(row['component'] for row in installers)),
    explicit_file_target_install_entries=len(explicit_install_paths),
    unique_explicit_file_target_destinations=len(set(row['destination'] for row in explicit_install_paths)),
    present_explicit_install_sources=sum(row['source_exists'] for row in explicit_install_paths),
    install_directory_rules=sum(row['type'] == 'directory' for row in installers),
    opaque_install_code_rules=sum(row['type'] == 'code' for row in installers),
    opaque_install_script_rules=sum(row['type'] == 'script' for row in installers),
    complete_installed_tree_inventory=False, actual_installed_files=0)
receipt = dict(
    schema='darling.normal-cli-configured-inventory/v1', time_utc=datetime.now(timezone.utc).isoformat(),
    root_head=git('rev-parse', 'HEAD'), root_status=git('status', '--porcelain=v1'),
    profile=dict(COMPONENTS='cli', selected_families=['cli', 'system', 'core'],
                 architecture='x86_64', build_type='Release', install_prefix='/usr',
                 SWIFT_TOOLCHAIN=False, ENABLE_METAL=False),
    summary=summary, capacity=capacity, host_outputs=host_outputs,
    provenance=dict(file_api_index=str(index_path), file_api_index_sha256=digest(index_path),
                    codemodel_sha256=digest(objects['codemodel']), makefile2_sha256=digest(makefile),
                    default_all_method='Static traversal of the generated Makefile2 dependency rules beginning at all; no make recipe execution.',
                    prior_receipt_sha256=report_inputs),
    limits=['This is a configured graph and explicit installer plan, not a completed normal build or installed image.',
            'Directory install contents, install(CODE), install(SCRIPT), and module-BMI rules are not expanded into claimed installed files.',
            'The source-path availability check uses filesystem metadata only and is not full recursive include or LFS payload qualification.',
            'No source implementation inspection was used for this inventory; no system installation or guest execution occurred.',
            'The old native environment resolves OpenSSL Crypto to the existing host libcrypto.so; not every native dependency is private.'],
    targets=targets, installers=installers, explicit_install_paths=explicit_install_paths,
    missing_nongenerated_compile_sources=missing_compiled_sources,
    system_installation=False, guest_execution=False, inventory_executes_build=False)
output.write_text(json.dumps(receipt, indent=2) + '\n')
with tarfile.open(archive, 'w:gz') as bundle:
    bundle.add(reply, arcname='reply')
    bundle.add(makefile, arcname='Makefile2')
    bundle.add(build / 'CMakeCache.txt', arcname='CMakeCache.txt')
print(json.dumps(dict(path=str(output), sha256=digest(output), archive=str(archive),
                     archive_sha256=digest(archive), summary=summary, capacity=capacity), indent=2))
