from pathlib import Path
import json,sys,hashlib,os
H=Path(__file__).resolve().parent
O=H.parent
LAB=O
sys.path.insert(0,str(O/'Studio'))
from runtime_paths import CPU as PY,IND as L
P=O/'Face'
REG=O/'Registry'
def read(p):return Path(p).read_text('utf-8-sig') and json.loads(Path(p).read_text('utf-8-sig'))
def save(p,d):Path(p).write_text(json.dumps(d,indent=2,ensure_ascii=True,allow_nan=False),'utf8')
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
