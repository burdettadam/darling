#!/usr/bin/env python3
"""Ordinary local seam controls; no root, mount, VM, or candidate qualification."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import types
import unittest.mock

BASE=Path('/workspace/scratch/38e1d250c8b3')
ROOT=BASE/'darling'
WORK=BASE/'composefs-vm-local'

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result

m=load('vm_controls',ROOT/'tools/upstream-sudo/composefs-backing/vm-run.py')
p=load('prep_controls',ROOT/'tools/upstream-sudo/composefs-backing/vm-prepare.py')
checks=[]
def passed(name):
    checks.append(name)
    print('PASS',name,flush=True)

def refused(name,operation):
    try:operation()
    except (ValueError,OSError):passed(name)
    else:raise AssertionError(name+' unexpectedly accepted')

binary=BASE/'composefs-probe-target/release/composefs-probe'
contents=p.shared.regular(binary,m.MAX_PROBE,contents=True,single_link=False)
assert binary.stat().st_nlink==2 and contents.startswith(b'\x7fELF')
passed('Cargo hardlinked output has a bounded stable ordinary read')
copy_path=WORK/'single-link-probe'
with copy_path.open('xb') as stream:stream.write(contents)
copy_path.chmod(0o555)
assert m.read_file(copy_path,m.MAX_PROBE)==contents and copy_path.stat().st_nlink==1
passed('fresh probe handoff has exactly one link')
raw=subprocess.check_output(['/usr/bin/ldd',str(binary)],timeout=10,text=True)
libs={}
for line in raw.splitlines():
    fields=line.split()
    if not fields or fields[0].startswith('linux-vdso.'):continue
    path=Path(fields[2] if len(fields)>2 and fields[1]=='=>' else fields[0]).resolve()
    libs[Path(fields[2] if len(fields)>2 and fields[1]=='=>' else fields[0]).name]=m.read_file(path,m.MAX_PROBE)
# The real host packer already refused these local UID65534 system libraries.
# Use explicit ordinary copies only to check loader execution, not to assert
# that this environment satisfies the approved CI's root-owned library profile.
runtime=WORK/'ordinary-loader-control';runtime.mkdir(mode=0o700)
for leaf,raw in libs.items():
    (runtime/leaf).write_bytes(raw)
    (runtime/leaf).chmod(0o555 if leaf=='ld-linux-x86-64.so.2' else 0o444)
profile=json.loads(subprocess.check_output([str(runtime/'ld-linux-x86-64.so.2'),'--library-path',str(runtime),str(copy_path),'profile'],timeout=10))
assert profile['ok'] is True and profile['command']=='profile'
passed('copied loader and eight linked libraries execute the real probe profile')

sources={name:'0'*64 for name in m.SOURCE_NAMES}
lockhash=m.file_digest(ROOT/m.MODULE/'probe/Cargo.lock');sources[m.MODULE+'/probe/Cargo.lock']=lockhash
runtime_files={leaf:{'source_path':'/ordinary-fixture/'+leaf,'bytes':len(raw),'sha256':m.sha256(raw)} for leaf,raw in libs.items()}
expected_source='git+https://github.com/composefs/composefs-rs?rev='+m.UPSTREAM_REV+'#'+m.UPSTREAM_REV
contract={'format':1,'kind':'darling-composefs-vm-input','nonce':'a'*32,'root_commit':'b'*40,'actor_uid':1001,'actor_gid':1001,
    'source_files':sources,'source_digest':m.sha256(m.encoded(sources)),'probe_sha256':m.sha256(contents),
    'probe_runtime_sha256':m.sha256(m.encoded(m.RUNTIME_MANIFEST)),'payload_sha256':'c'*64,
    'kernel':{'release':m.RELEASE,'image_sha256':'d'*64,'config_sha256':'e'*64},'runtime_files':runtime_files,
    'build':{'rust_version':m.RUST_VERSION,'upstream_rev':m.UPSTREAM_REV,'lockfile_sha256':lockhash,
             'default_features':False,'features':[], 'resolved_composefs':{name:{'source':expected_source,'features':[]} for name in ('composefs','composefs-ioctls')}}}
m.validate_contract(contract);passed('complete synthetic input schema accepted')
for name,mutate in (
    ('source digest substitution',lambda v:v.update(source_digest='9'*64)),
    ('unlisted build input',lambda v:v['source_files'].update({'probe/hidden.rs':'0'*64})),
    ('runtime path escape',lambda v:v['runtime_files'].update({'../loader':next(iter(v['runtime_files'].values()))})),
    ('runtime loader substitution',lambda v:v.update(probe_runtime_sha256='8'*64)),
    ('dependency feature promotion',lambda v:v['build']['resolved_composefs']['composefs-ioctls'].update(features=['pre-6.15'])),
    ('unfixed kernel',lambda v:v['kernel'].update(release='7.3.8'))):
    changed=copy.deepcopy(contract);mutate(changed)
    refused(name,lambda:m.validate_contract(changed))

native={'kind':'darling-composefs-native','status':'completed','identity_gate':False,'adoption_eligible':False,'candidate_status':'blocked',
    **{key:contract[key] for key in ('nonce','source_digest','actor_uid','actor_gid','probe_sha256','probe_runtime_sha256','payload_sha256')},
    **{key:True for key in ('root_fixture_removed','all_children_reaped','outer_mounts_unchanged','private_proc_verified','private_proc_removed')},
    **m.UNQUALIFIED}
m.verify_native(native,contract);passed('completed investigation preserves blocked candidate')
for name,change in (
    ('blocked identity cannot claim candidate support',{'candidate_status':'supported'}),
    ('blocked identity cannot claim adoption',{'candidate_status':'supported','adoption_eligible':True}),
    ('missing cleanup cannot complete',{'private_proc_removed':False}),
    ('runtime qualification cannot promote',{'runtime_admitted':True}),
    ('runtime digest cannot change',{'probe_runtime_sha256':'7'*64})):
    refused(name,lambda change=change:m.verify_native(dict(native,**change),contract))
supported=dict(native,identity_gate=True,adoption_eligible=True,candidate_status='supported')
m.verify_native(supported,contract);passed('consistent supported candidate schema accepted without promotion')
refused('nonadoptable candidate cannot claim support',lambda:m.verify_native(dict(supported,adoption_eligible=False),contract))

stage=WORK/'adapter-stage';stage.mkdir(mode=0o700)
args=types.SimpleNamespace(work=stage,owner_uid=os.getuid(),owner_gid=os.getgid())
receipt={'tools':{},'commands':[],'artifacts':{}}
prep=p.Preparation(args,receipt,contract,contents,libs)
(prep.root/'boot').mkdir(parents=True)
(prep.root/'opt').mkdir()
config=b'CONFIG_FS_VERITY=y\nCONFIG_OVERLAY_FS=m\nCONFIG_EROFS_FS=m\nCONFIG_EROFS_FS_BACKED_BY_FILE=y\n'
(prep.root/'boot'/('config-'+m.RELEASE)).write_bytes(config)
init=prep.root/'opt/darling-checkout'/m.MODULE/'vm-init.sh';init.parent.mkdir(parents=True);init.write_bytes(b'#!/bin/sh\n');init.chmod(0o644)
recorded=[]
with unittest.mock.patch.object(p.shared.Preparation,'command',lambda self,name,argv,seconds:recorded.append((name,argv,seconds))):
    prep.command('ext4-image',['/usr/sbin/mkfs.ext4','-q','-F','-L','erofs-vm-root','-d',str(prep.root),str(stage/'base.raw')],120)
assert recorded==[('ext4-image',['/usr/sbin/mkfs.ext4','-O','verity','-q','-F','-L','composefs-vm-root','-d',str(prep.root),str(stage/'base.raw')],120)]
assert stat.S_IMODE(init.stat().st_mode)==0o755
assert (prep.root/'opt/composefs-probe').read_bytes()==contents
assert json.loads((prep.root/'opt/composefs-probe-runtime.json').read_bytes())==m.RUNTIME_MANIFEST
assert all((prep.root/'opt/composefs-runtime'/name).read_bytes()==raw for name,raw in libs.items())
assert prep.inside('opt/erofs-input.json')==prep.root/'opt/composefs-input.json'
assert receipt['composefs_kernel_features']['CONFIG_OVERLAY_FS_METACOPY']=='n'
passed('shared preparation adapter stages exact runtime and selects verity without default-metacopy gate')
refused('preparation extras cannot stage twice',lambda:prep.command('ext4-image',recorded[0][1],120))
refused('missing fs-verity config refuses',lambda:m.kernel_features(config.replace(b'CONFIG_FS_VERITY=y',b'CONFIG_FS_VERITY=n')))

result={'format':1,'kind':'composefs-vm-local-controls','passed':True,'controls':checks,
        'scope':'ordinary loader, synthetic receipt refusal and staging-adapter controls; no mount, root fixture, native VM or candidate qualification',
        'actual_probe_sha256':m.sha256(contents),'source_files':{name:m.file_digest(ROOT/m.MODULE/name) for name in ('vm-run.py','vm-prepare.py','vm-guest.py','vm-init.sh')},
        'local_runtime_owner_refusal':{'expected':True,'observed_library_uid':Path('/lib/x86_64-linux-gnu/libssl.so.3').resolve().stat().st_uid},
        **m.UNQUALIFIED}
(WORK/'controls.json').write_bytes(m.encoded(result))
print(json.dumps({'passed':True,'controls':len(checks),'receipt':str(WORK/'controls.json')}))
