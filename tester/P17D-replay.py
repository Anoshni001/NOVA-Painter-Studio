"""Offline replay of the P17-D evidence. No model inference or production database access."""
import sys,json,csv,subprocess,hashlib,tempfile,base64,io
from pathlib import Path
import cv2,numpy as np
from PIL import Image
E=Path(__file__).resolve().parents[1]/'outputs/P17D_20261217_233000'
sys.path[:0]=[str(Path.cwd()),str(E)]
from test_contract import request,api
import editor_adapter as ed
def read(p):return json.loads(p.read_text('utf-8-sig'))
def rgb(p):return np.array(Image.open(p).convert('RGB'),dtype=np.int16)
def verify(name,ok):
    if not ok:raise AssertionError(name)
    print('PASS',name)
assert __debug__
rows=list(csv.DictReader((E/'R1/prior.csv').open(encoding='utf-8-sig')))
verify('original evidence SHA256 '+str(len(rows)),all(ed.digest(x['Path'])==x['Hash'] for x in rows))
bench=read(E/'BENCHMARK.json')
trace=read(E/'worker/trace.json')
verify('worker trace ids and negative cases',len(trace)==29 and all(t['request']['id']==i==t['response']['id'] and t['response']['event']==('mask_error' if i in [2,3,4,5,6,7,8,16,21,22,23,28] else 'mask_result') for i,t in enumerate(trace,1)))
r={t['request']['id']:t['response'] for t in trace}
verify('cache lifecycle',r[1]['encoder_calls']==r[20]['encoder_calls']==0 and r[1]['session']!=r[20]['session'] and all(r[i]['encoder_calls']==1 and r[i]['embedding_bytes']==4194304 and r[i]['providers']==[['CPUExecutionProvider']]*2 and ('encoding_ms' in r[i])==(i in [9,24]) for i in [9,11,13,17,24]))
verify('undo redo release shutdown',r[15]['mask_digest']==r[18]['mask_digest'] and r[9]['mask_digest']==r[19]['mask_digest'] and r[27]['released'] and r[29]['shutdown'] and 'Worker exit 0' in (E/'worker.log').read_text())
for i in [10,12,14,25]:
    assert ed.digest(r[i]['path'])==r[i]['sha256']
    assert hashlib.sha256(np.asarray(Image.open(r[i]['path'])).tobytes()).hexdigest()==r[i]['mask_digest']
verify('Smart Mask exact reference',np.array_equal(rgb(r[10]['path']),rgb(next(E.parent.glob('P17C1C*/01-Clothing-mask.png')))))
verify('C1D feather x256 y420',Image.open(next(E.parent.glob('P17C1D*/final-edit-mask.png'))).getpixel((256,420))==253)
def visual(name,paths):
    with Image.open(E/(name+'.png')) as im:
        x=8
        for p in paths:
            a=rgb(p)
            assert np.array_equal(a,np.asarray(im.crop((x,44,x+a.shape[1],44+a.shape[0]))))
            x+=16+a.shape[1]
visual('selection',[r[i]['path'] for i in [10,12,14,25]])
for m in ['inpainting','emerald_fast','emerald_mk2']:
    z=bench[m]
    p=E/'jobs'/z['job_id']
    d=E/(m+'-actual')
    q=read(p/'request.json')
    result=read(p/'result.json')
    life=read(d/'lifecycle.json')
    info=read(p/'generation_info.json')
    assert q==api.validate_job(read(d/'request.json'))==read(d/'job.json')
    assert all(info[k]==q[k]==result[k] for k in ['seed','steps','sampler_name','cfg_scale'])
    assert result['status']=='completed' and result['face_worker_seconds']==0 and result['method']==m
    assert life['error'] is None and not life['port_open'] and len(life['servers'])==1 and life['servers'][0]['exit'] is not None
    events=[json.loads(l) for l in (d/'controller.jsonl').read_text().splitlines()]
    assert dict(event='job_completed',**result)==events[-1] and events[2]['seconds']==z['generation_seconds']==result['generation_seconds']
    for key,file in [('input_png_sha256','input.png'),('raw_sha256','raw.png'),('sha256','final.png'),('mask_sha256','mask.png')]:
        assert ed.digest(p/file)==result[key]
    assert ed.digest(result['original_copy'])==ed.digest(q['input_image'])==result['input_sha256']
    a,b=rgb(p/'input.png'),rgb(p/'final.png')
    assert np.array_equal(a,rgb(q['input_image'])) and b.shape==(q['height'],q['width'],3)
    visual(m,[p/'input.png',p/'mask.png',p/'final.png'])
    if m=='inpainting':
        assert ed.digest(q['mask_path'])==result['mask_sha256']
        core=cv2.dilate((np.asarray(Image.open(p/'mask.png'))>0).astype('uint8'),np.ones((33,33),'uint8'))==0
        delta=abs(a-b)[core]
    else:
        delta=abs(a[:,64:448]-b[:,192:576]).reshape(-1,3)
    verify('%s %.2f s core=%d MAE=%.6f'%(m,result['generation_seconds'],len(delta),delta.mean()),len(delta)==z['core_pixels'] and round(float(delta.mean()),6)==z['core_mae'])
caps=json.loads(subprocess.check_output([sys.executable,'-IB','studio_bridge.py','capabilities']))
verify('bridge capability snapshot',caps==read(E/'capabilities.json') and caps['masks']['model_available'] and caps['engines']['indrema']['operations']['outpainting']['methods']['emerald_mk2']['local_verified'])
with tempfile.TemporaryDirectory(dir=E) as tmp:
    path=Path(tmp)/'request.json'
    path.write_text(json.dumps(dict(request('inpainting'),mask_path='absent')))
    for module,op,event in [('painter_api.py','validate','job_error'),('studio_bridge.py','run','studio_error')]:
        x=subprocess.run([sys.executable,'-IB',module,op,str(path)],capture_output=True)
        assert x.returncode and json.loads(x.stdout)['event']==event and len(list(Path(tmp).iterdir()))==1
    # Only manual operations. No select, model session or inference.
    mask=str(Path(tmp)/'mask.png')
    proc=subprocess.Popen([sys.executable,'-IB','-u','studio_bridge.py','smart_mask'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    session=None
    try:
        for i,item in enumerate([dict(op='load',path=request('inpainting')['input_image']),dict(op='brush',points=[[1,2]],radius=3),dict(op='refine',settings=dict(feather=3),preview=True),dict(op='export',path=mask),dict(op='release'),dict(op='clear'),dict(op='shutdown')]):
            proc.stdin.write(json.dumps(dict(item,id=i,session=session))+'\n');proc.stdin.flush()
            res=json.loads(proc.stdout.readline())
            assert res['id']==i and res['event']==('mask_error' if i==5 else 'mask_result') and res.get('encoder_calls',0)==0
            if i==0:session=res['session']
            if i==2:preview=base64.b64decode(res['png_base64'])
            if i==3:assert preview==Path(mask).read_bytes()
    finally:proc.stdin.close();assert proc.wait(timeout=15)==0
verify('CLI errors and live manual JSONL lifecycle without inference',True)
