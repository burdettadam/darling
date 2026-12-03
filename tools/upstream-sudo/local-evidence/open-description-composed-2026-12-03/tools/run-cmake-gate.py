#!/usr/bin/env python3
"""Run actual CMake test targets with retained normal parent build settings."""
import json
import pathlib
import subprocess
import sys

evidence = pathlib.Path(__file__).resolve().parent
repo = pathlib.Path('/workspace/scratch/8c7f57c41726/darling/src/external/darlingserver')
fixture = evidence / 'cmake-normal-parent-fixture'
build = evidence / 'cmake-normal-parent-build'
normal = pathlib.Path('/workspace/scratch/77906fa79d60/normal-cli-build/src/external/darlingserver')
toolbin = pathlib.Path('/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin')
clangbin = pathlib.Path('/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin')
parent_receipt = pathlib.Path('/workspace/scratch/b727ada4b839/normal-cli-build-c91f648/configure-1.json')
environment = json.loads(parent_receipt.read_text())['environment']
environment.update({'CC': str(clangbin / 'clang'), 'CXX': str(clangbin / 'clang++'), 'DSERVER_IMAGE_PUBLISHER_ROOT': str(repo.parents[2])})
commands = [
    ('composed-clang-cmake-configure', [str(toolbin / 'cmake'), '-S', str(fixture), '-B', str(build), '-G', 'Unix Makefiles', '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_C_FLAGS_RELEASE=', '-DCMAKE_CXX_FLAGS_RELEASE=', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON', '-DCMAKE_C_COMPILER=' + environment['CC'], '-DCMAKE_CXX_COMPILER=' + environment['CXX'], '-DOPENSSL_INCLUDE_DIR=/usr/include', '-DOPENSSL_CRYPTO_LIBRARY=/usr/lib/x86_64-linux-gnu/libcrypto.so', '-DDSERVER_IMAGE_PUBLISHER_ROOT=' + str(repo.parents[2])]),
    ('composed-clang-cmake-build', [str(toolbin / 'cmake'), '--build', str(build), '--target', 'dserver_process_filesystem_test', 'dserver_open_file_description_test', 'dserver_image_generation_authority_test', 'dserver_filesystem_records_test', 'dserver_filesystem_account_test', '--parallel', '2']),
    ('composed-clang-cmake-ctest', [str(toolbin / 'ctest'), '--test-dir', str(build), '-R', '^darlingserver_(process_filesystem|open_file_description|image_generation_authority|filesystem_records|filesystem_account)$', '--output-on-failure']),
]
(evidence / 'cmake-gate-planned-commands.json').write_text(json.dumps({'commands':commands, 'environment_overrides':environment}, indent=2) + '\n')
inputs = [pathlib.Path(__file__).resolve(), fixture / 'CMakeLists.txt', fixture / 'construction.json', parent_receipt,
          normal / 'include/darlingserver/rpc.h', normal / 'internal-include/darlingserver/rpc.internal.h', repo.parents[2] / 'tests/image-generation-authority.py']
for label, command in commands:
    if label == 'composed-clang-cmake-build':
        inputs += [build / 'CMakeCache.txt', build / 'compile_commands.json']
        inputs += [build / ('server-tests/CMakeFiles/' + name + '.dir/flags.make') for name in ['dserver_process_filesystem_test', 'dserver_open_file_description_test', 'dserver_image_generation_authority_test', 'dserver_filesystem_records_test', 'dserver_filesystem_account_test']]
    if label == 'composed-clang-cmake-ctest':
        inputs += [build / 'server-tests' / name for name in ['dserver_process_filesystem_test', 'dserver_open_file_description_test', 'dserver_image_generation_authority_test', 'dserver_filesystem_records_test', 'dserver_filesystem_account_test']]
        inputs += [build / 'server-tests/CTestTestfile.cmake']
    argv = [sys.executable, str(evidence / 'record-run.py'), '--cwd', str(repo)]
    for key, value in environment.items():
        argv += ['--env', key + '=' + value]
    for value in inputs:
        argv += ['--input', str(value)]
    argv += [label, '--'] + command
    result = subprocess.run(argv)
    if result.returncode:
        sys.exit(result.returncode)
