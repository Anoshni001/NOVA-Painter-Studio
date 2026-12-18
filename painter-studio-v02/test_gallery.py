import json,sqlite3,tempfile,shutil,sys,hashlib
from pathlib import Path
from unittest.mock import patch
import gallery_index as g
import library
with tempfile.TemporaryDirectory(dir=g.ROOT) as d:
    tmp=Path(d)
    g.HOME=tmp/'gallery'
    g.SOURCES=library.locations=[tmp/'a',tmp/'b']
    job=next((g.ROOT/'jobs').glob('*0fc2cb5f'))
    def copy(base):
        p=base/job.name
        p.mkdir(parents=True)
        for n in ['request.json','result.json','raw.png','final.png']:
            shutil.copyfile(job/n,p/n)
        return p
    a=copy(g.SOURCES[0])
    def scan():
        return g.dispatch('list','','')['items']
    assert len(scan())==1
    k=scan()[0]['meta']['id']
    g.dispatch('favorite',str(k),'1')
    b=copy(g.SOURCES[1])
    assert len(scan())==2 and len(scan())==2
    assert g.dispatch('gallery','{"favorite":true}','')['items'][0]['meta']['id']==k
    print('PASS new import, cross-root duplicate IDs, repeat scan and favorite')
    (b/'raw.png').unlink()
    assert not next(i for i in scan() if i['key'].startswith('1_'))['meta']['raw_path']
    (b/'final.png').unlink()
    assert len(scan())==1
    (b/'final.png').write_bytes(b'corrupt')
    assert len(scan())==1
    shutil.copyfile(job/'final.png',b/'final.png')
    (b/'request.json').write_text('{')
    assert len(scan())==1
    shutil.copyfile(job/'request.json',b/'request.json')
    assert len(scan())==2
    print('PASS missing original, missing/corrupt final, invalid JSON, repair')
    dest=tmp/'copy.png'
    sys.argv=['library.py','save','0_'+job.name,'final']
    with patch('tkinter.filedialog.asksaveasfilename',return_value=str(dest)):
        library.main()
        assert dest.read_bytes()==(job/'final.png').read_bytes()
        try: library.main()
        except FileExistsError: pass
        else: raise AssertionError('overwrite')
    print('PASS export with injected destination, overwrite rejected')
