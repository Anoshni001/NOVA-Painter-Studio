function sections(title,topics,search=false){
 if(!openDesk(title))return
 $('deskBody').innerHTML='<div class=manager><div><input type=search id=helpSearch placeholder="Search topics"><div id=sections></div></div><div id=reading></div></div>'
 const list=$('sections'),page=$('reading'),q=$('helpSearch');q.hidden=!search
 q.oninput=()=>{
 list.replaceChildren();page.textContent='No matching topics'
 for(const [name,text] of Object.entries(topics)){
 if(!(name+' '+(typeof text==='string'?text:'')).toLowerCase().includes(q.value.toLowerCase()))continue
 const b=btn(list,name,()=>{
 for(const x of list.children)x.classList.toggle('on',x===b)
 page.replaceChildren();const h=document.createElement('h2');h.textContent=name;page.append(h)
 if(typeof text==='function')text(page);else page.append(text)
 page.scrollTop=0
 })
 }
 list.firstChild?.click()
 };q.oninput()
}
function helpCenter(){
 const topics=Object.fromEntries(guide.trim().split(/\n\s*\n/).map(s=>[s.split('\n')[0],s.slice(s.indexOf('\n')+1)]))
 Object.assign(topics,{
 'Import LoRA and checkpoints':'In Model Studio choose Add LoRA or Checkpoints → Add Checkpoint. Select local .safetensors or import a LoRA folder. Library copies stay separate. Remove hides by identity until Restore hidden. Static compatibility does not grant runtime verification. Only the accepted AniThing checkpoint runs.',
 'Keyboard shortcuts':'Tab moves focus. Enter on a Gallery image opens the viewer. Arrow keys step through this page, F toggles fullscreen and Escape exits. Paste images in Transformation and Editing.',
 'Parameters':'Fixed seeds repeat the starting noise. Higher denoising allows greater change. Strength blends restoration or swap with the input. Higher CodeFormer fidelity favors identity. Original and Final can use a slider when sizes agree.',
 'Runtime requirements':'Windows x64, WebView2 and the configured Python environments are required. GPU generation uses CUDA. Close other diffusion servers. Never expose the local server to the network.',
 'Recovery':'Settings → Maintenance & Recovery creates a verified private backup of Gallery job images, JSON, index, theme and preferences. Keep originals and external models separately. Restore creates a new data folder alongside the ZIP. Only restore your own trusted archives. Use a clean app copy with its Studio data folders empty and the application closed.'
 })
 sections('Help & Guide',topics,true)
}
function creditsCenter(){
 sections('About',{Application:'NOVA Painter Studio 0.2 · Emerald Studio\nCrystal Garden · Local build\n\nWindows · Rust · Tao · Wry · WebView2 · Python',Contributors:'Ard · NOVA · Codex · Skydive\nTencent ARC and Xintao Wang · GFPGAN\nShangchen Zhou and contributors · CodeFormer',Dependencies:about,'Model authors':'Tencent AI Lab · IP-Adapter FaceID\nInsightFace · InSwapper and buffalo_l\nPrismML · Bonsai\nAniThing and user LoRA authors require provenance review.',Sources:about.split('\n').filter(s=>s.includes('/')).join('\n'),Licenses:'See NOTICE, Studio/notices and SOURCES_AND_LICENSES.md in Face and Registry. Code licenses and model terms are separate. No redistribution clearance.',Research:'Face models remain restricted. Research references and upstream product names do not imply endorsement.'})
}
function readableHistory(){
 if(!openDesk('History'))return
 if(!items.length)$('deskBody').textContent='No completed works yet'
 for(const i of items){
 const a=i.meta,r=document.createElement('div');r.className='historyRow row';$('deskBody').append(r)
 const im=new Image;im.src=i.thumb;im.width=60;r.append(im)
 const label=document.createElement('div');label.textContent=[a.operation,a.engine,a.created_at?.replace('T',' '),a.wall_seconds!=null?a.wall_seconds+' s':'—',a.status].join(' · ');r.append(label)
 btn(r,'Open',()=>{if(!busy)workspace(true);openViewer(i)})
 btn(r,'Settings',()=>{workspace(false);picked=i;restoreSettings()}).disabled=busy||a.engine==='face'
 btn(r,'Copy',()=>navigator.clipboard.writeText(JSON.stringify(a)).catch(()=>label.textContent='Clipboard unavailable'))
 }
 if(!busy&&prefs.retry)btn($('deskBody'),'Review failed Original job',()=>{workspace(false);const j=prefs.retry;choose(j.engine);$('prompt').value=j.prompt;$('negative').value=j.negative_prompt||'';$('size').value=[j.width,j.height].join(',');$('steps').value=j.steps;$('seedmode').value='fixed';$('seed').value=j.seed;seedUI();status('Review settings, then Generate a new job')})
}
function settingsCenter(){
 function select(p,key,values){
 const s=document.createElement('select');for(const v of values)s.add(new Option(v,v))
 s.value=prefs[key]||values[0];s.onchange=()=>{prefs[key]=s.value;persist()};p.append(s)
 }
 sections('Settings',{
 General:p=>{p.append('Local processing · No automatic uploads\n');btn(p,'Diagnostics',()=>pageLog(p))},
 Appearance:p=>btn(p,'Switch light / dark',()=>$('theme').click()),
 Generation:p=>{p.append('Startup engine　');select(p,'startup',['bonsai','indrema']);p.lastChild.id='defaultEngine';p.append('\nSeed mode　');select(p,'seedDefault',[...$('seedmode').options].map(x=>x.value))},
 'Models & Storage':'Model/Library · Registry/REGISTRY_CONFIG.json\nStudio/jobs · Studio/gallery\nStorage is relative to this copy. Back up before moving.',
 Performance:p=>{p.append('Restoration device　');select(p,'restoreDevice',['auto','cpu','cuda']);p.append('\nSwap uses CPU. Generation uses its validated low VRAM profile.')},
 Export:p=>{p.append('PNG · Batch copies go to Studio/gallery/exports\n');select(p,'exportAction',['Keep folder closed','Open after export'])},
 'Maintenance & Recovery':p=>{
 for(const k of ['backup','restore'])btn(p,k==='backup'?'Backup':'Restore separately',()=>send(k))
 btn(p,'Reset preferences',()=>{const b=btn(p,'Confirm reset',()=>{prefs={adapters:[],checkpoint:null};persist();updateRecipes();modelHint();b.remove()})})
 p.insertAdjacentHTML('beforeend','<p id=backupMessage></p>')
 }
 })
 function pageLog(p){p.append('\n'+(log||'No recent errors'))}
}
let draftRetry
$('go').addEventListener('click',()=>{draftRetry=null},true)
function manageEvent(d){
 if(d.event==='notice'&&$('backupMessage'))$('backupMessage').textContent=d.message
 if(d.event==='maintenance'){if($('backupMessage'))$('backupMessage').textContent=d.message;return true}
 if(d.event==='task_exit'&&draftRetry){if(d.code){prefs.retry=draftRetry;persist()}draftRetry=null}
 if(d.event==='preferences'||d.event==='capabilities')setTimeout(()=>{
 if(caps&&prefs.startup&&items.length>=0&&!busy&&!body.classList.contains('active'))choose(prefs.startup)
 if(prefs.seedDefault){$('seedmode').value=prefs.seedDefault;seedUI()}
 if(prefs.restoreDevice)$('fdevice').value=prefs.restoreDevice
 },200)
 return false
}
