"""Offline checks. Reads the isolated runtime, never starts an engine."""
from pathlib import Path
import sys,json,hashlib,csv,sqlite3,tempfile
from unittest.mock import Mock,patch
import numpy as np
from PIL import Image
import cv2
root=Path.cwd()
sys.path.insert(0,str(root))
import studio_bridge as bridge, gallery_index as gallery
lab=root.parent
d=lab/'outputs/P17E_20261218_1248'
t=lab/(d.name+'-test')
old=lab/'outputs/P17D_20261217_233000'
ref=next((lab/'outputs').glob('P17C1E_*'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest().upper()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def raw(p):return np.array(Image.open(p),dtype=np.int16)
def check(name,ok):
 if not ok:raise AssertionError(name)
 print('PASS',name)
assert __debug__
with tempfile.TemporaryDirectory(dir=d) as tmp:
 p=Path(tmp)
 proc=Mock()
 proc.poll.return_value=None
 for msg,expect in [('Startup time:',False),('Stable diffusion model failed to load',False),('Model loaded in 1s',True)]:
    (p/'indrema-server.log').write_text(msg)
    try:bridge.await_edit_model(proc,p,.1);v=True
    except RuntimeError:v=False
    assert v==expect
 (p/'stop.local').touch()
 try:bridge.await_edit_model(proc,p)
 except RuntimeError as exc:assert 'stop' in str(exc)
 else:raise AssertionError('missed stop')
 check('simulated readiness timeout, load failure, success, stop',True)
check('export exact grayscale reference including 253',Image.open(d/'export.png').mode=='L' and np.array_equal(raw(d/'export.png'),raw(ref/'smart-mask.png')) and raw(d/'export.png')[420,256]==253)
for f in ('models','protected'):
 rows=list(csv.DictReader((old/(f+'.csv')).open(encoding='utf-8-sig')))
 rows=[r for r in rows if '\\src\\' not in r['Path']]
 check(f+' retained '+str(len(rows)),all(sha(Path(row['Path']))==row['Hash'] for row in rows))
 if f=='protected':
    actual={str(p.resolve()) for base in ['gallery','jobs','../painter-api-v01/jobs'] for p in Path(base).rglob('*') if p.is_file()}
    check('production file set',actual=={row['Path'] for row in rows})
check('P11 881 hashes',read(d/'p11.json')==dict(checked=881,mismatch=[]))
check('snapshot',all(sha(root/'snapshot'/d.name/name)==h for h,name in (line.split('  ',1) for line in (root/'snapshot'/d.name/'snapshot.sha256').read_text('utf-8-sig').splitlines())))
for f in ['painter_api.py','library.py','editor_adapter.py','smart_mask_worker.py','gallery_index.py','Launch-P14.bat','Cargo.toml','Cargo.lock']:
 assert sha(root/f)==sha(root/'snapshot'/d.name/f)
check('unchanged API, engine profiles, index, worker, launcher and dependencies',True)
summary={}
for p in (t/'jobs').iterdir():
 r=read(p/'result.json')
 if r['status']!='completed':continue
 q=read(p/'request.json');m=q['method']
 g=read(d/(m+'-gui.json'))
 assert m not in summary and g['r']['job_id']==p.name and not g['fail']
 assert r['seed']==q['seed']==42 and r['mode']=='original' and r['engine']=='indrema'
 assert sha(Path(r['original_copy']))==sha(ref/'original.png')==r['input_sha256']
 assert sha(p/'mask.png')==r['mask_sha256']
 assert sha(p/'final.png')==r['sha256'] and sha(p/'raw.png')==r['raw_sha256']
 a,b=raw(p/'input.png'),raw(p/'final.png')
 assert np.array_equal(a,raw(ref/'original.png')) and b.shape==(512,512 if m=='inpainting' else 768,3)
 if m=='inpainting':
    assert r['mask_sha256']==sha(d/'sent-preview.png')==g['digest'] and q['mask_origin']=='smart_mask'
    assert q['refinement']==dict(expand=4,shrink=0,feather=8,invert=False)
    mask=raw(p/'mask.png')
    core=cv2.dilate((mask>0).astype('uint8'),np.ones((33,33),'uint8'))==0
    delta=abs(a-b)[core]
    assert delta.mean()==0 and np.any(abs(a-b)[mask==255])
 else:
    assert q['expansion']['left']==q['expansion']['right']==128
    if m=='emerald_fast':
        assert q['expansion']['overlap']==32 and np.array_equal(raw(p/'mask.png'),raw(next((lab/'outputs').glob('P17C_*/mask.png'))))
    else:assert r['script_args']==[None,128,8,['left','right'],1.0,.05] and not (p/'expanded-input.png').exists()
    delta=abs(a[:,64:448]-b[:,192:576]).reshape(-1,3)
 samples=read(d/(m+'-samples.json'))
 rss=[int(x['gpu'].split(',')[0]) for x in samples if x['gpu']]
 summary[m]=dict(id=p.name,generation=r['generation_seconds'],wall=r['wall_seconds'],timer=g['elapsed'],peak_device_MiB=max(rss),samples=len(rss),core=len(delta),mae=round(float(delta.mean()),6),sha256=r['sha256'])
 check('runtime '+m,True)
check('one success per method',set(summary)=={'inpainting','emerald_fast','emerald_mk2'})
with tempfile.TemporaryDirectory(dir=d) as tmp,patch.object(gallery,'SOURCES',[t/'jobs']),patch.object(gallery,'HOME',Path(tmp)):
 for _ in range(2):
    page=gallery.dispatch('list','','')
    assert len(page['items'])==3 and page['total']==3
    for item in page['items']:
        a=item['meta']
        assert a['has_input'] and a['has_mask'] and a['job_id']==summary[a['method']]['id']
 check('Gallery twice, method and source mapping',True)
check('source hash matches baseline',sha(ref/'original.png')==read(old/'BENCHMARK.json')['inpainting']['input_sha256'])
print(json.dumps(summary,indent=2))
(d/'runtime.json').write_text(json.dumps(summary,indent=2))
