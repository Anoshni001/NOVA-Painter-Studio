"""Unified model contract v1.0, offline resolution via accepted P20-A."""
from pathlib import Path
import sys,re,math,copy,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_bc import *
sys.path[:0]=[str(REG),str(P)]
import MODEL_REGISTRY as mr
import FACE_CONTRACT
legacy=FACE_CONTRACT.validate
class Problem(ValueError):
    def __init__(self,code,message=''):
        self.code=code
        super().__init__(message or code)
def need(test,code):
    if not test:raise Problem(code)
def safe_text(s):
    need(isinstance(s,str) and '<' not in s and '>' not in s and '\x00' not in s and len(s)<=2000,'TEXT')
def fields(x,keys):
    need(type(x)==dict and set(x)==set(keys.split()),'FIELDS')
def live(row,registry):
    p=Path(row['resolved_path'])
    need(row['availability']=='AVAILABLE' and p.is_file(),'MISSING')
    mr.secure(p)
    need(mr.model_signature(p)==registry.cache[str(p)]['signature'],'STALE')
    return p
class Contract:
    def __init__(self,state,roots=None,config=None):
        self.cfg=copy.deepcopy(config or read(H/'DEFAULT_CONFIG.json'))
        mr.tc.torch.set_num_threads(2)

        self.reg=mr.Registry(roots or read(REG/'REGISTRY_CONFIG.json'),state)
        self.reg.scan()
    def lookup(self,mid):
        need(isinstance(mid,str) and re.fullmatch('sha256:[0-9a-f]{64}',mid),'UNKNOWN_ID')
        matches=[x for x in self.reg.rows if x['id']==mid]
        need(matches,'UNKNOWN_ID')
        x=next((x for x in matches if x['availability']=='AVAILABLE'),matches[0])
        live(x,self.reg)
        return x
    def validate(self,q):
        try:return dict(ok=True,plan=self.plan(q))
        except (ValueError,OSError,TypeError,OverflowError) as e:
            return dict(ok=False,error=dict(code=getattr(e,'code','INVALID_REQUEST'),message=str(e)))
    def plan(self,q):
        fields(q,'schema_version engine checkpoint_id checkpoint_sha256 prompt negative_prompt settings adapters faceid')
        need(q['schema_version']=='1.0','VERSION')
        engine=q['engine'];ind=engine=='Indrema'
        need(engine in ('Bonsai','Indrema'),'ENGINE')
        cp=self.lookup(q['checkpoint_id'])
        need(cp['engine']==engine and cp['model_type']==('CHECKPOINT' if ind else 'BONSAI'),'ARCHITECTURE')
        need(cp['sha256']==q['checkpoint_sha256'],'IDENTITY')
        need(cp['id']==self.cfg['checkpoints'][engine],'CHECKPOINT')
        if ind:
            need(cp['family']=='SD1.5' and cp['status']=='RUNTIME_VERIFIED' and self.reg.runtime_match,'CHECKPOINT')
        else:need(cp['family']=='Flux2Klein' and cp['provenance_status']=='LOCAL_MATCH','CHECKPOINT')
        s=q['settings']
        fields(s,'width height steps seed'+(' sampler cfg' if ind else ''))
        need(all(type(s[k])==int for k in ('width','height','seed','steps')) and 0<=s['seed']<=2147483647,'SETTINGS')
        need((s['width'],s['height']) in ([(512,512)] if ind else [(512,512),(768,1280)]) and s['steps']==(24 if ind else 4),'SETTINGS')
        if ind:need(s['cfg']==5.5 and s['sampler']=='Euler','SETTINGS')
        safe_text(q['prompt']);safe_text(q['negative_prompt'])
        need(q['prompt'].strip() and (ind or not q['negative_prompt']),'TEXT')
        f=q['faceid'];face=f is not None
        if face:
            need(ind,'NATIVE_ONLY')
            fields(f,'reference_id weight lora_weight')
            need(f['weight']==.8 and f['lora_weight']==.6 and isinstance(f['reference_id'],str) and f['reference_id'] in self.cfg['references'],'FACEID')
            ref=Path(self.cfg['references'][f['reference_id']])
            need(ref.is_file() and 'sha256:'+sha(ref)==f['reference_id'],'FACEID')
        policy=self.cfg['policy'];active=[];words=[];seen=set();warnings=[]
        need(type(q['adapters'])==list,'FIELDS')
        for a in q['adapters']:
            need(type(a)==dict and {'id','enabled','strength'}<=a.keys()<=set(['id','enabled','strength','trigger_words']),'FIELDS')
            mid=a['id'];v=a['strength'];tr=a.get('trigger_words',[])
            need(isinstance(mid,str) and re.fullmatch('sha256:[0-9a-f]{64}',mid) and type(a['enabled'])==bool and type(tr)==list,'FIELDS')
            for word in tr:safe_text(word)
            need(type(v) in (int,float) and policy['min_strength']<=v<=policy['max_strength'] and math.isfinite(v),'STRENGTH')
            if not a['enabled'] or v==0:continue
            need(ind,'NATIVE_ONLY')
            need(mid not in seen,'DUPLICATE');seen.add(mid)
            x=self.lookup(mid)
            need(x['model_type']=='LORA' and mid!=self.cfg['companion'],'RESERVED')
            need(mid not in self.cfg['specialized'],'SPECIALIZED')
            need(x['status'] in ('STATIC_COMPATIBLE','RUNTIME_VERIFIED') and x['selectable'],x['status'] if x['status'] in ('INVALID','INCOMPATIBLE') else 'INCOMPATIBLE')
            active.append(dict(id=mid,strength=v,status=x['status']))
            words.extend(w for w in tr if w.strip())
        need(len(active)<=policy['max_with_faceid' if face else 'max_generic'],'CAPACITY')
        pairs=[[x['id'],x['strength']] for x in active]
        try:self.reg.configure(engine,pairs,face)
        except ValueError as e:raise Problem('BINDING',str(e))
        coverage='NATIVE' if not ind else ('PRE04' if dict(faceid=face,pairs=pairs) in self.cfg['pre04'] else 'UNVERIFIED')
        if coverage=='UNVERIFIED':warnings.append('UNVERIFIED_CONFIGURATION')
        prompt=', '.join([q['prompt'],*words]);safe_text(prompt)
        resources=self.cfg['resources'] if ind else dict(sequential=True,lowvram=True,device='CUDA',precision='NATIVE',cancel=False)
        return copy.deepcopy(dict(schema_version='1.0',request=q,engine=engine,checkpoint_id=cp['id'],checkpoint_status=cp['status'],effective=active,faceid=f,coverage=coverage,resources=resources,warnings=warnings,prompt=prompt,negative_prompt=q['negative_prompt'],settings=s))
