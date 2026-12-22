import importlib.util, tempfile, pathlib, json, hashlib, tarfile, io
spec=importlib.util.spec_from_file_location('runtime', pathlib.Path(__file__).resolve().parent.parent / 'ci-vm-runtime-transport.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as d:
    base=pathlib.Path(d);root=base/'payload';root.mkdir();(root/'probe-runtime').mkdir()
    for name in ('native-payload','authority-consumer','probe-runtime.json','probe-runtime/ld-linux-x86-64.so.2'):
        (root/name).write_bytes(b'test')
    (root/'native-payload').chmod(0o555)
    (root/'runtime-inventory.json').write_text(json.dumps({'ld-linux-x86-64.so.2':{'bytes':4,'sha256':hashlib.sha256(b'test').hexdigest()}}))
    b={'source':'a'*40,'attempt':'1:1','profile':'vm-native-runtime','tools_sha256':'b'*64}
    a=base/'data.tar.gz';m.pack(root,a,b);m.unpack(a,base/'restore',b)
    assert (base/'restore/native-payload').stat().st_mode & 0o777 == 0o555
    try:m.unpack(a,base/'wrong',{**b,'attempt':'1:2'})
    except ValueError:pass
    else:raise AssertionError('wrong run accepted')
    bad=base/'bad.tar.gz'
    with tarfile.open(a,'r:gz') as original,tarfile.open(bad,'w:gz') as out:
        for member in original:
            out.addfile(member,original.extractfile(member))
        item=tarfile.TarInfo('../escape');item.size=1;out.addfile(item,io.BytesIO(b'x'))
    try:m.unpack(bad,base/'unsafe',b)
    except ValueError:pass
    else:raise AssertionError('traversal accepted')
    assert not (base/'escape').exists()
print('runtime archive tests passed')
