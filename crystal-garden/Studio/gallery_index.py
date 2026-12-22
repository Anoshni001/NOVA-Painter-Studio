"""Local metadata index. Source folders are read-only."""
import base64, datetime, hashlib, json, math, sqlite3, uuid
from pathlib import Path
from PIL import Image

def normalized(path):
    text=str(path.resolve())
    return Path(text[4:]) if text.startswith('\\\\?\\') and text[5:7]==':\\' else Path(text)
ROOT=normalized(Path(__file__)).parent
SOURCES=[ROOT/'jobs']
HOME=ROOT/'gallery'
PAGE=24
SCHEMA="""
CREATE TABLE IF NOT EXISTS works(
 id INTEGER PRIMARY KEY, source_root TEXT NOT NULL, job_id TEXT NOT NULL,
 engine TEXT, mode TEXT, prompt TEXT, negative_prompt TEXT,
 width INTEGER,height INTEGER,seed INTEGER,steps INTEGER,
 raw_path TEXT,final_path TEXT,reference_path TEXT,
 generation_seconds REAL,face_worker_seconds REAL,wall_seconds REAL,
 sha256 TEXT,created_at TEXT,favorite INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL, fingerprint TEXT,thumbnail TEXT,diagnostic TEXT,
 UNIQUE(source_root,job_id));
CREATE INDEX IF NOT EXISTS recent ON works(status,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS starred ON works(status,favorite,created_at DESC);
PRAGMA user_version=1;
"""
def connect():
    (HOME/'thumbnails').mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(HOME/'gallery.sqlite',timeout=30)
    db.row_factory=sqlite3.Row
    if db.execute('pragma user_version').fetchone()[0]==0:
        db.executescript(SCHEMA)
    db.execute('CREATE TABLE IF NOT EXISTS archived(job TEXT,digest TEXT,PRIMARY KEY(job,digest))')
    return db

def local(p):
    if p.resolve().parent!=p.parent.resolve(): raise ValueError('Non-local asset')
    return p

def valid_image(path,size=None,cache=None):
    with Image.open(local(path)) as im:
        if im.format!='PNG' or im.width*im.height>25000000 or (size and im.size!=size):
            raise ValueError('Unexpected image')
        im.load()
        if cache:
            im.thumbnail((320,320))
            tmp=cache.with_suffix('.'+uuid.uuid4().hex+'.tmp')
            im.convert('RGB').save(tmp,'JPEG',quality=86)
            tmp.replace(cache)
    return str(path)

def optional(path,size=None):
    try: return valid_image(path,size)
    except (ValueError,OSError,Image.DecompressionBombError): return None

def metadata(p):
    def read(name):
        f=local(p/name)
        if f.stat().st_size>2**20: raise ValueError('Oversized JSON')
        return json.loads(f.read_text('utf-8-sig'))
    r=read('result.json')
    if r['status']=='failed': return dict(status='failed',diagnostic='Controller failed')
    if r['status']!='completed' or r['job_id']!=p.name: raise ValueError('Incomplete or inconsistent result')
    q=read('request.json')
    data={k:q[k] for k in ('prompt','steps','mode','engine','seed','width','height')}
    data['negative_prompt']=q.get('negative_prompt') or ''
    for k in ('prompt','engine','mode','negative_prompt'):
        if not isinstance(data[k],str) or len(data[k])>16000 or (k!='negative_prompt' and not data[k].strip()): raise ValueError(k)
    is_enhancement=q.get('operation')=='enhancement'
    if is_enhancement and (data['engine']!='enhancement' or data['seed'] is not None or data['steps'] is not None):
        raise ValueError('Invalid enhancement metadata')
    for k in ('width','height','steps','seed'):
        if (is_enhancement or data['engine']=='face' and data['mode'] in ('restore','swap')) and k in ('seed','steps'): continue
        if type(data[k]) is not int or not (0 if k=='seed' else 1)<=data[k]<=4294967295: raise ValueError(k)
    for k in ('engine','mode','width','height','seed','steps'):
        if r.get(k,data[k])!=data[k]: raise ValueError('Mismatch '+k)
    for k in ('generation_seconds','face_worker_seconds','wall_seconds'):
        v=r.get(k)
        if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0): raise ValueError(k)
        data[k]=v
    final=local(p/'final.png')
    with final.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if r.get('sha256') and digest!=r['sha256'].lower(): raise ValueError('SHA256 mismatch')
    cache=HOME/'thumbnails'/(digest+'.jpg')
    size=(q['width'],q['height'])
    try: created=datetime.datetime.strptime(p.name[:15],'%Y%m%d_%H%M%S')
    except ValueError: created=datetime.datetime.fromtimestamp(p.stat().st_ctime)
    return dict(data,status='completed',sha256=digest.upper(),created_at=created.isoformat(),
                final_path=valid_image(final,size,cache),raw_path=optional(p/'raw.png',size),
                reference_path=optional(p/'reference.png'),thumbnail=cache.name,diagnostic=None)

def scan(db):
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS relocation(job TEXT,old_root TEXT,new_root TEXT,outcome TEXT,UNIQUE(job,old_root,new_root,outcome))')
        previous={(r['source_root'],r['job_id']):r for r in db.execute('SELECT * FROM works')}
        db.execute("UPDATE works SET status='missing' WHERE status!='missing'")
        for base in SOURCES:
            if not base.exists(): continue
            for p in base.iterdir():
                if not p.is_dir() or p.resolve()!=p: continue
                ident=(str(base),p.name)
                old=previous.get(ident)
                try:
                    sig=[]
                    for name in ('request.json','result.json','final.png','raw.png','reference.png'):
                        f=p/name
                        st=f.stat() if f.is_file() else None
                        sig.append((st.st_size,st.st_mtime_ns) if st else None)
                    fp=json.dumps(sig)
                    if old and old['status']=='completed' and old['fingerprint']==fp and (HOME/'thumbnails'/old['thumbnail']).is_file():
                        db.execute("UPDATE works SET status='completed' WHERE id=?",(old['id'],))
                        continue
                    data=metadata(p)
                    data['fingerprint']=fp
                    # Preserve the row id on a unique relocation. A same-id collision
                    # never overwrites either record or transfers to a different image.
                    peers=[r for (root,key),r in previous.items() if key==p.name and root!=str(base)]
                    matches=[r for r in peers if r['sha256']==data['sha256'] and Path(r['source_root']) not in SOURCES]
                    if old is None and len(matches)==1:
                        row=matches[0]
                        db.execute('UPDATE works SET source_root=? WHERE id=?',(str(base),row['id']))
                    elif old is None and matches:
                        data['favorite']=max(r['favorite'] for r in matches)
                    elif old and old['sha256'] and old['sha256']!=data['sha256']:
                        raise ValueError('Identity conflict. Restore the prior job or use a distinct job ID.')
                    for row in peers:
                        outcome='moved' if len(matches)==1 and row in matches and old is None else 'conflict retained'
                        db.execute('INSERT OR IGNORE INTO relocation VALUES(?,?,?,?)',(p.name,row['source_root'],str(base),outcome))
                except Exception as exc:
                    data=dict(status='invalid',diagnostic=str(exc)[:300],fingerprint=None)
                cols=','.join(data)
                update=','.join(k+'=excluded.'+k for k in data)
                db.execute('INSERT INTO works(source_root,job_id,'+cols+') VALUES(?,?'+',?'*len(data)+') ON CONFLICT(source_root,job_id) DO UPDATE SET '+update,(*ident,*data.values()))

def batch(keys,action):
    import uuid,shutil
    db=connect()
    try:
        if action=='restore':
            with db:db.execute('DELETE FROM archived')
            return dict(event='batch_done',message='Library visibility restored')
        if not isinstance(keys,list) or not 1<=len(keys)<=200 or action not in ('remove','export'):raise ValueError('Select 1–200 works')
        rows=[]
        for k in set(keys):
            row=db.execute("SELECT * FROM works WHERE status='completed' AND id=?",(int(k),)).fetchone()
            if not row or Path(row['source_root']) not in SOURCES:raise ValueError('Refresh Gallery')
            p=Path(row['source_root'])/row['job_id']/'final.png'
            if p.resolve()!=p or p.parent.parent not in SOURCES or not p.is_file():raise ValueError('Invalid source')
            rows.append((row,p))
        if action=='remove':
            with db:db.executemany('INSERT OR IGNORE INTO archived VALUES(?,?)',[(r['job_id'],r['sha256']) for r,p in rows])
            return dict(event='batch_done',message='Hidden from library. Restore all to recover.')
        dest=HOME/'exports'/uuid.uuid4().hex
        if dest.resolve()!=dest:raise ValueError('Invalid export directory')
        dest.mkdir(parents=True)
        for r,p in rows:
            with (dest/(r['job_id']+'.png')).open('xb') as f,p.open('rb') as src:shutil.copyfileobj(src,f)
        if (HOME.parent/'models.json').is_file() and json.loads((HOME.parent/'models.json').read_text('utf8')).get('exportAction')=='Open after export':
            import subprocess
            subprocess.Popen(['explorer.exe',str(dest)])
        return dict(event='batch_done',message='Exported '+str(len(rows))+' · '+str(dest))
    finally:db.close()
def query(db,params,recent=False):
    where="status='completed' AND NOT EXISTS(SELECT 1 FROM archived WHERE job=works.job_id AND digest=works.sha256)"
    info={}
    from functools import lru_cache
    @lru_cache(maxsize=1)
    def names():
        # Labels only, keyed by recorded content digest. Never infer the active model.
        labels={}
        try:
            catalog=json.loads((HOME.parent.parent/'Registry/REFERENCE.json').read_text('utf8'))['catalog']
            labels={'sha256:'+k:r['display_name'] for k,r in catalog.items() if r.get('display_name')}
        except (OSError,ValueError,KeyError,AttributeError,TypeError):pass
        try:
            data=json.loads((HOME.parent.parent/'Model/state.json').read_text('utf8'))
            labels.update({r['id']:r['display_name'] for r in data['history'].values() if r.get('status')=='RUNTIME_VERIFIED'})
        except (OSError,ValueError,KeyError,AttributeError,TypeError):pass
        return labels
    def extra(root,job):
        if (root,job) not in info:
            p=Path(root)/job
            try:
                if p.parent not in SOURCES or p.resolve()!=p:raise ValueError()
                q=json.loads(local(p/'request.json').read_text('utf-8-sig'))
                v=q.get('studio',{})
                cp=q.get('model') or (v.get('checkpoint_id') if isinstance(v,dict) else v[0]['settings'].get('model'))
                ads=[names().get(a['id'],a['id'][7:19])+' × '+str(a['strength']) for a in v.get('effective',[])] if isinstance(v,dict) else []
                info[root,job]=(q.get('operation','unknown'),names().get(cp,cp) or 'unknown',', '.join(ads) or '—',local(p/'final.png').stat().st_size)
            except Exception:info[root,job]=('unknown','unknown','—',None)
        return info[root,job]
    args=[]
    total=db.execute('SELECT count(*) FROM works WHERE '+where).fetchone()[0]
    options={}
    for j,name in enumerate(['operation','model','lora']):
        db.create_function('ux'+name,2,lambda r,k,j=j:extra(r,k)[j])
    for field,expr in [(k,'ux'+k+'(source_root,job_id)') for k in ['operation','model','lora']]+[('engine','engine'),('mode','mode'),('size',"width||' × '||height")]:
        options[field]=[r[0] for r in db.execute("SELECT DISTINCT "+expr+" FROM works WHERE status='completed' ORDER BY 1")]
        if params.get(field):
            where+=' AND ('+expr+')=?'
            args.append(params[field])
    if params.get('favorite'): where+=' AND favorite=1'
    if params.get('search'):
        db.create_function('fold',1,str.casefold)
        where+=" AND instr(fold(prompt||' '||job_id),?)>0"
        args.append(params['search'].casefold())
    count=db.execute('SELECT count(*) FROM works WHERE '+where,args).fetchone()[0]
    page=min(max(0,params.get('page',0)),max(0,(count-1)//PAGE))
    order='ASC' if params.get('old') else 'DESC'
    sql='SELECT * FROM works WHERE '+where+' ORDER BY created_at '+order+',id '+order+' LIMIT ? OFFSET ?'
    items=[]
    for row in db.execute(sql,(*args,18 if recent else PAGE,page*PAGE)):
        meta=dict(row)
        _,meta['modelName'],meta['loRAs'],meta['bytes']=extra(meta['source_root'],meta['job_id'])
        # Read extended metadata only for the visible page. No schema change.
        try:
            folder=Path(meta['source_root'])/meta['job_id']
            if folder.parent not in SOURCES or folder.resolve()!=folder: continue
            req=json.loads(local(folder/'request.json').read_text('utf-8-sig'))
            details=req.get('studio')
            if isinstance(details,dict) and isinstance(details.get('effective'),list):
                meta['studio']=details
            meta['operation']=req.get('operation','txt2img')
            if meta['operation'] in ('inpainting','outpainting'):
                for k in ('method','mask_origin','refinement','source_width','source_height','expansion',
                          'denoising_strength','cfg_scale','sampler_name','script_args'):
                    if k in req: meta[k]=req[k]
                if meta['operation']=='outpainting':
                    meta['mask_origin']=json.loads(local(folder/'result.json').read_text('utf-8-sig')).get('mask_origin')
                meta['has_mask']=local(folder/'mask.png').is_file()
                meta['has_input']=local(folder/'input.png').is_file()
            if meta['operation']=='enhancement':
                for k in ('scale','model','enhancement','source_width','source_height'):
                    meta[k]=req.get(k)
                meta['has_input']=local(folder/'input.png').is_file()
                meta['enhancement_info']=json.loads(local(folder/'result.json').read_text('utf-8-sig')).get('enhancement_info')
            if meta['operation']=='img2img':
                meta.update(denoising_strength=req.get('denoising_strength'),batch_id=req.get('batch_id'),
                            has_input=local(folder/'input.png').is_file())
        except (OSError,ValueError,AttributeError): continue
        path=HOME/'thumbnails'/meta.pop('thumbnail')
        if not path.is_file(): continue
        thumb='data:image/jpeg;base64,'+base64.b64encode(path.read_bytes()).decode()
        key=str(SOURCES.index(Path(meta['source_root'])))+'_'+meta['job_id']
        items.append(dict(key=key,meta=meta,prompt=meta['prompt'],steps=meta['steps'],thumb=thumb))
    return dict(event='list' if recent else 'gallery',items=items,total=total,count=count,page=page,
                pages=(count+PAGE-1)//PAGE,options=options,token=params.get('token'))

def dispatch(op,key,value):
    db=connect()
    try:
        if op=='list': scan(db)
        if op=='favorite':
            with db:
                db.execute("UPDATE works SET favorite=? WHERE id=? AND status='completed'",(int(value=='1'),int(key)))
            return dict(event='starred',id=int(key),favorite=int(value=='1'))
        return query(db,json.loads(key) if op=='gallery' else {},op=='list')
    finally: db.close()



