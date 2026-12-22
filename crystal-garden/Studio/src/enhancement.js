// Enhancement has its own draft. Only an accepted complete run replaces the saved result.
const isUp=a=>a?.operation==='enhancement'
const upVisible=()=>body.classList.contains('upview')
const upNames={quick:'Quick Upscale',ai:'AI Upscale',enhance:'Enhance Only',quick_enhance:'Quick + Enhance',ai_enhance:'AI + Enhance'}
const upModels={General_x4v3:'AI General',RealESRGAN_x2plus:'AI Natural',RealESRGAN_x4plus:'AI Detail'}
const upAI=m=>m==='ai'||m==='ai_enhance'
const upFilters=m=>m==='enhance'||m?.endsWith('_enhance')
const upSize=(w,h)=>w+' × '+h
const upSummary=a=>upNames[a.mode]+' · '+a.scale+'× · '+upSize(a.width,a.height)
function upDetails(a){
 const info=a.enhancement_info||{}
 return {Operation:upNames[a.mode],Source:upSize(a.source_width,a.source_height),Result:upSize(a.width,a.height),Scale:a.scale+'×',
  Model:a.model||'CPU',Precision:info.precision||'—',...(upFilters(a.mode)?a.enhancement:{}),
  Worker:a.generation_seconds+' s',Controller:a.wall_seconds+' s',SHA256:a.sha256}
}
const up={cap:null,id:0,version:0,viewId:0,requests:new Map(),loading:false,scale:2,filters:{},run:null,src:null,result:null}
const upPair=compareCanvas($('ucanvas'),$('uspacer'),[$('ufit'),null,$('uplus'),$('uminus')].map(b=>b||document.createElement('button')),true)
upPair.buttons.before.textContent='Original';upPair.buttons.after.textContent='Final'
const upBar=activityPanel($('ucanvas'))
activityBars.push(upBar)
upBar.stop.textContent='Stop before start'
upBar.stop.title='Only before acceptance. An active operation must finish before Studio can close.'
function upView(){
 if(!upVisible()){workspace(false);body.classList.add('upview')}
 $('nav-Generate').classList.remove('on');$('nav-Enhancement').classList.add('on')
 upUI()
}
function upStatus(text,warn=false){
 $('ustatus').textContent=text;$('ustatus').classList.toggle('warn',warn)
}
function upError(e){upStatus(e.message||String(e),true)}
function upAsset(op,fields={}){
 const id=++up.id
 return new Promise((ok,fail)=>{
  up.requests.set(id,{ok,fail})
  send('enhancement_asset',{request:{id,op,...fields}})
 })
}
function upSetFilters(values){
 up.filters={...values}
 for(const k of Object.keys(up.filters)){
  if(!$('u_'+k))continue
  $('u_'+k).value=up.filters[k];$('uv_'+k).textContent=up.filters[k]
 }
 upUI()
}
function upCapabilities(c){
 const first=!up.cap
 up.cap=c
 if(!c){upUI();return}
 const mode=first?'quick':$('umode').value,model=first?c.default_model:$('umodel').value
 $('umode').replaceChildren(...c.modes.filter(m=>upNames[m]).map(m=>new Option(upNames[m]+'  ·  '+(upAI(m)?'GPU':'CPU'),m)))
 $('umode').value=mode
 $('umodel').replaceChildren(...Object.entries(c.models).map(([id,x])=>{
  const o=new Option((upModels[id]||'AI')+' · '+id+(x.present?'':' · missing'),id)
  o.title=id+' · native '+x.native_scale+'×';return o
 }))
 $('umodel').value=model
 $('usliders').replaceChildren()
 for(const k of Object.keys(c.settings)){
  const label=document.createElement('label'),input=document.createElement('input'),out=document.createElement('output')
  label.textContent=k[0].toUpperCase()+k.slice(1)
  input.id='u_'+k;input.type='range';input.step=1;input.min=['contrast','color'].includes(k)?-100:0;input.max=100
  out.id='uv_'+k
  input.oninput=()=>{up.filters[k]=input.valueAsNumber;out.textContent=input.value;upUI()}
  label.append(input,out);$('usliders').append(label)
 }
 upSetFilters(first?c.settings:up.filters)
}
function upDraft(){
 const c=up.cap,src=up.src,mode=$('umode').value
 if(!c||!c.modes.includes(mode))throw Error('Enhancement unavailable. Refresh capabilities.')
 const scale=mode==='enhance'?1:up.scale
 if(mode!=='enhance'&&!c.scales.includes(scale))throw Error('Unsupported scale')
 const job={operation:c.operation,engine:c.engine,mode,scale}
 let native=scale
 if(upAI(mode)){
  const model=$('umodel').value
  if(!c.gpu_runtime_present)throw Error('AI runtime unavailable. Check Comfy Desktop or select a CPU mode.')
  if(!c.models[model]?.present)throw Error('Model missing. Check model location and refresh.')
  native=c.models[model].native_scale;job.model=model
 }
 if(upFilters(mode)){
  job.enhancement={}
  for(const key of Object.keys(c.settings)){
   const value=up.filters[key]
   if(!Number.isInteger(value)||value<+$( 'u_'+key).min||value>100)throw Error('Invalid '+key)
   job.enhancement[key]=value
  }
 }
 if(!src)throw Error('Select an image to continue.')
 const pixels=src.width*src.height
 if(pixels*scale*scale>c.max_pixels)throw Error('Target exceeds '+c.max_pixels/1e6+' MP. Reduce scale or choose a smaller source.')
 if(pixels*native*native>c.max_pixels)throw Error('Native '+native+'× intermediate exceeds '+c.max_pixels/1e6+' MP. Choose a different model or smaller image.')
 return job
}
function upUI(){
 const c=up.cap,m=$('umode').value,ai=upAI(m),model=$('umodel').value,src=up.src,scale=m==='enhance'?1:up.scale
 const locked=busy||!!up.run||up.loading
 $('uform').inert=locked
 $('uopen').disabled=$('ugallery').disabled=busy||!!up.run
 $('ureset').disabled=locked||!c
 $('uclear').disabled=!src
 $('umodelrow').hidden=!ai
 $('ufilters').hidden=!upFilters(m)
 $('uchip').textContent=ai?'GPU':'CPU'
 $('umodel').title=model
 $('uavailability').textContent=ai?(c?.models[model]?.present?'Present · native '+c.models[model].native_scale+'× · hash checked at run':'Model unavailable'):'Local CPU · no model required'
 $('uscales').replaceChildren()
 for(const n of m==='enhance'?[1]:c?.scales||[])btn($('uscales'),n+'×',()=>{if(n>1)up.scale=n;upUI()},scale===n)
 $('utarget').textContent=src?upSize(src.width*scale,src.height*scale):'—'
 $('uname').title=$('uname').textContent=src?.name||'No image selected'
 $('udims').textContent=src?upSize(src.width,src.height)+' px':'—'
 $('uthumb').hidden=!src
 if(src&&$('uthumb').src!==src.url)$('uthumb').src=src.url
 if(!src)$('uthumb').removeAttribute('src')
 let reason=''
 try{upDraft()}catch(e){reason=e.message}
 $('uwarning').textContent=reason==='Select an image to continue.'?'':reason
 $('uapply').disabled=locked||!!reason
 $('uapply').textContent=up.run?'Processing…':'✧　Apply'+(m==='enhance'?'':' '+scale+'×')
 for(const id of ['usend','usave','ufolder'])$(id).disabled=locked||!up.result
 for(const id of ['ufit','uplus','uminus','uone'])$(id).disabled=!src||up.loading
 $('usaved').title=$('usaved').textContent=up.result?upSummary(up.result.meta):'No result yet'
 const r=up.result?.meta
 $('utiming').textContent=r?(r.model||'CPU')+' · Worker '+r.generation_seconds+' s · Filters '+(r.enhancement_info?.filter_seconds||0).toFixed(3)+' s':''
}
function upInvalidate(){
 up.viewId++;up.src=null;up.result=null;upPair.close();upPair.available(false);$('uempty').hidden=false
 $('uelapsed').textContent=''
}
async function upDisplay(mode='before',native=false){
 const seq=++up.viewId,s=up.src,r=up.result
 if(!s)return
 let a=s.url,b=r?.url||s.url
 try{
  if(native){
   upStatus('Loading full resolution…')
   if(mode!=='after')a=(await upAsset('native',{token:s.token})).url
   if(r&&mode!=='before')b=(await upAsset('gallery',{key:r.key,variant:'final',native:true})).url
  }
  if(seq!==up.viewId)return
  $('uempty').hidden=true
  await upPair.show(a,b,['Original · '+upSize(s.width,s.height),r?'Final · '+upSize(r.meta.width,r.meta.height):''],mode)
  if(seq!==up.viewId)return
  const same=r&&s.width===r.meta.width&&s.height===r.meta.height
  for(const k of ['side','after','slide'])upPair.buttons[k].disabled=!r||k==='slide'&&!same
  upPair.buttons.slide.title=same?'Compare aligned pixels':'Slider requires equal dimensions'
  if(native){upPair.actual();upStatus('100% · one image pixel per display pixel')}
 }catch(e){if(seq===up.viewId)upError(e)}
}
upPair.onchoose=k=>upDisplay(k)
$('uone').onclick=()=>upDisplay(upPair.mode||'before',true)
$('ufit').addEventListener('click',()=>upStatus('Fit preview · drag to pan'),true)
function upRead(file){
 if(file.size>15*1024**2)throw Error('Local import exceeds 15 MiB. Use a Gallery source or smaller file.')
 return new Promise((ok,fail)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=()=>fail(r.error);r.readAsDataURL(file)})
}
async function upLoad({file,item,restore=false}){
 if(busy||up.run)return
 const serial=++up.version
 upInvalidate();up.loading=true;upUI();upStatus('Staging original…')
 try{
  const args=file?{data:await upRead(file)}:{key:item.key,variant:restore?'input':'final'}
  if(serial!==up.version)return
  const src=await upAsset('stage',args)
  if(serial!==up.version)return
  up.src={...src,name:file?.name||item.meta.job_id}
  if(restore){
   const a=item.meta
   $('umode').value=a.mode
   if(a.scale!==1)up.scale=a.scale
   if(a.model)$('umodel').value=a.model
   upSetFilters(a.enhancement)
   const saved=await upAsset('gallery',{key:item.key,variant:'final'})
   if(serial!==up.version)return
   up.result={key:item.key,meta:a,url:saved.url}
  }
  await upDisplay(restore?'side':'before')
  if(serial===up.version)upStatus(restore?'Saved settings restored · original input':'Ready · fit preview')
 }catch(e){if(serial===up.version)upError(e)}
 finally{if(serial===up.version){up.loading=false;upUI()}}
}
function upGallery(item,restore=false){upView();upLoad({item,restore})}
$('gup').onclick=()=>upGallery(picked)
$('ugallery').onclick=()=>{workspace(true);$('gnotice').textContent='Select a final image and click Enhance'}
$('uopen').onclick=()=>$('ufile').click()
$('ufile').onchange=e=>{const file=e.target.files[0];e.target.value='';if(file)upLoad({file})}
$('uclear').onclick=()=>{up.version++;upInvalidate();up.loading=false;upAsset('clear').catch(upError);upUI();upStatus('Source cleared')}
$('umode').onchange=$('umodel').onchange=upUI
$('uneutral').onclick=()=>upSetFilters(up.cap.settings)
$('ubalanced').onclick=()=>upSetFilters(up.cap.balanced)
$('ureset').onclick=()=>{$('umode').value='quick';$('umodel').value=up.cap.default_model;up.scale=2;upSetFilters(up.cap.settings)}
$('urefresh').onclick=()=>{if(!busy){lock(true);upUI();send('capabilities')}}
$('usend').onclick=()=>upLoad({item:up.result})
for(const [id,action] of [['usave','save'],['ufolder','open']])$(id).onclick=()=>send(action,{key:up.result.key,variant:'final'})
$('uapply').onclick=()=>{
 if(busy||up.loading||up.run)return
 try{
  const job=upDraft()
  start=Date.now();error='';pendingSeed=null
  up.run={job};lock(true);beginActivity(job);upUI();upStatus('Preparing · stop is available only before acceptance')
  send('enhance_run',{job,token:up.src.token})
 }catch(e){upError(e)}
}
function upEvent(d){
 const ev=d.event
 if(ev==='enhancement_asset'){
  const p=up.requests.get(d.id);up.requests.delete(d.id)
  if(p){if(d.error)p.fail(Error(d.error));else p.ok(d)}
  return true
 }
 if(ev==='capabilities')upCapabilities(d.enhancement)
 if(ev==='notice'&&upVisible())upStatus(d.message,true)
 const run=up.run
 if(!run){if(ev==='task_exit'||ev==='list')queueMicrotask(upUI);return false}
 if(ev==='job_started'){run.id=d.job_id;upStatus('Processing · you can close Studio after this operation finishes')}
 if(ev==='job_completed'&&run.id&&d.job_id===run.id&&isUp(d)&&d.status==='completed'&&d.mode===run.job.mode&&d.input_sha256===up.src.sha)run.meta=d
 if(ev==='images'&&run.meta&&d.final?.startsWith('data:image/png;base64,')&&d.folder?.endsWith(run.id))run.url=d.final
 if(['job_error','studio_error','job_failed'].includes(ev)&&!run.error)run.error=d.error||'Enhancement failed'
 if(ev==='task_exit'){
  up.run=null;start=null;lock(false)
  if(!d.code&&!run.error&&run.meta&&run.url){
   up.result={meta:run.meta,url:run.url,key:'0_'+run.id}
   upDisplay('side')
   upStatus('Completed · full PNG saved · fit preview')
   send('list');send('system')
  }else upStatus(run.error||'Incomplete result. Check diagnostics and retry.',true)
  upUI();return true
 }
 return ev==='images'
}
upPair.available(false);upUI()

