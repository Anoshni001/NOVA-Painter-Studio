;(async()=>{
 const sleep=n=>new Promise(r=>setTimeout(r,n))
 const check=(name,ok)=>{send('assert',{name,ok:!!ok});if(!ok)throw Error(name)}
 const until=async fn=>{for(let n=0;n<100;n++){if(fn())return;await sleep(80)}throw Error('timeout '+fn)}
 try{
 await until(()=>indexed&&!busy&&pic.naturalWidth)
 $('nav').children[2].click()
 await until(()=>picked&&$('gpreview').naturalWidth)
 check('G03/G08/G14',browsing()&&shown.length===7&&document.querySelector('.work img').naturalWidth&&getComputedStyle($('cards')).display==='grid')
 if(picked.meta.favorite){
  check('G17',picked.key==='0_20261215_223550_0fc2cb5f')
  $('gstar').click();await until(()=>!picked.meta.favorite&&!$('gstar').disabled)
  send('assert',{name:'DONE',ok:true});return
 }
 const first=picked
 const filter=async(id,v,fn)=>{
 const prev=shown;$(id).value=v
 if(id==='gsearch')$(id).oninput();else $(id).onchange()
 await until(()=>shown!==prev);check(id+' '+v,fn())
 }
 await filter('gsearch','high collar',()=>shown.length>0&&shown.every(i=>i.prompt.toLowerCase().includes('high collar')))
 await filter('gsearch','0fc2cb5f',()=>shown.length===1)
 await filter('gsearch','',()=>shown.length===7)
 for(const [id,v,k] of [['gengine','bonsai','engine'],['gmode','hybrid','mode'],['gsize','768 × 1280','height']]){
 await filter(id,v,()=>shown.length>0&&shown.length<7&&shown.every(i=>i.meta[k]===(k==='height'?1280:v)))
 await filter(id,'',()=>shown.length===7)}
 await filter('gsort','old',()=>shown[0].meta.job_id.includes('020000'))
 await filter('gsort','new',()=>shown[0].key===first.key)
 document.querySelector('.work').click()
 $('glist').click();check('G15',getComputedStyle($('cards')).display==='flex');$('ggrid').click()
 check('G18',$('gid').textContent===first.meta.job_id&&$('gmeta').textContent.includes('52.97 s')&&$('gprompt').textContent===first.prompt)
 $('graw').click();await until(()=>$('gpreview').naturalWidth===512)
 check('G19 raw',gVariant==='raw');$('gfinal').click();await until(()=>$('gpreview').naturalWidth===512)
 check('G19 final',gVariant==='final')
 $('gcompare').click();await until(()=>!pic.hidden);check('compare',!browsing()&&selected.key===first.key)
 $('nav').children[2].click();await sleep(500)
 $('guse').click()
 check('G20',!browsing()&&engine==='indrema'&&mode==='hybrid'&&$('seedmode').value==='fixed'&&$('seed').value==='42'&&$('steps').value==='24'&&$('prompt').value===first.prompt&&$('size').value==='512,512'&&!busy)
 $('close').click()
 $('random').click();check('G21 fixed',validSeed($('seed').valueAsNumber)&&$('seed').value!=='42')
 $('seedmode').value='reuse';seedUI();check('G21 reuse',lastSeed===42&&$('fixedseed').hidden)
 $('seedmode').value='random';seedUI();check('G21 random',$('seedhint').textContent.includes('New seed'))
 choose('bonsai');$('prompt').value='';$('go').click();check('G28 smoke',!busy&&$('state').textContent.includes('Enter a prompt')&&$('modes').children.length===2)
 $('nav').children[2].click();await sleep(700)
 check('favorite target',picked.key===first.key&&!picked.meta.favorite)
 $('gstar').click();await until(()=>picked.meta.favorite&&!$('gstar').disabled)
 $('gfav').click();await until(()=>shown.length===1&&shown[0].meta.favorite)
 check('G16',picked.key===first.key)
 $('grefresh').click();await until(()=>!$('grefresh').disabled);await sleep(700)
 check('refresh',picked.meta.favorite)
 send('assert',{name:'DONE',ok:true})
 }catch(e){send('assert',{name:String(e),ok:false})}
})()
