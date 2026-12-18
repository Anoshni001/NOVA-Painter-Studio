import fs from 'node:fs'
import path from 'node:path'
import {execFileSync} from 'node:child_process'
const dir=path.resolve(process.argv[2]), scenario=process.argv[3]
const log=(...v)=>{console.log(...v);fs.appendFileSync(path.join(dir,scenario+'.log'),v.join(' ')+'\n')}
const wait=n=>new Promise(r=>setTimeout(r,n))
const pages=await (await fetch('http://127.0.0.1:9227/json/list')).json()
const targets=pages.filter(p=>p.title==='NOVA Painter Studio'&&p.type==='page')
if(targets.length!==1||!targets[0].webSocketDebuggerUrl.startsWith('ws://127.0.0.1:9227/'))throw Error('Ambiguous target')
const ws=new WebSocket(targets[0].webSocketDebuggerUrl)
await new Promise((ok,fail)=>{ws.onopen=ok;ws.onerror=fail})
let seq=0,requests=new Map()
ws.onmessage=e=>{
 const m=JSON.parse(e.data)
 if(m.id)requests.get(m.id)?.(m)
 if(m.method==='Runtime.exceptionThrown')log('Exception',m.params.exceptionDetails.exception?.description)
}
function call(method,params={}){
 return new Promise((ok,fail)=>{
  const id=++seq,t=setTimeout(()=>fail(Error(method+' timeout')),15000)
  requests.set(id,m=>{clearTimeout(t);requests.delete(id);if(m.error)fail(Error(m.error.message));else ok(m.result)})
  ws.send(JSON.stringify({id,method,params}))
 })
}
async function js(expression){
 const r=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true})
 if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text)
 return r.result.value
}
async function until(expr,n=10000){
 const end=Date.now()+n
 while(Date.now()<end){if(await js('!!('+expr+')'))return;await wait(100)}
 throw Error('Timeout '+expr+' '+await js("document.getElementById('estatus')?.textContent"))
}
const click=id=>js('document.getElementById("'+id+'").click()')
async function shot(name){
 await wait(350)
 const r=await call('Page.captureScreenshot',{format:'png'})
 fs.writeFileSync(path.join(dir,name+'.png'),Buffer.from(r.data,'base64'))
}
async function check(name,expr){
 if(!await js(expr))throw Error(name+' '+expr)
 log('PASS',name)
}
await call('Runtime.enable')
try{
 log('connected',JSON.stringify(await js("[innerWidth,innerHeight,typeof ed,typeof caps,document.querySelectorAll('nav button').length]")))
 await until('typeof ed==="object"&&ed.ready&&!busy')
 await js("$('nav').children[4].click()")
 await check('navigation','editing()&&surface.clientWidth>200')
  const ref=path.resolve('../outputs/P17C1E_SmartMask_Inpainting_20261217_231527')
 const prev=path.resolve('../outputs/P17D_20261217_233000')
 const source=path.join(ref,'original.png')
 const mask=path.join(ref,'smart-mask.png')
 async function file(id,f){
  const {root}=await call('DOM.getDocument')
  const {nodeId}=await call('DOM.querySelector',{nodeId:root.nodeId,selector:'#'+id})
  await call('DOM.setFileInputFiles',{nodeId,files:[f]})
  await wait(220);await until('!ed.loading&&!ed.pending')
 }
 async function action(id){
  await click(id);await wait(100);await until('!ed.pending&&!ed.loading');await wait(80)
 }
 async function mouse(a,b=a){
  const [x,y]=a
  await call('Input.dispatchMouseEvent',{type:'mousePressed',x,y,button:'left',buttons:1,clickCount:1})
  if(b!==a)await call('Input.dispatchMouseEvent',{type:'mouseMoved',x:b[0],y:b[1],button:'left',buttons:1})
  await call('Input.dispatchMouseEvent',{type:'mouseReleased',x:b[0],y:b[1],button:'left',buttons:0,clickCount:1})
  await wait(100);await until('!ed.pending',18000);await wait(140)
 }
 const pt=(x,y)=>js('(()=>{let r=raster.getBoundingClientRect();return [r.x+ed.left+('+x+'+.5)*ed.z,r.y+ed.top+('+y+'+.5)*ed.z]})()')
 const slider=async(k,n)=>{await js("(()=>{let a=$('e"+k+"');a.value="+n+";a.dispatchEvent(new Event('input'));a.dispatchEvent(new Event('change'))})()");await wait(160);await until('!ed.pending');await wait(100)}
 await file('esource',source)
 await check('source native raster and lazy load','ed.w===512&&ed.h===512&&ed.state.encoder_calls===0')
 if(scenario==='component'){
  await shot('dark')
  await click('theme');await check('light theme',"body.classList.contains('light')");await shot('light');await click('theme')
  await click('emanual');await click('eone')
  await check('1:1','Math.abs(ed.z*devicePixelRatio-1)<.001')
  await click('eplus');await click('epan')
  const p=await pt(200,200);await mouse(p,[p[0]+28,p[1]-15])
  await check('zoom and pan','ed.x>20&&ed.y<0')
  await click('ebrush');await mouse(await pt(200,210),await pt(240,240))
  await check('brush under zoom and pan',"ed.state.nonzero>300&&tint.getContext('2d').getImageData(220,225,1,1).data[3]===255")
  const first=await js('ed.state.mask_digest')
  await click('eerase');await mouse(await pt(220,225))
  await check('eraser',"tint.getContext('2d').getImageData(220,225,1,1).data[3]===0")
  const second=await js('ed.state.mask_digest')
  await action('eundo');await check('exact undo',"ed.state.mask_digest==='"+first+"'")
  await action('eredo');await check('exact redo',"ed.state.mask_digest==='"+second+"'")
  await slider('alpha',32);await check('opacity keeps pixels',"ed.state.mask_digest==='"+second+"'&&$('ealphaval').textContent==='32%'")
  await action('eclear');await check('clear and generation guard',"!ed.state.nonzero&&$('erun').disabled")
  await file('emaskfile',source);await check('invalid mask recovery',"$('estatus').classList.contains('warn')&&!ed.state.nonzero")
  await file('emaskfile',path.resolve('../outputs/P17C1D_MaskRefinement_20261217_201557/01-Baseline-mask.png'))
  await slider('expand',4);await slider('shrink',2);await check('shrink applied','ed.state.settings.shrink===2')
  await slider('shrink',0);await slider('feather',8)
  await check('feather pixel 253',"tint.getContext('2d').getImageData(256,420,1,1).data[3]===253")
  const refined=await js('ed.state.mask_digest')
  await action('einvert');await check('invert exact',"tint.getContext('2d').getImageData(256,420,1,1).data[3]===2")
  await action('eundo');await check('refinement history',"ed.state.mask_digest==='"+refined+"'")
  await click('efit');await shot('manual')
  await action('eexport')
  const exported=await js("$('estatus').textContent.split(' · ')[1]")
  if(!exported||!fs.existsSync(exported))throw Error('No export')
  fs.copyFileSync(exported,path.join(dir,'export.png'))
  log('PASS','PNG export')
  const old=await js('ed.state.session')
  await file('esource',path.resolve('../outputs/P17C_Outpainting_20261216_195348/expanded-input.png'))
  await js("editEvent({event:'mask_result',id:1,session:'"+old+"',nonzero:300})")
  await check('image switch and stale rejection',"ed.state.session!=='"+old+"'&&!ed.state.nonzero&&ed.w===768&&$('erun').disabled")
  await click('eout');await check('outpaint preview','ed.mode==="out"&&ed.method==="emerald_fast"&&ed.z*1024<=surface.clientWidth')
  await click('emk2');await check('MK2 selection','ed.method==="emerald_mk2"')
  await click('efast');await file('esource',source)
  await check('empty prompt guard',"(()=>{try{editBuild()}catch(e){return /prompt/.test(e.message)}})()")
  await js("$('eprompt').value='sample';$('eseedmode').value='fixed';$('eseed').value=-1")
  await check('invalid seed guard',"(()=>{try{editBuild()}catch(e){return /seed/.test(e.message)}})()")
  await js("$('eseed').value=42;start=Date.now();beginActivity(editBuild());activityEvent({event:'request_folder'});activityEvent({event:'phase',phase:'indrema_generation',status:'running'})")
  await until("activeRun.bar.timer.textContent!=='00:00'",5000)
  await check('simulated activity and timer',"!activeRun.bar.el.hidden&&activeRun.bar.timer.textContent!=='00:00'&&!activeRun.bar.stop.disabled")
  await js("activityEvent({event:'task_exit'});start=null;transformView()")
  await check('transformation presets','transforming()&&tc.presets.join()==="0.25,0.5,0.75"&&tc.all_presets')
  await js("workspace(false);choose('indrema','hybrid')")
  await check('Generate engine modes','mode==="hybrid"&&caps.indrema.modes.length===4&&caps.bonsai.modes.length===2')
  await js('workspace(true)');await until("shown.length>0")
  await check('Gallery works','browsing()&&shown.length>0')
  await click('gedit');await until('editing()&&!ed.loading&&ed.img')
  await check('Gallery to editor','ed.w===picked.meta.width')
 }
  if(scenario.startsWith('regress')){
  await js("workspace(true)");await until("shown.filter(i=>editingJob(i.meta)).length===3")
  await check('Gallery methods unique','new Set(shown.filter(i=>editingJob(i.meta)).map(i=>i.meta.method)).size===3')
  for(const m of ['inpainting','emerald_fast','emerald_mk2']){
   await js("pick(shown.find(i=>i.meta.method==='"+m+"'))")
   await click('graw');await until("gVariant==='input'&&$('gpreview').naturalWidth===512")
   await check('Before source '+m,"$('graw').textContent==='Before'&&picked.meta.has_input&&picked.meta.has_mask")
   await click('gcompare');await until("genPair.mode==='side'")
   await check('Compare uses input '+m,"genPair.view.querySelector('.first img').naturalWidth===512&&genPair.view.querySelector('.second img').naturalWidth==="+(m==='inpainting'?512:768))
   await js("genPair.buttons.slide.click()")
   await check('slider or size fallback '+m,"genPair.mode==='"+(m==='inpainting'?'slide':'side')+"'")
   await js("workspace(true)");await until("picked?.meta.method==='"+m+"'")
   await click('guse');await until("editing()&&!ed.loading&&ed.state&&$('eseedmode').value==='fixed'")
   await check('Use Settings '+m,"(editBuild().method||editBuild().operation)==='"+m+"'&&editBuild().seed===42&&$('eprompt').value===picked.prompt")
   if(m==='inpainting')await check('saved grayscale mask restored',"ed.state.nonzero>0&&ed.state.manual===true")
   await js("workspace(true)");await until("browsing()&&shown.length")
  }
  await js("transformView()");await file('tfile',source)
  await until("!!sourceImage&&!loadingKey")
  await js("$('tprompt').value='studio';$('tseedmode').value='fixed';$('tseed').value=42")
  for(const [i,str] of [.25,.5,.75].entries()){
   await js("$('tpresets').children["+i+"].click()")
   await check('Transformation preset '+str,"buildTransform(false).denoising_strength==="+str+"&&buildTransform(true).all_presets&&buildTransform(true).seed===42")
  }
  await js("workspace(false)")
  for(const [engine,modes] of Object.entries({bonsai:['original','fast'],indrema:['original','fast','faceid','hybrid']})){
   for(const mode of modes){
    await js("choose('"+engine+"','"+mode+"')")
    await check(engine+' '+mode,"engine==='"+engine+"'&&mode==='"+mode+"'&&$('reference').hidden==="+(mode==='original')+"&&!!$('size').value")
   }
  }
  await js("editView();editMode('manual');$('eseedmode').value='reuse';lastSeed=987;editUI()")
  await file('esource',source)
  await click('ebrush');await mouse(await pt(125,148))
  await check('reuse seed','editBuild().seed===987')
  await js("$('eseedmode').value='random'")
  await check('random seed','validSeed(editBuild().seed)')
  await js("ed.smart=false;editMode('manual')")
  await check('simulated missing model manual mode',"$('esmart').disabled&&!$('ebrush').disabled&&ed.state.nonzero>0")
  await click('efull');await until("body.classList.contains('efull')")
  await click('efull');await until("!body.classList.contains('efull')")
  await wait(400)
  for(const [width,height] of [[900,580],[1540,840]]){
   await call('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false})
   await wait(250);await click('efit')
   await check('responsive '+width,"surface.clientWidth>220&&surface.clientHeight>150&&$('editing').scrollWidth<=$('editing').clientWidth+2")
   await mouse(await pt(305,310))
   await check('coordinate '+width,"tint.getContext('2d').getImageData(305,310,1,1).data[3]===255")
   await action('eclear')
  }
  await call('Emulation.clearDeviceMetricsOverride')
  await file('esource',path.join(dir,'portrait.png'))
  await click('efit');await mouse(await pt(150,350))
  await check('portrait coordinate',"ed.w===320&&ed.h===480&&tint.getContext('2d').getImageData(150,350,1,1).data[3]===255&&!ed.state.encoder_calls")
  await file('esource',source)
  await js("editMode('out');$('efields').scrollTop=0")
  await shot('outpainting-controls')
 }

 if(scenario.startsWith('live')){
  const test=path.resolve('../P17E_20261218_1248-test')
  if(!fs.existsSync(path.join(test,'jobs')))throw Error('Missing isolation')
  const names=['inpainting','emerald_fast','emerald_mk2']
  for(const name of names){
   const already=fs.readdirSync(path.join(test,'jobs')).some(f=>{
    const p=path.join(test,'jobs',f,'result.json')
    if(!fs.existsSync(p))return false
    const r=JSON.parse(fs.readFileSync(p));return r.method===name&&r.status==='completed'
   })
   if(already){log('RETAIN',name);continue}
   const q=JSON.parse(fs.readFileSync(path.join(prev,name+'-actual','request.json')))
   await js("$('eprompt').value="+JSON.stringify(q.prompt)+";$('eneg').value="+JSON.stringify(q.negative_prompt)+";$('eseedmode').value='fixed';$('eseed').value=42;editUI()")
   if(name==='inpainting'){
    await click('einclude');await mouse(await pt(256,420))
    await check('include on CPU','ed.state.encoder_calls===1&&ed.state.nonzero>0&&ed.points.length===1')
    await click('eexclude');await mouse(await pt(260,225))
    await check('exclude cached','ed.state.encoder_calls===1&&!ed.state.encoding_ms&&ed.points.length===2&&ed.points[1][2]===0')
    await shot('smart')
    await slider('expand',4);await slider('feather',8)
    await check('smart refinement','ed.state.settings.expand===4&&ed.state.settings.feather===8')
    fs.writeFileSync(path.join(dir,'sent-preview.png'),Buffer.from(await js('ed.state.png_base64'),'base64'))
   }else{
    await click('eout');await click(name==='emerald_fast'?'efast':'emk2')
    await shot(name+'-preview')
   }
   await check('profile ready '+name,"!$('erun').disabled&&(editBuild().method||editBuild().operation)==='"+name+"'")
   const begin=Date.now()
   await click('erun');await until('ed.running&&busy&&activeRun')
   await until('activeRun&&!activeRun.bar.stop.disabled')
   await shot(name+'-activity')
   const samples=[]
   let last=''
   while(await js('ed.running||busy')){
    const phase=await js("activeRun?.bar.phase.textContent||''")
    if(phase!==last){log('phase',name,phase);last=phase}
    let gpu=''
    try{gpu=execFileSync('nvidia-smi',['--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],{windowsHide:true,timeout:4000}).toString().trim()}catch{}
    samples.push({sec:(Date.now()-begin)/1000,phase,gpu})
    if(Date.now()-begin>900000)throw Error('Runtime timeout')
    await wait(1900)
   }
   fs.writeFileSync(path.join(dir,name+'-samples.json'),JSON.stringify(samples,null,2))
   const result=await js("({r:ed.result,fail:ed.failure,digest:ed.sentDigest,status:$('estatus').textContent,elapsed:$('etime').textContent,log:log.slice(-600)})")
   fs.writeFileSync(path.join(dir,name+'-gui.json'),JSON.stringify(result,null,2))
   if(!result.r||result.fail)throw Error(name+' '+result.status)
   if(!fs.existsSync(path.join(test,'jobs',result.r.job_id,'final.png')))throw Error('Isolation mismatch')
   log('PASS','actual',name,result.r.job_id,result.r.generation_seconds)
   await until('editPair.mode==="side"&&items.some(i=>i.meta.job_id===ed.result.job_id)')
   await shot(name)
   await js("editPair.buttons.before.click()");await check('Before '+name,'editPair.mode==="before"')
   await js("editPair.buttons.after.click()");await check('After '+name,'editPair.mode==="after"')
   await js("editPair.buttons.slide.click()");await check('Compare '+name,'editPair.mode==="'+(name==='inpainting'?'slide':'side')+'"')
  }
 }


}catch(e){log('FAIL',String(e));process.exitCode=1}
finally{ws.close()}




