"""Local metadata index. Source folders are read-only."""
import base64, datetime, hashlib, json, math, sqlite3, uuid
from pathlib import Path
from PIL import Image

def normalized(path):
    text=str(path.resolve())
    return Path(text[4:]) if text.startswith('\\\\?\\') and text[5:7]==':\\' else Path(text)
ROOT=normalized(Path(__file__)).parent
SOURCES=[ROOT/'jobs', ROOT.parent/'painter-api-v01'/'jobs']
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
    for k in ('width','height','steps','seed'):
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
        for base in SOURCES:
            alias=chr(92)*2+'?'+chr(92)+str(base)
            db.execute('UPDATE works SET favorite=1 WHERE source_root=? AND job_id IN (SELECT job_id FROM works WHERE source_root=? AND favorite=1)',(str(base),alias))
            db.execute('UPDATE OR IGNORE works SET source_root=? WHERE source_root=?',(str(base),alias))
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
                except Exception as exc:
                    data=dict(status='invalid',diagnostic=str(exc)[:300],fingerprint=None)
                cols=','.join(data)
                update=','.join(k+'=excluded.'+k for k in data)
                db.execute('INSERT INTO works(source_root,job_id,'+cols+') VALUES(?,?'+',?'*len(data)+') ON CONFLICT(source_root,job_id) DO UPDATE SET '+update,(*ident,*data.values()))

def query(db,params,recent=False):
    where="status='completed'"
    args=[]
    total=db.execute('SELECT count(*) FROM works WHERE '+where).fetchone()[0]
    options={}
    for field,expr in [('engine','engine'),('mode','mode'),('size',"width||' × '||height")]:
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
        # Read extended metadata only for the visible page. No schema change.
        try:
            folder=Path(meta['source_root'])/meta['job_id']
            if folder.parent not in SOURCES or folder.resolve()!=folder: continue
            req=json.loads(local(folder/'request.json').read_text('utf-8-sig'))
            meta['operation']=req.get('operation','txt2img')
            if meta['operation'] in ('inpainting','outpainting'):
                for k in ('method','mask_origin','refinement','source_width','source_height','expansion',
                          'denoising_strength','cfg_scale','sampler_name','script_args'):
                    if k in req: meta[k]=req[k]
                if meta['operation']=='outpainting':
                    meta['mask_origin']=json.loads(local(folder/'result.json').read_text('utf-8-sig')).get('mask_origin')
                meta['has_mask']=local(folder/'mask.png').is_file()
                meta['has_input']=local(folder/'input.png').is_file()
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
