import base64, io, json, shutil, subprocess, sys
from pathlib import Path
from PIL import Image
def normalized(path):
    text=str(path.resolve())
    return Path(text[4:]) if text.startswith('\\\\?\\') and text[5:7]==':\\' else Path(text)
root=normalized(Path(__file__)).parent
locations=[root/'jobs',root.parent/'painter-api-v01'/'jobs']
def send(**kw):
    print(json.dumps(kw),flush=True)
def image(path,small=False):
    with Image.open(path) as im:
        if im.width*im.height>25000000: raise ValueError('Image too large')
        if small: im.thumbnail((168,140))
        b=io.BytesIO()
        im.convert('RGB').save(b,'JPEG' if small else 'PNG',quality=86)
    return 'data:image/'+('jpeg' if small else 'png')+';base64,'+base64.b64encode(b.getvalue()).decode()
def main():
    op=sys.argv[1]
    sys.argv.extend(['']*max(0,4-len(sys.argv)))
    if op=='system':
        free=shutil.disk_usage(root).free/2**30
        try:
            gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],timeout=6,creationflags=subprocess.CREATE_NO_WINDOW).decode().strip()
        except Exception: gpu='GPU unavailable'
        send(event='system',gpu=gpu,free=round(free,1))
        return
    sys.path.insert(0,str(root))
    import gallery_index as gallery
    if op in ('list','gallery','favorite'):
        send(**gallery.dispatch(op,*sys.argv[2:4]))
        return
    key=sys.argv[2]
    source,folder=key.split('_',1)
    base=locations[int(source)]
    p=base/folder
    if p.resolve()!=p or p.parent!=base or not p.is_dir(): raise ValueError('Job unavailable. Refresh Gallery.')
    if op=='transform_asset':
        variant=sys.argv[3]
        name={'final':'final.png','raw':'raw.png','input':'input.png'}[variant]
        send(event=op,key=key,variant=variant,url=image(gallery.local(p/name)))
        return
    if op=='open':
        subprocess.Popen(['explorer.exe',str(p)])
        return
    name={'raw':'raw.png','input':'input.png','final':'final.png'}[sys.argv[3]]
    src=gallery.local(p/name)
    if op in ('show','detail'):
        send(event=op,key=key,variant=sys.argv[3],url=image(src))
    elif op=='save':
        import tkinter as tk
        from tkinter import filedialog
        w=tk.Tk()
        w.withdraw()
        w.attributes('-topmost',True)
        dest=filedialog.asksaveasfilename(parent=w,initialfile=p.name+'-'+name,defaultextension='.png',filetypes=[('PNG','*.png')])
        if dest:
            data=src.read_bytes()
            with open(dest,'xb') as out: out.write(data)
            send(event='notice',message='Saved · '+dest)
if __name__=='__main__':
    try: main()
    except Exception as e: send(event='notice',message=str(e))


