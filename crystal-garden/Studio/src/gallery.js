let previewTimer,picked=null,gVariant='final',gPage=0,token=0,searchTimer,shown=[],indexed=false
const browsing=()=>body.classList.contains('browse')
function workspace(g){
 closeExtra()
 body.classList.remove('upview');$('nav-Enhancement').classList.remove('on')
 if(editing())leaveEdit()
 body.classList.remove('transform')
 $('nav-Transformation').classList.remove('on')
 body.classList.toggle('browse',g)
 $('nav-Generate').classList.toggle('on',!g)
 $('nav-Gallery').classList.toggle('on',g)
 if(g&&indexed)queryGallery()
}
function queryGallery(page=gPage){
 const q={operation:$('goperation').value,model:$('gmodel').value,lora:$('glora').value,token:++token,page,search:$('gsearch').value.trim(),engine:$('gengine').value,
 mode:$('gmode').value,size:$('gsize').value,old:$('gsort').value==='old',favorite:$('gfav').classList.contains('on')}
 send('gallery',{key:JSON.stringify(q)})
}
function galleryEvent(d){
 if(d.event==='list'){
  indexed=true;$('grefresh').disabled=false
  if(browsing())queryGallery()
 }else if(d.event==='gallery'){
  if(d.token===token)draw(d)
  return true
 }else if(d.event==='starred'){
  if(picked?.meta.id===d.id)picked.meta.favorite=d.favorite
  queryGallery();return true
 }else if(d.event==='detail'){
  if(d.key===picked?.key&&d.variant===gVariant)$('gpreview').src=d.url
  return true
 }else if(d.event==='notice'){
  document.querySelectorAll('.heart').forEach(h=>h.disabled=false);$('gnotice').textContent=d.message;$('grefresh').disabled=false;$('gstar').disabled=false
 }
 return false
}
function star(i){
 send('favorite',{key:String(i.meta.id),variant:i.meta.favorite?'0':'1'})
}
function draw(d){
 for(const field of ['engine','mode','size','operation','model','lora']){
  const sel=$('g'+field),old=sel.value
  sel.replaceChildren(sel.options[0],...d.options[field].map(x=>new Option(x,x)))
  if(old&&!d.options[field].includes(old))sel.add(new Option(old,old))
  sel.value=old
 }
 gPage=d.page;shown=d.items
 $('gtotal').textContent=d.count+' of '+d.total+' works'
 $('pager').hidden=d.pages<=1;$('page').textContent=(gPage+1)+' / '+d.pages
 $('prev').disabled=!gPage;$('next').disabled=gPage+1>=d.pages
 const cards=$('cards'),top=cards.scrollTop;cards.replaceChildren()
 for(const i of shown){
  const a=i.meta,box=document.createElement('div');box.className='tile';cards.append(box)
  const b=btn(box,'',()=>pick(i));b.className='work';b.dataset.key=i.key;wireTile(i,b,box)
  const im=new Image;im.loading='lazy';im.src=i.thumb;im.alt=a.job_id;b.append(im)
  const line=document.createElement('span');line.className='badges'
  for(const v of isUp(a)?[upNames[a.mode],a.scale+'×',a.width+' × '+a.height]:[a.engine,editingJob(a)?operationName(a):a.mode,a.width+' × '+a.height]){
   const tag=document.createElement('span');tag.textContent=v;line.append(tag)
  }
  const cap=document.createElement('span');cap.className='caption';cap.textContent=a.job_id;b.title=a.job_id;b.append(line,cap)
  const h=btn(box,a.favorite?'♥':'♡',()=>{h.disabled=true;star(i)});h.className='heart';h.title='Favorite'
 }
 if(!shown.length)cards.textContent='No matching works'
 cards.scrollTop=top
 const keep=shown.find(i=>i.key===picked?.key)
 pick(keep||shown[0],keep?gVariant:'final')
}
function pick(i,v='final'){
 clearTimeout(previewTimer);picked=i
 $('gbody').hidden=!i
 for(const id of ['gup','gedit','gtransform','guse','gcompare','gsave','gopen','gfinal','graw'])$(id).disabled=!i
 if(!i){$('gpreview').removeAttribute('src');return}
 const a=i.meta
 $('guse').disabled=a.engine==='face'
 if(!comparable(a))v='final'
 if(v!=='final')v=sourceVariant(a)
 gVariant=v
 document.querySelectorAll('.work').forEach(b=>b.classList.toggle('on',b.dataset.key===i.key))
 $('graw').disabled=!comparable(a);$('gcompare').disabled=!comparable(a)
 $('gcompare').title=comparable(a)?'Side by Side':'Comparison image unavailable'
 $('graw').title=a.raw_path?'Original':'Original unavailable';$('graw').textContent=a.raw_path?'Original':'No original'
 $('gfinal').classList.toggle('on',v==='final');$('graw').classList.toggle('on',v!=='final')
 if(usesInput(a))$('graw').textContent=$('graw').title='Before'
 $('gid').textContent=a.job_id;$('gstar').textContent=a.favorite?'♥':'♡';$('gstar').disabled=false
 $('gpreview').removeAttribute('src')
 if(v==='final')$('gpreview').src=i.thumb
 previewTimer=setTimeout(()=>send('detail',{key:i.key,variant:v}),100)
 $('gmeta').replaceChildren();for(const [k,v] of Object.entries({Created:a.created_at,Bytes:a.bytes,Model:a.modelName,Adapters:a.loRAs})){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=v??'—';$('gmeta').append(dt,dd)}
 const seconds=n=>n==null?'—':n+' s'
 for(const [label,value] of Object.entries(isUp(a)?upDetails(a):{Operation:a.engine==='face'?'Face Studio':operationName(a),...(a.operation==='img2img'?{Strength:a.denoising_strength}:{}),Engine:a.engine,Mode:a.mode,...(a.studio?.effective?.length?{LoRA:a.studio.effective.map(x=>x.id.slice(7,15)+' × '+x.strength).join(', '),Coverage:a.studio.coverage}:{}),Resolution:a.width+' × '+a.height,Seed:a.seed,Steps:a.steps,Generation:seconds(a.generation_seconds),'Face worker':seconds(a.face_worker_seconds),'Wall time':seconds(a.wall_seconds),SHA256:a.sha256})){
  const term=document.createElement('dt'),val=document.createElement('dd')
  term.textContent=label;val.textContent=value;if(label==='SHA256'){val.title=value;val.onclick=()=>modal('SHA256',value)}$('gmeta').append(term,val)
 }
 $('gprompthead').hidden=$('gprompt').hidden=isUp(a);$('gprompt').textContent=isUp(a)?'':i.prompt;$('gnegative').replaceChildren()
 if(a.negative_prompt){const p=document.createElement('p');p.textContent=a.negative_prompt;$('gnegative').append('Negative prompt',p)}
}
function restoreSettings(){
 if(isUp(picked.meta))return upGallery(picked,true)
 if(editingJob(picked.meta))return editFromGallery(picked,true)
 if(picked.meta.operation==='img2img')return restoreTransform(picked)
 const a=picked.meta,c=caps?.[a.engine],size=[a.width,a.height].join(',')
 if(!c||!c.modes.includes(a.mode)||!c.steps.includes(a.steps)||!(c.resolution_by_mode?.[a.mode]||c.resolutions).some(r=>r.join(',')===size)||!validSeed(a.seed)||!a.prompt.trim()||a.prompt.length>$('prompt').maxLength)
 return modal('Settings unavailable','This job does not match current engine capabilities.')
 if(a.engine==='indrema'){
  const recipe=a.studio?.request
  if(recipe?.adapters){prefs={...prefs,adapters:structuredClone(recipe.adapters.filter(r=>!prefs.hidden?.includes(r.id))),checkpoint:recipe.checkpoint_id}}
  else prefs.adapters.forEach(x=>x.enabled=false)
  saveModels()
 }
 choose(a.engine,a.mode)
 $('size').value=size;$('steps').value=a.steps;$('prompt').value=a.prompt
 $('negative').value=a.engine==='indrema'?a.negative_prompt:''
 if($('negative').value&&!advanced)$('advanced').click()
 $('seedmode').value='fixed';$('seed').value=a.seed;seedUI()
 $('file').value='';workspace(false);select(picked)
 $('seedmode').scrollIntoView({block:'nearest'})
 status('Settings restored · Fixed Seed')
 if(a.mode!=='original'){
  const msg=a.reference_path?'Choose a face reference before generating. The saved copy is reference.png in this job folder.':'Reference image missing. Choose a new portrait before generating.'
  $('hint').textContent=msg;$('file').scrollIntoView({block:'nearest'});modal('Reference required',msg)
 }
}
$('guse').onclick=restoreSettings
$('gcompare').onclick=()=>{if(isUp(picked.meta))return upGallery(picked,true);workspace(false);select(picked,'final');genPair.onchoose('side')}
$('gstar').onclick=()=>{$('gstar').disabled=true;star(picked)}
for(const v of ['raw','final'])$('g'+v).onclick=()=>pick(picked,v)
for(const act of ['open','save'])$('g'+act).onclick=()=>send(act,{key:picked.key,variant:gVariant})
for(const id of ['gsize','gmode','gengine','gsort'])$(id).onchange=()=>queryGallery(0)
$('gsearch').oninput=()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>queryGallery(0),240)}
$('gfav').onclick=()=>{$('gfav').classList.toggle('on');queryGallery(0)}
$('grefresh').onclick=()=>{$('grefresh').disabled=true;$('gtotal').textContent='Indexing…';$('gnotice').textContent='';send('list')}
for(const id of ['ggrid','glist'])$(id).onclick=()=>{
 const list=id==='glist';$('cards').classList.toggle('list',list);$('ggrid').classList.toggle('on',!list);$('glist').classList.toggle('on',list)
}
$('prev').onclick=()=>queryGallery(gPage-1);$('next').onclick=()=>queryGallery(gPage+1)
pick(null)

