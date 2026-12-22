function addTools(anchor,html){
 const r=document.createElement('div');r.className='row uxrow';r.style.flexWrap='wrap';r.innerHTML=html;$(anchor).before(r)
}
addTools('prompt','<input id=recipe placeholder="Preset name" size=12><select id=recipes aria-label="Saved presets"></select><button id=saveRecipe>Save</button><button id=loadRecipe>Load</button><button id=resetGen>Reset</button><button id=phistory>Prompts</button><button id=copyPrompt>Copy prompt</button>')
function updateRecipes(){$('recipes').replaceChildren(...Object.keys(prefs.recipes||{}).map(n=>new Option(n,n)))}
function persist(){send('preferences',{settings:prefs})}
$('saveRecipe').onclick=()=>{
 const n=$('recipe').value.trim();prefs.recipes??={}
 if(!n||n in prefs.recipes)return status('Use a unique preset name')
 prefs.recipes[n]={engine,mode,fields:Object.fromEntries(['prompt','negative','size','steps','seedmode','seed'].map(k=>[k,$(k).value]))};persist();updateRecipes();$('recipes').value=n
}
$('loadRecipe').onclick=()=>{
 const r=prefs.recipes?.[$('recipes').value];if(!r||!caps[r.engine]?.modes.includes(r.mode))return
 choose(r.engine,r.mode);for(const k of ['prompt','negative','size','steps','seedmode','seed'])$(k).value=r.fields[k];seedUI()
}
$('resetGen').onclick=()=>{choose(engine);$('prompt').value=$('negative').value='';$('seedmode').value='random';seedUI()}
$('copyPrompt').onclick=()=>navigator.clipboard.writeText($('prompt').value).catch(()=>status('Clipboard unavailable'))
$('phistory').onclick=()=>{modal('Recent prompts','');for(const i of items)if(i.meta.prompt)btn($('content'),i.meta.prompt,()=>{$('prompt').value=i.meta.prompt;$('close').click()}).style.whiteSpace='normal'}
addTools('tprompt','<button id=trReset>Reset</button><button id=trNext>Result as input</button>')
addTools('eprompt','<button id=edReset>Reset</button><button id=edNext>Result as input</button>')
$('trReset').onclick=()=>{$('tprompt').value=$('tnegative').value='';$('tseedmode').selectedIndex=0;$('tseedmode').dispatchEvent(new Event('change'));setStrength(.5,false);$('tpad').checked=false}
$('edReset').onclick=()=>{$('eprompt').value=$('eneg').value='';$('eseedmode').selectedIndex=0;$('eseedmode').dispatchEvent(new Event('change'));$('efast').click()}
$('trNext').onclick=()=>resultWork?fromWork(resultWork,'final'):transformStatus('Generate a result first')
$('edNext').onclick=()=>{const i=items.find(x=>x.meta.job_id===ed.result?.job_id);if(i)editFromGallery(i);else editMsg('Generate a result first')}
for(const ev of ['dragover','drop','paste'])document.addEventListener(ev,e=>{
 if(busy||!(editing()||transforming()))return
 const files=(e.clipboardData||e.dataTransfer)?.files
 if(ev==='dragover'){e.preventDefault();return}
 if(!files?.length)return
 e.preventDefault();const t=new DataTransfer();t.items.add(files[0])
 const el=$(editing()?'esource':'tfile');el.files=t.files;el.dispatchEvent(new Event('change',{bubbles:true}))
})
addTools('uapply','<button id=saveUp>Save preset</button><button id=loadUp>Load preset</button><button id=toEdit>Edit result</button>')
$('saveUp').onclick=()=>{prefs.upPreset={mode:$('umode').value,model:$('umodel').value,scale:up.scale,filters:{...up.filters}};persist();upStatus('Preset saved')}
$('loadUp').onclick=()=>{const v=prefs.upPreset;if(!v)return upStatus('Save a preset first');$('umode').value=v.mode;$('umodel').value=v.model;up.scale=v.scale;upSetFilters(v.filters);upUI()}
$('toEdit').onclick=()=>up.result?editFromGallery(up.result):upStatus('Process an image first')
for(const id of ['fsource','ftarget']){
 const im=new Image();im.id='pic'+id;im.style='height:70px;max-width:100%;object-fit:contain';im.hidden=true;$(id).after(im)
 $(id).addEventListener('change',()=>{if(im.src)URL.revokeObjectURL(im.src);im.hidden=!$(id).files.length;if(!im.hidden)im.src=URL.createObjectURL($(id).files[0])})
}
btn($('ftarget').parentElement,'Swap inputs',e=>{
 e.preventDefault();const a=$('fsource'),b=$('ftarget')
 if(!a.files.length||!b.files.length)return
 const f=a.files;a.files=b.files;b.files=f
 for(const el of [a,b])el.dispatchEvent(new Event('change',{bubbles:true}))
}).id='swapFiles'
for(const id of ['fstrength','frestore','ffidelity']){
 const v=$(id),r=v.cloneNode();r.type='range';r.removeAttribute('id');r.ariaLabel=id;r.value=v.value
 r.oninput=()=>v.value=r.value;v.oninput=()=>r.value=v.value;v.after(r)
}
