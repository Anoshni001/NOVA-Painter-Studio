"""Personal data only. Restore to an empty new directory."""
from pathlib import Path
import hashlib,zipfile,json,sqlite3,tempfile,uuid,os,re
def allowed(n):
 return bool(re.fullmatch(r'Studio/(models\.json|light\.pref|gallery/gallery\.sqlite|jobs/\d{8}_\d{6}_[0-9a-f]{8}/[a-zA-Z0-9_-]+\.(png|json|jpg|webp))',n))
def digest(f):return hashlib.file_digest(f,'sha256').hexdigest()
def backup(home,target):
 with tempfile.TemporaryDirectory(dir=home) as t:
    files={p.relative_to(home).as_posix():p for p in (home/'Studio/jobs').glob('*/*') if p.is_file() and p.resolve()==p}
    for n in ('Studio/models.json','Studio/light.pref'):
        if (home/n).is_file():files[n]=home/n
    name='Studio/gallery/gallery.sqlite'
    if (home/name).exists():
        files[name]=Path(t)/'gallery.sqlite'
        src=sqlite3.connect(home/name);dst=sqlite3.connect(files[name])
        try:src.backup(dst)
        finally:src.close();dst.close()
    with zipfile.ZipFile(target,'x',compression=8) as z:
        hashes={}
        for n,p in files.items():
            if allowed(n):
                with p.open('rb') as f:hashes[n]=digest(f)
                z.write(p,n)
        z.writestr('manifest.json',json.dumps(hashes))
 verify(target)
def verify(path,dest=None):
 with zipfile.ZipFile(path) as z:
    names=z.namelist()
    if len(set(x.casefold() for x in names))!=len(names) or sum(x.file_size for x in z.infolist())>100*1024**3:raise ValueError('Archive limits')
    hashes=json.loads(z.read('manifest.json'))
    if set(names)!=set(hashes)|{'manifest.json'}:raise ValueError('Inventory mismatch')
    for n,h in hashes.items():
        if not allowed(n) or any(Path(k).is_reserved() for k in Path(n).parts):raise ValueError('Invalid path')
        with z.open(n) as f:
            if digest(f)!=h:raise ValueError('Corrupt backup')
    if dest:
        dest.mkdir()
        for n,h in hashes.items():
            p=dest/n
            if p.resolve()!=p:raise ValueError('Unexpected link')
            p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(n) as src,p.open('xb') as dst:
                import shutil
                shutil.copyfileobj(src,dst)
            with p.open('rb') as f:
                if digest(f)!=h:raise ValueError('Restore verification failed')
def manage(op):
 import tkinter as tk
 from tkinter import filedialog
 w=tk.Tk();w.withdraw();w.attributes('-topmost',True)
 try:
    if op=='backup':
        p=filedialog.asksaveasfilename(parent=w,defaultextension='.zip',initialfile='Emerald-data.zip')
        if p:backup(Path(__file__).resolve().parent.parent,Path(p));return 'Verified backup '+p
    else:
        p=filedialog.askopenfilename(parent=w,filetypes=[('Personal backup','*.zip')])
        if p:
            d=Path(p).parent/('Recovered-'+uuid.uuid4().hex[:10]);verify(Path(p),d);return 'Verified data in '+str(d)
    return 'Cancelled'
 finally:w.destroy()

