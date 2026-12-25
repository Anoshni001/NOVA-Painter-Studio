const $=id=>document.getElementById(id), body=document.body
let caps,engine,mode,advanced=false,items=[],selected,variant='final',busy=true,start,log='',error='',zoom=1,x=0,y=0,fitting=true
const send=(action,data={})=>window.ipc.postMessage(JSON.stringify({action,...data}))
function btn(parent,text,fn,active=false){
 const b=document.createElement('button'); b.textContent=text;b.onclick=fn;b.classList.toggle('on',active);parent.append(b);return b
}
function modal(title,text){
 $('title').textContent=title;$('content').textContent=text;$('dialog').showModal()
}
$('close').onclick=()=>$('dialog').close()
function theme(light){body.classList.toggle('light',light);$('theme').textContent=light?'☾':'☼'}
$('theme').onclick=()=>{theme(!body.classList.contains('light'));send('theme',{light:body.classList.contains('light')})}
const about=`NOVA Painter Studio 0.2 · Emerald Studio · Ard / NOVA
Emerald Canvas · Editing / Enhancement / Transformation / Gallery
Real-ESRGAN · Xintao Wang and contributors · github.com/xinntao/Real-ESRGAN
Spandrel 0.4.2 · chaiNNer team · MIT · github.com/chaiNNer-org/spandrel
MobileSAM · github.com/ChaoningZhang/MobileSAM · ONNX by Acly
OpenCV · opencv.org
SQLite · Public domain · sqlite.org · Python sqlite3 / PSF · Local inference

Registry LoRA check includes AUTOMATIC1111 code · AGPL-3.0 · review open
PrismML · Bonsai Image Demo · Apache-2.0 (unverified)
Local 4B weights · registry records Apache-2.0; provenance and permissions unverified
github.com/PrismML-Eng/Bonsai-Image-Demo
Indrema · AUTOMATIC1111 · AGPL-3.0
github.com/AUTOMATIC1111/stable-diffusion-webui
ControlNet · GPL-3.0 · github.com/Mikubill/sd-webui-controlnet
IP-Adapter FaceID · Tencent AI Lab · Apache-2.0 code
github.com/tencent-ailab/IP-Adapter
FaceID runtime acknowledgment: h94 and contributors; OpenAI CLIP and OpenCLIP.
External runtime dependencies include torchvision, NumPy, Transformers, Hugging Face, safetensors, xFormers and NVIDIA CUDA; their own notices apply.
InsightFace / InSwapper · MIT code · github.com/deepinsight/insightface
Face restoration: GFPGAN - Tencent ARC, Xintao Wang and contributors - github.com/TencentARC/GFPGAN
CodeFormer - Shangchen Zhou and contributors - github.com/sczhou/CodeFormer
facexlib - Xintao Wang and contributors - github.com/xinntao/facexlib
P19 uses restoration and swap adapters. ReActor is an external local runtime path (Gourieff/ReActor), not a bundled application.
Model and runtime provenance and redistribution permissions remain open; no redistribution rights are claimed.
Treat pretrained face models and FaceID as research-only. Verify separate model permissions before any commercial use. AniThing V3 checkpoint terms unverified.

Python · PSF · python.org
PyTorch · BSD-3-Clause · pytorch.org
Pillow · HPND · python-pillow.org
ONNX Runtime · MIT · onnxruntime.ai
Rust · rust-lang.org · MIT / Apache-2.0
Tao & Wry · github.com/tauri-apps · MIT / Apache-2.0
serde_json · github.com/serde-rs/json · MIT / Apache-2.0
WebView2 · Microsoft terms · developer.microsoft.com/microsoft-edge/webview2`
function historyView(){
 modal('Recent history', '')
 items.forEach(i=>btn($('content'),i.meta.job_id+'   '+i.meta.engine+' · '+i.meta.mode,()=>{$('dialog').close();workspace(false);select(i)}).style.display='block')
}
const actions=[
 ['☰','Collapse',()=>body.classList.toggle('fold')],
 ['✧','Generate',()=>{workspace(false);$('prompt').focus()}],['▧','Gallery',()=>workspace(true)],['⇄','Transformation',()=>transformView()],['◩','Editing',()=>editView()],['◈','Enhancement',()=>upView()],['◎','Face Studio',()=>openExtra('face','Face Studio')],['◴','History',readableHistory],['▤','Queue · Later'],['◇','Model Studio',()=>openModels()],
 ['⚙','Settings',settingsCenter],
['?','Help & Guide',helpCenter],
 ['ⓘ','About',creditsCenter]]
const groups={'Creation':['Generate','Transformation','Editing','Enhancement','Face Studio'],'Library':['Gallery','History'],'Management':['Model Studio','Settings'],'Information':['Help & Guide','About']}
const ordered=['Collapse',...Object.values(groups).flat()]
ordered.map(n=>actions.find(x=>x[1]===n)).forEach(([icon,name,fn])=>{
 for(const [label,names] of Object.entries(groups))if(name===names[0])$('nav').insertAdjacentHTML('beforeend','<div class="group">'+label+'</div>')
 const b=btn($('nav'),'',fn,name==='Generate');b.innerHTML='<i>'+icon+'</i><span>'+name+'</span>';b.disabled=!fn;b.title=name;b.id='nav-'+name;b.setAttribute('aria-label',name)})
$('nav').insertAdjacentHTML('beforeend','<div id=recent><hr><b>◴　Recent Jobs</b><p id=jobs></p></div>')
function choose(e,m='original'){
 engine=e;mode=m;const c=caps[e]
 $('engines').replaceChildren();$('modes').replaceChildren()
 for(const key in caps)btn($('engines'),'',()=>choose(key),key===e).innerHTML=key==='bonsai'?'<em>♣</em>Bonsai Image<small>4B · Low VRAM</small>':'<em style="color:#79b4d8">◢</em>Indrema<small>SD 1.5 · Euler</small>'
 for(const k of c.modes)btn($('modes'),({original:'Original',fast:'Fast',faceid:'FaceID',hybrid:'Hybrid'})[k],()=>{const s=$('size').value;choose(e,k);if([...$('size').options].some(o=>o.value===s))$('size').value=s},k===mode)
 $('size').replaceChildren(...(c.resolution_by_mode?.[m]||c.resolutions).map(r=>new Option(r.join(' × '),r.join(','))))
 $('steps').replaceChildren(...c.steps.map(n=>new Option(n,n)))
 $('steps').value=c.default_steps;$('steps').disabled=c.steps.length===1
 $('reference').hidden=m==='original';$('neg').hidden=!advanced||e!=='indrema'
 $('settings').textContent=e==='indrema'?'Euler · CFG 5.5 · Automatic server':'P07 · Separate GPU worker'
 modelHint();$('hint').textContent=m==='original'?'No face reference required.':'Choose a reference portrait · up to 15 MiB'
}
$('advanced').onclick=()=>{advanced=!advanced;$('advanced').textContent=advanced?'Simple':'Advanced';$('extra').hidden=!advanced;$('neg').hidden=!advanced||engine!=='indrema'}
const validSeed=n=>Number.isInteger(n)&&n>=0&&n<=4294967295
const randomSeed=()=>crypto.getRandomValues(new Uint32Array(1))[0]
let lastSeed=null,pendingSeed=null
function seedUI(){
 const m=$('seedmode').value
 $('fixedseed').hidden=m!=='fixed'
 $('seedhint').textContent=m==='random'?'New seed for every generation':m==='reuse'?(validSeed(lastSeed)?'Last successful seed: '+lastSeed:'No previous successful seed available'):'Use an integer from 0 to 4294967295'
}
$('seedmode').onchange=seedUI
$('random').onclick=()=>$('seed').value=randomSeed()
$('useseed').onclick=()=>{if(validSeed(selected?.meta.seed)){$('seedmode').value='fixed';$('seed').value=selected.meta.seed;seedUI();status('Seed copied to Fixed Seed')}}
seedUI()
function status(s){if(transforming())transformStatus(s);$('state').textContent=s;$('state').title=s}
function lock(v){busy=v;transformLock(v);$('go').disabled=v||!caps;body.classList.toggle('active',v);jobNavigation(v)}
$('go').onclick=async()=>{
 if(busy)return
 const prompt=$('prompt').value.trim(),[width,height]=$('size').value.split(',').map(Number)
 if(!prompt){$('prompt').focus();return status('Enter a prompt')}
 const sm=$('seedmode').value,seed=sm==='random'?(engine==='indrema'&&activeAds().length?randomSeed()>>>1:randomSeed()):sm==='reuse'?lastSeed:$('seed').valueAsNumber
 if(!validSeed(seed))return status(sm==='reuse'?'No previous successful seed available':'Seed must be an integer from 0 to 4294967295')
 const job={engine,mode,prompt,width,height,seed,steps:+$('steps').value}
 if(!$('neg').hidden&&$('negative').value.trim())job.negative_prompt=$('negative').value
 const f=$('file').files[0]
 if(mode!=='original'&&(!f||f.size>15*1024**2))return status('Choose a reference up to 15 MiB')
 lock(true);error='';start=Date.now();beginActivity(job);status('Preparing')
 try{
 if(mode!=='original')job.reference_data=await new Promise((ok,fail)=>{const r=new FileReader;r.onload=()=>ok(r.result.split(',')[1]);r.onerror=()=>fail(r.error);r.readAsDataURL(f)})
 if(engine==='indrema'&&activeAds().length){prepareModel(job);activeRun.bar.stop.hidden=true;activeRun.model=true}
 if(mode==='original')draftRetry=job;pendingSeed=seed;send('generate',{job})
 }catch(e){pendingSeed=null;endActivity();lock(false);status(String(e));start=null}
}

$('logs').onclick=()=>modal('Diagnostics',log)
function asset(action){if(selected)send(action,{key:selected.key,variant})}
function select(i,v='final'){
 $('raw').disabled=!comparable(i.meta)
 selected=i;variant=v==='final'||!comparable(i.meta)?'final':sourceVariant(i.meta)
 singlePreview()
 const a=i.meta
 $('useseed').disabled=!validSeed(a.seed)
 $('meta').textContent=isUp(a)?upSummary(a):a.engine==='face'?a.width+' × '+a.height+'　|　Face Studio · '+a.mode:a.width+' × '+a.height+'　|　'+i.steps+' steps　|　Seed '+a.seed+'　|　'+a.engine+' · '+a.mode
 $('meta').title=$('meta').textContent
 for(const b of $('strip').children)b.classList.toggle('on',b.title===a.job_id)
 $('picture').hidden=true;$('empty').hidden=false;$('empty').textContent='Loading…';asset('show')
}
$('info').onclick=()=>selected&&modal('Image metadata',isUp(selected.meta)?JSON.stringify(upDetails(selected.meta),null,2):selected.prompt+'\n\n'+JSON.stringify({...selected.meta,steps:selected.steps},null,2))
for(const id of ['save','open'])$(id).onclick=()=>asset(id)
for(const id of ['raw','final'])$(id).onclick=()=>selected&&select(selected,id)
const pic=$('picture'),stage=$('stage')
function paint(){pic.style.transform='translate(-50%,-50%) translate('+x+'px,'+y+'px) scale('+zoom+')'}
function fit(){if(!pic.naturalWidth)return;fitting=true;x=y=0;zoom=Math.min(stage.clientWidth/pic.naturalWidth,stage.clientHeight/pic.naturalHeight);paint()}
pic.onload=()=>{pic.hidden=false;$('empty').hidden=true;fit()}
new ResizeObserver(()=>{if(fitting)fit()}).observe(stage)
function scale(z){fitting=false;zoom=Math.min(12,Math.max(.05,z));paint()}
$('fit').onclick=fit;$('actual').onclick=()=>{x=y=0;scale(1/devicePixelRatio)}
$('minus').onclick=()=>scale(zoom/1.2);$('plus').onclick=()=>scale(zoom*1.2)
stage.onwheel=e=>{e.preventDefault();scale(zoom*(e.deltaY>0?.88:1.14))}
stage.onpointerdown=e=>stage.setPointerCapture(e.pointerId)
stage.onpointermove=e=>{if(stage.hasPointerCapture(e.pointerId)){fitting=false;x+=e.movementX;y+=e.movementY;paint()}}
$('full').onclick=()=>{body.classList.toggle('full');send('fullscreen')}
document.onkeydown=e=>{
 if(ownerTab&&body.dataset.reading||$('dialog').open||browsing()||body.classList.contains('extra'))return
 if(upVisible()){if(e.ctrlKey&&e.key==='Enter')$('uapply').click();return}
 if(editing()){editKeys(e);return}
 if(transforming()){if(e.ctrlKey&&e.key==='Enter')$('trun').click();return}
 if(e.key==='F11'||e.key==='Escape'&&body.classList.contains('full')){e.preventDefault();$('full').click()}
 if(e.ctrlKey&&e.key==='Enter')$('go').click()
}
window.receive=d=>{
 const ev=d.event
 if(manageEvent(d)||viewerEvent(d)||extraEvent(d))return
 activityEvent(d)
 if(upEvent(d))return
 if(editEvent(d))return
 if(ev==='show'&&onPairImage(d))return
 if(ev==='notice'&&comparison){singlePreview();genPair.available(false)}
 if(ev==='browse')return workspace(true)
 if(transformEvent(d)||galleryEvent(d))return
 if(!['list','images','show','system'].includes(ev)){
 log=(log+JSON.stringify(d)+'\n').slice(-18000)
 if($('title').textContent==='Diagnostics')$('content').textContent=log
 }
 switch(ev){case 'light':theme(true);break
 case 'system':$('gpu').hidden=$('disk').hidden=false;$('gpu').textContent=d.gpu;$('disk').textContent=d.free+' GiB free';break
 case 'capabilities':{const first=!caps;caps=d.engines;if(first){setupTransform();choose('bonsai')}}$('api').textContent='API '+d.api_version;break
 case 'list':
 items=d.items;if(lastSeed===null&&items.some(i=>validSeed(i.meta.seed))){lastSeed=items.find(i=>validSeed(i.meta.seed)).meta.seed;seedUI()}$('strip').replaceChildren();$('jobs').replaceChildren();$('count').textContent=items.length+' items'
 items.forEach((i,n)=>{
 const img=new Image;img.src=i.thumb;const b=btn($('strip'),'',()=>select(i));b.append(img);b.title=i.meta.job_id
 if(n<5){const j=btn($('jobs'),'',()=>select(i));const s=document.createElement('span');s.textContent=i.meta.engine+' · '+i.meta.mode;j.append(img.cloneNode(),s)}
 });if(items.length)select(items[0]);else{selected=null;singlePreview();pic.hidden=true;pic.removeAttribute('src');$('meta').textContent='';$('empty').hidden=false;$('empty').textContent='No completed jobs'}break
 case 'show':if(d.key===selected?.key&&variant===d.variant)pic.src=d.url;break
 case 'phase':status(({server_start:'Loading engine',server_stop:'Stopping server',bonsai_generation:'Bonsai generation',indrema_generation:'Indrema generation',face_processing:'Face processing',saving:'Saving'})[d.phase]||d.phase+' '+d.status);break
 case 'notice':status(d.message);break
 case 'studio_error':case 'job_failed':error=d.error||'See diagnostics';status(error);break
 case 'task_exit':
 const localStop=/local stop/i.test(error)
 if(start&&d.code===0&&validSeed(pendingSeed)){lastSeed=pendingSeed;seedUI()}pendingSeed=null;
 lock(false);status(d.code?(localStop?'Stopped':'Failed · '+error):start?'Completed':'Ready')
 if(start){send('list');send('system')}
 start=null;break
 }
}
/*GALLERY*/
if(innerWidth<1120)body.classList.add('fold')
send('init');send('capabilities');send('list');send('system')




const guide = `
GETTING STARTED
Choose Generate, then an available engine and face-consistency mode. Enter a prompt; Advanced exposes additional controls. Select a resolution, steps and seed when available. Generate runs locally; the status and Diagnostics show progress or errors.

ENGINE & GENERATE
Bonsai uses its native model; Indrema uses SD 1.5. Choose the available mode and reference image if requested. Advanced offers a negative prompt. A fixed seed helps repeat settings.

GALLERY
Search by prompt or job ID, filter and select an item. View Final or Original and use Compare, Transform, Edit, Enhance, Open Folder or Export Copy when available.

TRANSFORMATION
Open a PNG or JPEG up to 15 MiB or choose Gallery. Set prompt, resolution, denoising and seed, then Generate. Compare Before and After. Stop after current skips remaining presets.

INPAINTING & OUTPAINTING
Editing requires a 512 x 512 source for inpainting. Use Smart Select points or Manual Mask brush and eraser; refine the mask, enter a prompt and seed, then Inpaint.
D75 is the validated inpaint strength. Outpainting supports horizontal expansion; vertical expansion is unavailable.

ENHANCEMENT
Choose a source, available mode, model, scale and adjustments, then Apply. Local PNG/JPEG import is limited to 15 MiB and 25 MP; transparency is not supported.

FACE STUDIO
Select restoration, swap, FaceID or Hybrid. Supply the requested portrait and target where needed. Set offered options, then Apply. One clear face per image gives the best results.

MODEL STUDIO & ADDING MODELS
Refresh scans configured local roots. Review availability, compatibility, provenance and license. Select an Indrema checkpoint and adapters, then Use in Generate.
LoRA collection: C:/NOVA/MODELS/LoRA/SD15. Add compatible files you may use, then Refresh. See Registry/REGISTRY_CONFIG.json for roots. Static checks do not guarantee success.
Indrema Original supports two active adapters, FaceID one. Strength is -1 to 1; zero is inactive. LoRA requires 512 x 512 and 24 steps. Unverified combinations are session-only; Hyper-SD15 is disabled.

PERFORMANCE & TROUBLESHOOTING
Controls vary by mode. Processing time and memory depend on device, model and size; avoid concurrent workloads. If a job fails, check Diagnostics, input, available resources and compatibility.

OUTPUTS & BACKUP
Keep source images separately. Open Folder locates results; Save As or Export Copy makes a separate copy. Back up outputs, metadata, masks and settings elsewhere and verify copies before recovery. Close the app before recovery. Restore verified copies into a separate working copy first; keep existing data untouched. Re-establish external runtime and model paths, then reopen and check Gallery and settings. Gallery reconnects a unique job ID and matching digest after relocation. Inspect conflicting identities before relying on a restored collection.
`;


