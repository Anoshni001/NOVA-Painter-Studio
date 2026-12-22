// A single viewport transform keeps both panes aligned, including at 1:1.
function compareCanvas(host,tools,controls,allowSingles=false){
 const bar=document.createElement('div'),view=document.createElement('div')
 bar.className='compare-tools';view.className='compare-view';view.hidden=true
 view.innerHTML='<div class="pane first"><img draggable="false"></div><div class="pane second"><img draggable="false"></div><div class="divider" role="slider" aria-orientation="horizontal" tabindex="0" aria-label="Compare position" aria-valuemin="0" aria-valuemax="100"></div><span class="tag left"></span><span class="tag right"></span><span class="compare-hint" hidden></span>'
 host.append(view);tools.before(bar)
 const [left,right]=view.querySelectorAll('img'),divider=view.querySelector('.divider'),hint=view.querySelector('.compare-hint')
 let mode='',relative=1,dx=0,dy=0,actual=false,split=50,version=0,compatible=false
 const buttons={}
 for(const [key,title] of Object.entries(allowSingles?{before:'Before',after:'After',side:'Side by Side',slide:'Slider'}:{side:'Side by Side',slide:'Slider'})){
  buttons[key]=btn(bar,title,()=>api.onchoose(key));buttons[key].disabled=true
 }
 function position(v){
  split=Math.max(0,Math.min(100,v))
  view.style.setProperty('--split',split+'%');divider.setAttribute('aria-valuenow',Math.round(split))
 }
 function draw(){
  if(view.hidden)return
  for(const im of [left,right]){
   if(!im.naturalWidth)continue
   const pane=im.parentElement
   const base=actual?1/devicePixelRatio:Math.min(pane.clientWidth/im.naturalWidth,pane.clientHeight/im.naturalHeight)
   im.style.transform='translate(-50%,-50%) translate('+dx+'px,'+dy+'px) scale('+base*relative+')'
  }
 }
 function zoomBy(f){relative=Math.max(.1,Math.min(relative*f,16));draw()}
 function reset(one=false){actual=one;relative=1;dx=dy=0;draw()}
 function highlight(){for(const k in buttons)buttons[k].classList.toggle('on',mode===k)}
 function choose(k){
  const fallback=k==='slide'&&!compatible
  mode=fallback?'side':k;view.dataset.mode=mode;view.hidden=false
  divider.hidden=mode!=='slide';position(50);hint.hidden=!fallback
  hint.textContent=fallback?'Different dimensions · showing Side by Side':''
  highlight();reset()
 }
 function close(){
  version++;mode='';view.hidden=true;highlight()
  left.removeAttribute('src');right.removeAttribute('src')
 }
 function available(yes){for(const b of Object.values(buttons))b.disabled=!yes}
 async function show(a,b,labels,k){
  const id=++version;view.hidden=true
  left.src=a;right.src=b
  try{await Promise.all([left.decode(),right.decode()])}
  catch{if(id===version){close();available(false);status('Comparison image unavailable')}return}
  if(id!==version)return
  compatible=left.naturalWidth===right.naturalWidth&&left.naturalHeight===right.naturalHeight
  view.querySelector('.left').textContent=labels[0];view.querySelector('.right').textContent=labels[1]
  available(true);choose(k)
 }
 function move(e){const r=view.getBoundingClientRect();position(100*(e.clientX-r.left)/r.width)}
 divider.onpointerdown=e=>{e.stopPropagation();divider.setPointerCapture(e.pointerId);move(e)}
 divider.onpointermove=e=>{e.stopPropagation();if(divider.hasPointerCapture(e.pointerId))move(e)}
 divider.onkeydown=e=>{
  const next={ArrowRight:split+1,ArrowLeft:split-1,Home:0,End:100}[e.key]
  if(next!==undefined){e.preventDefault();position(next)}
 }
 view.onpointerdown=e=>{e.stopPropagation();view.setPointerCapture(e.pointerId)}
 view.onpointermove=e=>{e.stopPropagation();if(view.hasPointerCapture(e.pointerId)){dx+=e.movementX;dy+=e.movementY;draw()}}
 view.onwheel=e=>{e.stopPropagation();e.preventDefault();zoomBy(e.deltaY>0?.88:1.14)}
 for(const [i,el] of controls.entries())el.addEventListener('click',e=>{
  if(view.hidden)return
  e.stopImmediatePropagation()
  if(i<2)reset(i===1);else zoomBy(i===2?1.2:1/1.2)
 },true)
 new ResizeObserver(draw).observe(view)
 const api={actual:()=>reset(true),show,close,available,choose,buttons,view,get mode(){return mode},onchoose:choose}
 return api
}
const genPair=compareCanvas(stage,$('fit'),['fit','actual','plus','minus'].map($))
const trPair=compareCanvas($('tcanvas'),$('tminus'),['tfit','tactual','tzoom','tminus'].map($),true)
const usesInput=a=>['img2img','inpainting','outpainting','enhancement'].includes(a?.operation)
const sourceVariant=a=>usesInput(a)?'input':'raw'
const comparable=a=>!!(usesInput(a)?a.has_input:a.raw_path)
let comparison=null
function singlePreview(){
 comparison=null;genPair.close()
 const a=selected?.meta
 const img=usesInput(a)
 $('raw').textContent=img?'Before':'Original';$('final').textContent=img?'After':'Final'
 genPair.available(!!a&&comparable(a))
 for(const id of ['raw','final'])$(id).classList.toggle('on',id===(variant==='final'?'final':'raw'))
}
genPair.onchoose=k=>{
 if(!selected||!comparable(selected.meta))return
 if(isUp(selected.meta))return upGallery(selected,true)
 if(genPair.mode){genPair.choose(k);return}
 const key=selected.key,first=sourceVariant(selected.meta)
 comparison={key,first,k}
 genPair.available(false)
 $('raw').classList.remove('on');$('final').classList.remove('on')
 for(const v of [first,'final'])send('show',{key,variant:v})
}
function onPairImage(d){
 const pair=comparison
 if(!pair||d.key!==pair.key||![pair.first,'final'].includes(d.variant))return false
 pair[d.variant]=d.url
 if(pair.final&&pair[pair.first]){
  comparison=null
  genPair.show(pair[pair.first],pair.final,pair.first==='input'?['Before','After']:['Original','Final'],pair.k)
 }
 return true
}
function clearTransformPair(){trPair.close();trPair.available(false)}
let desiredMode='side'
trPair.onchoose=k=>{desiredMode=k;trPair.choose(k)}
function transformPairImage(url){
 if(sourceImage&&resultWork){
  const n=resultWork.meta.denoising_strength
  trPair.show(sourceImage.src,url,['Before','After · '+dcode(n)+' / '+n.toFixed(2)],desiredMode)
 }
}

// Keep the same phase stream and request-folder stop marker for both workspaces.
function activityPanel(anchor){
 const el=document.createElement('div');el.className='activity';el.hidden=true
 el.innerHTML='<div class="activity-line"><b>● Active</b><span role="status" class="phase"></span><time>00:00</time></div><div class="track" aria-hidden="true"></div><button disabled>Stop Generation</button>'
 anchor.after(el)
 const stop=el.querySelector('button')
 stop.title='Local stop. A running image will finish before shutdown.'
 stop.onclick=()=>{
  if(!activeRun||stop.disabled)return
  activeRun.stop=true;stop.disabled=true
  if(operation)$('tstop').click();else send('stop_transform')
  if(activeRun.up){activeRun.bar.phase.textContent='Stop requested before start';return}
  activityText('Stop requested · waiting for current job to finish')
  status('Waiting for the active job to finish and release the server')
 }
 return {el,stop,phase:el.querySelector('.phase'),timer:el.querySelector('time')}
}
const activityBars=[activityPanel(stage),activityPanel($('tcanvas'))]
let activeRun=null
function clockText(ms){
 const seconds=Math.floor(ms/1000)
 return [Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,'0')).join(':')
}
function activityTick(){
 if(activeRun)activeRun.bar.timer.textContent=clockText(Date.now()-activeRun.since)
}
function activityText(text){
 if(!activeRun)return
 const r=activeRun
 const desc=r.stop?'Stop requested · waiting for current job to finish':text
 r.bar.phase.title=r.bar.phase.textContent=[r.engine,r.preset,desc].filter(Boolean).join(' · ')
}
function beginActivity(job){
 const t=job.operation==='img2img',bar=activityBars[isUp(job)?3:editingJob(job)?2:+t]
 activeRun={bar,since:start,up:isUp(job),engine:isUp(job)?upNames[job.mode]:job.engine==='bonsai'?'Bonsai':'Indrema',preset:t&&!job.all_presets?dcode(job.denoising_strength):'',t}
 bar.el.hidden=false;bar.stop.disabled=true
 $('nav').inert=true;$('fields').inert=true
 activityText('Preparing');activityTick()
}
function endActivity(){
 if(!activeRun)return
 const r=activeRun
 activityTick();$(r.up?'uelapsed':r.bar===activityBars[2]?'etime':r.t?'ttime':'elapsed').textContent=r.bar.timer.textContent
 r.bar.el.hidden=true;r.bar.stop.hidden=false;activeRun=null;$('nav').inert=false;$('fields').inert=false
}
function activityEvent(d){
 const r=activeRun;if(!r)return
 if(d.event==='request_folder')r.bar.stop.disabled=r.up&&up.cap?.stop!=='before_start_only'
 if(d.event==='job_started'&&r.up){r.bar.stop.disabled=true;r.stop=false;activityText('Processing · wait for completion')}
 if(d.event==='batch_item'){r.preset=d.index+'/'+d.count+' · '+dcode(d.strength);activityText('Preparing')}
 if(d.event==='phase'){
  if(d.phase==='server_stop')r.bar.stop.disabled=true
  const label={enhancement:'Processing image',server_start:'Loading engine',server_stop:'Stopping server',bonsai_generation:'Generating image',indrema_generation:'Generating image',face_processing:'Processing face',saving:'Saving image'}[d.phase]||d.phase
  activityText(label+(d.status==='completed'?' · done':''))
 }
 if(d.event==='notice'&&d.message==='Stop request failed'){r.stop=false;stopping=false;$('tstop').disabled=false;r.bar.stop.disabled=false;activityText(d.message)}
 if(['job_error','studio_error','job_failed'].includes(d.event)){r.bar.stop.disabled=true;activityText(d.error||'Failed')}
 if(d.event==='task_exit')endActivity()
}
setInterval(activityTick,250)

