const editing=()=>body.classList.contains('editing')
const editingJob=a=>['inpainting','outpainting'].includes(a?.operation)
const operationName=a=>a.operation==='outpainting'?(a.method==='emerald_mk2'?'Emerald MK2':'Emerald Fast'):
 ({txt2img:'Generate',img2img:'Img2Img',inpainting:'Inpainting'})[a.operation]||'Generate'
const ed={mode:'smart',method:'emerald_fast',tool:'include',points:[],epoch:0,id:0,pending:null,fit:true,z:1,x:0,y:0,pan:false,ready:false,smart:false}
const surface=$('esurface'),raster=$('eraster'),ctx=raster.getContext('2d'),tint=document.createElement('canvas')
const editPair=compareCanvas(surface,$('escale'),['efit','eone','eplus','eminus'].map($),true)
activityBars.push(activityPanel(surface))
editPair.buttons.before.title='Before · unmodified input'
editPair.buttons.after.title='After · generated result'
editPair.onchoose=k=>{if(ed.after){$('ecanvas').classList.remove('on');editPair.choose(k)}}
$('ecanvas').onclick=()=>{editPair.view.hidden=true;$('ecanvas').classList.add('on');Object.values(editPair.buttons).forEach(b=>b.classList.remove('on'));editDraw()}
function editView(){
 if(!editing()){workspace(false);body.classList.add('editing')}
 $('nav').children[1].classList.remove('on');$('nav').children[4].classList.add('on')
 editUI();editDraw()
}
function leaveEdit(){
 body.classList.remove('editing');$('nav').children[4].classList.remove('on')
}
function editMsg(s,warn=false){$('estatus').textContent=s;$('estatus').classList.toggle('warn',warn)}
function editFail(e){editMsg(e.message||String(e),true);editUI()}
function editKeys(e){
 if(e.key==='F11'||e.key==='Escape'&&body.classList.contains('efull')){e.preventDefault();$('efull').click()}
 if(e.ctrlKey&&e.key==='Enter')$('erun').click()
}
function editResetResult(){
 ed.after=ed.result=null;editPair.close();editPair.available(false);$('ecanvas').classList.add('on')
 $('esave').disabled=$('efolder').disabled=true
}
function editUI(){
 const out=ed.mode==='out',mk=ed.method==='emerald_mk2',s=ed.state,locked=!!(busy||ed.pending||ed.loading||ed.running)
 const profile=out?ed.ops?.outpainting?.methods[ed.method]?.settings:ed.ops?.inpainting?.settings
 $('efields').inert=!!(busy||ed.running||ed.loading)
 $('eopen').disabled=$('egallery').disabled=busy||!!ed.running
 $('emask').hidden=out;$('eexpansion').hidden=!out
 $('esmart').disabled=!ed.smart
 $('esmart').title=ed.smart?'Select with MobileSAM on CPU':'MobileSAM unavailable · Manual Mask is available'
 $('emk2').disabled=!ed.mk
 for(const k of ['smart','manual','out','fast','mk2','include','exclude','brush','erase','pan','invert']){
  const b=$('e'+k)
  b.classList.toggle('on',k===ed.mode||k==='pan'&&ed.pan||k==='invert'&&!!s?.settings.invert||!out&&!ed.pan&&k===ed.tool||out&&k===(mk?'mk2':'fast'))
 }
 $('ebrsize').hidden=ed.mode!=='manual'
 for(const k of ['include','exclude','brush','erase','import','export','clear','undo','redo','invert']){
  $('e'+k).disabled=locked||!s||(['include','exclude'].includes(k)&&!ed.smart)||(k==='undo'&&!s.undo)||(k==='redo'&&!s.redo)
 }
 for(const n of ['expand','shrink','feather'])$('e'+n).disabled=locked||!s
 $('eprofile').textContent=profile?'Indrema Original · '+profile.steps+' steps · '+profile.sampler_name+' · CFG '+profile.cfg_scale+' · Mask blur '+(profile.mask_blur??profile.script_args[2])+' px'+(out?'':' · Padding 32 px · D75 only'):'Profile unavailable'
 $('estrength').textContent=profile?.denoising_strength.toFixed(2)||'—';$('epresets').hidden=out
 $('emethodnote').textContent=mk?'Native multi-pass · longer processing time.':'Edge padding · 32 px overlap on each side.'
 $('erun').textContent='✧　'+(out?(mk?'Outpaint · MK2':'Outpaint · Fast'):'Inpaint · D75')
 $('erun').disabled=locked||!ed.ready||!profile||!s||ed.w!==512||ed.h!==512||(!out&&!s.nonzero)||(out&&mk&&!ed.mk)
 $('edims').textContent=s?ed.w+' × '+ed.h+(out?'  →  '+(ed.w+256)+' × '+ed.h:'   ·   '+(100*s.nonzero/(ed.w*ed.h)).toFixed(1)+'% selected'):'Indrema · Original'
 raster.style.cursor=ed.pan||out?'grab':'crosshair'
 const sm=$('eseedmode').value
 $('eseed').hidden=sm!=='fixed'
 const seed=sm==='metadata'?ed.seed:lastSeed
 $('eseedhint').textContent=sm==='random'?'New seed for each image':sm==='fixed'?'0 – 4294967295':validSeed(seed)?'Seed · '+seed:'Seed unavailable'
}
function editMode(m,tool){
 ed.mode=m;ed.tool=tool||(m==='manual'?'brush':'include');ed.pan=false
 $('ecanvas').click();editUI();editDraw()
}
for(const m of ['manual','smart','out'])$('e'+m).onclick=()=>editMode(m)
for(const t of ['include','exclude','brush','erase'])$('e'+t).onclick=()=>editMode(['include','exclude'].includes(t)?'smart':'manual',t)
for(const m of ['fast','mk2'])$('e'+m).onclick=()=>{ed.method='emerald_'+m;editMode('out')}
$('eseedmode').onchange=editUI
function editDraw(){
 if(!editing()||!surface.clientWidth)return
 const w=surface.clientWidth,h=surface.clientHeight,d=devicePixelRatio
 raster.width=Math.round(w*d);raster.height=Math.round(h*d)
 ctx.setTransform(d,0,0,d,0,0)
 $('eempty').hidden=!!ed.img
 if(!ed.img)return
 const out=ed.mode==='out',pad=out?128:0
 if(ed.fit){ed.x=ed.y=0;ed.z=Math.min((w-16)/(ed.w+2*pad),(h-16)/ed.h)}
 const z=ed.z,l=(w-ed.w*z)/2+ed.x,t=(h-ed.h*z)/2+ed.y
 ed.left=l;ed.top=t
 $('escale').textContent=Math.round(z*d*100)+'%'
 ctx.save();ctx.translate(l,t);ctx.scale(z,z);ctx.imageSmoothingEnabled=z*d<3
 ctx.drawImage(ed.img,0,0)
 if(out){
  for(const x0 of [-128,ed.w]){
   ctx.fillStyle='#09976e40';ctx.fillRect(x0,0,128,ed.h)
   ctx.strokeStyle='#33c999';ctx.lineWidth=1/z;ctx.strokeRect(x0,0,128,ed.h)
   ctx.font='600 '+Math.min(21,13/z)+'px Segoe UI';ctx.fillStyle=getComputedStyle(body).getPropertyValue('--fg');ctx.textAlign='center';ctx.fillText('+128 px',x0+64,ed.h/2)
  }
  if(ed.method==='emerald_fast'){ctx.fillStyle='#16c49240';for(const x0 of [0,ed.w-32])ctx.fillRect(x0,0,32,ed.h)}
 }else{
  ctx.globalAlpha=+$('ealpha').value/100;ctx.drawImage(tint,0,0)
  if(ed.stroke&&!ed.stroke.pan){
   const a=ed.stroke.points
   ctx.lineWidth=2*+$('eradius').value;ctx.lineCap=ctx.lineJoin='round';ctx.strokeStyle=ed.tool==='brush'?'#00e197':'#ff9855'
   ctx.beginPath();for(const pt of a)ctx.lineTo(...pt);ctx.stroke()
  }
 }
 ctx.restore()
 if(!out&&ed.mode==='smart')for(const [x,y,v] of ed.points){
  const a=l+(x+.5)*z,b=t+(y+.5)*z
  ctx.beginPath();ctx.arc(a,b,8,0,Math.PI*2);ctx.fillStyle=v?'#007e54':'#bb343b';ctx.fill();ctx.lineWidth=1.5;ctx.strokeStyle='white';ctx.stroke()
  ctx.fillStyle='white';ctx.font='bold 15px Segoe UI';ctx.textAlign='center';ctx.fillText(v?'+':'−',a,b+5)
 }
}
function editPoint(e){
 const r=raster.getBoundingClientRect()
 return [Math.floor((e.clientX-r.left-ed.left)/ed.z),Math.floor((e.clientY-r.top-ed.top)/ed.z)]
}
function editScale(z){ed.fit=false;ed.z=Math.max(.01,Math.min(z,24));editDraw()}
$('efit').onclick=()=>{ed.fit=true;editDraw()}
$('eone').onclick=()=>{ed.x=ed.y=0;editScale(1/devicePixelRatio)}
$('eplus').onclick=()=>editScale(ed.z*1.25)
$('eminus').onclick=()=>editScale(ed.z/1.25)
$('epan').onclick=()=>{ed.pan=!ed.pan;editUI()}
$('efull').onclick=()=>{body.classList.toggle('efull');send('fullscreen')}
raster.onwheel=e=>{e.preventDefault();editScale(ed.z*(e.deltaY>0?.85:1/.85))}
new ResizeObserver(editDraw).observe(surface)
raster.onpointerdown=e=>{
 if(!ed.state||ed.stroke||ed.pending||ed.loading||busy||ed.running)return
 const [x,y]=editPoint(e),pan=ed.pan||e.button===1||ed.mode==='out'
 if(!pan&&(x<0||y<0||x>=ed.w||y>=ed.h))return
 if(!pan&&ed.mode==='smart'){editSelect([x,y,ed.tool==='include'?1:0]);return}
 ed.stroke={pan,points:[[x,y]],x:e.clientX,y:e.clientY}
 raster.setPointerCapture(e.pointerId)
}
raster.onpointermove=e=>{
 const s=ed.stroke;if(!s)return
 if(s.pan){ed.fit=false;ed.x+=e.clientX-s.x;ed.y+=e.clientY-s.y;s.x=e.clientX;s.y=e.clientY}
 else{const [x,y]=editPoint(e);if(x>=0&&y>=0&&x<ed.w&&y<ed.h&&s.points.length<4096)s.points.push([x,y])}
 editDraw()
}
raster.onpointercancel=()=>{ed.stroke=null;editDraw()}
raster.onpointerup=()=>{
 const s=ed.stroke;ed.stroke=null
 if(s&&!s.pan)editChange(ed.tool==='brush'?'brush':'eraser',{points:s.points,radius:+$('eradius').value})
}
function editRequest(op,params={}){
 if(ed.pending)return Promise.reject(Error('Wait for the current tool'))
 const id=++ed.id
 return new Promise((ok,fail)=>{
  ed.pending={id,ok,fail,epoch:ed.epoch};editUI()
  send('mask',{request:{id,op,session:ed.state?.session,...params}})
 })
}
function editImage(data){
 const img=new Image();img.src='data:image/png;base64,'+data;return img.decode().then(()=>img)
}
async function editApply(r,epoch){
 const img=await editImage(r.png_base64)
 if(epoch!==ed.epoch||r.id!==ed.id)return false
 tint.width=ed.w;tint.height=ed.h
 const c=tint.getContext('2d');c.drawImage(img,0,0)
 const p=c.getImageData(0,0,ed.w,ed.h),a=p.data
 for(let i=0;i<a.length;i+=4){a[i+3]=a[i];a[i]=0;a[i+1]=222;a[i+2]=152}
 c.putImageData(p,0,0);ed.state=r
 for(const k of ['expand','shrink','feather']){
  $('e'+k).value=r.settings[k];$('e'+k+'val').textContent=r.settings[k]+' px'
 }
 editUI();editDraw();return true
}
async function editChange(op,params={},points=[]){
 const epoch=ed.epoch
 try{
  $('ecanvas').click()
  const r=await editRequest(op,params)
  if(await editApply(r,epoch)){
   if(['select','clear','import','brush','eraser','undo','redo'].includes(op)){
    ed.points=points
    if(op==='select')ed.origin='smart_mask'
    else if(op==='clear'||op==='import')ed.origin='manual'
    else if(op==='undo'||op==='redo')ed.origin=r.manual?'manual':'smart_mask'
   }
   editMsg(op==='select'?'MobileSAM · CPU · '+r.decoder_ms+' ms · '+(r.encoding_ms?'Image encoded':'Cached image'):r.nonzero?'Mask updated':'Mask empty')
  }
 }catch(e){if(epoch===ed.epoch){if(op==='select'&&/model|onnx|provider|file/i.test(e.message))editMode('manual');editFail(e)}}
 finally{editUI();editDraw()}
}
function editSelect(pt){
 const manual=ed.state.manual
 if(manual&&!confirm('Replace manual edits with a new selection? Undo restores them.'))return
 const points=[...ed.points,pt]
 editMsg('Selecting on CPU…')
 editChange('select',{points,previous:ed.points.length>0,replace_manual:manual},points)
}
for(const k of ['undo','redo','clear','invert'])$('e'+k).onclick=()=>editChange(k)
for(const k of ['radius','alpha']){
 const a=$('e'+k)
 a.oninput=()=>{$('e'+k+'val').textContent=a.value+(k==='alpha'?'%':' px');editDraw()};a.oninput()
}
for(const k of ['expand','shrink','feather']){
 const l=document.createElement('label')
 l.title={expand:'Extend the selection outward',shrink:'Contract the selection inward',feather:'Soften edges with a grayscale transition'}[k]
 l.innerHTML=k[0].toUpperCase()+k.slice(1)+'<input type=range min=0 max=64 value=0 id=e'+k+'><output id=e'+k+'val>0 px</output>'
 $('erefine').append(l)
 $('e'+k).oninput=e=>$('e'+k+'val').textContent=e.target.value+' px'
 $('e'+k).onchange=()=>editChange('refine',{settings:{expand:+$('eexpand').value,shrink:+$('eshrink').value,feather:+$('efeather').value,invert:ed.state.settings.invert}})
}


async function editLoad(params,name,seed,restore=null){
 if(ed.running||busy)return
 const epoch=++ed.epoch
 if(ed.pending){ed.pending.fail(Error('Image changed'));ed.pending=null}
 Object.assign(ed,{loading:true,state:null,img:null,stroke:null,origin:'manual',points:[],fit:true,seed})
 editResetResult();editDraw();editMsg('Opening image…')
 $('efilename').textContent=name
 try{
  const r=await editRequest('load',params)
  const img=await editImage(r.image)
  if(epoch!==ed.epoch)return
  Object.assign(ed,{img,w:r.width,h:r.height})
  if(!await editApply(r,epoch))return
  if(restore){
   $('eprompt').value=restore.prompt;$('eneg').value=restore.negative_prompt||''
   $('eseedmode').value='fixed';$('eseed').value=restore.seed
   ed.method=restore.method==='emerald_mk2'?'emerald_mk2':'emerald_fast'
   editMode(restore.operation==='outpainting'?'out':'manual')
   if(restore.operation==='inpainting'){
    const m=await editRequest('import',{key:params.key})
    if(!await editApply(m,epoch))return
    ed.origin=restore.mask_origin||'manual'
   }
  }
  editMsg(ed.w!==512||ed.h!==512?'Mask editing only · generation requires 512 × 512':restore?'Settings restored · saved mask already includes refinements':ed.smart?'Ready · choose a tool':'MobileSAM unavailable · use Manual Mask',!ed.smart)
 }catch(e){if(epoch===ed.epoch)editFail(e)}
 finally{if(epoch===ed.epoch){ed.loading=false;editUI();editDraw()}}
}
function editFromGallery(i,restore=false){
 editView()
 editLoad({key:i.key,restore},i.meta.job_id,i.meta.seed,restore?i.meta:null)
}
$('gedit').onclick=()=>editFromGallery(picked)
$('egallery').onclick=()=>{workspace(true);$('gnotice').textContent='Select a work, then click Edit'}
function editRead(file){
 if(file.size>15*1024**2)throw Error('Choose a file up to 15 MiB')
 return new Promise((ok,fail)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=()=>fail(r.error);r.readAsDataURL(file)})
}
$('eopen').onclick=()=>$('esource').click()
$('eimport').onclick=()=>$('emaskfile').click()
for(const id of ['esource','emaskfile'])$(id).onchange=async e=>{
 const f=e.target.files[0],epoch=ed.epoch
 e.target.value=''
 if(!f)return
 try{
  const data=await editRead(f)
  if(epoch!==ed.epoch)return
  if(id==='esource')await editLoad({data},f.name)
  else if(!ed.state.manual||confirm('Replace manual edits with the imported mask?'))await editChange('import',{data,replace_manual:true})
 }catch(err){editFail(err)}
}
$('eexport').onclick=async()=>{
 try{
  const r=await editRequest('export')
  editMsg('Saved · '+r.path)
 }catch(e){editFail(e)}finally{editUI()}
}
function editBuild(){
 const prompt=$('eprompt').value.trim(),out=ed.mode==='out'
 if(!ed.state||ed.w!==512||ed.h!==512)throw Error('Select a 512 × 512 image')
 if(!out&&!ed.state.nonzero)throw Error('Select an area first')
 if(!prompt)throw Error('Enter a prompt')
 const sm=$('eseedmode').value,seed=sm==='random'?randomSeed():sm==='metadata'?ed.seed:sm==='reuse'?lastSeed:$('eseed').valueAsNumber
 if(!validSeed(seed))throw Error('Choose a valid seed from 0 to 4294967295')
 const job={engine:'indrema',mode:'original',operation:out?'outpainting':'inpainting',prompt,negative_prompt:$('eneg').value,seed}
 if(out){
  if(!ed.ops.outpainting.methods[ed.method]||ed.method==='emerald_mk2'&&!ed.mk)throw Error('Method unavailable')
  job.method=ed.method
 }else Object.assign(job,{refinement:ed.state.settings,mask_origin:ed.origin})
 return job
}
$('erun').onclick=async()=>{
 if(ed.running||busy||ed.pending||ed.loading)return
 try{
  const job=editBuild()
  ed.running=true;ed.failure='';editUI();$('nav').inert=true
  const r=await editRequest('prepare',{operation:job.operation,digest:ed.state.mask_digest})
  job.input_image=r.input_image
  if(job.operation==='inpainting')job.mask_path=r.mask_path
  editResetResult();ed.job=job;ed.sentDigest=r.mask_sha256
  start=Date.now();error='';pendingSeed=job.seed;lock(true);beginActivity(job);editMsg('Preparing · seed '+job.seed)
  send('generate',{job})
 }catch(e){ed.running=false;$('nav').inert=false;editFail(e)}
}
for(const name of ['save','folder'])$('e'+name).onclick=()=>send(name==='save'?'save':'open',{key:'0_'+ed.result.job_id,variant:'final'})
function editEvent(d){
 if(d.event==='mask_result'||d.event==='mask_error'){
  const p=ed.pending
  if(p&&p.id===d.id&&p.epoch===ed.epoch){
   ed.pending=null
   if(d.event==='mask_error')p.fail(Error(d.error));else p.ok(d)
  }
  return true
 }
 if(d.event==='capabilities'){
  ed.ops=d.engines.indrema?.operations
  ed.ready=!!(ed.ops?.inpainting&&ed.ops?.outpainting)
  ed.mk=!!ed.ops?.outpainting?.methods.emerald_mk2?.local_verified
  ed.smart=!!d.masks?.model_available
  if(!ed.smart)editMode('manual')
 }
 if(d.event==='notice'&&editing())editMsg(d.message,true)
 if(ed.running){
  if(d.event==='job_completed')ed.result=d
  if(d.event==='images'&&ed.result){
   ed.after=d.final
   editPair.show(ed.img.src,d.final,['Before','After'],'side')
   $('ecanvas').classList.remove('on')
   $('esave').disabled=$('efolder').disabled=false
  }
  if(['job_error','studio_error'].includes(d.event)&&!ed.failure)ed.failure=d.error
  if(d.event==='task_exit'){
   ed.running=false
   editMsg(d.code?ed.failure||'Generation failed':operationName(ed.result)+' · '+ed.result.generation_seconds+' s · Seed '+ed.result.seed,!!d.code)
  }
 }
 if(d.event==='task_exit')queueMicrotask(editUI)
 return false
}
editResetResult();editUI()

