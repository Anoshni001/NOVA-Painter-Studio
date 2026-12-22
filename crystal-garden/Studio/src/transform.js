const transforming=()=>body.classList.contains('transform')
let tc,sourceImage,sourceSeed,sourceVersion=0,loadingKey='',strength=.5,custom=false
let operation=null,finished=null,resultWork,stopping=false,phaseLabel=''
const presetName=n=>({25:'Preserve',50:'Balanced',75:'Creative'})[Math.round(n*100)]||'Custom'
const dcode=n=>'D'+String(Math.round(n*100)).padStart(2,'0')
function transformView(){
 workspace(false);body.classList.add('transform')
 $('nav-Generate').classList.remove('on');$('nav-Transformation').classList.add('on')
 seedHint();transformLock(busy)
}
function transformStatus(s){
 const text=(stopping?'Stop requested · ':'')+(operation?phaseLabel:'')+s
 $('tstatus').title=$('tstatus').textContent=text
}
function transformLock(v){
 const disabled=v||!tc||!!loadingKey
 $('tfields').disabled=disabled;$('trun').disabled=disabled;$('tall').disabled=disabled||!tc?.all_presets
 $('tstop').hidden=!operation
 $('tgallery').disabled=disabled
 if(!ownerTab)$('nav').inert=!!operation
 $('gtransform').disabled=v||!picked
}
function setupTransform(){
 tc=caps.indrema?.operations?.img2img
 if(!tc||tc.mode!=='original'){tc=null;transformStatus('Img2Img is unavailable');return}
 $('tsize').replaceChildren(...tc.resolutions.map(r=>new Option(r.join(' × '),r.join(','))))
 $('tslider').min=tc.range[0];$('tslider').max=tc.range[1]
 $('tpresets').replaceChildren()
 for(const n of tc.presets){
 const b=btn($('tpresets'),dcode(n),()=>setStrength(n));b.innerHTML+='<small>'+presetName(n)+'</small>'
 }
 btn($('tpresets'),'Custom',()=>setStrength(strength,true))
 setStrength(tc.default_strength)
}
function setStrength(n,isCustom=false){
 custom=isCustom;strength=n
 $('tslider').disabled=!custom;$('tslider').value=n
 $('tvalue').textContent=n.toFixed(2)
 $('trun').textContent='Generate · '+(custom?n.toFixed(2):dcode(n))
 $('tdesc').textContent=custom?'Adjust strength from 0.05 to 0.95':n===.25?'Smaller changes':n===.5?'Moderate transformation':'Stronger transformation'
 ;[...$('tpresets').children].forEach((b,i)=>b.classList.toggle('on',custom?i===tc.presets.length:tc.presets[i]===n))
}
$('tslider').oninput=()=>setStrength($('tslider').valueAsNumber,true)
function resetResults(){
 clearTransformPair();desiredMode='side'
 resultWork=null;finished=null;$('tafter').removeAttribute('src');$('tafter').hidden=true
 $('twait').hidden=false;$('tafterlabel').textContent='After';$('tresults').replaceChildren()
 $('tbatch').textContent='';$('tresultlabel').textContent='Results'
 for(const id of ['tsave','topen','tinfo','tfit','tactual','tzoom','tminus'])$(id).disabled=true
}
function removeInput(){
 ++sourceVersion;sourceImage=null;sourceSeed=null;loadingKey=''
 $('tbefore').removeAttribute('src');$('tbefore').hidden=true;$('tempty').hidden=false
 $('tname').textContent='PNG or JPEG · up to 15 MiB';$('tfile').value=''
 resetResults();checkSize();seedHint();transformLock(busy)
}
function checkSize(){
 const same=!sourceImage||[sourceImage.naturalWidth,sourceImage.naturalHeight].join(',')===$('tsize').value
 $('tpadrow').hidden=same;$('tpad').checked=false
 if(!same)transformStatus('Size mismatch · select Fit a copy or change resolution')
}
$('tsize').onchange=checkSize
$('tremove').onclick=()=>{removeInput();transformStatus('Ready')}
$('tbrowse').onclick=()=>$('tfile').click()
$('tgallery').onclick=()=>{workspace(true);$('gnotice').textContent='Select a work and click Transform'}
async function acceptImage(url,name,seed,restore=false){
 const version=++sourceVersion
 const im=new Image;im.src=url
 await im.decode()
 if(version!==sourceVersion||operation)return
 if(im.naturalWidth*im.naturalHeight>25000000)throw Error('Maximum 25 megapixels')
 const size=[im.naturalWidth,im.naturalHeight]
 sourceImage=im;sourceSeed=seed;resetResults()
 $('tbefore').src=url;$('tbefore').hidden=false;$('tempty').hidden=true
 $('tname').textContent=name+' · '+size.join(' × ')
 if(restore)$('ttime').textContent=''
 if(!restore&&tc.resolutions.some(r=>r.join()===size.join()))$('tsize').value=size.join()
 transformStatus('Ready');checkSize();seedHint()
}
$('tfile').onchange=async()=>{
 const f=$('tfile').files[0];if(!f)return
 $('tfile').value=''
 if(!['image/png','image/jpeg'].includes(f.type)||f.size>15*1024**2)return transformStatus('Choose PNG or JPEG up to 15 MiB')
 loadingKey='file';transformLock(busy)
 try{
 const data=await new Promise((resolve,reject)=>{const reader=new FileReader;reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(reader.error);reader.readAsDataURL(f)})
 await acceptImage(data,f.name,null)
 }catch(e){transformStatus('Image unavailable · '+e.message)}
 finally{loadingKey='';transformLock(busy)}
}
let pendingSource
function fromWork(i,v){
 if(busy||!tc)return
 transformView();removeInput()
 loadingKey=i.key;pendingSource={i,v};transformLock(busy);transformStatus('Loading image…')
 send('transform_asset',{key:i.key,variant:v})
}
$('gtransform').onclick=()=>fromWork(picked,gVariant==='input'?'final':gVariant)
function restoreTransform(i){
 const a=i.meta
 if(!tc||busy||a.engine!=='indrema'||a.mode!==tc.mode||!caps.indrema.steps.includes(a.steps)||!validSeed(a.seed)||!tc.resolutions.some(r=>r.join()===[a.width,a.height].join())||!validStrength(a.denoising_strength))return modal('Unavailable','Saved job does not match the current Img2Img capabilities.')
 $('tprompt').value=a.prompt;$('tnegative').value=a.negative_prompt||''
 $('tsize').value=[a.width,a.height].join();setStrength(a.denoising_strength,!tc.presets.includes(a.denoising_strength))
 $('tseedmode').value='fixed';$('tseed').value=a.seed;seedHint()
 if(a.has_input)fromWork(i,'input')
 else{transformView();removeInput();transformStatus('Saved input missing · choose an image')}
}
function seedHint(){
 const m=$('tseedmode').value
 $('tfixed').hidden=m!=='fixed'
 const n=m==='metadata'?sourceSeed:lastSeed
 $('tseedhint').textContent=m==='random'?'One shared seed for All Presets':m==='fixed'?'0 – 4294967295':validSeed(n)?'Seed · '+n:m==='reuse'?'No successful job yet':'Choose an input from Gallery to use its seed'
}
$('tseedmode').onchange=seedHint;$('tdice').onclick=()=>$('tseed').value=randomSeed()
function validStrength(n){return Number.isFinite(n)&&n>=tc.range[0]&&n<=tc.range[1]&&Math.abs(n*100-Math.round(n*100))<1e-7}
function buildTransform(all){
 if(!sourceImage)throw Error('Open an image or select one from Gallery')
 const prompt=$('tprompt').value.trim()
 if(!prompt)throw Error('Enter a prompt')
 const [width,height]=$('tsize').value.split(',').map(Number)
 if(!tc.resolutions.some(r=>r[0]===width&&r[1]===height)||!validStrength(strength)||all&&!tc.all_presets)throw Error('Unsupported resolution or strength')
 const sm=$('tseedmode').value
 const seed=sm==='random'?randomSeed():sm==='reuse'?lastSeed:sm==='metadata'?sourceSeed:$('tseed').valueAsNumber
 if(!validSeed(seed))throw Error('Choose a valid seed or a Gallery input with metadata')
 let url=sourceImage.src
 const w=sourceImage.naturalWidth,h=sourceImage.naturalHeight
 if(w!==width||h!==height||url.startsWith('data:image/jpeg')){
 if((w!==width||h!==height)&&!$('tpad').checked)throw Error('Dimensions must match · choose Fit a copy to continue')
 const c=document.createElement('canvas');c.width=width;c.height=height
 const ctx=c.getContext('2d'),scale=Math.min(width/w,height/h)
 ctx.fillStyle='#101614';ctx.fillRect(0,0,width,height);ctx.drawImage(sourceImage,(width-w*scale)/2,(height-h*scale)/2,w*scale,h*scale)
 url=c.toDataURL('image/png')
 }
 return {engine:'indrema',mode:tc.mode,operation:'img2img',prompt,negative_prompt:$('tnegative').value.trim(),width,height,steps:caps.indrema.default_steps,seed,denoising_strength:strength,all_presets:all,input_data:url.split(',')[1]}
}
function runTransform(all){
 if(busy||!tc||loadingKey)return
 let job
 try{job=buildTransform(all)}catch(e){transformStatus(e.message);return}
 resetResults();error='';start=Date.now();pendingSeed=job.seed;phaseLabel='';stopping=false
 operation={ids:[],seed:job.seed,expected:all?tc.presets.length:1}
 $('tstop').disabled=true;lock(true);beginActivity(job);status('Preparing · Seed '+job.seed)
 send('generate',{job})
}
$('trun').onclick=()=>runTransform(false);$('tall').onclick=()=>runTransform(true)
$('tstop').onclick=()=>{if(operation){stopping=true;$('tstop').disabled=true;send('stop_transform');transformStatus('Waiting for local cleanup')}}
$('tlogs').onclick=()=>$('logs').click()
let tz=1,tx=0,ty=0,tfit=true
const afterPic=$('tafter'),afterStage=$('tstage')
function paintAfter(){afterPic.style.transform='translate(-50%,-50%) translate('+tx+'px,'+ty+'px) scale('+tz+')'}
function fitAfter(){
 if(!afterPic.naturalWidth)return
 tx=ty=0;tfit=true;tz=Math.min(afterStage.clientWidth/afterPic.naturalWidth,afterStage.clientHeight/afterPic.naturalHeight);paintAfter()
}
afterPic.onload=()=>{afterPic.hidden=false;$('twait').hidden=true;fitAfter()}
new ResizeObserver(()=>{if(tfit)fitAfter()}).observe(afterStage)
function scaleAfter(n){tfit=false;tz=Math.max(.05,Math.min(n,12));paintAfter()}
$('tfit').onclick=fitAfter;$('tzoom').onclick=()=>scaleAfter(tz*1.2);$('tminus').onclick=()=>scaleAfter(tz/1.2)
$('tactual').onclick=()=>{tx=ty=0;scaleAfter(1/devicePixelRatio)}
afterStage.onpointerdown=e=>afterStage.setPointerCapture(e.pointerId)
afterStage.onpointermove=e=>{if(afterStage.hasPointerCapture(e.pointerId)){tfit=false;tx+=e.movementX;ty+=e.movementY;paintAfter()}}
function chooseResult(i){
 clearTransformPair()
 resultWork=i;const n=i.meta.denoising_strength
 $('tafterlabel').textContent='After · '+dcode(n)+' / '+n.toFixed(2)
 for(const b of $('tresults').children)b.classList.toggle('on',b.dataset.key===i.key)
 for(const id of ['tsave','topen','tinfo','tfit','tactual','tzoom','tminus'])$(id).disabled=false
 afterPic.src=i.thumb;send('transform_asset',{key:i.key,variant:'final'})
}
function showResults(group){
 if(!group.length)return
 $('tresults').replaceChildren()
 $('tresultlabel').textContent=group.length===3?'All Presets · 3':group.length===1?'Single result':'Partial results'
 $('tbatch').textContent='Seed '+group[0].meta.seed+' · '+group[0].meta.width+' × '+group[0].meta.height
 for(const i of group){
 const n=i.meta.denoising_strength,b=btn($('tresults'),'',()=>chooseResult(i))
 b.dataset.key=i.key;const im=new Image;im.src=i.thumb;const t=document.createElement('span')
 t.textContent=dcode(n)+' · '+presetName(n)+'\n'+n.toFixed(2);b.append(im,t)
 }
 chooseResult(group.find(i=>i.meta.denoising_strength===.5)||group[0])
}
$('tinfo').onclick=()=>modal('Transformation · Job info',JSON.stringify(resultWork.meta,null,2))
for(const op of ['save','open'])$('t'+op).onclick=()=>send(op,{key:resultWork.key,variant:'final'})
function transformEvent(d){
 if(d.event==='transform_asset'){
 if(d.key===loadingKey&&pendingSource?.v===d.variant){
 const {i,v}=pendingSource
 acceptImage(d.url,i.meta.job_id+' / '+v+'.png',i.meta.seed,v==='input').then(()=>{
 if(v==='input'){
 const group=[...new Map([...items,...shown].map(j=>[j.key,j])).values()].filter(j=>i.meta.batch_id&&j.meta.batch_id===i.meta.batch_id).sort((a,b)=>a.meta.denoising_strength-b.meta.denoising_strength)
 showResults(group.length?group:[i]);if(resultWork?.key!==i.key)chooseResult(i)
 }
 }).catch(e=>transformStatus(e.message)).finally(()=>{loadingKey='';transformLock(busy)})
 }else if(d.key===resultWork?.key&&d.variant==='final'){afterPic.src=d.url;transformPairImage(d.url)}
 return true
 }
 if(d.event==='notice'&&loadingKey&&!d.message.startsWith('Job masih')){loadingKey='';transformLock(busy)}
 if(d.event==='list'){
 seedHint()
 if(finished){
 const group=finished.ids.map(id=>d.items.find(i=>i.meta.job_id===id&&i.key.startsWith('0_'))).filter(Boolean)
 showResults(group)
 if(group.length<finished.expected||finished.failed)transformStatus((finished.stopped&&/local stop/i.test(finished.message)?'Stopped':group.length===finished.expected?'Cleanup error':'Failed')+' · '+group.length+' of '+finished.expected+' saved · '+finished.message)
 finished=null
 }
 }
 if(operation){
 if(d.event==='request_folder')$('tstop').disabled=false
 if(d.event==='phase'&&d.phase==='server_stop')$('tstop').disabled=true
 if(d.event==='batch_item'){phaseLabel=d.index+' / '+d.count+' · '+dcode(d.strength)+' · ';transformStatus('Preparing')}
 if(d.event==='job_started')operation.ids.push(d.job_id)
 if(d.event==='batch_results')operation.ids=d.items.map(i=>i.job_id)
 if(d.event==='job_error')operation.reason=d.error
 if(d.event==='task_exit'){
 finished={...operation,failed:!!d.code,stopped:stopping,message:operation.reason||error}
 operation=null;phaseLabel='';stopping=false
 }
 }
 return false
}
/*EXPERIENCE*/
resetResults();seedHint()
