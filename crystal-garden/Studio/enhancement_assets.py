"""Candidate-only local asset transport. No model code and no arbitrary path API."""
import base64, io, json, re, sys, tempfile, uuid
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio_bridge import ROOT
from enhancement_adapter import MAX_PIXELS, digest

LIMIT=15*1024**2

def require(ok,msg):
    if not ok:raise ValueError(msg)

def asset(key,variant):
    require(isinstance(key,str) and re.fullmatch(r'0_\d{8}_\d{6}_[0-9a-f]{8}',key),'Invalid Gallery key')
    name={'input':'input.png','raw':'raw.png','final':'final.png'}[variant]
    path=ROOT/'jobs'/key[2:]/name
    require(path.resolve()==path and path.is_file(),'Gallery asset unavailable')
    require(path.stat().st_size<=96*1024**2,'Gallery input exceeds 96 MiB')
    return path

def view(path,native=False):
    with Image.open(path) as im:
        require(im.format in ('PNG','JPEG') and im.width*im.height<=MAX_PIXELS,'Use a PNG or JPEG up to 25 MP')
        require('A' not in im.getbands() and 'transparency' not in im.info,'Transparent images are not supported')
        w,h=im.size
        im.verify()
    with Image.open(path) as im:
        if not native:im.thumbnail((1280,1280))
        out=io.BytesIO()
        im.convert('RGB').save(out,'PNG',compress_level=3)
        require(out.tell()<=LIMIT,'Full view exceeds 15 MiB. Fit preview retained. Save As exports the full PNG.')
        return dict(width=w,height=h,url='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode())

class Session:
    def __init__(self):
        base=ROOT/'staged-inputs'
        base.mkdir(exist_ok=True)
        require(base.resolve()==base,'Invalid stage directory')
        self.folder=tempfile.TemporaryDirectory(dir=base)
        self.source=Path(self.folder.name)/'source'
        self.token=None
    def __enter__(self):return self
    def __exit__(self,*args):self.folder.cleanup()
    def handle(self,q):
        op=q['op']
        if op=='stage':
            self.token=None
            if 'key' in q:
                require('data' not in q,'Ambiguous input')
                raw=asset(q['key'],q['variant']).read_bytes()
            else:
                data=q.get('data')
                require(isinstance(data,str) and len(data)<=20*1024**2,'Local file exceeds 15 MiB')
                raw=base64.b64decode(data,validate=True)
            require(self.source.resolve()==self.source,'Invalid stage')
            self.source.write_bytes(raw)
            result=view(self.source)
            self.sha=digest(self.source)
            self.token=uuid.uuid4().hex
            return dict(result,token=self.token,sha=self.sha)
        if op=='clear':
            self.token=None
            self.source.unlink(missing_ok=True)
            return {}
        if op=='gallery':return view(asset(q['key'],q['variant']),q.get('native') is True)
        require(self.token and q.get('token')==self.token,'Source changed. Open it again.')
        require(self.source.resolve()==self.source and digest(self.source)==self.sha,'Staged input changed')
        if op=='native':return view(self.source,True)
        if op=='claim':return dict(file=str(self.source))
        raise ValueError('Unknown asset request')

if __name__=='__main__':
    with Session() as s:
        for line in sys.stdin.buffer:
            q=json.loads(line)
            try:result=s.handle(q)
            except Exception as exc:result=dict(error=str(exc))
            print(json.dumps(dict(event='enhancement_asset',id=q.get('id'),**result)),flush=True)

