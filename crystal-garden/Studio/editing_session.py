"""WebView transport for the existing Smart Mask worker. Only local assets."""
import base64, json, sys, tempfile, uuid, hashlib
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio_bridge import ROOT
from smart_mask_worker import Worker, require, png, render
from gallery_index import local
SOURCES=[ROOT/'jobs']
from editor_adapter import digest

def asset(key, name):
    index, folder = key.split('_',1)
    require(index=='0' and folder and all(c in '0123456789abcdef_' for c in folder),'Invalid job key')
    root = SOURCES[int(index)]
    path = root / folder
    require(path.resolve()==path and path.parent==root,'Invalid job folder')
    return local(path/name)

def unpack(data):
    raw=base64.b64decode(data,validate=True)
    require(0<len(raw)<=15*1024**2,'Choose a file up to 15 MiB')
    return raw

def main():
    w=Worker()
    with tempfile.TemporaryDirectory(prefix='nova-mask-') as tmp:
        source=Path(tmp)/'input'
        mask=Path(tmp)/'import.png'
        def handle(q):
            op=q['op']
            if op=='load':
                raw=asset(q['key'],'input.png' if q.get('restore') else 'final.png').read_bytes() if q.get('key') else unpack(q['data'])
                require(len(raw)<=15*1024**2,'Choose a file up to 15 MiB')
                w.release()
                source.write_bytes(raw)
                result=w.handle(dict(op='load',path=str(source),preview=True))
                result['image']=base64.b64encode(png(np.asarray(w.image))).decode()
                return result
            if op=='shutdown':return w.handle(dict(op=op))
            require(w.sid and w.sid==q.get('session'),'Stale or missing image session')
            if op=='import':
                mask.write_bytes(asset(q['key'],'mask.png').read_bytes() if q.get('key') else unpack(q['data']))
                q['path']=str(mask)
            if op in ('export','prepare'):
                if op=='export':
                    folder=ROOT/'mask-exports'
                    folder.mkdir(exist_ok=True)
                    require(folder.resolve()==folder,'Invalid export directory')
                    return w.handle(dict(op='export',session=w.sid,path=str(folder/('NOVA-mask-'+uuid.uuid4().hex+'.png'))))
                preview=render(*w.state[:2])
                data=png(preview)
                require(q['digest']==hashlib.sha256(preview).hexdigest(),'Preview changed. Retry.')
                require(w.image.size==(512,512),'Generation requires 512 × 512')
                inp=q['operation']=='inpainting'
                require(inp or q['operation']=='outpainting','Unknown operation')
                require(not inp or preview.any(),'Select a mask first')
                # Temporary paths remain valid while Studio holds the job lock.
                path=Path(tmp)/'preview.png'
                path.write_bytes(data)
                return dict(session=w.sid,input_image=str(source),mask_path=str(path) if inp else None,mask_sha256=digest(path))
            require(op in 'select refine invert brush eraser undo redo clear reset import release'.split(),'Unsupported tool')
            return w.handle(dict(q,preview=True))
        for line in sys.stdin.buffer:
            q={}
            try:
                q=json.loads(line)
                result=dict(event='mask_result',id=q['id'],**handle(q))
            except Exception as exc:
                result=dict(event='mask_error',id=q.get('id'),error=str(exc),error_type=type(exc).__name__)
            print(json.dumps(result,allow_nan=False),flush=True)
            if result.get('shutdown'):break
        w.release()
if __name__=='__main__':main()
