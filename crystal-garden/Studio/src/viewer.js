const batchIds=new Set()
function wireTile(i,b,box){
 b.ondblclick=()=>openViewer(i)
 b.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();openViewer(i)}}
 const c=document.createElement('input');c.type='checkbox';c.className='batch';c.checked=batchIds.has(i.meta.id);c.ariaLabel='Select '+i.meta.job_id
 c.onchange=()=>{if(c.checked)batchIds.add(i.meta.id);else batchIds.delete(i.meta.id);$('bexport').textContent='Export selected · '+batchIds.size}
 box.append(c)
}
for(const n of ['goperation','gmodel','glora'])$(n).onchange=()=>queryGallery(0)
$('thumb').oninput=()=>$('cards').style.setProperty('--thumb',$('thumb').value+'px')
$('collapseMeta').onclick=()=>$('gallery').classList.toggle('slim')
function batch(action){send('batch',{key:JSON.stringify([...batchIds]),variant:action})}
$('bexport').onclick=()=>batch('export')
$('bremove').onclick=()=>{if(batchIds.size)$('removeDialog').showModal()}
$('cancelRemove').onclick=()=>$('removeDialog').close()
$('confirmRemove').onclick=()=>{$('removeDialog').close();batch('remove')}
$('undoRemove').onclick=()=>batch('restore')
const viewerPair=compareCanvas($('vstage'),$('vfit'),[$('vfit'),$('vactual')],true)
let viewing=null,vfullOn=false
function openViewer(i,dest='viewer'){
 if(!i||(busy&&dest!=='viewer'))return
 pick(i);viewerPair.close();viewing={i,dest}
 if(dest==='viewer'){
 if(!$('viewer').open)$('viewer').showModal()
 const a=i.meta
 const generation=a.generation_seconds
 const modelLabel=['enhancement','face_studio'].includes(a.operation)?'Model':'Checkpoint'
 $('vmeta').textContent=[
  [a.job_id,a.operation,a.bytes==null?'':a.bytes+' bytes'].filter(Boolean).join(' · '),
  'Engine  '+(a.engine||'unknown')+'    '+modelLabel+'  '+(a.modelName||'unknown')+'    LoRA  '+(a.loRAs||'—'),
  'Seed  '+(a.seed??'unknown')+'    Resolution  '+a.width+' × '+a.height+'    Generation  '+(generation==null?'unknown':generation+' s'),
  'Prompt  '+(a.prompt||'—'),'Negative prompt  '+(a.negative_prompt||'—')
 ].join('\n')
 $('vstar').textContent=a.favorite?'♥ Favorite':'♡ Favorite'
 if(comparable(a))send('view_asset',{key:i.key,variant:sourceVariant(a)})
 }
 send('view_asset',{key:i.key,variant:'final'})
}
function viewerEvent(d){
 if(d.event==='notice'&&$('viewer').open)$('vmeta').textContent=d.message
 if(d.event==='batch_done'){
 $('gnotice').textContent=d.message
 if(!d.message.startsWith('Exported')){batchIds.clear();$('bexport').textContent='Export selected';send('list')}
 return true
 }
 if(d.event!=='view_asset')return false
 const v=viewing
 if(!v||v.i.key!==d.key)return true
 v[d.variant==='final'?'final':'original']=d.url
 if(v.dest!=='viewer'){
 viewing=null
 fetch(d.url).then(r=>r.blob()).then(blob=>{
 const dt=new DataTransfer();dt.items.add(new File([blob,'Gallery.png'],{type:'image/png'}))
 if(v.dest==='fsource'){openExtra('face','Face Studio');$('fmode').value='restore'}
 else{workspace(false);choose('indrema','faceid')}
 $(v.dest).files=dt.files;$(v.dest).dispatchEvent(new Event('change',{bubbles:true}))
 }).catch(()=>modal('Cannot route','Choose a smaller image'))
 }else if(v.final&&(v.original||!comparable(v.i.meta))){
 viewerPair.show(v.original||v.final,v.final,['Original','Final'],'after').then(()=>{
 for(const k of ['before','side','slide'])viewerPair.buttons[k].disabled=!v.original
 })
 }
 return true
}
$('gface').onclick=()=>openViewer(picked,'fsource')
$('gref').onclick=()=>openViewer(picked,'file')
$('large').onclick=()=>openViewer(picked)
$('vfull').onclick=()=>{vfullOn=!vfullOn;$('viewer').classList.toggle('wide',vfullOn);send('fullscreen')}
$('vclose').onclick=()=>{if(vfullOn)$('vfull').click();viewerPair.close();viewing=null;$('viewer').close()}
$('viewer').oncancel=e=>{e.preventDefault();$(vfullOn?'vfull':'vclose').click()}
for(const [k,n] of [['vprev',-1],['vnext',1]])$(k).onclick=()=>openViewer(shown[(shown.findIndex(i=>i.key===viewing.i.key)+shown.length+n)%shown.length])
$('viewer').onkeydown=e=>{
 const k={ArrowLeft:'vprev',ArrowRight:'vnext',Escape:vfullOn?'vfull':'vclose',f:'vfull'}[e.key]
 if(k&&!e.target.classList.contains('divider')){e.preventDefault();e.stopPropagation();$(k).click()}
}
$('vstar').onclick=()=>{const i=viewing.i;star(i);i.meta.favorite=+!i.meta.favorite;$('vstar').textContent=i.meta.favorite?'♥ Favorite':'♡ Favorite'}
$('vsave').onclick=()=>send('save',{key:viewing.i.key,variant:viewerPair.mode==='before'?sourceVariant(viewing.i.meta):'final'})
$('vcopy').onclick=async()=>{
 try{await navigator.clipboard.write([new ClipboardItem({'image/png':fetch(viewerPair.mode==='before'?viewing.original:viewing.final).then(r=>r.blob())})]);$('vmeta').textContent='Copied'}
 catch{$('vmeta').textContent='Clipboard unavailable · Use Save As'}
}
