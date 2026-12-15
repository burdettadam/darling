from pathlib import Path
import hashlib,json,os,subprocess,time
base=Path('/workspace/scratch/38e1d250c8b3')
server=base/'darling/src/external/darlingserver'
out=base/'erofs-authority-after/erofs-magic-guard'
compiler=base/'clang19-toolchain/root/usr/lib/llvm-19/bin/clang++'
env=dict(os.environ,LD_LIBRARY_PATH=str(base/'clang19-toolchain/root/usr/lib/x86_64-linux-gnu'))
record=json.loads((out/'evidence.json').read_text())
record['compiler_version']=subprocess.run([str(compiler),'--version'],env=env,text=True,capture_output=True,check=True).stdout
record['controls']=[]
sources=['guest-metadata','startup-directories','protected-installation','filesystem-object','readable-object','filesystem-authority','filesystem-records','filesystem-path-context','filesystem-path-resolver','utility']
for label,source,expected in [('before',out/'image-generation-before.cpp',-95),('after',server/'src/image-generation.cpp',-9)]:
    binary=out/('check-'+label)
    command=[str(compiler),'-std=c++17','-O1','-g','-Wall','-Wextra','-Werror','-pthread','-I'+str(server/'internal-include'),'-DIMAGE_GENERATION_SOURCE="'+str(source)+'"',str(out/'check.cpp')]
    command += [str(server/('src/'+name+'.cpp')) for name in sources]
    command += ['-lcrypto','-o',str(binary)]
    started=time.monotonic()
    with (out/(label+'-compile.log')).open('w') as log:
        built=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=120)
    result={'case':label,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'compile_command':command,'compile_returncode':built.returncode}
    if built.returncode == 0:
        run=subprocess.run([str(binary),str(expected)],cwd=base,env=env,text=True,capture_output=True,timeout=15)
        result.update(returncode=run.returncode,stdout=run.stdout,stderr=run.stderr,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    result['elapsed_seconds']=round(time.monotonic()-started,3)
    record['controls'].append(result)
    (out/'evidence.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps({key:value for key,value in result.items() if key != 'compile_command'}),flush=True)
    if built.returncode or result.get('returncode'):
        raise SystemExit(1)
