from pathlib import Path
import subprocess,json,hashlib,time,sys,os,re
repo=Path('/workspace/scratch/8c7f57c41726/darling/src/external/darlingserver')
e=Path('/workspace/scratch/4f20db6481f9/filesystem-profile-evidence')
label=sys.argv[1]
commands={
 'profile-current':['sh','tests/run-host.sh','filesystem_identity_profile'],
 'profile-sanitized':['sh','tests/run-host.sh','filesystem_identity_profile'],
 'authority-current':['sh','tests/run-filesystem-authority.sh'],
 'path-current':['sh','tests/run-filesystem-path.sh'],
 'cmake-configure':['/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake','-S','/workspace/scratch/4f20db6481f9/kernel-async-cmake/source','-B','/workspace/scratch/4f20db6481f9/kernel-async-cmake/build'],
 'cmake-build':['/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake','--build','/workspace/scratch/4f20db6481f9/kernel-async-cmake/build','--target','dserver_filesystem_identity_profile_test','-j','2'],
 'ctest':['/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/ctest','--test-dir','/workspace/scratch/4f20db6481f9/kernel-async-cmake/build','--verbose','-R','^darlingserver_filesystem_identity_profile$']
}
assert label in commands and not (e/(label+'-command.json')).exists()
paths=['internal-include/darlingserver/filesystem-records.hpp','internal-include/darlingserver/filesystem-authority.hpp','src/filesystem-records.cpp','src/filesystem-authority.cpp','internal-include/darlingserver/filesystem-object.hpp','internal-include/darlingserver/filesystem-path-context.hpp','internal-include/darlingserver/filesystem-path-resolver.hpp','src/filesystem-path-context.cpp','src/filesystem-path-resolver.cpp','tests/host/filesystem_identity_profile_test.cpp','tests/host/filesystem_authority_support.hpp','tests/run-filesystem-identity-profile.sh','tests/CMakeLists.txt','tests/run-host.sh']
if label.startswith('authority'): paths+=['tests/run-filesystem-authority.sh']+['tests/host/'+s+'_test.cpp' for s in ['filesystem_records','filesystem_account','filesystem_authority','filesystem_path_bound']]
if label.startswith('path'): paths+=['tests/run-filesystem-path.sh']+['tests/host/'+s+'_test.cpp' for s in ['filesystem_path_context','filesystem_path_resolver']]
def source_rows():
 return [{'path':p,'bytes':len((repo/p).read_bytes()),'sha256':hashlib.sha256((repo/p).read_bytes()).hexdigest()} for p in paths]
rows=source_rows(); command=commands[label]; env=os.environ.copy(); overrides={}
if label=='profile-sanitized':
 overrides={'FILESYSTEM_IDENTITY_PROFILE_SANITIZE':'1','ASAN_OPTIONS':'detect_leaks=0'};env.update(overrides)
start=time.monotonic()
with (e/(label+'.log')).open('w') as log:r=subprocess.run(command,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT)
raw=(e/(label+'.log')).read_bytes(); after=source_rows()
receipt={'command':command,'cwd':str(repo),'environment':overrides,'exit_code':r.returncode,'elapsed_seconds':round(time.monotonic()-start,3),'sources_before':rows,'sources_after':after,'sources_stable':rows==after,'log':{'path':label+'.log','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}}
(e/(label+'-command.json')).write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:v for k,v in receipt.items() if k not in ('sources_before','sources_after')}))
for line in raw.decode().splitlines():
 if 'controls passed' in line or 'tests passed' in line or line.startswith(('FAIL','BLOCKED')) or 'error:' in line:print(line)
