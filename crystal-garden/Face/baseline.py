"""D04 package-local configuration and file verification. No historical checkpoint import."""
import os,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def dump(p,data):Path(p).write_text(json.dumps(data,indent=2),encoding='utf8')
def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()
CONFIG=Path(os.environ.get('NOVA_FACE_CONFIG',HERE/'LOCAL_PATHS.json'))
if not CONFIG.is_absolute():raise ValueError('NOVA_FACE_CONFIG must be absolute')
roots={k:Path(os.path.expandvars(v)) for k,v in read(CONFIG).items()}
if set(roots)!={'models','buffalo','lab','indrema','face'} or any(not p.is_absolute() for p in roots.values()):
    raise ValueError('Five absolute roots required')
roots={k:p.resolve() for k,p in roots.items()}
ROOT=HERE.parent
LAB=roots['indrema']
MODELS=roots['models']/'Face-Restoration'
C03=HERE/'workers'
roots['package']=HERE
models=read(HERE/'MODEL_MANIFEST.json')
runtime=read(HERE/'RUNTIME_MANIFEST.json')
def resolve(row):
    return roots[row['root']]/row['relative']
class AvailabilityError(RuntimeError):
    def __init__(self,code,path):
        self.code=code
        super().__init__(str(path))
def require_files(operation=None,full=False):
    routes=set(['faceid','swap'] if operation=='hybrid' else [operation]) if operation else {'restore','faceid','swap'}
    count=0
    for entries,code in [(models,'MISSING_MODEL'),(runtime['files'],'MISSING_RUNTIME')]:
        for row in entries:
            if not routes.intersection(row['routes']):continue
            path=resolve(row)
            if not path.is_file():raise AvailabilityError(code,path)
            if path.stat().st_size!=row['size'] or (full and digest(path)!=row['sha256']):
                raise AvailabilityError('INTEGRITY_ERROR',path)
            count+=1
    lock=ROOT/'painter-api-v01/painter.lock'
    if not lock.is_file() or lock.stat().st_size<1:raise AvailabilityError('MISSING_RUNTIME',lock)
    return dict(status='AVAILABLE',checked=count,hashes=full,routes=sorted(routes))
def pinned(paths):
    pins={resolve(row):row['sha256'] for row in models+runtime['files']}
    for path in paths:
        if path not in pins or digest(path)!=pins[path]:raise AvailabilityError('INTEGRITY_ERROR',path)

