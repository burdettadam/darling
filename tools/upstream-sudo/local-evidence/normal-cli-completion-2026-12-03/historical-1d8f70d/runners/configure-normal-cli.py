from pathlib import Path
import json
import os
import subprocess
import time

base = Path('/workspace/scratch/77906fa79d60')
native = base / 'native-prerequisites/root'
compiler = native / 'usr/lib/llvm-19/bin'
cmake = Path('/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake')
source = base / 'normal-cli-source'
build = base / 'normal-cli-build'
evidence = Path('/workspace/scratch/b727ada4b839/normal-cli-build-continuation')
evidence.mkdir(exist_ok=True)
environment = dict(os.environ)
environment['PATH'] = ':'.join([str(compiler), str(native / 'usr/bin'), str(cmake.parent), environment['PATH']])
environment['LD_LIBRARY_PATH'] = ':'.join([str(native / 'usr/lib/x86_64-linux-gnu'), str(compiler.parent / 'lib')])
environment['PKG_CONFIG_PATH'] = ':'.join([str(native / 'usr/lib/x86_64-linux-gnu/pkgconfig'), str(native / 'usr/share/pkgconfig')])
environment['PKG_CONFIG_SYSROOT_DIR'] = str(native)
environment['BISON_PKGDATADIR'] = str(native / 'usr/share/bison')
environment['M4'] = str(native / 'usr/bin/m4')
command = [str(cmake), '-S', str(source), '-B', str(build), '-G', 'Unix Makefiles',
           '-DCMAKE_INSTALL_PREFIX=/usr', '-DCOMPONENTS=cli', '-DDARLING_ARCHS=x86_64',
           '-DCMAKE_BUILD_TYPE=Release', '-DSWIFT_TOOLCHAIN=OFF', '-DENABLE_METAL=OFF',
           '-DDARLING_NO_CCACHE=ON', '-DCMAKE_C_COMPILER=' + str(compiler / 'clang'),
           '-DCMAKE_CXX_COMPILER=' + str(compiler / 'clang++'),
           '-DCMAKE_PREFIX_PATH=' + str(native / 'usr'),
           '-DCMAKE_INCLUDE_PATH=' + str(native / 'usr/include'),
           '-DCMAKE_LIBRARY_PATH=' + str(native / 'usr/lib/x86_64-linux-gnu')]
attempt = 1
while (evidence / ('configure-' + str(attempt) + '.json')).exists():
    attempt += 1
log = evidence / ('configure-' + str(attempt) + '.log')
start = time.time()
with log.open('w') as output:
    result = subprocess.run(command, env=environment, stdout=output, stderr=subprocess.STDOUT)
receipt = {'argv': command, 'source_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'],
           cwd=source, text=True).strip(), 'exit_code': result.returncode,
           'seconds': round(time.time() - start, 3), 'log': log.name,
           'environment': {key: environment[key] for key in ['PATH', 'LD_LIBRARY_PATH', 'PKG_CONFIG_PATH', 'PKG_CONFIG_SYSROOT_DIR', 'BISON_PKGDATADIR', 'M4']},
           'system_installation': False, 'guest_execution': False}
(evidence / ('configure-' + str(attempt) + '.json')).write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({key: value for key, value in receipt.items() if key not in ['argv', 'environment']}), flush=True)
print('\n'.join(log.read_text().splitlines()[-65:]), flush=True)
