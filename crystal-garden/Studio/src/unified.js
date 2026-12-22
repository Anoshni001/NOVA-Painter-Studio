let modelRows=[],prefs={adapters:[],checkpoint:null},scanning=false
let unRun=null,faceReady=false
function closeExtra(){
 body.classList.remove('extra')
 document.querySelectorAll('.extraPage').forEach(x=>x.hidden=true)
 document.querySelectorAll('nav button.on').forEach(x=>x.classList.remove('on'))
}
function openExtra(id,name){
 if(busy)return
 workspace(false);closeExtra();body.classList.add('extra');$(id).hidden=false
 document.querySelector('nav button[title="'+name+'"]').classList.add('on')
}
const fPair=compareCanvas($('fcanvas'),$('ffit'),['ffit','factual','fin','fout'].map($),true)
function fUI(){
 const m=$('fmode').value,gen=['faceid','hybrid'].includes(m),swap=m==='swap',restore=m==='restore'||swap&&$('fpost').checked
 for(const [id,on] of Object.entries({ftarget:swap,fprompt:gen,fneg:gen,fseed:gen,fstrength:swap||m==='hybrid',fpost:swap,fmodel:restore,fdevice:restore,frestore:restore,ffidelity:restore&&$('fmodel').value==='codeformer'}))$(id).parentElement.hidden=!on
 $('faceLora').parentElement.hidden=m!=='faceid';$('faceLora').disabled=!activeAds().length
 $('fslabel').textContent=m==='restore'?'Input portrait':'Reference portrait'
 $('fpolicy').textContent=(gen?'Indrema · 512 × 512 · Euler 24 · CFG 5.5. ':'')+(swap||m==='hybrid'?'InSwapper 128 · CPU. ':'')+'Original preserved. Opaque images only, up to 15 MiB and 24 MP.'
 $('frun').disabled=busy||!faceReady||swap&&!$('ftarget').files.length||gen&&!$('fprompt').value.trim()
 $('frun').textContent={restore:'Restore portrait',swap:'Swap faces',faceid:'Generate FaceID',hybrid:'Generate hybrid'}[m]
}
function encodeImage(f){
 return new Promise((ok,fail)=>{
  if(!f||f.size>15*1024**2)return fail(Error('Choose a portrait up to 15 MiB'))
  const reader=new FileReader;reader.onload=()=>ok(reader.result);reader.onerror=()=>fail(Error('Cannot read portrait'));reader.readAsDataURL(f)
 })
}
$('fpanel').oninput=fUI;$('fpanel').onchange=fUI
$('fgallery').onclick=()=>workspace(true)
for(const id of ['fsource','ftarget'])$(id).onchange=async()=>{
 faceReady=false;fUI();fPair.close();fPair.available(false)
 try{
 const file=$(id).files[0],data=await encodeImage(file)
 $('fpic').src=data;await $('fpic').decode();$('fempty').hidden=true;$('fpic').hidden=false
 faceReady=!!$('fsource').files.length;$('fstatus').textContent=file.name+' · '+$('fpic').naturalWidth+' × '+$('fpic').naturalHeight
 }catch(e){$('fstatus').textContent=e.message}
 fUI()
}
function beginExtra(kind){
 if(busy)return false
 unRun=kind;busy=true;start=Date.now();error='';body.classList.add('active')
 jobNavigation(true);$('go').disabled=true;$('fpanel').inert=true;$('fgallery').disabled=true
 $('fstatus').textContent='Preparing';fUI();return true
}
setInterval(()=>{if(unRun)$('ftime').textContent=clockText(Date.now()-start)},250)
function endExtra(){
 unRun=null;start=null;lock(false);$('nav').inert=false;$('fpanel').inert=false;$('fgallery').disabled=false;fUI()
}
$('frun').onclick=async()=>{
 for(const x of $('fpanel').querySelectorAll('input[type=number]'))if(!x.parentElement.hidden&&(!x.value||!x.reportValidity()))return
 if(!beginExtra('face'))return
 try{
 const mode=$('fmode').value
 const job={operation:'face_studio',mode,engine:'face',prompt:$('fprompt').value.trim(),negative:$('fneg').value,seed:+$('fseed').value,device:$('fdevice').value,model:$('fmodel').value,strength:+$('fstrength').value,restore_strength:+$('frestore').value,fidelity:+$('ffidelity').value,post:$('fpost').checked,source:(await encodeImage($('fsource').files[0])).split(',')[1]}
 if(mode==='faceid'&&$('faceLora').checked&&activeAds().length)prepareModel(job)
 if(mode==='swap')job.target=(await encodeImage($('ftarget').files[0])).split(',')[1]
 send('generate',{job})
 }catch(e){$('fstatus').textContent=e.message;endExtra()}
}
function extraEvent(d){
 if(modelEvent(d))return true
 if(!unRun)return false
 if(d.event==='phase')$('fstatus').textContent=d.phase
 if(d.event==='unified_done'){
 $('fstatus').textContent='Saved to Gallery · '+d.wall+' s'
 if(d.raw)fPair.show(d.raw,d.final,['Original','Final'],'side')
 send('list');send('system');return true
 }
 if(d.event==='studio_error'||d.event==='notice')$('fstatus').textContent=d.error||d.message
 if(d.event==='task_exit'){endExtra();return true}
 return ['phase','studio_error'].includes(d.event)
}
fUI()

function activeAds(){return prefs.adapters.filter(a=>a.enabled&&a.strength!==0)}
function modelHint(){
 if(engine==='indrema')$('settings').textContent='Euler · CFG 5.5'+(activeAds().length?' · '+activeAds().length+' LoRA':' · Automatic server')
}
function prepareModel(job){
 if(!['original','faceid'].includes(job.mode))throw Error('Choose Original or FaceID, or disable LoRA in Model Studio')
 if(job.seed>2147483647)throw Error('Model Studio seed limit is 2147483647')
 if(job.width&&job.width!==512||job.height&&job.height!==512||job.steps&&job.steps!==24)throw Error('LoRA requires 512 × 512 and 24 steps')
 if(activeAds().length>(job.mode==='faceid'?1:2))throw Error('Too many active LoRA for this mode')
 Object.assign(job,{operation:'model_studio',engine:'indrema',width:512,height:512,steps:24,checkpoint:prefs.checkpoint,adapters:activeAds(),experimental:$('experimental').checked})
}
function modelSummary(){
 const active=activeAds()
 $('mactive').replaceChildren()
 for(const a of active){
 const x=modelRows.find(x=>x.id===a.id&&x.availability==='AVAILABLE')
 btn($('mactive'),(x?.display_name||'Missing · '+a.id.slice(7,15))+' × '+a.strength+'　×',()=>{a.enabled=false;drawModels();saveModels()})
 }
 if(!active.length)$('mactive').textContent='Off · No active adapters'
 $('muse').disabled=!prefs.checkpoint||active.length>2
 modelHint();fUI()
}
function saveModels(){send('preferences',{settings:prefs});modelSummary()}
let category='LoRA'
for(const n of ['Checkpoints','LoRA','Face Models','Upscalers','Smart Mask'])btn($('categories'),n,()=>{category=n;drawModels()})
$('addLo').onclick=()=>{$('importer').showModal()}
$('iCancel').onclick=()=>$('importer').close()
for(const id of ['ifile','idir'])$(id).onclick=()=>{$('importer').close();openModels(id==='idir'?'FOLDER':category==='LoRA'?'LORA':'CHECKPOINT')}
$('openModelsFolder').onclick=()=>send('model_folder')
$('searchModels').oninput=$('mfilter').onchange=()=>drawModels()
$('unhide').onclick=()=>{prefs.hidden=[];saveModels();drawModels()}
$('clearCombo').onclick=()=>{prefs.adapters=[];saveModels();drawModels()}
$('saveCombo').onclick=()=>{
 const name=$('presetName').value.trim()
 if(!name||prefs.combos.some(c=>c.name===name))return $('mstatus').textContent='Enter a unique preset name'
 prefs.combos.push({name,items:structuredClone(prefs.adapters)});saveModels();drawModels();$('combinations').value=name
}
$('loadCombo').onclick=()=>{
 const c=prefs.combos.find(c=>c.name===$('combinations').value)
 if(c){prefs.adapters=structuredClone(c.items.filter(x=>!prefs.hidden.includes(x.id)));drawModels();saveModels()}
}
function drawModels(){
 prefs.hidden??=[];prefs.combos??=[]
 $('combinations').replaceChildren(...prefs.combos.map(c=>new Option(c.name,c.name)))
 for(const b of $('categories').children)b.classList.toggle('on',b.textContent===category)
 $('addLo').hidden=!['LoRA','Checkpoints'].includes(category)
 $('idir').hidden=category!=='LoRA'
 $('importTitle').textContent=$('addLo').textContent=category==='LoRA'?'Add LoRA':'Add Checkpoint'
 const select=$('checkpoint');select.replaceChildren()
 const cps=modelRows.filter(x=>x.model_type==='CHECKPOINT')
 const cp=cps.find(x=>x.verified)
 for(const x of cps){
 const opt=new Option(x.display_name+' · '+x.family,x.id);opt.disabled=!x.verified;select.add(opt)
 }
 select.value=prefs.checkpoint=cp?.id||''
 $('cpinfo').textContent=cps.map(x=>[x.relative_path,x.availability,x.verified?'Runtime verified':'Unavailable · '+x.status,x.id].join(' · ')).join('\n')||'No local checkpoints'
 const brief=$('cpbrief');brief.replaceChildren()
 if(cp){
   const code=document.createElement('code');code.textContent=cp.id;code.title=cp.id
   const note=document.createElement('small');note.textContent=cp.relative_path+' · '+cp.availability+' · Runtime verified'
   brief.append(note,code)
 }else brief.textContent=$('cpinfo').textContent
 const list=$('catalog');list.replaceChildren()
 const title=document.createElement('b');title.textContent='LoRA library　 /　 Strength　 /　 Trigger words';list.append(title)
 if(category!=='LoRA'){
 list.textContent=category==='Checkpoints'?$('cpinfo').textContent:({'Face Models':'GFPGAN v1.4 · CodeFormer · InSwapper 128 · IP-Adapter FaceID Plus V2',Upscalers:'Real-ESRGAN · Lanczos','Smart Mask':'MobileSAM · CPU'})[category]+' · Managed externally'
 modelSummary();return
 }
 for(const x of modelRows.filter(x=>x.model_type==='LORA'&&!prefs.hidden.includes(x.id)&&x.display_name.toLowerCase().includes($('searchModels').value.toLowerCase())&&(!$('mfilter').value||x.status===$('mfilter').value))){
 const el=document.createElement('div');el.className='adapter';el.dataset.name=x.display_name
 el.innerHTML='<div><label><input type=checkbox> </label><details><summary></summary><small></small></details></div><input type=number aria-label="Strength" min="-1" max="1" step="any"><input aria-label="Trigger words" placeholder="Words, separated by commas">'
 const [on,v,t]=el.querySelectorAll('input')
 let a=prefs.adapters.find(y=>y.id===x.id)
 if(!a)a={id:x.id,enabled:false,strength:.5,trigger_words:Array.isArray(x.trigger_words)?x.trigger_words:[]}
 el.querySelector('label').append(x.display_name||x.relative_path||'Unreadable')
 el.querySelector('summary').textContent=[x.family,x.availability==='AVAILABLE'?x.status:x.availability,x.specialized?'Reserved':x.duplicate_of?'Duplicate':''].filter(Boolean).join(' · ').replaceAll('_',' ')
 el.querySelector('small').textContent=[x.relative_path,x.id,x.author,x.license,x.provenance_status].join(' · ')
 on.checked=a.enabled&&!x.duplicate_of;v.value=a.strength;t.value=a.trigger_words.join(', ')
 on.disabled=v.disabled=t.disabled=!!(x.duplicate_of||x.specialized||!x.selectable||x.availability!=='AVAILABLE')
 on.onchange=v.onchange=t.onchange=()=>{
 if(v.value===''||!v.reportValidity()){v.value=a.strength;on.checked=a.enabled;return}
 if(!prefs.adapters.includes(a))prefs.adapters.push(a)
 Object.assign(a,{enabled:on.checked,strength:+v.value,trigger_words:t.value.split(',').map(s=>s.trim()).filter(Boolean)})
 saveModels()
 }
 const slide=document.createElement('input');slide.type='range';slide.min=-1;slide.max=1;slide.step=.05;slide.value=v.value;slide.disabled=v.disabled;slide.ariaLabel='Strength'
 slide.oninput=()=>{v.value=slide.value;v.onchange()};v.addEventListener('change',()=>slide.value=v.value)
 el.append(slide)
 btn(el,'Reset',()=>{v.value=slide.value=.5;v.onchange()}).disabled=v.disabled
 btn(el,'Remove from Library',()=>{prefs.hidden.push(x.id);prefs.adapters=prefs.adapters.filter(r=>r.id!==x.id);drawModels();saveModels()})
 const tile=document.createElement('span')
 tile.className='crystalTile';tile.title='LoRA · decorative identifier'
 tile.setAttribute('aria-hidden','true')
 tile.style.setProperty('--tint',parseInt(x.id?.slice(7,9),16)%220-65+'deg')
 tile.innerHTML='<svg viewBox="0 0 64 70"><path fill="#dcfff6" d="M31 3 49 26 43 49 30 66 13 32Z"/><path fill="#00c7a0" d="M31 4 29 32 14 32Z"/><path fill="#006852" d="M30 33 48 26 42 48 30 64Z"/><path fill="#27f9d7" d="M31 4 48 25 30 32Z"/><path fill="#069999" d="M14 33 29 33 30 64Z"/><path fill="#8fffc4" d="M7 36 17 42 24 61 9 53ZM56 29 56 50 39 63 48 40Z"/><path fill="#fff" d="M16 8 18 14 24 16 18 18 16 24 14 18 8 16 14 14Z"/></svg>'
 el.prepend(tile);el.classList.toggle('verified',x.status==='RUNTIME_VERIFIED'&&x.availability==='AVAILABLE'&&!x.duplicate_of)
 list.append(el)
 }
 modelSummary()
}
let registryReady=false
function openModels(add=null,refresh=false){
 if(busy||scanning)return
 openExtra('models','Model Studio')
 if(registryReady&&!add&&!refresh)return
 scanning=true;registryReady=false;beginExtra('scan')
 $('models').querySelector('.collection').inert=true
 $('mfooter').inert=$('mscan').disabled=true
 $('mstatus').textContent='Reading local registry';$('mpanel').inert=$('catalog').inert=true
 send('generate',{job:{operation:'model_scan',engine:'models',add:typeof add==='string'?add:null}})
}
$('mscan').onclick=()=>openModels(null,true)
$('muse').onclick=()=>{saveModels();workspace(false);choose('indrema')}
function modelEvent(d){
 if(d.event==='preferences'){
 if(Array.isArray(d.settings?.adapters)&&d.settings.adapters.every(a=>a&&Array.isArray(a.trigger_words)&&Number.isFinite(a.strength)))prefs=d.settings;updateRecipes()
 modelHint();fUI();return true
 }
 if(!scanning)return false
 if(d.event==='model_rows'){modelRows=d.rows;registryReady=true;prefs.names=Object.fromEntries(modelRows.map(r=>[r.id,r.display_name]));drawModels();$('mstatus').textContent=d.imports?JSON.stringify(d.imports):modelRows.filter(x=>x.model_type==='LORA').length+' adapters discovered';return true}
 if(d.event==='phase')$('mstatus').textContent=d.phase
 if(d.event==='studio_error'||d.event==='notice')$('mstatus').textContent=d.error||d.message
 if(d.event==='task_exit'){scanning=false
 if(d.code||!registryReady){registryReady=false;$('mstatus').textContent='Scan failed · Refresh to retry'}
 $('models').querySelector('.collection').inert=false
 $('mfooter').inert=!registryReady;$('mscan').disabled=false
 endExtra();$('mpanel').inert=$('catalog').inert=false;return true}
 return ['phase','studio_error'].includes(d.event)
}
send('preferences')


