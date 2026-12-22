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

PAINTER = ROOT.parents[1]
sys.path.insert(0,str(ROOT))
API = ROOT / 'painter_api.py'
from paths_bc import L as LAB
PY = PAINTER / '.venv-face-cpu' / 'Scripts' / 'python.exe'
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


def start_server(folder,ckpt):
    if any(port_open(p) for p in (7860,7861)):
        raise RuntimeError('Close existing Indrema servers (7860/7861) first.')
    web = LAB / 'webui'
    py = LAB / 'system' / 'python' / 'python.exe'
    ckpt = Path(ckpt)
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
    if request.is_file() and json.loads(request.read_text('utf-8-sig')).get('operation') in ('inpainting','outpainting','txt2img'):
        # Native MK2 saves a second copy even with save_images=False. Keep all
        # settings private to the owned server. The API still saves raw/final.
        options=json.loads(config.read_text('utf-8-sig'))
        options.update(samples_save=False,grid_save=False,
                       outdir_samples=str(folder/'samples'),
                       outdir_grids=str(folder/'grids'),
                       outdir_txt2img_samples=str(folder/'samples'),
                       outdir_txt2img_grids=str(folder/'grids'),
                       outdir_img2img_samples=str(folder/'samples'),
                       outdir_img2img_grids=str(folder/'grids'))
        settings=folder/'server-settings.json'
        with settings.open('x',encoding='utf-8') as f:json.dump(options,f)
        ui=folder/'server-ui.json'
        with ui.open('xb') as f:f.write((LAB/'faceid-ui-config.json').read_bytes())
        args[args.index('--ui-settings-file')+1]=str(settings)
        args[args.index('--ui-config-file')+1]=str(ui)
        env.setdefault('SD_WEBUI_CACHE_DIR',str(ROOT/'studio-requests'/'server-cache'))
    args.extend(['--lora-dir',str(folder/'loras')])
    args[args.index(str(web/'launch.py'))]=str(ROOT/'launch_probe.py')
    env['NOVA_PRE_DIR']=str(folder)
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




