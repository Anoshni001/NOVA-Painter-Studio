from pathlib import Path
def put(name,text): Path(name).write_text(text,encoding='utf8')
def get(name): return Path('P14-HF01',name).read_text('utf8')
s=get('library.py')
s=s[:s.index('    jobs={}')]+'''    sys.path.insert(0,str(root))
    import gallery_index as gallery
    if op in ('list','gallery','favorite'):
        send(**gallery.dispatch(op,*sys.argv[2:4]))
        return
    key=sys.argv[2]
    source,folder=key.split('_',1)
    base=locations[int(source)]
    p=base/folder
    if p.resolve()!=p or p.parent!=base or not p.is_dir(): raise ValueError('Job unavailable. Refresh Gallery.')
'''+s[s.index("    if op=='open':"):]
s=s.replace("src=p/name","src=gallery.local(p/name)").replace("if op=='show':","if op in ('show','detail'):").replace("send(event='show'","send(event=op").replace("with open(dest,'xb') as out: out.write(src.read_bytes())","data=src.read_bytes()\n            with open(dest,'xb') as out: out.write(data)")
put('library.py',s)
s=get('src/main.rs').replace('"list"|"system"','"list"|"gallery"|"favorite"|"detail"|"system"')
s=s.replace('.replace("/*APP*/", include_str!("app.js"))','''.replace("</style>",concat!(include_str!("gallery.css"),"</style>"))
        .replace("</nav>",concat!("</nav>",include_str!("gallery.html")))
        .replace("/*APP*/",include_str!("app.js"))
        .replace("/*GALLERY*/",include_str!("gallery.js"))''')
s=s.replace('Some("init") => {if root.join("light.pref").exists()', '''Some("init") => {
                            if std::env::args().any(|a|a=="--gallery"){deliver(&json!({"event":"browse"}).to_string());}
                            if std::env::args().any(|a|a=="--light") || (root.join("light.pref").exists() && !std::env::args().any(|a|a=="--dark"))''')
put('src/main.rs',s)
s=get('src/app.js').replace("['✧','Generate',()=>$('prompt').focus()],['▧','Gallery · P15']","['✧','Generate',()=>{workspace(false);$('prompt').focus()}],['▧','Gallery · P15',()=>workspace(true)]")
s=s.replace('Emerald Canvas · P14','Emerald Canvas · P15 Gallery\nSQLite · Public domain · sqlite.org · Python sqlite3 / PSF')
s=s.replace("function select(i,v='final'){","function select(i,v='final'){\n $('raw').disabled=!i.meta.raw_path; if(!i.meta.raw_path)v='final'")
s=s.replace("if($('dialog').open)return","if($('dialog').open||browsing())return").replace("const ev=d.event","const ev=d.event\n if(ev==='browse')return workspace(true)\n if(galleryEvent(d))return")
s=s.replace("if(innerWidth<1120)","/*GALLERY*/\nif(innerWidth<1120)").replace("$('dialog').close();select(i)","$('dialog').close();workspace(false);select(i)")
put('src/app.js',s)
