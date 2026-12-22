"""Emerald Model Registry v1. Offline, single writer. Does not load an inference engine."""
import argparse,hashlib,os,sys,stat,json,math,tempfile
from pathlib import Path
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
import tensor_check as tc
from safetensors import safe_open

UNKNOWN='UNKNOWN'
ENGINES={'LORA':'Indrema','CHECKPOINT':'Indrema','FACEID':'Indrema','BONSAI':'Bonsai',
         'RESTORATION':'Face Studio','ANALYSIS':'Face Studio','SWAP':'Face Studio','VISION':'Indrema','UPSCALE':'Enhancement'}
FIELDS=('display_name','trigger_words','suggested_strength','source','author','license')
EXTENSIONS={'.safetensors','.pt','.pth','.bin','.ckpt','.onnx','.gguf','.pkl','.pickle','.sft'}
def read(path):return json.loads(Path(path).read_text('utf-8-sig'))
def encode(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf8')
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def atomic(path,blob):
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.registry-')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(blob);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)
def reparse(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st,'st_file_attributes',0)&0x400)
def secure(path):
    if not path.is_absolute() or '..' in path.parts or path.drive.startswith('\\'):
        raise ValueError('absolute local root required')
    for p in [*reversed(path.parents),path]:
        try:s=p.lstat()
        except FileNotFoundError:break
        if reparse(s):raise ValueError('unsafe link: '+str(p))
    if path.resolve()!=path:raise ValueError('path escaped: '+str(path))
def walk(root):
    secure(root)
    if not root.exists():return
    pending=[root]
    while pending:
        d=pending.pop()
        secure(d)
        for p in sorted(d.iterdir()):
            st=p.lstat()
            if reparse(st):continue
            if stat.S_ISDIR(st.st_mode):pending.append(p)
            elif stat.S_ISREG(st.st_mode) and p.suffix.lower() in EXTENSIONS:
                if not p.resolve().is_relative_to(root):raise ValueError('root escape')
                yield p
def signature(p):
    s=p.lstat()
    if reparse(s) or not stat.S_ISREG(s.st_mode):raise ValueError('unsafe file')
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def model_signature(p):
    sig=signature(p)
    if os.name=='nt':
        # FILE_BASIC_INFO.ChangeTime also changes for a rewrite followed by restoring mtime.
        import msvcrt,ctypes as c
        basic=(c.c_longlong*5)()
        with p.open('rb') as f:
            handle=c.c_void_p(msvcrt.get_osfhandle(f.fileno()))
            if not c.windll.kernel32.GetFileInformationByHandleEx(handle,0,c.byref(basic),40):
                raise c.WinError()
        sig.append(basic[3])
    return sig

def inspect_file(path,role,reference):
    info=dict(status='DISCOVERED',architecture=UNKNOWN,rank=UNKNOWN,target_modules=UNKNOWN)
    if path.suffix.lower()!='.safetensors':
        if role in ('LORA','CHECKPOINT'):info['status']=UNKNOWN
        return info
    try:
        with safe_open(str(path),framework='pt',device='cpu') as f:
            keys=f.keys()
            if not keys:return dict(info,status='INVALID')
            meta=f.metadata() or {}
            info['metadata']={k:meta[k] for k in ('ss_base_model_version','ss_network_module','ss_sd_model_name','modelspec.architecture','modelspec.author','modelspec.title','modelspec.license','modelspec.trigger_phrase') if k in meta}
            if role=='CHECKPOINT':
                shapes={k.split('.',1)[1][:-7].replace('.','_'):f.get_slice(k).get_shape() for k in keys if k.startswith(('model.diffusion_model.','cond_stage_model.')) and k.endswith('.weight')}
                if all(shapes.get(k)==v for k,v in reference['target_shapes'].items()):
                    info.update(status='STATIC_COMPATIBLE',architecture='SD1.x / SD1.5 target layout')
                else:info.update(status='INCOMPATIBLE' if shapes or any(k.startswith(('transformer_blocks.','lora_')) for k in keys) else UNKNOWN)
                return info
            if role!='LORA':return info
            if not any(k.startswith(('lora_unet_','lora_te_')) for k in keys):
                info['status']='INCOMPATIBLE' if any(k.startswith(('transformer_blocks.','model.diffusion_model.','lora_te2_','lora_transformer_')) for k in keys) else UNKNOWN
                return info
            if any(f.get_slice(k).get_shape() and len(f.get_slice(k).get_shape())>4 for k in keys):
                return dict(info,status='INCOMPATIBLE')
        result=tc.inspect(path,reference['target_shapes'])
        if 'error' in result:return dict(info,status='INVALID')
        info.update(rank=result['ranks'] or UNKNOWN,target_modules=sorted(set(result['targets'].values()) & reference['target_shapes'].keys()),
                    status='STATIC_COMPATIBLE' if result['valid'] else 'INCOMPATIBLE',
                    architecture='SD1.5 LoRA' if result['valid'] else UNKNOWN,unsupported=result['errors'])
    except Exception as e:
        info.update(status='INVALID',reason=type(e).__name__)
    return info

class Registry:
    def __init__(self,config,state_path):
        self.config=config
        if config['schema_version']!=1:raise ValueError('config version')
        self.path=Path(state_path).absolute()
        self.backup=self.path.with_suffix(self.path.suffix+'.bak')
        secure(self.path);secure(self.backup)
        self.ref=read(H/'REFERENCE.json')
        self.version=sha(H/'REFERENCE.json')+sha(H/'tensor_check.py')+sha(H/'MODEL_REGISTRY.py')
        self.recovered=False
        self.rows=[]
        self.roots={}
        for r in config['roots']:
            root=Path(r['path'])
            secure(root)
            if self.path.is_relative_to(root) or any(root.is_relative_to(x) or x.is_relative_to(root) for x,_ in self.roots.values()):raise ValueError('overlapping paths')
            if not r['key'] or r['key'] in self.roots or r['role'] not in ENGINES:raise ValueError('root definition')
            self.roots[r['key']]=(root,r['role'])
        secure(Path(config['runtime_root']))
        self.state=self._load()
    def _load(self):
        for p in (self.path,self.backup):
            if not p.exists():continue
            try:
                x=read(p)
                if x.get('schema_version',1)!=1:raise ValueError('unsupported version')
                expected=x.pop('checksum')
                if expected!=hashlib.sha256(encode(x)).hexdigest():raise KeyError('checksum')
                if not all(isinstance(x[k],dict) for k in ('cache','overrides','history')):raise KeyError('schema')
                self.recovered=p==self.backup
                return x
            except (KeyError,TypeError,AttributeError,json.JSONDecodeError,UnicodeError):self.recovered=True
        return dict(schema_version=1,cache={},overrides={},history={})
    def _save(self,state):
        data=encode(dict(state,checksum=hashlib.sha256(encode(state)).hexdigest()))
        for p in (self.path,self.backup):
            if not p.exists() or p.read_bytes()!=data:atomic(p,data)
        self.state=state
    def override(self,model_id,changes):
        if not any(x['id']==model_id for x in self.rows):raise ValueError('unknown model')
        ov=dict(self.state['overrides'])
        current=dict(ov.get(model_id,{}))
        for k,v in changes.items():
            if k not in FIELDS:raise ValueError('reserved field')
            if v is None:current.pop(k,None);continue
            if k=='suggested_strength':valid=type(v) in (float,int) and math.isfinite(v)
            elif k=='trigger_words':valid=isinstance(v,list) and all(isinstance(s,str) for s in v)
            else:valid=isinstance(v,str)
            if not valid:raise ValueError(k)
            current[k]=v
        ov[model_id]=current
        self._save(dict(self.state,overrides=ov))
    def _fingerprint(self,p,model=False):
        sig=model_signature(p) if model else signature(p)
        entry=self.state['cache'].get(str(p),{})
        if self.verify or sig!=entry.get('signature'):
            entry=dict(signature=sig,sha256=sha(p));self.hashed+=1
            if sig!=(model_signature(p) if model else signature(p)):raise RuntimeError('file changed while hashing')
        self.cache[str(p)]=dict(entry)
        return self.cache[str(p)]
    def _runtime(self):
        root=Path(self.config['runtime_root'])
        secure(root)
        if self.config['profile']!=self.ref['profile']:return False
        checked=set()
        for n,d in self.ref['runtime'].items():
            p=root/n
            if p.parent not in checked:
                secure(p.parent);checked.add(p.parent)
            if not p.is_file() or self._fingerprint(p)['sha256']!=d:return False
        return True
    def _record(self,key,root,role,p):
        entry=self._fingerprint(p,True)
        h=entry['sha256']
        pin=self.ref['catalog'].get(h,{})
        kind=pin.get('model_type',role)
        if entry.get('inspector')!=[self.version,kind,p.suffix.lower()]:
            entry.update(inspection=inspect_file(p,kind,self.ref),inspector=[self.version,kind,p.suffix.lower()])
        if entry['signature']!=model_signature(p):raise RuntimeError('file changed during inspection')
        x=dict(entry['inspection'])
        meta=x.get('metadata',{})
        x.update({k:UNKNOWN for k in FIELDS},display_name=p.stem,provenance=UNKNOWN)
        for k,m in [('author','author'),('license','license'),('display_name','title'),('trigger_words','trigger_phrase')]:
            if meta.get('modelspec.'+m):
                v=meta['modelspec.'+m];x[k]=[v] if k=='trigger_words' else v
                x['provenance']='SELF_DECLARED'
        x.update(pin)
        x.update(id='sha256:'+h,sha256=h,size=entry['signature'][2],model_type=kind,engine=ENGINES[kind],root=key,
                 family={'CHECKPOINT':'SD1.5' if x['status']=='STATIC_COMPATIBLE' else UNKNOWN,'LORA':'SD1.5' if x['status']=='STATIC_COMPATIBLE' else UNKNOWN,'BONSAI':'Flux2Klein' if pin else UNKNOWN}.get(kind,kind),
                 relative_path=p.relative_to(root).as_posix(),resolved_path=str(p),availability='AVAILABLE',
                 runtime_verification=UNKNOWN,selectable=False,compatibility=x['status'])
        x['provenance_status']='LOCAL_MATCH' if pin else UNKNOWN
        x['license_status']='DECLARED_REVIEW_REQUIRED' if x['license']!=UNKNOWN else UNKNOWN
        if kind!=role and kind in ('LORA','CHECKPOINT'):x.update(status='INCOMPATIBLE',compatibility='INCOMPATIBLE')
        return x
    def scan(self,verify=False):
        self.rows=[]
        self.verify=verify;self.hashed=0;self.cache={}
        runtime=self._runtime()
        active={}
        for key,(root,role) in sorted(self.roots.items()):
            for path in walk(root):
                x=self._record(key,root,role,path)
                active[key+'/'+x['relative_path']]=x
        target=self.config['checkpoint_id']
        accepted='sha256:'+self.ref['checkpoint']
        bound=target==accepted and any(x['model_type']=='CHECKPOINT' and x['id']==target and x['status']=='STATIC_COMPATIBLE' for x in active.values())
        self.bound=bound;self.runtime_match=runtime
        seen={}
        for key,x in sorted(active.items()):
            if x['id'] in seen:x['duplicate_of']=seen[x['id']]
            else:seen[x['id']]=key
            if x['model_type'] in ('CHECKPOINT','LORA') and x['status']=='STATIC_COMPATIBLE':
                x['target_checkpoint_id']=accepted
                if x['model_type']=='LORA' and not bound:x.update(status=UNKNOWN,compatibility=UNKNOWN)
                elif bound and runtime and (x.get('evidence') or x['id']==accepted):
                    x.update(status='RUNTIME_VERIFIED',runtime_verification='RUNTIME_VERIFIED')
                x['selectable']=x['model_type']=='LORA' and bound and runtime
        for key,x in self.state['history'].items():
            if key not in active and x['root'] in self.roots and Path(x['resolved_path']).is_relative_to(self.roots[x['root']][0]):
                active[key]=dict(x,status='MISSING',availability='MISSING',runtime_verification=UNKNOWN,selectable=False,compatibility=UNKNOWN)
                active[key].pop('duplicate_of',None)
        self._save(dict(self.state,cache=self.cache,history=active))
        self.rows=[dict(x,**self.state['overrides'].get(x['id'],{})) for _,x in sorted(active.items())]
        return self.rows
    def configure(self,engine,pairs,faceid=False):
        if engine=='Bonsai' and not pairs and not faceid:return dict(engine=engine,adapters=[])
        if engine!='Indrema' or not self.rows or not self.bound or not self.runtime_match:raise ValueError('unsupported engine or profile')
        valid={x['id']:x for x in self.rows if x['selectable']}
        required={self.ref['checkpoint']}
        if faceid:required.update(h for h,a in self.ref['catalog'].items() if a['model_type'] in ('FACEID','VISION','ANALYSIS'))
        for digest in required:
            matches=[x for x in self.rows if x['sha256']==digest and x['availability']=='AVAILABLE' and x['status']!='INVALID']
            if not matches:raise ValueError('required model missing')
            target=Path(matches[0]['resolved_path']);secure(target)
            if model_signature(target)!=self.cache[str(target)]['signature']:raise ValueError('rescan required')
        result=[];used=set()
        for mid,v in pairs:
            if mid not in valid or mid in used or type(v) not in (int,float) or not math.isfinite(v):raise ValueError('adapter or strength')
            used.add(mid)
            x=valid[mid];p=Path(x['resolved_path']);secure(p)
            if model_signature(p)!=self.cache[str(p)]['signature']:raise ValueError('rescan required')
            result.append(dict(id=mid,path=str(p),strength=v))
        return dict(engine=engine,checkpoint_id=self.config['checkpoint_id'],faceid=faceid,adapters=result)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',type=Path,default=H/'REGISTRY_CONFIG.json')
    parser.add_argument('--state',required=True,type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    tc.torch.set_num_threads(2)
    registry=Registry(read(args.config),args.state)
    print(json.dumps(registry.scan(args.verify),indent=2))
