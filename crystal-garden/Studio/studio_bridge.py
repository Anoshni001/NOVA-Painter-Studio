"""P13 desktop bridge. The P12 controller and frozen engines remain untouched."""
import base64, io, json, os, socket, subprocess, sys, time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
import msvcrt
from PIL import Image


def normal_local_path(value):
    text = str(Path(value).resolve())
    prefix = "\\\\?\\"

    if text.startswith(prefix):
        text = text[len(prefix):]

        if len(text) < 3 or text[1:3] != ":\\":
            raise ValueError("Expected local drive path")

    return Path(text)


ROOT = normal_local_path(__file__).parent

PAINTER = ROOT.parent
sys.path.insert(0,str(ROOT))
API = ROOT / 'painter_api.py'
from runtime_paths import IND as LAB, CPU as PY
import runtime_locks

H01 = PAINTER / 'outputs' / 'P08_Human_20261215_003911' / 'H01_Portrait.png'
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
OPENER = build_opener(ProxyHandler({}))


def emit(event, **data):
    print(json.dumps(dict(event=event, **data), ensure_ascii=True), flush=True)


def port_open(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=.4):
            return True
    except OSError:
        return False


def api_command(*args):
    return [str(PY), '-I', '-B', '-X', 'utf8', '-u', str(API), *map(str,args)]


def start_server(folder):
    if any(port_open(p) for p in (7860,7861)):
        raise RuntimeError('Close existing Indrema servers (7860/7861) first.')
    web = LAB / 'webui'
    py = LAB / 'system' / 'python' / 'python.exe'
    ckpt = web / 'models' / 'Stable-diffusion' / 'AniThing V3.0-Pruned.safetensors'
    config = LAB / 'faceid-config.json'
    if json.loads(config.read_text(encoding='utf-8-sig')).get('controlnet_clip_detector_on_cpu') is not True:
        raise RuntimeError('Frozen CLIP CPU setting missing.')
    for path in (py, ckpt, web/'launch.py'):
        if not path.is_file(): raise FileNotFoundError(path)
    env = os.environ.copy()
    for k in ('PYTHONHOME','PYTHONPATH','COMMANDLINE_ARGS'): env.pop(k,None)
    env.update(PYTHONNOUSERSITE='1', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', GRADIO_ANALYTICS_ENABLED='False', TRANSFORMERS_CACHE=str(LAB/'system'/'transformers-cache'))
    env['PATH'] = os.pathsep.join([str(LAB/'system'/'git'/'bin'),str(py.parent),str(py.parent/'Scripts'),env.get('PATH','')])
    args = [str(py),'-s','-B','-u',str(web/'launch.py'),'--skip-prepare-environment','--no-prompt-history','--skip-install','--no-download-sd-model','--do-not-download-clip','--xformers','--lowvram','--no-half','--no-half-vae','--api','--server-name','127.0.0.1','--port','7861','--ckpt',str(ckpt),'--data-dir',str(web),'--ui-settings-file',str(config),'--ui-config-file',str(LAB/'faceid-ui-config.json')]
    request=folder/'job.json'
    if request.is_file() and json.loads(request.read_text('utf-8-sig')).get('operation') in ('inpainting','outpainting'):
        # Native MK2 saves a second copy even with save_images=False. Keep all
        # settings private to the owned server. The API still saves raw/final.
        options=json.loads(config.read_text('utf-8-sig'))
        options.update(samples_save=False,grid_save=False,
                       outdir_img2img_samples=str(folder/'samples'),
                       outdir_img2img_grids=str(folder/'grids'))
        settings=folder/'server-settings.json'
        with settings.open('x',encoding='utf-8') as f:json.dump(options,f)
        ui=folder/'server-ui.json'
        with ui.open('xb') as f:f.write((LAB/'faceid-ui-config.json').read_bytes())
        args[args.index('--ui-settings-file')+1]=str(settings)
        args[args.index('--ui-config-file')+1]=str(ui)
        env.setdefault('SD_WEBUI_CACHE_DIR',str(ROOT/'studio-requests'/'server-cache'))
    log = folder/'indrema-server.log'
    emit('phase',phase='server_start',status='running',log=str(log))
    with log.open('wb') as f:
        process = subprocess.Popen(args,cwd=web,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
    return process


def await_server(process,folder=None):
    end = time.monotonic()+180
    while time.monotonic()<end:
        if folder and (folder/'stop.local').exists(): raise RuntimeError('Local stop during startup')
        if process.poll() is not None:
            raise RuntimeError(f'Indrema exited: {process.returncode}. See server log.')
        try:
            with OPENER.open('http://127.0.0.1:7861/sdapi/v1/options',timeout=2) as r:
                options=json.load(r)
            if 'd5946614cd' in options.get('sd_model_checkpoint',''):
                with OPENER.open('http://127.0.0.1:7861/controlnet/version',timeout=2) as r:
                    assert json.load(r).get('version') == 3
                emit('phase',phase='server_start',status='completed')
                return
        except (OSError,ValueError,AssertionError): pass
        time.sleep(1)
    raise RuntimeError('Indrema startup timeout. See indrema-server.log.')


def await_edit_model(process,folder,timeout=180):
    """API routes can be ready while low-VRAM model initialization still runs."""
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if (folder/'stop.local').exists():raise RuntimeError('Local stop during model loading')
        if process.poll() is not None:raise RuntimeError('Indrema exited during model loading')
        log=(folder/'indrema-server.log').read_bytes()
        if b'Stable diffusion model failed to load' in log:
            raise RuntimeError('Indrema model failed to load. See indrema-server.log.')
        if b'Model loaded in ' in log:return
        time.sleep(.25)
    raise RuntimeError('Indrema model readiness timeout. See indrema-server.log.')


def stop_server(process):
    emit('phase',phase='server_stop',status='running')
    if process.poll() is None:
        # Only the process tree that this bridge started; never kill by image name.
        try:
            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],
                           capture_output=True,creationflags=NO_WINDOW,timeout=20)
        except (subprocess.TimeoutExpired, OSError) as exc:
            emit('worker_log',phase='server_stop',message=str(exc))
        # A timed-out helper can leave an already exited server or a live one.
        # Only use the handle returned by this bridge. Verify both exit and port.
        if process.poll() is None:
            process.kill()
        process.wait(timeout=20)
    end=time.monotonic()+10
    while port_open(7861) and time.monotonic()<end: time.sleep(.3)
    if port_open(7861): raise RuntimeError('Port 7861 still occupied; inspect server before another job.')
    emit('phase',phase='server_stop',status='completed')


def preview(path):
    with Image.open(path) as image:
        image.thumbnail((1280,1280))
        buf=io.BytesIO()
        image.convert('RGB').save(buf,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode('ascii')


def run(path):
    folder=path.parent
    job=json.loads(path.read_text(encoding='utf-8'))
    if job.get('operation') in ('face_studio','model_studio','model_scan'):
        from unified import route
        return route(job,folder,emit,preview)
    if any(t in str(job.get(k,'')) for t in '<>' for k in ('prompt','negative_prompt')):raise ValueError('Use Model Studio for adapter selection')
    is_enhancement=job.get("operation")=="enhancement"
    if is_enhancement:
        import painter_api
        job=painter_api.validate_job(job)
        if (folder/"stop.local").exists(): raise RuntimeError("Local stop before enhancement")
        if any((folder/name).exists() for name in ("job.json","controller.jsonl")):
            raise ValueError("Use a fresh enhancement request directory")
    if job.get("operation") in ("inpainting","outpainting"):
        # The editor uses absolute file paths. Validate before touching any request file or GPU.
        import painter_api
        job=painter_api.validate_job(job)
        if (folder/'stop.local').exists(): raise RuntimeError("Local stop before editing")
        if any((folder/name).exists() for name in ("job.json","controller.jsonl","indrema-server.log")):
            raise ValueError("Use a fresh editor request directory")
    # Local terminal input path; future GUI may send input_data (base64).
    input_data=job.pop('input_data',None)
    if input_data is not None:
        if job.get('operation')!='img2img': raise ValueError('Unexpected input image')
        if len(input_data)>20*1024*1024: raise ValueError('Input maximum 15 MiB')
        raw=base64.b64decode(input_data,validate=True)
        if len(raw)>15*1024*1024: raise ValueError('Input maximum 15 MiB')
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in ('PNG','JPEG') or image.width*image.height>25_000_000:
                raise ValueError('Input must be PNG/JPEG, maximum 25 MP')
            image.convert('RGB').save(folder/'img2img-input.png')
        job['input_image']=str(folder/'img2img-input.png')
    ref=job.pop('reference_data',None)
    example=job.pop('example_reference',False)
    if not is_enhancement and job.get('mode') != 'original':
        if example: job['reference']=str(H01)
        elif ref:
            raw=base64.b64decode(ref,validate=True)
            if len(raw)>15*1024*1024: raise ValueError('Reference maximum 15 MiB.')
            with Image.open(io.BytesIO(raw)) as image:
                if image.width*image.height>25_000_000: raise ValueError('Reference maximum 25 megapixels.')
                image.convert('RGB').save(folder/'reference.png')
            job['reference']=str(folder/'reference.png')
        else: raise ValueError('Choose a reference image.')
    request=folder/'job.json'
    request.write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf-8')
    if not is_enhancement and job.get('operation') not in ('inpainting','outpainting'):
        path.unlink() # legacy GUI transient base64 input
    if any(port_open(p) for p in (7860,7861)):
        raise RuntimeError('Close existing Indrema servers before using Studio.')
    server=None
    result=None
    results=[]
    try:
        if job['engine']=='indrema':
            server=start_server(folder)
            await_server(server,folder)
            if job.get('operation') in ('inpainting','outpainting'):
                await_edit_model(server,folder)
            if (folder/'stop.local').exists(): raise RuntimeError('Local stop before generation')
        with subprocess.Popen(api_command('run',request),cwd=API.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',creationflags=NO_WINDOW) as proc:
            with (folder/'controller.jsonl').open('w',encoding='utf-8') as log:
                for line in proc.stdout:
                    log.write(line); log.flush()
                    try: event=json.loads(line)
                    except ValueError:
                        emit('worker_log',phase='controller',message=line.rstrip()); continue
                    if event.get('event')=='job_completed':
                        result=event
                        results.append(event)
                    else: print(json.dumps(event,ensure_ascii=True),flush=True)
            if proc.wait()!=0 or result is None:
                raise RuntimeError('Controller failed. See '+str(folder/'controller.jsonl'))
    finally:
        if server is not None: stop_server(server)
    if len(results)>1:
        emit('batch_results',items=results)
    print(json.dumps(result,ensure_ascii=True),flush=True)
    emit('images',raw=preview(result['raw_image']),final=preview(result['final_image']),folder=str(Path(result['final_image']).parent))


def main():
    if sys.argv[1:]==['smart_mask']:
        import smart_mask_worker
        return smart_mask_worker.main()
    if sys.argv[1]=='capabilities':
        result=subprocess.run(api_command('capabilities'),capture_output=True,text=True,encoding='utf-8',creationflags=NO_WINDOW,check=True)
        print(result.stdout.strip(),flush=True)
        return
    if sys.argv[1]!='run' or len(sys.argv)!=3: raise ValueError('Invalid bridge command')
    runtime_locks.ensure(PAINTER)
    with (PAINTER/'painter-studio-v01'/'studio.lock').open('a+b') as lock:
        if lock.tell()==0: lock.write(b'0'); lock.flush()
        lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise RuntimeError('Another Studio job is active.')
        try: run(normal_local_path(sys.argv[2]))
        finally:
            lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

if __name__=='__main__':
    try: main()
    except Exception as e:
        emit('studio_error',error=str(e)); sys.exit(1)



