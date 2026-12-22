"""Execute one engine per owned sequential session. No public path or command inputs in a plan."""
from pathlib import Path
import sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from MODEL_CONTRACT import *
import FACE_BACKEND as backend,owned_process
from PIL import Image
def checked(c,plan):
    need(type(plan)==dict and 'request' in plan,'PLAN')
    fresh=c.plan(plan['request'])
    need(mr.encode(fresh)==mr.encode(plan),'PLAN')
    need(fresh['coverage']!='UNVERIFIED' or c.cfg['policy']['allow_unverified'],'UNVERIFIED')
    return fresh

def materialize(c,plans,folder):
    staging=folder/'loras';staging.mkdir()
    verified={};jobs=[]
    def resolve(mid):
        row=c.lookup(mid);p=live(row,c.reg)
        if mid not in verified:
            need(sha(p)==mid[7:],'STALE')
            verified[mid]=str(p)
        return p
    for key,plan in plans.items():
        cp=resolve(plan['checkpoint_id'])
        adapters=[]
        for a in plan['effective']+([dict(id=c.cfg['companion'],strength=.6)] if plan['faceid'] else []):
            mid=a['id'];path=resolve(mid);x=c.lookup(mid)
            companion=mid==c.cfg['companion']
            alias=read(L/'P103_validation.json')['faceid_lora'] if companion else 'nova_'+mid[7:23]
            need(re.fullmatch('[A-Za-z0-9_.-]+',alias),'BINDING')
            dest=staging/(alias+'.safetensors')
            if not dest.exists():shutil.copyfile(path,dest)
            need(sha(dest)==mid[7:],'STALE')
            adapters.append(dict(name='FaceID Plus V2' if companion else x['display_name'],alias=alias,sha256=mid[7:],strength=a['strength'],companion=companion,targets=[] if companion else x['target_modules']))
        ref=None
        if plan['faceid']:
            rid=plan['faceid']['reference_id'];ref=c.cfg['references'][rid]
            need(sha(ref)==rid[7:],'FACEID')
            for mid,x in c.reg.ref['catalog'].items():
                if x['model_type'] in ('VISION','ANALYSIS','FACEID'):resolve('sha256:'+mid)
        if plan['engine']=='Bonsai':
            for row in c.reg.rows:
                if row['model_type']=='BONSAI' and row['provenance_status']=='LOCAL_MATCH':resolve(row['id'])
        jobs.append(dict(id=key,plan=plan,checkpoint=str(cp),reference=ref,adapters=adapters))
    save(folder/'batch.json',jobs)
    return jobs

def execute(c,plans,folder,*,timeout=None,worker=H/'runtime_worker.py',python=PY,progress=None):
    start=time.monotonic();rec={};result=dict(ok=False,process=rec,results=[])
    try:
        need(type(plans)==dict and plans and all(isinstance(k,str) and re.fullmatch('[a-zA-Z0-9_-]{1,64}',k) for k in plans),'PLAN')
        fresh={k:checked(c,p) for k,p in plans.items()}
        need(len({p['engine'] for p in fresh.values()})==1,'ENGINE')
        need(python==PY and python.is_file() and worker==H/'runtime_worker.py' and worker.is_file(),'RUNTIME')
        limit=c.cfg['policy']['timeout_s'] if timeout is None else timeout
        need(type(limit) in (float,int) and math.isfinite(limit) and limit>0,'TIMEOUT')
        with backend.gpu_lock():
            backend.check_ports()
            need(c.reg._runtime() or next(iter(fresh.values()))['engine']=='Bonsai','RUNTIME')
            mr.secure(folder)
            need(folder.is_relative_to(H) and not folder.exists(),'OUTPUT')
            folder.mkdir()
            jobs=materialize(c,fresh,folder)
            if progress:progress('Starting isolated worker')
            owned_process.run([str(python),'-IB','-u',str(worker)],folder,limit,rec)
            need(not rec['timed_out'],'TIMEOUT')
            if rec['exit_code']:
                err=read(folder/'failure.json') if (folder/'failure.json').exists() else {'code':'STARTUP','message':'See worker.log'}
                raise Problem(err['code'],err['message'])
            need(rec['cleanup']=='tree_empty','CLEANUP')
            for j in jobs:
                d=folder/'GENERATED_OUTPUTS'/j['id'];png=d/'raw.png'
                need(png.is_file() and (d/'metrics.json').is_file(),'OUTPUT')
                m=read(d/'metrics.json');s=j['plan']['settings']
                need(m['id']==j['id'] and m['engine']==j['plan']['engine'] and m['output_sha256']==sha(png) and m['adapters']==j['adapters'] and m['checkpoint_id']==j['plan']['checkpoint_id'],'OUTPUT')
                with Image.open(png) as im:
                    im.load();need(im.format=='PNG' and list(im.size)==m['size']==[s['width'],s['height']],'OUTPUT')
                result['results'].append(m)
            backend.check_ports()
            result['ok']=True
    except Exception as e:
        result['error']=dict(code=getattr(e,'code','EXECUTION'),message=str(e))
    result['elapsed_s']=time.monotonic()-start
    return result
