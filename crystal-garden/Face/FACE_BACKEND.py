"""P19-D04 isolated backend handoff. No production integration."""
import sys,time,json,msvcrt,uuid,socket,os,math
from pathlib import Path
from contextlib import contextmanager,nullcontext
from PIL import Image,ImageOps
sys.path.insert(0,str(Path(__file__).resolve().parent))
import FACE_CONTRACT as contract
import owned_process,worker_adapters
from baseline import ROOT,HERE,read,digest,dump,require_files,AvailabilityError


class Failure(Exception):

    def __init__(self,code,message):
        self.code=code
        super().__init__(message)

def require(ok,code,message):
    if not ok:raise Failure(code,message)

def capabilities():
    c=contract.capabilities()
    c.update(implementation_status='ISOLATED_RUNTIME',execution_available=True,
                                        runtime_acceptance='D03_ACCEPTED_NOVA_VISUAL_REVIEW',production_enabled=False,auto_policy='cuda_if_available_else_cpu',
                                        timeout_scope='per_subprocess',platform='Windows x64')
    return c

@contextmanager
def gpu_lock():
    with (ROOT/'painter-api-v01/painter.lock').open('rb') as f:
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as e:raise Failure('BUSY','Painter resource already locked') from e
        try:yield
        finally:msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def check_ports():
    for port in (7860,7861,8188):
        with socket.socket() as sock:
            sock.settimeout(.15)
            require(sock.connect_ex(('127.0.0.1',port))!=0,'BUSY',f'Server on port {port}')

def decode(path):
    try:
        with Image.open(path) as im:
            if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>24000000 or getattr(im,'n_frames',1)!=1 or 'A' in im.getbands() or 'transparency' in im.info:
                raise ValueError('Use a single opaque image up to 24 MP')
            return ImageOps.exif_transpose(im).convert('RGB')
    except Exception as e:raise Failure('INVALID_IMAGE',str(e)) from e

def png(path,size):
    require(path.is_file(),'MISSING_OUTPUT',str(path))
    require(path.resolve()==path,'INVALID_PNG','Linked output')
    try:
        with Image.open(path) as im:
            require(im.format=='PNG','INVALID_PNG','Expected PNG')
            require(im.size==tuple(size),'DIMENSIONS',f'Expected {size}, received {im.size}')
            require(getattr(im,'n_frames',1)==1,'INVALID_PNG','Animated PNG')
            im.verify()
        with Image.open(path) as im:im.load()
    except Failure:raise
    except Exception as e:raise Failure('INVALID_PNG',str(e)) from e
    return dict(path=str(path),width=size[0],height=size[1],format='PNG',sha256=digest(path),bytes=path.stat().st_size)

def metadata(p,q):
    try:
        phase=q['phase']
        s=q['settings']
        if phase=='restore':
            r=read(p/'RESTORATION.json')
            ok=(r['status']=='PASS' and r['restricted_loading'] is True and r['device']==q['device']
                            and r['precision']=='fp32' and r['faces_restored']>0 and r.get('fidelity')==s.get('fidelity'))
        elif phase=='swap':
            r=read(p/'swap/RESULT.json')
            ok=(r['status']=='PASS' and r['device']=='cpu' and r['providers']==['CPUExecutionProvider']
                            and r['model']=='inswapper_128' and len(r['results'])==1 and r['results'][0]['strength']==s['strength'])
        elif phase=='faceid':
            r=read(p/'generation_info.json')
            info=' '.join(r['infotexts'])
            ok=(r['seed']==s['seed'] and r['steps']==24 and r['cfg_scale']==5.5 and r['sampler_name']=='Euler'
                            and r['sd_model_hash']=='d5946614cd' and 'ControlNet 0:' in info
                            and 'Module: ip-adapter_face_id_plus, Model: ip-adapter-faceid-plusv2_sd15 [6e14fc1a], Weight: 0.8,' in info
                            and 'ip-adapter-faceid-plusv2_sd15_lora: a95a0f4bdcb9' in info)
        else:
            r=read(p/'probe.json')
            ok=type(r['cuda']) is bool
        if not ok:raise ValueError('Unexpected worker metadata or device')
        return r
    except Exception as e:raise Failure('WORKER_METADATA',str(e)) from e

def exclusive(path,data):
    with path.open('xb') as f:f.write(data)

def restore_strength(original, full, strength):
    contract.number(strength,0,100,'strength')
    return Image.blend(original,full,strength/100)


def dispatch(request,emit=None,timeout_s=2100):
    return _dispatch(request,emit or (lambda e:None),worker_adapters.command,timeout_s)

def _dispatch(request,emit,build,timeout_s):
    started=time.monotonic()
    result=dict(job_id=uuid.uuid4().hex,schema_version=contract.VERSION,status='REJECTED',
                                                    phases=[],outputs=[],error=None,simulated=build is not worker_adapters.command)
    out=None

    def event(name,**data):
        row=dict(event=name,job_id=result['job_id'],elapsed_s=round(time.monotonic()-started,6),**data)
        if out:
            with (out/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
        emit(row)

    def phase(name,device,settings,inputs,size):
        folder=out/f"{len(result['phases'])+1:02d}-{name}"
        folder.mkdir()
        spec=dict(phase=name,device=device,settings=settings,inputs=inputs,size=size)
        dump(folder/'phase.json',spec)
        rec=dict(phase=name,device=device,folder=str(folder),exit_code=None,timed_out=False)
        result['phases'].append(rec)
        event('phase_started',phase=name,device=device)
        t=time.monotonic()
        try:
            argv=build(spec)
            rec['runtime']=argv[0]
            owned_process.run(argv,folder,timeout_s,rec)
            require(not rec['timed_out'],'TIMEOUT',f'{name} exceeded {timeout_s}s')
            if rec['exit_code']:
                with (folder/'worker.log').open('rb') as f:
                    f.seek(max(0,os.fstat(f.fileno()).st_size-2048))
                    raise Failure('WORKER_EXIT',f"{name} exit {rec['exit_code']}: "+f.read().decode('utf8','replace'))
            check_sources()
            if name=='probe':
                value=metadata(folder,spec)['cuda']
                rec['cuda_available']=value
            else:
                value=folder/{'restore':'GF01_RECOVERY.png','swap':'swap/result_00.png','faceid':'raw.png'}[name]
                rec['output']=png(value,size)
                metadata(folder,spec)
        except Exception as exc:
            rec['error']=str(exc)
            raise
        finally:
            rec['elapsed_s']=round(time.monotonic()-t,6)
            event('phase_failed' if 'error' in rec else 'phase_completed',record=rec)
        return value

    def check_sources():
        for path,h in protected.items():
            require(path.is_file() and digest(path)==h,'INPUT_CHANGED',str(path))
    try:
        req=contract.validate(request)
        op=req['operation'];s=req['settings']
        result.update(operation=op,settings=s)
        require(type(timeout_s) in (float,int) and math.isfinite(timeout_s) and 0<timeout_s<=86400,'INVALID_TIMEOUT','Timeout must be in (0,86400]')
        dest=Path(req['output_dir'])
        protected_tree = dest.is_relative_to(ROOT) or dest.is_relative_to(Path(r'C:\NOVA'))
        require(not protected_tree or dest.is_relative_to(HERE),'PROTECTED_PATH','Use an isolated output directory')
        require_files(op)
        protected={Path(p):digest(p) for p in req['inputs'].values()}
        ims={k:decode(v) for k,v in req['inputs'].items()}
        result['input_sha256']={k:protected[Path(v)] for k,v in req['inputs'].items()}
        needs_gpu=op in ('faceid','hybrid') or op=='restore' and s['device']!='cpu'
        result['status']='FAILED'
        with gpu_lock() if needs_gpu else nullcontext():
            if needs_gpu:check_ports()
            dest.mkdir(parents=True,exist_ok=False)
            out=dest
            event('job_started',operation=op,simulated=result['simulated'])
            staged={}
            for k,im in ims.items():
                path=out/(k+'.png')
                with path.open('xb') as f:im.save(f,'PNG')
                staged[k]=str(path)
                protected[path]=digest(path)
            check_sources()
            if op=='restore':
                size=ims['image'].size
                device=s['device']
                if device!='cpu':
                    cuda=phase('probe','auto',{}, {},None)
                    require(cuda or device=='auto','CUDA_UNAVAILABLE','Explicit CUDA unavailable')
                    device='cuda' if cuda else 'cpu'
                raw=phase('restore',device,s,staged,size)
            elif op=='swap':
                size=ims['target'].size
                raw=phase('swap','cpu',s,staged,size)
            else:
                require(phase('probe','cuda',{}, {},None),'CUDA_UNAVAILABLE','FaceID requires Indrema CUDA')
                size=(512,512)
                raw=phase('faceid','cuda',{k:v for k,v in s.items() if k!='strength'},staged,size)
                if op=='hybrid':
                    protected[raw]=digest(raw)
                    raw=phase('swap','cpu',dict(model='inswapper_128',device='cpu',strength=s['strength']),
                                                            dict(source=staged['reference'],target=str(raw)),size)
            check_sources()
            final=out/'final.png'
            if op=='restore' and s['strength']!=100:
                with Image.open(raw) as im,final.open('xb') as f:
                    restore_strength(ims['image'],im.convert('RGB'),s['strength']).save(f,'PNG')
            else:exclusive(final,raw.read_bytes())
            result['outputs']=[png(final,size)]
            result['status']='COMPLETED'
    except Exception as exc:
        if result['status']=='COMPLETED':result.update(status='FAILED',outputs=[])
        result['error']=dict(code=getattr(exc,'code','OUTPUT_EXISTS' if isinstance(exc,FileExistsError) else 'INTERNAL'),message=str(exc))
    finally:
        result['elapsed_s']=round(time.monotonic()-started,6)
    if out:exclusive(out/'result.json',json.dumps(result,indent=2).encode())
    event('job_'+result['status'].lower(),result=result)
    return result

if __name__=='__main__':
    if sys.argv[1:]==['--capabilities']:print(json.dumps(capabilities(),indent=2))
    elif sys.argv[1:2]==['--preflight']:
        route=sys.argv[2] if len(sys.argv)>2 else None
        if route and route not in capabilities()['operations']:sys.exit('Unknown route')
        try:print(json.dumps(require_files(route,True)))
        except AvailabilityError as exc:
            print(json.dumps(dict(status='UNAVAILABLE',code=exc.code,path=str(exc))))
            sys.exit(1)
    elif len(sys.argv)==2:
        r=dispatch(read(sys.argv[1]),lambda e:print(json.dumps(e),flush=True))
        sys.exit(0 if r['status']=='COMPLETED' else 1)
    else:sys.exit('Usage: FACE_BACKEND.py --capabilities | request.json')


