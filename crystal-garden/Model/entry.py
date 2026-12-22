import sys,os,uuid,shutil
from pathlib import Path
sys.path.insert(0,os.path.dirname(__file__))
from MODEL_DISPATCHER import Contract,H,read,save,sha,execute
def phase(s):print('PHASE '+s,flush=True)
from MODEL_CONTRACT import mr,REG
def register(p,role,c,root):
    if role not in ('LORA','CHECKPOINT') or p.suffix.lower()!='.safetensors':return 'Rejected'
    mr.secure(p)
    if not p.is_file():return 'Rejected'
    digest=sha(p)
    if any(r['sha256']==digest and r['availability']=='AVAILABLE' for r in c.reg.rows):return 'Duplicate'
    status=mr.inspect_file(p,role,c.reg.ref)['status']
    if status!='STATIC_COMPATIBLE':return status
    dest=root/role/(digest+'.safetensors');mr.secure(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():return 'Duplicate'
    tmp=dest.with_suffix('.'+uuid.uuid4().hex+'.part')
    with p.open('rb') as src,tmp.open('xb') as out:shutil.copyfileobj(src,out)
    if sha(tmp)!=digest:raise ValueError('File changed during import')
    tmp.rename(dest)
    save(dest.with_suffix('.json'),dict(name=p.stem))
    return status
def main(d):
    j=read(d/'model.json')
    cfg=read(H/'DEFAULT_CONFIG.json')
    phase('Checking local models')
    roots=read(REG/'REGISTRY_CONFIG.json')
    root=H/'Library';mr.secure(root)
    for kind in ('LORA','CHECKPOINT'):
        loc=root/kind;mr.secure(loc);loc.mkdir(parents=True,exist_ok=True)
        roots['roots'].append(dict(key='local'+kind,role=kind,path=str(loc)))
    c=Contract(H/'state.json',roots=roots,config=cfg)
    if j.get('import_path'):
        source=Path(j['import_path']);mr.secure(source)
        files=source.rglob('*.safetensors') if source.is_dir() else [source]
        counts={}
        for path in files:
            result=register(path,j['kind'],c,root)
            counts[result]=counts.get(result,0)+1
        phase(str(counts));save(d/'imports.json',counts);c.reg.scan()

    if j['operation']=='model_scan':
        rows=[]
        for x in c.reg.rows:
            if x['model_type'] not in ('LORA','CHECKPOINT','BONSAI'):continue
            row={k:x.get(k) for k in 'id model_type display_name family status engine availability selectable duplicate_of author license relative_path trigger_words rank provenance_status'.split()}
            row.update(specialized=x['id'] in cfg['specialized']+[cfg['companion']],verified=x['id']==cfg['checkpoints']['Indrema'] and x['status']=='RUNTIME_VERIFIED' and c.reg.runtime_match)
            if x['root'].startswith('local'):
                name=Path(x['resolved_path']).with_suffix('.json')
                if name.is_file():row['display_name']=read(name)['name']
            rows.append(row)
        save(d/'collection.json',rows);return
    if j['engine']!='indrema' or j['mode'] not in ('original','faceid'):raise ValueError('Select Indrema Original or FaceID')
    ref=None
    if j['mode']=='faceid':
        path=d/'reference.png';rid='sha256:'+sha(path)
        c.cfg['references']={rid:str(path)}
        ref=dict(reference_id=rid,weight=.8,lora_weight=.6)
    c.cfg['policy']['allow_unverified']=j.get('experimental') is True
    cp=j['checkpoint']
    q=dict(schema_version='1.0',engine='Indrema',checkpoint_id=cp,checkpoint_sha256=cp[7:],prompt=j['prompt'],negative_prompt=j.get('negative',''),settings=dict(width=j['width'],height=j['height'],steps=j['steps'],sampler='Euler',cfg=5.5,seed=j['seed']),adapters=j['adapters'],faceid=ref)
    plan=c.plan(q)
    session=H/('run_'+uuid.uuid4().hex)
    phase('Verifying checkpoint and adapters')
    import threading
    done=threading.Event()
    def watch():
        offset=0
        while not done.wait(.4):
            try:
                with (session/'worker.log').open('rb') as f:
                    f.seek(offset)
                    for line in f:
                        if not line.endswith(b'\n'):break
                        offset+=len(line)
                        if b'"event": "phase"' in line:
                            import json
                            e=json.loads(line)
                            if e['status']=='running':phase(e['phase'].replace('_',' ').title())
            except (OSError,ValueError,KeyError):pass
    monitor=threading.Thread(target=watch,daemon=True);monitor.start()
    try:result=execute(c,{'image':plan},session,progress=phase)
    finally:done.set();monitor.join()

    save(d/'runtime.json',result)
    if (session/'loras').is_dir() and result['process'].get('cleanup')=='tree_empty':
        for p in (session/'loras').glob('*.safetensors'):
            if p.resolve().parent==session/'loras' and sha(p) in [a['id'][7:] for a in plan['effective']]+[cfg['companion'][7:]]:p.unlink()
    if not result['ok']:raise ValueError(str(result['error']))
    phase('Saving verified PNG')
    shutil.copyfile(session/'GENERATED_OUTPUTS/image/raw.png',d/'generated.png')
    save(d/'plan.json',plan)
if __name__=='__main__':main(Path.cwd())
