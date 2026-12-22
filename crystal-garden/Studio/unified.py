"""Trusted GUI to isolated backend bindings. No client output paths."""
import sys,io,os,json,uuid,base64,hashlib,time,shutil
from pathlib import Path
from datetime import datetime
from PIL import Image,ImageOps
U=Path(__file__).resolve().parent
HOME=U.parent
FACE=HOME/'Face'
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=True,indent=2),'utf8')
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def image(text,path):
    data=base64.b64decode(text,validate=True)
    if len(data)>15*1024**2:raise ValueError('Image exceeds 15 MiB')
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>24000000 or 'A' in im.getbands() or 'transparency' in im.info or getattr(im,'n_frames',1)!=1:
            raise ValueError('Use a single opaque PNG, JPEG or WebP up to 24 megapixels')
        ImageOps.exif_transpose(im).convert('RGB').save(path)
    return path
def publish(job,final,original,begin,emit,preview,metadata):
    key=datetime.now().strftime('%Y%m%d_%H%M%S_')+uuid.uuid4().hex[:8]
    dest=U/'jobs'/key;dest.mkdir(parents=True)
    with Image.open(final) as im:
        im.load();w,h=im.size
        if im.format!='PNG':raise ValueError('PNG output required')
    shutil.copyfile(final,dest/'final.png')
    if original:shutil.copyfile(original,dest/'raw.png')
    mode=job['mode'];generate=mode in ('hybrid','faceid','original')
    req=dict(operation=job['operation'],engine=job['engine'],mode=mode,prompt=job.get('prompt') or mode.title(),negative_prompt=job.get('negative',''),width=w,height=h,seed=job.get('seed') if generate else None,steps=24 if generate else None,studio=metadata)
    write(dest/'request.json',req)
    wall=round(time.monotonic()-begin,3)
    result=dict(status='completed',job_id=key,sha256=sha(final),wall_seconds=wall,generation_seconds=wall if generate else None,face_worker_seconds=None if generate else wall)
    write(dest/'result.json',result)
    emit('unified_done',key=key,folder=str(dest),wall=wall,raw=preview(original) if original else '',final=preview(final))
def route(job,folder,emit,preview):
    begin=time.monotonic()
    if job['operation']!='face_studio':return model_route(job,folder,emit,preview,begin)
    sys.path.insert(0,str(FACE))
    import FACE_BACKEND as b
    op=job['mode'];job['engine']='face'
    if op not in ('swap','restore','faceid','hybrid'):raise ValueError('Unknown face operation')
    src=image(job['source'],folder/'source.png')
    target=image(job['target'],folder/'target.png') if op=='swap' else None
    original=target or src
    strength=job['strength']
    def restoration():
        cfg=dict(model=job['model'],device=job['device'],precision='fp32',strength=job['restore_strength'])
        if cfg['model']=='codeformer':cfg['fidelity']=job['fidelity']
        return cfg
    if op=='restore':inputs={'image':src};settings=restoration()
    elif op=='swap':inputs=dict(source=src,target=target);settings=dict(model='inswapper_128',device='cpu',strength=strength)
    else:
        if any(x in job['prompt']+job['negative'] for x in '<>'):raise ValueError('Do not include adapter tags')
        inputs=dict(reference=src)
        settings=dict(prompt=job['prompt'],negative_prompt=job['negative'],width=512,height=512,seed=job['seed'],steps=24,cfg=5.5,sampler='Euler',faceid_weight=.8,lora_weight=.6)
        if op=='hybrid':settings['strength']=strength
    history=[]
    def event(e):
        if e['event']=='phase_started':emit('phase',phase=e['phase']+' · '+str(e['device']),status='running')
    def execute(operation,inputs,s):
        out=FACE/'runs'/uuid.uuid4().hex
        out.parent.mkdir(exist_ok=True)
        request=dict(schema_version='1.0',operation=operation,inputs={k:str(v) for k,v in inputs.items()},settings=s,output_dir=str(out))
        result=b.dispatch(request,event)
        history.append(dict(operation=operation,settings=s,job_id=result['job_id'],status=result['status']))
        if result['status']!='COMPLETED':raise ValueError(str(result['error']))
        if sha(out/'final.png')!=result['outputs'][0]['sha256']:raise ValueError('Unexpected output digest')
        return out/'final.png'
    final=execute(op,inputs,settings)
    if op=='swap' and job['post']:final=execute('restore',dict(image=final),restoration())
    if op=='hybrid':original=next(final.parent.glob('*-faceid/raw.png'),src)
    publish(job,final,original,begin,emit,preview,history)


def model_route(job,folder,emit,preview,begin):
    import subprocess
    from runtime_paths import IND
    scan=job['operation']=='model_scan'
    ref=None
    if not scan:
        if job['mode']=='faceid':ref=image(job.pop('source',None) or job.pop('reference_data'),folder/'reference.png')
        job['negative']=job.get('negative',job.get('negative_prompt',''))
    job.pop('import_path',None)
    if scan and job.get('add') in ('LORA','CHECKPOINT','FOLDER'):
        import tkinter as tk
        from tkinter import filedialog
        w=tk.Tk();w.withdraw();w.attributes('-topmost',True)
        try:path=filedialog.askdirectory(parent=w) if job['add']=='FOLDER' else filedialog.askopenfilename(parent=w,filetypes=[('SafeTensors','*.safetensors')])
        finally:w.destroy()
        if path:job.update(import_path=path,kind='CHECKPOINT' if job['add']=='CHECKPOINT' else 'LORA')
    write(folder/'model.json',job)
    cmd=[str(IND/'system/python/python.exe'),'-IB','-X','utf8','-u',str(HOME/'Model/entry.py')]
    with subprocess.Popen(cmd,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW) as child,(folder/'model.log').open('w',encoding='utf8') as log:
        last=''
        for line in child.stdout:
            log.write(line);log.flush()
            if line.startswith('PHASE '):emit('phase',phase=line[6:].strip(),status='running')
            if line.strip():last=line.strip()
        if child.wait():
            if 'UNVERIFIED' in last:last='Unverified combination. Review the opt-in in Model Studio.'
            raise RuntimeError(last or 'Model validation failed')
    if scan:return emit('model_rows',rows=read(folder/'collection.json'),imports=read(folder/'imports.json') if (folder/'imports.json').exists() else None)
    job['operation']='txt2img'
    publish(job,folder/'generated.png',ref,begin,emit,preview,read(folder/'plan.json'))

