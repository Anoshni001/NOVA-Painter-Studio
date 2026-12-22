"""P20-BC private worker. PRE04 sampler and D04 generation bindings."""
from pathlib import Path
import sys,re,time,ctypes as c,threading,subprocess,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_bc import *
from PIL import Image
import bridge
sys.path.insert(0,str(P/'workers'))
import painter_api as api
api.FACELAB=L
api.PAINTER=LAB
api.FREEZE=LAB/'freeze/P11_20261215_015536'
api.DEMO=LAB/'source/Bonsai-Image-Demo-main'
S=Path.cwd()
class Fault(RuntimeError):
    def __init__(self,code,message):
        self.code=code;super().__init__(message)
def guard(ok,code):
    if not ok:raise Fault(code,code)
def monitor(proc,stop,rss):
    while not stop.wait(.25):
        mem=(c.c_ulonglong*9)()
        if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(int(proc._handle)),c.byref(mem),72):rss.append(mem[2])
def validate_active(events,ads):
    loads=[e['active'] for e in events if 'active' in e]
    wanted=[(a['alias'],a['strength'],a['strength']) for a in ads]
    guard(loads and all([(x['name'],x['te'],x['unet']) for x in row]==wanted for row in loads),'ADAPTER_LOAD')
    guard(not any(e.get('errors') for e in events),'ADAPTER_LOAD')
    applied={}
    for event in events:
        for alias,keys in event.get('applied',{}).items():applied.setdefault(alias,set()).update(keys)
    guard(set(applied)<={a['alias'] for a in ads},'ADAPTER_LOAD')
    for a,x in zip(ads,loads[-1]):
        guard(Path(x['path']).resolve()==S/'loras'/(a['alias']+'.safetensors'),'ADAPTER_LOAD')
        modules=set(x['modules'])
        guard(modules and (not a['targets'] or modules==set(a['targets'])),'ADAPTER_LOAD')
        if a['alias'] in applied:guard(applied[a['alias']]<=modules,'ADAPTER_LOAD')
    return {k:len(v) for k,v in applied.items()}
def generate(item,proc):
    plan=item['plan'];s=plan['settings'];ads=item['adapters'];key=item['id'];ind=proc is not None
    d=S/'GENERATED_OUTPUTS'/key;d.mkdir()
    print('Starting',key,time.ctime(),flush=True)
    for a in ads:guard(sha(S/'loras'/(a['alias']+'.safetensors'))==a['sha256'],'STALE')
    tags=''.join(' <lora:'+a['alias']+':'+str(a['strength'])+'>' for a in ads if not a['companion'])
    job=dict(operation='txt2img',engine=plan['engine'].lower(),mode='faceid' if plan['faceid'] else 'original',prompt=plan['prompt']+tags,negative_prompt=plan['negative_prompt'],width=s['width'],height=s['height'],seed=s['seed'],steps=s['steps'])
    if item['reference']:
        shutil.copyfile(item['reference'],d/'reference.png')
        guard('sha256:'+sha(d/'reference.png')==plan['faceid']['reference_id'],'FACEID')
    save(d/'job.json',job)
    log=S/'indrema-server.log' if ind else d/'generation.log'
    trace=S/'activation.jsonl'
    offset=log.stat().st_size if ind else 0
    pos=trace.stat().st_size if ind else 0
    stop=threading.Event();rss=[]
    with (d/'gpu.csv').open('wb') as f:
        mon=subprocess.Popen(['nvidia-smi','--query-gpu=timestamp,memory.used,utilization.gpu','--format=csv,noheader,nounits','-lms','200'],stdout=f,creationflags=subprocess.CREATE_NO_WINDOW)
        if ind:
            th=threading.Thread(target=monitor,args=(proc,stop,rss),daemon=True);th.start()
        start=time.perf_counter()
        try:
            if ind:gen=api.indrema_generate(job,d)
            else:
                release=api.read_json(api.FREEZE/'BASELINE_RELEASE.json')
                guard(release['status']=='LOGICAL_BASELINE_FROZEN','RUNTIME')
                gen=api.bonsai_generate(job,d,release)
        finally:
            total=time.perf_counter()-start
            stop.set()
            if ind:th.join()
            mon.terminate();mon.wait(5)
    events=[json.loads(v) for v in trace.read_bytes()[pos:].splitlines()] if ind else []
    applied=validate_active(events,ads) if ind else {}
    gpu=[int(line.split(',')[1]) for line in (d/'gpu.csv').read_text().splitlines() if line.count(',')==2 and line.split(',')[1].strip().isdigit()]
    notes=[v[:500] for v in log.read_bytes()[offset:].decode('utf8','replace').splitlines() if re.search('warning|error|failed|exception|out of memory|not found|missed|mismatch',v,re.I)]
    guard(not any(re.search('out of memory|traceback|failed to load|resource exhausted',v,re.I) for v in notes),'RESOURCE')
    png=d/'raw.png'
    with Image.open(png) as im:
        im.load();size=list(im.size);guard(im.format=='PNG' and size==[s['width'],s['height']],'OUTPUT')
    prompt=job['prompt']
    if ind:
        meta=read(d/'generation_info.json')
        prompt+=next((' <lora:'+a['alias']+':0.6>' for a in ads if a['companion']),'')
        guard(meta['prompt']==prompt and meta['negative_prompt']==job['negative_prompt'] and meta['sampler_name']==s['sampler'] and meta['steps']==s['steps'] and meta['cfg_scale']==s['cfg'] and not meta['restore_faces'] and meta['seed']==s['seed'] and meta['sd_model_hash']==plan['checkpoint_id'][7:17],'METADATA')
    guard(gpu,'RESOURCE')
    m=dict(id=key,engine=plan['engine'],server_pid=proc.pid if ind else None,checkpoint_id=plan['checkpoint_id'],job=job,settings=s,resources=plan['resources'],prompt=prompt,adapters=ads,applied=applied,events=events,load_s=sum(e.get('load_s',0) for e in events),generation_s=gen,total_s=total,peak_sampled_mib=max(gpu),samples=len(gpu),server_rss_mib=max(rss)/2**20 if rss else None,size=size,output_sha256=sha(png),warnings=plan['warnings']+notes,errors=[])
    save(d/'metrics.json',m)
    print(key,gen,max(gpu),applied,flush=True)
def main():
    batch=read(S/'batch.json');first=batch[0]
    save(S/'job.json',dict(operation='txt2img'))
    (S/'GENERATED_OUTPUTS').mkdir()
    proc=None
    try:
        if first['plan']['engine']=='Indrema':
            proc=bridge.start_server(S,first['checkpoint'])
            bridge.await_server(proc,S);bridge.await_edit_model(proc,S)
        for item in batch:generate(item,proc)
    finally:
        if proc:bridge.stop_server(proc)
if __name__=='__main__':
    try:main()
    except Exception as e:
        save(S/'failure.json',dict(code=getattr(e,'code','WORKER'),message=str(e)))
        raise
