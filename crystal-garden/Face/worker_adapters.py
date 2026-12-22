"""Thin isolated entrypoints. Commands never come from the request."""
import os,sys,json,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from baseline import HERE,ROOT,C03,MODELS,read,dump,digest

from baseline import roots, LAB, pinned, require_files
FACE=roots['face']/'Scripts/python.exe'
INDREMA=LAB/'system/python/python.exe'
SWAPPER=roots['models']/'Face-Consistency/ReActor/inswapper_128.onnx'
BUFFALO=roots['buffalo']
GF=C03/'BENCHMARK_WORKER.py'
CF=C03/'CODEFORMER_WORKER.py'
SW=C03/'FACE_SWAP_ADAPTER.py'

def source(q):
    if q['phase']=='restore':return {'codeformer':CF,'gfpgan_v14':GF}[q['settings']['model']]
    return {'swap':SW,'faceid':C03/'studio_bridge.py','probe':INDREMA}[q['phase']]

def command(q):
    exe=INDREMA if q['phase'] in ('probe','restore') else FACE
    pinned([exe,source(q)])
    return [str(exe),'-I','-B','-X','utf8','-u',str(HERE/'worker_adapters.py'),source(q).name]

def faceid(q,folder):
    require_files('faceid',True)
    sys.path.insert(0,str(C03))
    import studio_bridge as bridge
    import painter_api as api
    # The archived bridge and API derive their default roots from __file__.
    bridge.LAB=api.FACELAB=LAB
    bridge.PY=FACE
    from PIL import Image
    job=dict(q['settings'],engine='indrema',mode='faceid',operation='txt2img')
    dump(folder/'job.json',job)
    with Image.open(q['inputs']['reference']) as im:im.save(folder/'reference.png')
    server=bridge.start_server(folder)
    try:
        bridge.await_server(server,folder)
        bridge.await_edit_model(server,folder)
        if server.poll() is not None:raise RuntimeError('Owned server exited')
        api.indrema_generate(job,folder)
    finally:
        bridge.stop_server(server)

def main():
    folder=Path.cwd()
    q=read(folder/'phase.json')
    script=source(q)
    if sys.argv[1]!=script.name:raise RuntimeError('Route mismatch')
    pinned([script,Path(sys.executable)])
    s=q['settings']
    if q['phase']=='probe':
        import torch
        dump(folder/'probe.json',{'cuda':bool(torch.cuda.is_available())})
        return
    if q['phase']=='faceid':return faceid(q,folder)
    if q['phase']=='restore':
        pinned([MODELS/m['name'] for m in read(MODELS/'MODEL_MANIFEST.json')['models']]+[MODELS/'MODEL_MANIFEST.json'])
        os.environ.update(NOVA_P19_MODELS=str(MODELS),NOVA_P19_OUT=str(folder),
            NOVA_P19_FIXTURE=q['inputs']['image'],NOVA_P19_DEVICE=q['device'],
            NOVA_P19_FIDELITY=str(s.get('fidelity',1.0)))
        sys.argv=[str(script)]
    else:
        pinned([SWAPPER,BUFFALO/'det_10g.onnx',BUFFALO/'w600k_r50.onnx'])
        sys.argv=[str(script),'--source',q['inputs']['source'],'--target',q['inputs']['target'],
                '--model-dir',str(BUFFALO),'--swapper',str(SWAPPER),'--output',str(folder/'swap'),
                '--strength',str(s['strength'])]
    runpy.run_path(str(script),run_name='__main__')

if __name__=='__main__':main()
