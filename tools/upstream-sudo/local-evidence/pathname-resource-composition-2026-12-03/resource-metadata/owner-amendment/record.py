from pathlib import Path
import os,sys,subprocess,json,time,hashlib
root=Path('/workspace/scratch/8c7f57c41726/darling')
base=Path(__file__).resolve().parent
mode=sys.argv[1]
folder=base/mode;folder.mkdir(exist_ok=True)
paths=[row['path'] for row in json.loads((base.parent/'freeze-manifest.json').read_text())['files']]+['src/launchd/CMakeLists.txt','tests/guest-metadata-declarations.py','cmake/darling_guest_metadata.cmake','cmake/darling_complete_image.cmake','cmake/InstallSymlink.cmake','tools/install/complete-image-envelope.py']
def sources():return {p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths}
env=dict(os.environ)
for key in ['DARLING_RESOURCE_POLICY_SOURCE_ROOT','DARLING_RESOURCE_SOURCE_ROOT','DARLING_RESOURCE_METADATA_EVIDENCE']:env.pop(key,None)
env['CMAKE']='/workspace/scratch/66596ea1f2e3/registry-tools/cmake/data/bin/cmake'
script='tests/guest-metadata-declarations.py' if mode=='declarations' else 'tests/guest-resource-metadata.py'
argv=[sys.executable,'-I','-B',script,'-v']
if mode=='previous-owner':
 env['DARLING_RESOURCE_POLICY_SOURCE_ROOT']=str(folder/'source')
 argv+=['-k','actual_producers']
before=sources();started=time.monotonic()
with (folder/'output.log').open('w') as output:
 result=subprocess.run(argv,cwd=root,env=env,stdout=output,stderr=subprocess.STDOUT,timeout=180)
after=sources();elapsed=time.monotonic()-started
receipt=dict(argv=argv,cwd=str(root),environment_overrides={k:env[k] for k in ['CMAKE','DARLING_RESOURCE_POLICY_SOURCE_ROOT'] if k in env},returncode=result.returncode,seconds=elapsed,sources_before=before,sources_after=after,source_stable=before==after,log='output.log',log_sha256=hashlib.sha256((folder/'output.log').read_bytes()).hexdigest(),runtime_qualified=False)
(folder/'execution.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(dict(mode=mode,returncode=result.returncode,seconds=elapsed,source_stable=before==after,tail=(folder/'output.log').read_text()[-1000:])))
