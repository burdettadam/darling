#!/usr/bin/env python3
from pathlib import Path
import datetime,hashlib,json,os,re,shutil,subprocess,sys,time
ROOT=Path('/workspace/scratch/8c7f57c41726/darling')
OUT=Path('/workspace/scratch/b727ada4b839/runtime-support-metadata')
OWNED=('cmake/darling_mig_metadata.cmake','cmake/darling_terminfo_metadata.cmake',
 'cmake/terminfo-source-inventory.json','cmake/verify-terminfo-source.py','cmake/mig.cmake',
 'src/CMakeLists.txt','tests/guest-runtime-support-metadata.py','tools/install/runtime-support-metadata.md')
SUPPORT=('tests/guest-metadata-declarations.py','tools/install/complete-image-envelope.py',
 'tools/install/publish-image-generation.py','cmake/darling_guest_metadata.cmake',
 'cmake/darling_complete_image.cmake','cmake/guest-metadata-payloads.py',
 'src/external/ncurses/CMakeLists.txt','src/external/ncurses/README.md','src/external/ncurses/ncurses/COPYING',
 'src/external/ncurses/darling/script/gen_terminfo.sh','src/external/ncurses/ncurses/misc/terminfo.src',
 'src/external/ncurses/ncurses/misc/run_tic.sh')
label=sys.argv[1]
if not re.fullmatch('[A-Za-z0-9_-]+',label):raise SystemExit('bad label')
run=OUT/label
run.mkdir()
paths=set(OWNED+SUPPORT)
driver=os.environ.get('DARLING_RUNTIME_METADATA_TEST_DRIVER','tests/guest-runtime-support-metadata.py')
if driver not in ('tests/guest-runtime-support-metadata.py','tests/guest-metadata-declarations.py'):
 raise SystemExit('unexpected fixture driver')
if driver=='tests/guest-metadata-declarations.py':
 paths.update(('CMakeLists.txt','cmake/darling_clt_directories.cmake','src/clt/CMakeLists.txt'))
paths.update(str(p.relative_to(ROOT)) for p in (ROOT/'src/external/ncurses/gen/usr/share/terminfo').rglob('*') if p.is_file())
policy_root=Path(os.environ.get('DARLING_RUNTIME_SUPPORT_POLICY_SOURCE_ROOT',ROOT))
external_inputs=[] if policy_root==ROOT else [policy_root/'src/CMakeLists.txt',policy_root/'cmake/mig.cmake']
def hashes():
 result=[]
 for name in sorted(paths):
  data=(ROOT/name).read_bytes(); result.append({'path':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
 for path in external_inputs:
  data=path.read_bytes(); result.append({'path':str(path),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
 return result
before=hashes()
(run/'before.json').write_text(json.dumps(before,indent=2)+'\n')
for name in OWNED+SUPPORT:
 target=run/'source'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
for path in external_inputs:
 target=run/'previous-source'/path.relative_to(policy_root);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
env={key:os.environ[key] for key in ('PATH','HOME','USER','LOGNAME','LD_LIBRARY_PATH') if key in os.environ}
env.update(CMAKE='/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake',
 CLANG=os.environ.get('CLANG',shutil.which('clang')),PYTHONDONTWRITEBYTECODE='1',LC_ALL='C',LANG='C',
 DARLING_RUNTIME_METADATA_EVIDENCE=str(run/'fixtures'))
for key in ('DARLING_RUNTIME_SUPPORT_POLICY_SOURCE_ROOT','DARLING_TERMINFO_SOURCE_ROOT'):
 if key in os.environ:env[key]=os.environ[key]
argv=[sys.executable,'-I','-B',str(ROOT/driver),'-v']+sys.argv[2:]
tools={}
for name,path in [('python',sys.executable),('cmake',env['CMAKE']),('clang',env['CLANG'])]:
 resolved=Path(path).resolve();data=resolved.read_bytes();version=subprocess.check_output([str(resolved),'--version'],text=True).splitlines()[0]
 tools[name]={'path':str(resolved),'sha256':hashlib.sha256(data).hexdigest(),'version':version}
request={'argv':argv,'cwd':str(ROOT),'environment':env,'tools':tools,
 'root_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
 'ncurses_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'src/external/ncurses',text=True).strip(),
 'ncurses_status':subprocess.check_output(['git','status','--porcelain=v1'],cwd=ROOT/'src/external/ncurses',text=True),
 'source_before':str(run/'before.json'),'source_snapshot':str(run/'source'),
 'capacity_dependency':'Root-owned parallel capacity candidate is frozen at16384entries in CMake/payload/publisher; metadata unit changes none of those bounds.',
 'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(run/'request.json').write_text(json.dumps(request,indent=2)+'\n')
start=time.monotonic()
with (run/'run.log').open('w') as log:
 result=subprocess.run(argv,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
after=hashes();(run/'after.json').write_text(json.dumps(after,indent=2)+'\n')
receipt={'returncode':result.returncode,'seconds':time.monotonic()-start,'inputs':len(before),'source_unchanged':before==after,
 'log_sha256':hashlib.sha256((run/'run.log').read_bytes()).hexdigest(),'request':str(run/'request.json')}
(run/'result.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2),flush=True)
print((run/'run.log').read_text()[-12000:],flush=True)
